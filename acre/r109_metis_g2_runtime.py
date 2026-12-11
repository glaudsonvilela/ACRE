"""Opt-in experimental runtime for G2 heads. Keeps legacy METIS/Oracle intact.
New shared weights are immutable; each scientist owns a bounded private residual
learner. Online/inheritance updates use development evidence only.
"""
from __future__ import annotations
import collections as C, copy, hashlib, json, math, random
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from metis_heads import Heads, encode_body, SCHEMA
from metis_generalization import VERSION, q_input, tool_input, context_and_folds, select_program, observed_proposals
from metis_neural import sha, atomic_json
from r109_metis_curriculum import FOUNDATION_SHA256

MAX_UPDATES=320; MAX_PRIVATE=12; EXPLORATION=.30

def need(v,msg):
    if not v:raise ValueError(msg)

def load_verified(run):
    run=Path(run);need(run.is_dir() and run.resolve()==run,'G2 run path')
    report=json.loads((run/'report.json').read_text());settings=json.loads((run/'experiment.json').read_text());selection=json.loads((run/'selection.json').read_text())
    need(report['settings']==settings and report['selection']==selection,'G2 evidence mismatch')
    root=Path(__file__).resolve().parent
    need(settings.get('feature_sha256')==sha(root/'metis_generalization.py') and settings.get('heads_sha256')==sha(root/'metis_heads.py'),'G2 feature code mismatch')
    need(settings['version']==VERSION and settings['profile']=='full' and not settings['diagnostic'] and settings['foundation_sha']==FOUNDATION_SHA256,'G2 real training required')
    need(report['benchmark_gate'] is True and report['foundation_preserved'] is True and all(all(v.values()) for v in report['gates'].values()),'G2 generalization gate not passed')
    arm=selection['selected_by_validation'];need(arm in ('medium_warm','medium_scratch'),'G2 control cannot be promoted')
    p=run/'arms'/arm/'candidate_heads.pt';need(p.resolve()==p and sha(p)==selection['selected_sha'],'G2 candidate hash')
    obj=torch.load(p,map_location='cpu',weights_only=True);need(obj['schema']==SCHEMA and obj['arm']=='medium' and obj['experiment_arm']==arm and obj['feature_schema']==VERSION and obj['settings']==settings,'G2 candidate identity')
    model=Heads('medium');model.load_state_dict(obj['state'],strict=True);need(model.counts()==obj['counts'] and all(torch.isfinite(v).all().item() for v in model.parameters()),'G2 invalid tensor')
    return model.eval().requires_grad_(False),{'candidate_sha256':sha(p),'report_sha256':sha(run/'report.json'),'arm':arm,'protocol_sha':settings['protocol_sha'],'run':str(run)}

class Private(nn.Module):
    def __init__(self):
        super().__init__();self.q=nn.Linear(128,1);self.tool=nn.Linear(128,1)
        for p in self.parameters():nn.init.zeros_(p)
    def forward(self,kind,h):return .25*torch.tanh(getattr(self,kind)(h).squeeze(-1))

