"""SOPHIA Universal: bounded synthetic model-discovery and transfer inside math_bench.
The hidden simulators provide observations, not solution expressions. Existing HEPHAESTUS
programs fit source observations; their structure and fitted coefficients are kept fixed
when testing a matched and a mismatched unseen environment. Not a physical or market model.
"""
import hashlib,json,math,random
from collections import Counter
from pathlib import Path
import numpy as np

VERSION='sophia-universal/1'
DOMAINS=('dynamics','physical_response','probability_surrogate','network_response','resource_control','optimization')
FAMILIES=('linear','interaction','threshold','curvature','oscillation','saturation','mixed')
MAX_TRIALS=256
MAX_FINALISTS=8
TOOL_LABEL_INTERVAL=8

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def problem(seed):
    r=np.random.default_rng(seed)
    family=FAMILIES[int(r.integers(len(FAMILIES)))]
    a=r.uniform(.4,1.8,3)
    domains=r.choice(DOMAINS,2,replace=False).tolist()
    other=next(f for f in r.permutation(FAMILIES).tolist() if f!=family)
    return {'seed':int(seed),'family':family,'other':other,'coefficients':a.tolist(),
            'source_domain':domains[0],'target_domain':domains[1]}

def response(x,a,family):
    u,v,z=x.T
    y=a[0]*u+a[1]*v-a[2]*z
    if family=='interaction':y=y+a[1]*u*v
    elif family=='threshold':y=y+a[2]*np.maximum(u-v-.2,0)
    elif family=='curvature':y=y+a[0]*u*u-a[1]*z*z
    elif family=='oscillation':y=y+a[2]*np.sin(2*u)
    elif family=='saturation':y=y+a[2]*np.tanh(u+v)
    elif family=='mixed':y=y+a[0]*np.abs(u+v)+a[1]*v*z+a[2]*np.sin(z)
    elif family!='linear':raise ValueError('family')
    return y

def observations(p):
    r=np.random.default_rng(p['seed']+832197)
    # All observations in an explicit common dimensionless coordinate system.
    x=r.uniform(-1.6,1.6,(40,3))
    dev=r.uniform(-1.6,1.6,(40,3))
    confirm=r.uniform(-1.8,1.8,(40,3))
    target=r.uniform(-2.,2.,(48,3))
    a=p['coefficients'];f=p['family']
    return (x,response(x,a,f)),(dev,response(dev,a,f)),(confirm,response(confirm,a,f)),(target,response(target,a,f)),(target,response(target,a,p['other']))

def metric(pred,actual,linear,quadratic):
    if not all(np.isfinite(z).all() for z in (pred,actual,linear,quadratic)):raise ValueError('nonfinite experiment')
    mse=lambda v:float(np.mean((v-actual)**2))
    err,base,strong=mse(pred),mse(linear),mse(quadratic)
    variance=float(np.var(actual));floor=max(1e-8,.0001*variance)
    gain=(min(base,strong)-err)/max(min(base,strong),floor)
    return {'mse':err,'linear_mse':base,'quadratic_mse':strong,'strong_gain':max(-10.,min(1.,gain)),
            'normalized_rmse':math.sqrt(err/max(variance,1e-8))}

def tool_labels(p):
    """Measured development utility of each primitive (best of four fixed templates).
    Match the original METIS tool curriculum. No transfer or final labels enter replay.
    """
    from metis_science import OPS
    from athena_hephaestus import math_tool,math_baseline,strong_math_baseline
    (x,y),(probe,actual),*_=observations(p)
    base=min(float(np.mean((math_baseline(x,y,probe)-actual)**2)),
             float(np.mean((strong_math_baseline(x,y,probe)-actual)**2)))
    floor=max(1e-8,.0001*float(np.var(actual)))
    gains=[]
    for op in OPS:
        err=min(float(np.mean((math_tool([[op,a,b,c]],x,y,probe)-actual)**2))
                for a,b,c in ((1,2,7),(2,3,8),(3,1,7),(1,2,8)))
        gain=(base-err)/max(base,floor)
        if not math.isfinite(gain):raise ValueError('nonfinite instrument teacher')
        gains.append(float(np.clip(gain,-1.,1.)))
    return gains

