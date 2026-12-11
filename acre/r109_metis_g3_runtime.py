"""Explicit G3 experimental deployment. A failed benchmark is NOT promotion.
G2 compatibility hooks keep the existing private learner and Oracle contract.
Shadow predictions only: unexecuted tool alternatives have no measured outcome.
"""
from __future__ import annotations
import collections as C, hashlib, json, math
from pathlib import Path
import numpy as np
import torch
from torch import nn
from metis_heads import Heads,encode_body
from metis_generalization import q_input,observed_proposals
import metis_g3 as g
import r109_metis_g2_runtime as legacy
from metis_neural import sha,atomic_json
from r109_metis_curriculum import FOUNDATION_SHA256
need=legacy.need

def tensor_sha(m):
    h=hashlib.sha256()
    for k,v in m.state_dict().items():
        h.update(k.encode());h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def read(p):return json.loads(Path(p).read_text())
def checked(root,name,h):
    p=root/name
    need(p.resolve()==p and p.is_file() and sha(p)==h,'G3 SHA mismatch '+name)
    return p

class Bundle(nn.Module):
    def __init__(self,q,ensemble,history):
        super().__init__();self.q=q;self.ensemble=nn.ModuleList(ensemble);self.history=nn.ModuleDict(history)
    def counts(self):
        # The shared active q + ensemble; shadow weights accounted separately.
        return {'total':sum(p.numel() for p in self.q.parameters())+sum(p.numel() for p in self.ensemble.parameters())}

def load_verified(run):
    root=Path(run).resolve();need(root==Path(run) and root==Path(__file__).resolve().parent,'G3 bundle location')
    identity=read(root/'g3_experimental_identity.json')
    for name in ('report','selection','experiment','plan'):
        checked(root,'g3_formation_'+name+'.json',identity['formation_'+name])
    report=read(root/'g3_formation_report.json');sel=read(root/'g3_formation_selection.json');settings=read(root/'g3_formation_experiment.json')
    need(report['settings']==settings and report['selection']==sel and report['plan']==read(root/'g3_formation_plan.json'),'G3 evidence mismatch')
    need(settings['version']==g.VERSION and settings['profile']=='full' and not settings['diagnostic'] and settings['foundation_sha']==identity['foundation']==FOUNDATION_SHA256 and report['legacy_exact_preservation'],'G3 formation identity')
    need(report['benchmark_gate'] is False and identity['benchmark_gate'] is False and identity['mode']=='experimental_only_no_promotion' and sel['arm']=='regime_real','experimental authorization only; no promotion')
    for n in ('metis_g3.py','metis_heads.py','metis_generalization.py','metis_curriculum.py'):
        checked(root,n,settings['protocol'][n])
    history={}
    for name,info in identity['history'].items():
        o=torch.load(checked(root,info['file'],info['sha256']),map_location='cpu',weights_only=True)
        need(o['settings']['foundation_sha']==FOUNDATION_SHA256,'G3 control foundation')
        m=Heads(o['arm']);m.load_state_dict(o['state'],strict=True);history[name]=m.eval().requires_grad_(False)
    need(len(history)==7,'missing historical controls')
    q=history['g2_medium_warm'].q
    need(tensor_sha(q)==identity['q_tensor']==report['g2_q_tensor_sha'],'frozen q identity')
    ensemble=[]
    for row in sel['candidates']:
        if row['arm']!='regime_real':continue
        n='g3_regime_real_'+str(row['seed'])+'.pt';need(identity['models'][n]==row['sha256'],'G3 selection mismatch')
        o=torch.load(checked(root,n,row['sha256']),map_location='cpu',weights_only=True)
        need(o['settings']==settings,'G3 checkpoint settings')
        m=g.Instrument('regime_real');m.load_state_dict(o['state'],strict=True);need(sum(p.numel() for p in m.parameters())==279427,'G3 shape');ensemble.append(m)
    need(len(ensemble)==3 and len(identity['models'])==3,'G3 ensemble missing')
    model=Bundle(q,ensemble,history).eval().requires_grad_(False)
    need(all(torch.isfinite(v).all().item() for v in model.state_dict().values()),'nonfinite G3 model')
    return model,identity