def split(key):return 'guard' if int(key[:8],16)%4==0 else 'train'
def keyhash(*x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def hidden_scores(base,head,arrays,kind):
    a=torch.from_numpy(np.stack([r[0] for r in arrays]));z=torch.from_numpy(np.stack([r[1] for r in arrays]));
    with torch.no_grad():
        h=encode_body(base,a);hidden=head.layers[:-1](torch.cat((F.silu(head.projection(h)),z),dim=1));p=head(h,z);score=p[:,0]+.35*p[:,1]-.5*z[:,48] if kind=='q' else p[:,0]
    return hidden.detach().cpu(),score.detach().cpu()

def rows_tensors(rows):
    return torch.tensor(np.asarray([r[1] for r in rows]),dtype=torch.float32),torch.tensor([r[2] for r in rows],dtype=torch.float32),torch.tensor([r[3] for r in rows],dtype=torch.float32)

def error(model,kind,rows):
    if not rows:return None
    h,p,y=rows_tensors(rows)
    with torch.no_grad():return float((p+model(kind,h)-y).abs().mean())

def fit_private(model,kind,train,guard,teachers=()):
    # Use identical held-back development cases for baseline and candidate.
    if len(train)<4 or len(guard)<2:return model,{'accepted':False,'reason':'insufficient_distinct_development_evidence'}
    trial=copy.deepcopy(model);h,p,y=rows_tensors(train);opt=torch.optim.SGD(getattr(trial,kind).parameters(),lr=.04)
    with torch.no_grad():teacher=torch.stack([t(kind,h) for t in teachers]).mean(0) if teachers else None
    before=error(model,kind,guard)
    for _ in range(3):
        delta=trial(kind,h);loss=F.smooth_l1_loss(p+delta,y,beta=.05)+.05*delta.square().mean()
        if teacher is not None:loss=loss+.20*F.mse_loss(delta,teacher)
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(trial.parameters(),.5);opt.step()
    after=error(trial,kind,guard);parents=[error(t,kind,guard) for t in teachers];accepted=math.isfinite(after) and after<before-1e-7
    return (trial if accepted else model),{'accepted':accepted,'before_mae':before,'candidate_mae':after,'parent_mae_same_guard':parents,'train_rows':len(train),'guard_rows':len(guard),'gradient_steps':3,'scope':'held-back development cases, not independent hereditary intelligence proof'}

class Generalist:
    def __init__(self,w,model,identity):
        self.w=w;self.model=model;self.identity=identity;self.base=w.metis.base;self.private={};self.replay={};self.count=C.Counter();self.attempts=C.Counter();self.pending={};self.audit_rows=[];self.retired={};self.initial={};self.folder=w.folder/'metis_g2';self.folder.mkdir();self.w.event('metis_g2_foundation',**identity,shared_parameters=model.counts()['total'],private_parameters=258,free_exploration=EXPLORATION)
    def birth(self,s,parents):
        i=s.id;self.private[i]=Private();self.replay[i]={'q':{'train':C.deque(maxlen=48),'guard':C.deque(maxlen=24)},'tool':{'train':C.deque(maxlen=48),'guard':C.deque(maxlen=24)}};teachers=[p.id for p in parents if p.id in self.private] if self.w.metis.transfer else []
        if teachers:
            for kind in ('q','tool'):
                for partition in ('train','guard'):
                    # Same content-hash split for all scientists: no inherited split contamination.
                    dedup={r[0]:r for j in teachers for r in self.replay[j][kind][partition]}
                    self.replay[i][kind][partition].extend(list(dedup.values())[-24:])
                self.update(i,kind,[self.private[j] for j in teachers],parents=teachers)
        self.initial[i]=self.serialize(i);self.count['births']+=1;self.w.event('metis_g2_birth',id=i,parents=teachers,parameters=258)
    def serialize(self,i):return {k:v.detach().cpu().tolist() for k,v in self.private[i].state_dict().items()}
    def retire(self,s):
        self.retired[s.id]=self.serialize(s.id);self.private.pop(s.id);self.replay.pop(s.id);self.pending.pop(s.id,None)
    def add(self,i,kind,key,h,p,y):
        if not self.w.metis.online:return
        if not math.isfinite(float(y)):return
        bucket=self.replay[i][kind][split(key)]
        if any(r[0]==key for r in bucket):return
        bucket.append((key,h.detach().tolist(),float(p),float(y)));self.count[kind+'_observations']+=1
    def update(self,i,kind,teachers=(),parents=()):
        if not self.w.metis.online or self.count['update_attempts']>=MAX_UPDATES or self.attempts[i]>=MAX_PRIVATE:return
        a=self.replay[i][kind];tr=list(a['train']);va=list(a['guard']);need(not {r[0] for r in tr}&{r[0] for r in va},'G2 replay leakage')
        if len(tr)<4 or len(va)<2:return
        model,r=fit_private(self.private[i],kind,tr,va,teachers);self.count['update_attempts']+=1;self.attempts[i]+=1;self.count['update_accepted']+=int(r['accepted']);self.count['inheritance_attempts']+=int(bool(teachers));self.count['inheritance_accepted']+=int(bool(teachers) and r['accepted']);self.count['two_parent_attempts']+=int(len(teachers)==2)
        self.private[i]=model;event={'id':i,'kind':kind,'parents':list(parents),**r};self.audit_rows.append(event);self.w.event('metis_g2_plasticity',**{('plasticity_kind' if k == 'kind' else k): v for k, v in event.items()})
    def question(self,s,snapshot,current):
        import meduza
        from r107_metis import merge
        if not self.w.metis.guiding:return None
        meduza.validate(snapshot);a=[q_input(c['rows'],c['cost'],snapshot['budget']) for c in snapshot['candidates']];h,p=hidden_scores(self.base,self.model.q,a,'q')
        with torch.no_grad():v=p+self.private[s.id]('q',h)
        j=int(v.argmax());raw=j if float(v[j])>1e-8 else meduza.STOP;ad=merge(snapshot,raw,current);self.count['q_decisions']+=1;self.count['q_verified_improvements']+=int(ad['applied']);self.count['q_raw_stop']+=int(raw==meduza.STOP)
        for k,c in enumerate(snapshot['candidates']):self.add(s.id,'q',keyhash('q',a[k][1].tolist()),h[k],p[k],ad['utilities'][k])
        if self.count['q_decisions']%4==0:self.update(s.id,'q')
        self.w.event('metis_g2_question',id=s.id,raw=raw,final=ad['final'],previous=current,scores=v.tolist(),applied=ad['applied']);return ad
    def recommend(self,s,x,y,program,parents):
        from athena_hephaestus import new_program,canonical_program,validate_program
        if not self.w.metis.guiding:return program,parents
        # The original library/cooperation proposal is retained in the pool.
        pool=[];seen=set()
        def add(p,lineage):
            p=canonical_program(validate_program(p,'math'),'math');key=keyhash(p)
            if key not in seen:seen.add(key);pool.append((p,list(lineage)))
        add(program,parents)
        for _ in range(2):add(new_program(s.r,'math',program),parents)
        for _ in range(2):add(new_program(s.r,'math'),[])
        for proposal in observed_proposals(x,y,2):add(proposal,[])
        ctx,folds,_=context_and_folds(x,y,{'shift':.5,'noise':0.,'budget':float(np.clip(s.credits/self.w.a.credit_cap,0,1))})
        arrays=[tool_input(x,y,p,ctx,folds) for p,_ in pool];h,p=hidden_scores(self.base,self.model.tool,arrays,'tool')
        with torch.no_grad():v=p+self.private[s.id]('tool',h)
        j,branch=select_program(v.numpy(),s.r,EXPLORATION);program,parents=pool[j];k=keyhash('tool',program,np.asarray(x).tolist(),np.asarray(y).tolist());self.pending[s.id]=(k,program,h[j],float(p[j]),bool(ctx['baseline_quadratic']))
        self.count['tool_decisions']+=1;self.count[branch]+=1;self.count['all_negative_contexts']+=int(float(v.max())<=0);self.count['negative_prediction_experiments']+=int(float(v[j])<=0)
        self.w.event('metis_g2_tool_choice',id=s.id,branch=branch,selected=j,programs=[z[0] for z in pool],scores=v.tolist(),all_negative=bool(float(v.max())<=0),case=k,scope='voluntary development experiment, no neural veto');return program,parents
    def observe(self,s,program,primary,confirm):
        item=self.pending.pop(s.id,None)
        if item is None:return
        k,p,h,raw,quad=item
        if p!=program:self.count['unmatched_executions']+=1;return
        base='quadratic_mse' if quad else 'linear_mse'
        # Same selected reference on both probes; actual target variance may not
        # be exported by the universal lab, so use its numerical floor if present.
        gains=[float(np.clip((r[base]-r['mse'])/max(r[base],r.get('numerical_floor',1e-8),1e-8),-1,1)) for r in (primary,confirm)]
        target=float(np.mean(gains));self.count['tool_executed']+=1;self.count['tool_positive']+=int(target>.002);self.count['tool_negative']+=int(target<-.002);self.add(s.id,'tool',k,h,raw,target)
        self.w.event('metis_g2_tool_evidence',id=s.id,case=k,observed_gain=target,reference=base,scope='source development/confirmation only')
        if self.count['tool_executed']%4==0:self.update(s.id,'tool')
    def checkpoint(self):
        body={'version':VERSION,'identity':self.identity,'counts':dict(self.count),'initial':self.initial,'living':{str(i):self.serialize(i) for i in sorted(self.private)},'retired':self.retired,'updates':self.audit_rows,'replay':{str(i):{k:{p:list(rows) for p,rows in a.items()} for k,a in r.items()} for i,r in self.replay.items()}}
        atomic_json(self.folder/'state.json',body);return sha(self.folder/'state.json')
    def summary(self):return {'version':VERSION,'identity':self.identity,'shared_parameters':self.model.counts()['total'],'private_parameters_per_scientist':258,'counts':dict(self.count),'state_sha256':self.checkpoint(),'exploration_probability':EXPLORATION,'scope':'shared G2 weights + private residual plasticity; not full independent 526k copies or proven hereditary gains'}

def audit_runtime(folder,summary):
    p=Path(folder)/'metis_g2/state.json';need(sha(p)==summary['state_sha256'],'G2 state SHA');obj=json.loads(p.read_text());need(obj['counts']==summary['counts'] and obj['identity']==summary['identity'],'G2 state identity');n=0
    for i,r in obj['replay'].items():
        for kind,rows in r.items():
            keys=[]
            for partition,records in rows.items():
                for row in records:
                    need(len(row)==4 and split(row[0])==partition and len(row[1])==128 and all(math.isfinite(x) for x in [*row[1],row[2],row[3]]),'G2 invalid replay');keys.append(row[0]);n+=1
            need(len(keys)==len(set(keys)),'G2 duplicate replay')
    for r in obj['updates']:
        need(r['train_rows']>=4 and r['guard_rows']>=2 and (not r['accepted'] or r['candidate_mae']<r['before_mae']-1e-7),'G2 invalid update')
    need(len(obj['updates'])==obj['counts'].get('update_attempts',0),'G2 update inventory')
    for vals in [*obj['initial'].values(),*obj['living'].values(),*obj['retired'].values()]:
        m=Private();state={k:torch.tensor(v,dtype=torch.float32) for k,v in vals.items()};m.load_state_dict(state,strict=True);need(all(torch.isfinite(p).all().item() for p in m.parameters()),'G2 nonfinite private weights')
    c=obj['counts'];need(c.get('tool_decisions',0)==c.get('free_exploration',0)+c.get('neural_rank',0)+c.get('informative',0),'G2 exploration accounting')
    need(c.get('tool_decisions',0)>=c.get('tool_executed',0)+c.get('duplicate_deferred',0)+c.get('unmatched_executions',0),'G2 executions')
    return {'passed':True,'replay_rows':n,'private_updates':len(obj['updates']),'scope':'state and development evidence audit; no independent proof of general intelligence'}

def record_preflight(run,root,report_path):
    from verify_olympus import validate_report,check,marker
    root=Path(root);report_path=Path(report_path).resolve();_,identity=load_verified(run)
    h=check('candidate',r104=True,r105=True,r106=True,r107=True);proof=validate_report(report_path,h,True,True,True,True);r=json.loads(report_path.read_text());g2=r.get('metis_g2',{});c=g2.get('counts',{});need(g2.get('identity')==identity and r.get('audit',{}).get('metis_g2',{}).get('passed'),'G2 preflight audit missing')
    need(c.get('q_decisions',0)>0 and c.get('tool_executed',0)>0 and c.get('free_exploration',0)>0,'G2 routes not exercised')
    need(not c.get('unmatched_executions',0),'G2 mismatched program evidence');need(r['status'] in ('complete','time_limit'),'G2 preflight did not close')
    # Bind the exact report/weights and old gate to this G2 version; a new patch
    # invalidates both. No approval of a real campaign is generated here.
    atomic_json(marker('candidate',True,True,True,True),proof)
    atomic_json(root/'treinamento/g2_preflight.json',{'identity':identity,'report':str(report_path),'report_sha256':sha(report_path),'distribution_sha256':sha(root/'R10_SHA256SUMS'),'scope':'MOCK technical validation only; live is separately blocked pending review'})
    return {'passed':True,'identity':identity,'preflight_report':str(report_path)}

def live_gate(run,root):
    # Keep this package intentionally offline until real training results and
    # preflight are examined and an independent market reserve is prepared.
    raise RuntimeError('G2 LIVE BLOCKED: inspect full training and MOCK results; prepare a new independent reserve and the reviewed live launcher before contacting API.')