def evaluate(program,p):
    from athena_hephaestus import math_tool,math_baseline,strong_math_baseline,validate_program
    validate_program(program,'math')
    train,dev,confirm,target,negative=observations(p)
    x,y=train
    # The model is fitted only to source observations; same fit used for all probes.
    probe=np.concatenate([dev[0],confirm[0],target[0]])
    pred=math_tool(program,x,y,probe)
    lin=math_baseline(x,y,probe);quad=strong_math_baseline(x,y,probe)
    a,b=len(dev[0]),len(dev[0])+len(confirm[0])
    primary=metric(pred[:a],dev[1],lin[:a],quad[:a])
    replication=metric(pred[a:b],confirm[1],lin[a:b],quad[a:b])
    transferred=metric(pred[b:],target[1],lin[b:],quad[b:])
    counterexample=metric(pred[b:],negative[1],lin[b:],quad[b:])
    # Transfer structure alone to a related problem with changed coefficients:
    # the same program receives 12 target calibration observations. All controls
    # receive the identical observations; no target probe data is used to fit.
    r=np.random.default_rng(p['seed']+992145)
    ax=r.uniform(-1.6,1.6,(12,3));ay_coeff=np.array(p['coefficients'])*r.uniform(.5,1.5,3)
    ay=response(ax,ay_coeff,p['family']);actual=response(target[0],ay_coeff,p['family'])
    adaptation=metric(math_tool(program,ax,ay,target[0]),actual,math_baseline(ax,ay,target[0]),strong_math_baseline(ax,ay,target[0]))
    # Absolute quality as well as gain; no gain credit on already exact conventional baselines.
    useful=min(primary['strong_gain'],replication['strong_gain'])>.05
    transferable=(useful and transferred['strong_gain']>.05 and transferred['normalized_rmse']<=.20)
    return {'primary':primary,'confirm':replication,'transfer':transferred,'mismatch':counterexample,
            'source_useful':useful,'transfer_supported':transferable,'structure_transfer':adaptation,
            'structure_transfer_supported':bool(useful and adaptation['strong_gain']>.05 and adaptation['normalized_rmse']<=.20),
            'mismatch_rejected':counterexample['normalized_rmse']>.20,
            'structure_frozen':True,'coefficients_refit_on_target':False}

class Universal:
    def __init__(self,w):
        self.w=w;self.rows=[];self.count=Counter();self.final=[]
        self.r=random.Random(w.seed+7100701)
        self.plan={'version':VERSION,'development_seed_namespace':7100701,'final_seed_namespace':7100799,
                   'max_trials':MAX_TRIALS,'max_finalists':MAX_FINALISTS,'domains':list(DOMAINS),'tool_label_interval':TOOL_LABEL_INTERVAL,
                   'thresholds':{'strong_gain':.05,'normalized_rmse':.20},
                   'scope':'synthetic cross-context transfer in known dimensionless coordinates; not real-world analogies'}
        self.w.event('sophia_universal_plan',commit=digest(self.plan),plan=self.plan)
    def eligible(self,s):
        # Invoked only when the scientist voluntarily selects math_bench. Keep legacy math lab available.
        return len(self.rows)<MAX_TRIALS and self.w.mode=='full' and s.r.random()<.5
    def act(self,s):
        from metis_science import tool_features
        w=self.w;work=w.workshop
        seed=7100701*10**7+w.seed*10000+len(self.rows)
        p=problem(seed);(x,y),*_=observations(p)
        features=tool_features(x,y)
        neural=w.metis.tool_scores(s,features) if w.metis and s.id in w.metis.models else None
        # No hidden family labels or target observations in selection.
        program,parents=work.choose_program(s,'math','universal:'+p['source_domain'],neural)
        if getattr(w,'metis_g2',None):program,parents=w.metis_g2.recommend(s,x,y,program,parents)
        key=work.register(s,'math',program,parents)
        program=work.methods[key]['program']
        out=evaluate(program,p)
        gain=min(out['primary']['strong_gain'],out['confirm']['strong_gain'])
        ev={'domain':'math','family':'universal:'+p['source_domain'],'seed':seed,'primary':out['primary'],'confirm':out['confirm']}
        # Same legacy workshop evidence contract and accounting, based only on source.
        work.observe(s,key,gain,ev,out['source_useful'])
        if getattr(w,'metis_g2',None):w.metis_g2.observe(s,program,out['primary'],out['confirm'])
        teacher=None
        if neural is not None and getattr(w.metis,'online',False) and len(self.rows)%TOOL_LABEL_INTERVAL==0:
            from metis_science import OPS
            teacher=tool_labels(p)
            for j,v in enumerate(teacher):w.metis.record(s,'tool',features,v,j)
            self.count['metis_tool_labels']+=len(OPS)
            # The ordinary METIS replay/scheduler learns these labels; no separate optimizer or reserved feedback.
        # Do not mix single-program gain with the best-of-four teacher within this new lab.
        row={'id':digest([w.seed,seed,key,s.id]),'author':s.id,'generation':s.gen,'tick':w.tick,'project':s.fin_project.get('id') if s.fin_project else None,
             'scope':w.finlab.scope_for(s),'problem':p,'method':key,'program':program,'parents':list(parents),'result':out,
             'split':'development','origin':'hephaestus_math_bench','input_observations':40,'metis_tool_teacher':teacher}
        self.rows.append(row);self.count['trials']+=1
        self.count['source_useful']+=int(out['source_useful']);self.count['transfer_supported']+=int(out['transfer_supported'])
        self.count['mismatch_rejected']+=int(out['mismatch_rejected']);self.count['structure_transfer_supported']+=int(out['structure_transfer_supported'])
        self.count['metis_guided_contexts']+=int(neural is not None)
        self.w.event('sophia_universal_trial',row=row)
        # Publish observed evidence, not hidden laws or final results. No productivity reward.
        if out['source_useful']:
            fact={'experiment_id':row['id'],'method':key,'source':p['source_domain'],'target':p['target_domain'],
                  'source_gain':gain,'transfer_supported':out['transfer_supported'],
                  'transfer_error':out['transfer']['normalized_rmse'],'structure_transfer_supported':out['structure_transfer_supported'],'mismatch_rejected':out['mismatch_rejected'],
                  'scope':'synthetic development; not general scientific proof'}
            w.finlab._fact(s,'sophia_universal_evidence',fact)
        s.fin_last={'kind':'math_method','method':key,'gain':gain,'family':'universal:'+p['source_domain']}
        return max(-.2,min(.18,gain*.18))
    def freeze(self):
        if self.final:return
        eligible={}
        for r in self.rows:
            if r['result']['transfer_supported']:
                eligible.setdefault(r['method'],r)
        selected=sorted(eligible.values(),key=lambda r:(-r['result']['transfer']['strong_gain'],r['method']))[:MAX_FINALISTS]
        self.w.event('sophia_universal_freeze',methods=[r['method'] for r in selected],commit=digest([r['method'] for r in selected]))
        for i,row in enumerate(selected):
            # New seed namespace, disjoint from development. No training, reward, or memory feedback.
            p=problem(7100799*10**7+self.w.seed*10000+i)
            self.final.append({'method':row['method'],'program':row['program'],'problem':p,'result':evaluate(row['program'],p),'split':'final'})
    def summary(self):
        body={'version':VERSION,'plan':self.plan,'counts':dict(self.count),'development':self.rows,'final':self.final}
        # A training candidate, not a verified natural-language literature analogy.
        body['chaos_curriculum']=[{'trial':r['id'],'source':r['problem']['source_domain'],'target':r['problem']['target_domain'],
            'method':r['method'],'mechanism_match_by_construction':True,
            'observed_transfer':r['result']['transfer_supported'],'observed_structure_transfer':r['result']['structure_transfer_supported'],'observed_mismatch_rejection':r['result']['mismatch_rejected'],
            'label_scope':'synthetic functional transfer only; do not relabel as real paper analogy'} for r in self.rows]
        from metis_neural import atomic_json
        atomic_json(self.w.folder/'r107_universal.json',body)
        return {'version':VERSION,'counts':dict(self.count),'finalists':len(self.final),'final_supported':sum(x['result']['transfer_supported'] for x in self.final),
                'archive_sha256':digest(body),'scope':self.plan['scope']}