class Generalist(legacy.Generalist):
    def __init__(self,w,model,identity):
        super().__init__(w,model,identity)
        need(tensor_sha(self.base)==identity['body_tensor'],'METIS real tensor SHA mismatch')
        from metis_v2 import CortexQuant
        # Match historical random control without perturbing global training RNG.
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(109950);self.random_base=CortexQuant(**self.base.cfg).eval().requires_grad_(False)
        self.random_ok=tensor_sha(self.random_base)==identity['random_tensor']
        self.mem={};self.extra_pending={};self.shadow_questions=[];self.shadow_tools=[];self.memory_retired={}
        w.event('metis_g3_experiment',benchmark_gate=False,promotion=False,random_control_verified=self.random_ok,active_parameters=model.counts()['total'],scope='experimental G3 ensemble and frozen G2 question; historical controls shadow only')
    def birth(self,s,parents):
        super().birth(s,parents);m=g.EvidenceMemory(128)
        if self.w.metis.transfer:
            for p in parents:
                if p.id in self.mem:m.inherit(self.mem[p.id])
        self.mem[s.id]=m
    def retire(self,s):
        self.memory_retired[s.id]=self.mem.pop(s.id).rows;self.extra_pending.pop(s.id,None);super().retire(s)
    def latents(self,arrays):
        a=torch.from_numpy(np.stack([r[0] for r in arrays]));h=encode_body(self.base,a);hr=encode_body(self.random_base,a) if self.random_ok else None
        return h,hr
    @torch.no_grad()
    def question_shadow(self,s,snapshot,ad):
        import meduza
        arr=[q_input(c['rows'],c['cost'],snapshot['budget']) for c in snapshot['candidates']]
        h,hr=self.latents(arr);z=torch.from_numpy(np.stack([r[1] for r in arr]));u=ad['utilities'];best=max(0.,max(u))
        def decision(scores):
            j=int(scores.argmax());return j if float(scores[j])>1e-8 else meduza.STOP
        picks={'r8_foundation':decision(self.base.question(h)[:,1]),'g3_active':ad['raw'],'g3_verified':ad['final'],'pre_g3_combined':ad['previous']}
        for n,m in self.model.history.items():
            hh=hr if n.endswith('random_foundation') else h
            if hh is None:continue
            p=m.q(hh,z);picks[n]=decision(p[:,0]+.35*p[:,1]-.5*z[:,48])
        self.shadow_questions.append({'tick':self.w.tick,'id':s.id,'snapshot':legacy.keyhash(snapshot),'utilities':u,'choices':picks,'regret':{n:best-(0. if j==meduza.STOP else u[j]) for n,j in picks.items()}})
    def question(self,s,snapshot,current):
        ad=super().question(s,snapshot,current)
        if ad is not None:self.question_shadow(s,snapshot,ad)
        return ad
    @torch.no_grad()
    def predict_pool(self,x,y,pool,ctx):
        ctx,folds,ref,regimes=g.evidence_context(x,y,ctx)
        a=[g.evidence_features(x,y,p,ctx,folds,ref,regimes) for p,_ in pool]
        h,hr=self.latents(a);z=torch.from_numpy(np.stack([r[1] for r in a]));old=torch.from_numpy(np.stack([r[2] for r in a]));ex=torch.from_numpy(np.stack([r[3] for r in a]));ops=[r[4] for r in a];sig=np.stack([r[5] for r in a])
        pred=torch.stack([m(h,z,ex) for m in self.model.ensemble]);hidden=torch.stack([m.hidden(h,z,ex) for m in self.model.ensemble]).mean(0);raw=pred[:,:,0].mean(0);disagree=pred[:,:,0].var(0,unbiased=False).sqrt()
        forecasts={'g3_frozen':raw.tolist()}
        for n,m in self.model.history.items():
            hh=hr if n.endswith('random_foundation') else h
            if hh is None:continue
            forecasts[n]=m.tool(hh,old if n.startswith('g1') else z)[:,0].tolist()
        r8=self.base.tool(h);forecasts['r8_foundation_rank_only']=[float(r8[i,j]) for i,j in enumerate(ops)]
        for n,row in forecasts.items():need(all(math.isfinite(v) for v in row),'nonfinite shadow '+n)
        return ctx,hidden,raw,disagree,sig,forecasts
    def recommend(self,s,x,y,program,parents):
        from athena_hephaestus import new_program,canonical_program,validate_program
        if not self.w.metis.guiding:return program,parents
        pool=[];seen=set()
        def add(p,lineage):
            p=canonical_program(validate_program(p,'math'),'math');k=legacy.keyhash(p)
            if k not in seen:seen.add(k);pool.append((p,list(lineage)))
        add(program,parents)
        for _ in range(2):add(new_program(s.r,'math',program),parents)
        for _ in range(2):add(new_program(s.r,'math'),[])
        for p in observed_proposals(x,y,2):add(p,[])
        # Observed data only; no reserve labels. G3 structural features and ensemble disagreement.
        ctx,h,raw,disagree,sig,forecast=self.predict_pool(x,y,pool,{'shift':.5,'noise':0.,'budget':float(np.clip(s.credits/self.w.a.credit_cap,0,1))})
        with torch.no_grad():v=raw+self.private[s.id]('tool',h)
        context=legacy.keyhash('observed',np.asarray(x).tolist(),np.asarray(y).tolist());scores=v.numpy();prob=g.exploration_distribution(scores,disagree.numpy(),sig,np.ones(len(pool),bool),self.mem[s.id],context)
        # Sample the actual three-way mixture separately for honest branch telemetry.
        ids=list(range(len(pool)));best=np.flatnonzero(np.isclose(scores,scores.max(),rtol=0,atol=1e-10));u=s.r.random()
        if u<g.FREE:j=s.r.choice(ids);branch='free_exploration'
        elif u<g.FREE+g.INFO:
            p=prob-g.FREE/len(ids);p[best]-=(1-g.FREE-g.INFO)/len(best);p=np.maximum(p,0);need(p.sum()>0,'G3 informative mixture');j=s.r.choices(ids,weights=p.tolist(),k=1)[0];branch='informative'
        else:j=s.r.choice(best.tolist());branch='neural_rank'
        program,parents=pool[j];k=legacy.keyhash('tool',program,np.asarray(x).tolist(),np.asarray(y).tolist());self.pending[s.id]=(k,program,h[j],float(raw[j]),bool(ctx['baseline_quadratic']))
        forecast['g3_active']=scores.tolist();self.extra_pending[s.id]={'case':k,'context':context,'sig':sig[j].tolist(),'selected':j,'programs':[p for p,_ in pool],'forecasts':forecast,'disagreement':disagree.tolist(),'branch':branch,'probabilities':prob.tolist(),'tick':self.w.tick,'id':s.id}
        self.count['tool_decisions']+=1;self.count[branch]+=1;self.count['all_negative_contexts']+=int(float(v.max())<=0);self.count['negative_prediction_experiments']+=int(float(v[j])<=0)
        self.w.event('metis_g3_tool_choice',**{k:v for k,v in self.extra_pending[s.id].items() if k!='tick'});return program,parents
    def observe(self,s,program,primary,confirm):
        item=self.pending.get(s.id);meta=self.extra_pending.pop(s.id,None)
        super().observe(s,program,primary,confirm)
        if item is None or meta is None or item[1]!=program:return
        base='quadratic_mse' if item[4] else 'linear_mse';gain=float(np.mean([np.clip((r[base]-r['mse'])/max(r[base],r.get('numerical_floor',1e-8),1e-8),-1,1) for r in (primary,confirm)]))
        self.mem[s.id].observe(meta['context'],program,meta['sig'],gain)
        meta['observed_gain']=gain;meta['reference']=base;meta['absolute_error_selected']={n:abs(row[meta['selected']]-gain) for n,row in meta['forecasts'].items() if n!='r8_foundation_rank_only'}
        self.shadow_tools.append(meta)
    def checkpoint(self):
        h=super().checkpoint();atomic_json(self.folder/'g3_shadow.json',{'scope':'paired observed-development predictions; unexecuted alternatives have no measured outcomes; R8 tool rank only','random_control_verified':self.random_ok,'questions':self.shadow_questions,'tools':self.shadow_tools,'memory':{str(i):m.rows for i,m in self.mem.items()},'retired_memory':self.memory_retired});return h
    def summary(self):
        out=super().summary();out.update(version=g.VERSION,benchmark_gate=False,promotion=False,scope='experimental frozen G2 q + 3 G3 heads, private 258 parameter adapters; shadow controls, no promotion',exploration_probability=g.FREE,informative_probability=g.INFO,shadow_sha256=sha(self.folder/'g3_shadow.json'),shadow_counts={'questions':len(self.shadow_questions),'tools':len(self.shadow_tools)},random_control_verified=self.random_ok)
        return out

def audit_runtime(folder,summary):
    # Keep original replay/private checks, extending only the branch accounting.
    p=Path(folder)/'metis_g2/state.json';need(sha(p)==summary['state_sha256'],'G3 state SHA');obj=read(p)
    c=obj['counts'];need(c.get('tool_decisions',0)==sum(c.get(k,0) for k in ('free_exploration','informative','neural_rank')),'G3 branch accounting')
    # Original auditor is copied with its accounting extended in package build.
    audit=legacy.audit_runtime(folder,summary)
    q=Path(folder)/'metis_g2/g3_shadow.json';need(sha(q)==summary['shadow_sha256'],'G3 shadow SHA');s=read(q)
    need(len(s['questions'])==c.get('q_decisions',0) and len(s['tools'])==c.get('tool_executed',0),'G3 matched evidence inventory')
    need(all(0<=r['selected']<len(r['programs']) and math.isfinite(r['observed_gain']) for r in s['tools']),'G3 invalid evidence')
    return dict(audit,experimental=True,benchmark_gate=False,shadow_questions=len(s['questions']),shadow_tools=len(s['tools']),random_control_verified=s['random_control_verified'])

def record_preflight(run,root,report_path):
    from verify_olympus import validate_report,check,marker
    root=Path(root);p=Path(report_path).resolve();_,identity=load_verified(run);h=check('candidate',r104=True,r105=True,r106=True,r107=True);proof=validate_report(p,h,True,True,True,True);r=read(p);s=r.get('metis_g2',{});c=s.get('counts',{})
    need(s.get('identity')==identity and r.get('audit',{}).get('metis_g2',{}).get('passed') and s.get('benchmark_gate') is False,'G3 MOCK audit missing')
    need(c.get('q_decisions',0)>0 and c.get('tool_executed',0)>0 and c.get('free_exploration',0)>0 and not c.get('unmatched_executions',0),'G3 routes not exercised')
    need(r.get('audit',{}).get('metis_g2',{}).get('cerberos') and s.get('cerberos',{}).get('counts',{}).get('peer_receipts',0)>0 and s.get('cerberos',{}).get('counts',{}).get('active_updates',0)>0 and s.get('cerberos',{}).get('garden_fits',0)>0,'CERBEROS peer/update/garden route not exercised')
    if 'market_lab' in r:need(r.get('audit',{}).get('market_lab',{}).get('passed') and r['market_lab']['counts'].get('causal',0)>0,'market causal route not exercised')
    atomic_json(marker('candidate',True,True,True,True),proof)
    atomic_json(root/'treinamento/g3_experimental_preflight.json',{'identity':identity,'report':str(p),'report_sha256':sha(p),'distribution_sha256':sha(root/'R10_SHA256SUMS'),'scope':'MOCK technical validation only; benchmark failed; experimental authorization only'})
    return {'passed':True,'benchmark_gate':False,'promotion':False,'report':str(p)}

def live_gate(run,root,a):
    # This is a distinct experimental gate, not a modification of formation scores.
    root=Path(root);_,identity=load_verified(run);m=read(root/'treinamento/g3_experimental_preflight.json');p=Path(m['report'])
    need(m['identity']==identity and m['report_sha256']==sha(p) and m['distribution_sha256']==sha(root/'R10_SHA256SUMS'),'G3 preflight stale')
    need(bool(read(p).get('market_lab'))==bool(getattr(a,'market_lab',False)),'market preflight mode mismatch')
    need(not a.mock_api and a.r104 and a.r105 and a.r106 and a.r107 and a.neat and a.conditions=='full' and a.olympus_arm=='candidate','G3 full motor only')
    need(a.population==100 and a.max_population==100 and a.minutes==75 and a.evaluation_reserve==.20 and 0<a.api_calls<=96 and 0<a.token_budget<=5000000 and a.rpm<=4 and not a.synthetic,'G3 live budget/config')
    need(a.evaluation_seed!=839327 and a.evaluation_seed>1000000,'fresh synthetic reserve seed required')
    print('G3 EXPERIMENTAL LIVE: benchmark_gate=false; no definitive promotion.',flush=True)