def audit(folder,report):
    from r107_metis import merge,summarize
    folder=Path(folder);body=json.loads((folder/'r107_universal.json').read_text())
    u=report['r107']['universal']
    if digest(body)!=u['archive_sha256']:raise ValueError('universal archive mismatch')
    rows=body['development'];final=body['final']
    if len(rows)>MAX_TRIALS or len({r['id'] for r in rows})!=len(rows):raise ValueError('universal duplicate/limit')
    if {r['problem']['seed'] for r in rows}&{r['problem']['seed'] for r in final}:raise ValueError('universal seed leakage')
    for r in rows+final:
        if r.get('metis_tool_teacher') is not None:
            if not np.allclose(r['metis_tool_teacher'],tool_labels(r['problem']),rtol=1e-7,atol=1e-9):raise ValueError('METIS teacher replay mismatch')
        out=evaluate(r['program'],r['problem'])
        for k in ('primary','confirm','transfer','mismatch','structure_transfer'):
            for v in out[k]:
                if not math.isclose(out[k][v],r['result'][k][v],rel_tol=1e-7,abs_tol=1e-9):raise ValueError('universal numerical replay mismatch')
        for k in ('source_useful','transfer_supported','structure_transfer_supported','mismatch_rejected','structure_frozen','coefficients_refit_on_target'):
            if out[k]!=r['result'][k]:raise ValueError('universal result mismatch')
    decisions=[];path=folder/'meduza_decisions.jsonl'
    if path.exists():
        decisions=[json.loads(line) for line in path.read_text().splitlines()]
        for d in decisions:
            if d.get('metis') is not None:
                a=d.get('metis_verified',{});expected=merge(d['snapshot'],d['metis'],a.get('previous',-1))
                if a!=expected:raise ValueError('METIS interface mismatch')
                g2=d.get('metis_g2_verified');final_decision=expected['final']
                if g2 is not None:
                    g2_expected=merge(d['snapshot'],g2['raw'],final_decision)
                    if g2!=g2_expected:raise ValueError('G2 verifier mismatch')
                    final_decision=g2_expected['final']
                if d['final']!=final_decision:raise ValueError('METIS final mismatch')
    return {'passed':True,'trials':len(rows),'finalists':len(final),'metis_interface':summarize(decisions),
            'scope':'replay synthetic numerical trials and compare recorded METIS suggestions; not full neural retraining or causal improvement'}
