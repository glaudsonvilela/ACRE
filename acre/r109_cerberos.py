"""CERBEROS/1: adaptive expert mixture + verified instrumental peer learning.
Development-only evidence. Four paired, prequential shadow conditions never
control the laboratory, see future labels, or receive final-reserve results.
No shared checkpoint gradients; no financial or neural veto added.
"""
from __future__ import annotations
import collections as C, copy, math, json, random, sqlite3, hashlib, os, time
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import r109_metis_g3_runtime as g3
import r109_metis_g2_runtime as legacy
from metis_neural import atomic_json, sha

VERSION='cerberos/2-large'
SOCIAL_PARAMS=63985
LINEAR_PARAMS=129
EXPERTS=('g1_medium','g2_medium_warm','g3_frozen')
PRIOR=np.array([.10,.60,.30]) # historical-development hypothesis, not fitted to reserve
CAPACITY=128; BUS_CAP=512; RECEIVE=4; BATCH=12; MAX_UPDATES=320; MAX_PRIVATE=12
need=legacy.need

def held(context):
    return int(context[:8],16)%5==0

def replay_guard(context):
    return int(context[8:16],16)%4==0

def keyrow(r):return r['key']

def finite(a):return np.isfinite(np.asarray(a,dtype=float)).all()

def validate_row(r):
    need(len(r['context'])==64 and len(r['key'])==64,'CERBEROS identity')
    need(r['key']==legacy.keyhash(r['context'],r['program']),'CERBEROS case identity')
    need(len(r['h'])==128 and len(r['sig'])==12 and len(r['expert'])==3,'CERBEROS dimensions')
    need(finite([*r['h'],*r['sig'],*r['expert'],*r['probe'],r['y']]) and len(r['probe'])==2,'CERBEROS evidence finite')
    need(all(-1<=x<=1 for x in [*r['probe'],r['y'],*r['expert']]),'CERBEROS gain bounds')
    need(abs(r['y']-sum(r['probe'])/2)<1e-7,'CERBEROS independent-probe target')
    need(r['reference'] in ('linear_mse','quadratic_mse') and len(r['metrics'])==2,'CERBEROS probe contract')
    for v,y in zip(r['metrics'],r['probe']):
        base=r['reference'];need(finite(list(v.values())) and all(x>=0 for x in v.values()),'CERBEROS probe metrics')
        need(abs(float(np.clip((v[base]-v['mse'])/max(v[base],v.get('numerical_floor',1e-8),1e-8),-1,1))-y)<1e-7,'CERBEROS probe gain')
    need(r['split']=='development' and r['scope']=='global' and r['source'] in ('sophia','hephaestus'),'CERBEROS scope')
    need(r['digest']==legacy.keyhash({k:v for k,v in r.items() if k!='digest'}),'CERBEROS evidence digest')

def insert(bank,r,limit=CAPACITY):
    if r['key'] in bank:return False
    bank[r['key']]=r
    # Bound the replay by diversity in source and sign: evict from most crowded cell.
    if len(bank)>limit:
        cells=C.defaultdict(list)
        for k,v in bank.items():cells[(v['source'],int(np.sign(v['y'])),bool(held(v['context'])),replay_guard(v['context']))].append(k)
        victim=max(cells.values(),key=len)[0];del bank[victim]
    return True

def closest(rows,sig,context,limit=12):
    # Never retrieve labels of the very same observation context for prediction.
    rows=[r for r in rows if r['context']!=context]
    if not rows:return []
    d=np.linalg.norm(np.asarray([r['sig'] for r in rows],dtype=np.float64)-np.asarray(sig,dtype=np.float64),axis=1)
    order=np.lexsort((np.asarray([r['key'] for r in rows]),d))[:limit]
    return [rows[int(i)] for i in order]

def route(rows,sig,context):
    local=closest(rows,sig,context)
    # Prior regularization prevents one lucky experiment from deleting a competence.
    if not local:return PRIOR.copy()
    dist=np.array([np.linalg.norm(np.asarray(r['sig'])-sig)/np.sqrt(12) for r in local]);a=np.exp(-3*dist)
    e=np.array([np.abs(np.asarray(r['expert'])-r['y']) for r in local]);loss=(a[:,None]*e).sum(0)/(2+a.sum())
    w=PRIOR*np.exp(-4*loss);w=w/w.sum();return .94*w+.06/3

def base_score(r):return float(PRIOR@np.asarray(r['expert']))

def external(rows,sig,context):
    n=closest(rows,sig,context,4)
    if not n:return 0.
    weights=np.exp(-4*np.array([np.linalg.norm(np.asarray(r['sig'])-sig)/np.sqrt(12) for r in n]))
    residual=np.array([r['y']-base_score(r) for r in n])
    return float(np.clip(weights@residual/(2+weights.sum()),-.25,.25))

class LinearResidual(nn.Module):
    def __init__(self):
        super().__init__()
        with torch.random.fork_rng(devices=[]):self.layer=nn.Linear(128,1)
        nn.init.zeros_(self.layer.weight);nn.init.zeros_(self.layer.bias)
    def forward(self,h):return .25*torch.tanh(self.layer(h).squeeze(-1))

class Residual(nn.Module):
    """63,985 private parameters. Zero output at birth, deterministic initialization.
    No shared model mutation, no new global RNG consumption. All layers trainable."""
    def __init__(self):
        super().__init__()
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(640109)
            self.layers=nn.Sequential(nn.Linear(128,256),nn.SiLU(),nn.Linear(256,120),nn.SiLU(),nn.Linear(120,1))
        nn.init.zeros_(self.layers[-1].weight);nn.init.zeros_(self.layers[-1].bias)
    def forward(self,h):return .25*torch.tanh(self.layers(h).squeeze(-1))


def tensor_rows(rows):
    return torch.tensor([r['h'] for r in rows],dtype=torch.float32),torch.tensor([base_score(r) for r in rows],dtype=torch.float32),torch.tensor([r['y'] for r in rows],dtype=torch.float32)

def errors(model,rows):
    if not rows:return None
    h,p,y=tensor_rows(rows)
    with torch.no_grad():return float((p+model(h)-y).abs().mean())

def balanced(rows,n):
    # Deterministic diversity by independent lab, outcome sign and origin; no label of current case.
    cells=C.defaultdict(list)
    for r in rows:cells[(r['source'],int(np.sign(r['y'])))].append(r)
    for v in cells.values():v.sort(key=lambda r:(-r['tick'],r['key']))
    out=[]
    while cells and len(out)<n:
        for k in sorted(list(cells)):
            out.append(cells[k].pop(0))
            if not cells[k]:del cells[k]
            if len(out)==n:break
    return out

def train_trial(model,rows,teachers=()):
    trial=copy.deepcopy(model);h,p,y=tensor_rows(rows);opt=torch.optim.SGD(trial.parameters(),lr=.04)
    with torch.no_grad():t=torch.stack([m(h) for m in teachers]).mean(0) if teachers else None
    for _ in range(3):
        d=trial(h);loss=F.smooth_l1_loss(p+d,y,beta=.08)+.05*d.square().mean()
        if t is not None:loss=loss+.2*F.mse_loss(d,t)
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(trial.parameters(),.5);opt.step()
    return trial

def state(m,store=None):
    # Content-addressed, exact little-endian FP32. No giant lists of Python floats.
    # Names/shapes are fixed by the architecture; files are included in result ZIP.
    arrays=[v.detach().cpu().contiguous().numpy().astype('<f4',copy=False) for v in m.state_dict().values()]
    raw=b''.join(v.tobytes() for v in arrays);digest=hashlib.sha256(raw).hexdigest()
    count=sum(v.size for v in arrays);arch='large' if isinstance(m,Residual) else 'linear129'
    need(count==(SOCIAL_PARAMS if arch=='large' else LINEAR_PARAMS),'CERBEROS adapter shape')
    if store is not None:
        store=Path(store);store.mkdir(parents=True,exist_ok=True);p=store/(digest+'.bin')
        if not p.exists():
            tmp=p.with_suffix('.tmp')
            with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            os.replace(tmp,p)
    return {'architecture':arch,'sha256':digest,'parameters':count,'format':'fp32-le/1'}

def restore_state(entry,store):
    arch=entry['architecture'];need(arch in ('large','linear129'),'CERBEROS adapter architecture')
    model=Residual() if arch=='large' else LinearResidual();n=sum(p.numel() for p in model.parameters());h=entry['sha256']
    need(entry['format']=='fp32-le/1' and entry['parameters']==n and len(h)==64 and all(c in '0123456789abcdef' for c in h),'CERBEROS adapter reference')
    p=Path(store)/(h+'.bin');raw=p.read_bytes();need(len(raw)==4*n and hashlib.sha256(raw).hexdigest()==h,'CERBEROS adapter integrity')
    data=np.frombuffer(raw,dtype='<f4');need(np.isfinite(data).all(),'CERBEROS nonfinite weights');offset=0;weights={}
    for k,t in model.state_dict().items():
        size=t.numel();weights[k]=torch.from_numpy(data[offset:offset+size].copy()).reshape(t.shape);offset+=size
    model.load_state_dict(weights,strict=True);return model


class Learner:
    def __init__(self):
        self.a=Residual();self.c=copy.deepcopy(self.a);self.social=copy.deepcopy(self.a);self.linear129=LinearResidual();self.social_attempts=0;self.own={};self.peer={};self.attempts=0;self.seen=set();self.retention=[];self.last_eval=None;self.last_paired_signature=None;self.last_social_signature=None;self.parent_eval=[];self.parent_ids=[]
    def rows(self):return list(self.own.values())+list(self.peer.values())
    def own_train(self):return [r for r in self.own.values() if not held(r['context']) and not replay_guard(r['context'])]
    def peer_train(self):return [r for r in self.peer.values() if r['key'] not in self.own and not held(r['context']) and not replay_guard(r['context'])]
    def guards(self):return [r for r in self.own.values() if not held(r['context']) and replay_guard(r['context'])]
    def predict(self,h,expert,sig,context):
        p=expert@PRIOR
        available=[r for r in self.peer.values() if not held(r['context'])]
        with torch.no_grad():a=float(self.a(h[None])[0]);c=float(self.c(h[None])[0])
        ext=external(available,sig,context)
        return {k:float(np.clip(v,-1,1)) for k,v in {'A':p+a,'B':p+a+ext,'C':p+c,'D':p+c+ext}.items()}
    def update(self,parents=()):
        own=self.own_train();peer=self.peer_train();guard=self.guards()
        # Identical train size/steps and own guard for A/C. C substitutes peer rows,
        # so this is a matched-compute contrast, not a larger-data advantage.
        n=min(BATCH,len(own));npeer=min(n//2,len(peer));
        if n<4 or npeer<1 or len(guard)<2:return None
        arows=balanced(own,n);crows=balanced(own,n-npeer)+balanced(peer,npeer)
        need(not {r['context'] for r in arows+crows}&{r['context'] for r in guard},'CERBEROS guard leakage')
        rec={'train_a':[r['key'] for r in arows],'train_c':[r['key'] for r in crows],'guard':[r['key'] for r in guard],'guard_contexts':sorted({r['context'] for r in guard}),'peer_rows':npeer,'steps_each':3,'teachers':len(parents)}
        signature=legacy.keyhash(rec['train_a'],rec['train_c'],rec['guard'])
        if signature==self.last_paired_signature:return None
        self.last_paired_signature=signature
        # A/C both get the same inheritance protocol; learned peer effect remains paired.
        for k in ('a','c'):
            m=getattr(self,k);trial=train_trial(m,arows if k=='a' else crows,[p[0 if k=='a' else 1] for p in parents]);before=errors(m,guard);after=errors(trial,guard)
            accepted=math.isfinite(after) and after<before-1e-7
            rec[k]={'before':before,'candidate':after,'accepted':accepted,'parent_mae':[errors(p[0 if k=='a' else 1],guard) for p in parents]}
            if accepted:setattr(self,k,trial)
        self.attempts+=1;return rec
    def update_social(self,teachers=()):
        own=self.own_train();peer=self.peer_train();guard=[r for r in self.rows() if not held(r['context']) and replay_guard(r['context'])]
        # Deduplicate by case; prioritize own rows if also acquired through a parent.
        tr=list({r['key']:r for r in balanced(peer,8)+balanced(own,8)}.values());guard=list({r['key']:r for r in guard}.values())
        if len(tr)<4 or len(guard)<2 or not peer:return None
        need(not {r['context'] for r in tr}&{r['context'] for r in guard},'CERBEROS social guard leakage')
        signature=legacy.keyhash([r['key'] for r in tr],[r['key'] for r in guard])
        if signature==self.last_social_signature:return None
        self.last_social_signature=signature
        before=errors(self.social,guard);trial=train_trial(self.social,tr,teachers);after=errors(trial,guard);local=self.guards();old_local=errors(self.social,local);new_local=errors(trial,local)
        accepted=math.isfinite(after) and after<before-1e-7 and (old_local is None or new_local<=old_local+0.002)
        rec={'train':[r['key'] for r in tr],'guard':[r['key'] for r in guard],'before':before,'candidate':after,'accepted':accepted,'old_local':old_local,'new_local':new_local,'parent_mae':[errors(t,guard) for t in teachers],'teachers':len(teachers),'steps':3}
        if accepted:self.social=trial
        # Old 129-parameter architecture, matched evidence/steps, in shadow only.
        # It is not an intermediate-size experiment and does not control choices.
        linear_before=errors(self.linear129,guard);linear_trial=train_trial(self.linear129,tr);linear_after=errors(linear_trial,guard)
        ll=errors(self.linear129,local);nl=errors(linear_trial,local)
        linear_ok=math.isfinite(linear_after) and linear_after<linear_before-1e-7 and (ll is None or nl<=ll+.002)
        if linear_ok:self.linear129=linear_trial
        rec['linear129']={'before':linear_before,'candidate':linear_after,'accepted':linear_ok,'old_local':ll,'new_local':nl,'teachers':0}
        self.social_attempts+=1;return rec
    def export(self,store=None):return {'A':state(self.a,store),'C':state(self.c,store),'social':state(self.social,store),'linear129':state(self.linear129,store),'social_attempts':self.social_attempts,'own':list(self.own),'peer':list(self.peer),'attempts':self.attempts,'retention':self.retention,'parent_ids':self.parent_ids,'parent_social_at_birth':[state(t,store) for t in self.parent_eval]}

class Cerberos(g3.Generalist):
    def __init__(self,w,model,identity):
        super().__init__(w,model,identity);self.weight_store=self.folder/'cerberos_weights';self.learners={};self.retired_social={};self.bus={};self.archive={};self.social_counts=C.Counter();self.social_updates=[];self.active_updates=[];self.receipts=[];self.assays=[];self.births_social=[];self.garden=None;self.garden_plan={'seed':int(w.a.metis_eval_seed)+290109003,'families':['interaction','threshold','oscillation','mixed'],'max_scientists':12,'scope':'fresh synthetic tasks with frozen learners, no feedback'};self.active_id=None;self.pool_meta=None;self.chosen={}
        w.event('cerberos_plan',version=VERSION,experts=list(EXPERTS),prior=PRIOR.tolist(),evaluation='prequential context hash fifth; no holdout learning in A/B/C/D; equal compute; same selected instrument; no full counterfactual',peer_transport='Oracle verified source probes',capacity=CAPACITY,bus_capacity=BUS_CAP,garden_plan=self.garden_plan,garden_commit=legacy.keyhash(self.garden_plan))
    def birth(self,s,parents):
        super().birth(s,parents);l=Learner();self.learners[s.id]=l;teachers=[self.learners[p.id] for p in parents if p.id in self.learners] if self.w.metis.transfer else []
        # Inheritance is evidence-based distillation, not averaging incompatible tensors.
        # Parent rows are social evidence for the child, never own guard observations.
        if teachers:
            for t in teachers:
                for r in balanced([v for v in t.rows() if not held(v['context'])],12):
                    if r['author']!=s.id:insert(l.peer,r);l.seen.add(r['key'])
        self.births_social.append({'id':s.id,'parents':[p.id for p in parents if p.id in self.learners and p.id!=s.id] if teachers else [],'inherited_rows':list(l.peer),'initial':l.export(self.weight_store)})
        self.social_counts['births']+=1
        # Deferred distillation until the child has its own disjoint guard observations.
        l.parents=[(t.a,t.c) for t in teachers];l.parents_social=[t.social for t in teachers];l.parent_eval=list(l.parents_social);l.parent_ids=[p.id for p in parents if p.id in self.learners and p.id!=s.id] if teachers else []
    def retire(self,s):
        self.retired_social[s.id]=self.learners.pop(s.id).export(self.weight_store);self.chosen.pop(s.id,None);super().retire(s)
    def receive(self,s,sig,context):
        l=self.learners[s.id]
        if not self.w.metis.online or not self.w.finlab.shared:return
        eligible=[r for r in self.bus.values() if r['author']!=s.id and r['key'] not in l.seen and r['tick']<=self.w.tick and not held(r['context'])]
        for r in closest(eligible,sig,context,RECEIVE):
            validate_row(r);l.seen.add(r['key']);insert(l.peer,r)
            fact=self.w.finlab._fact(s,'cerberos_peer_evidence',{'source_author':r['author'],'evidence_digest':r['digest'],'case':r['key'],'source_tick':r['tick']})
            self.receipts.append({'recipient':s.id,'key':r['key'],'author':r['author'],'tick':self.w.tick,'fact':fact});self.social_counts['peer_receipts']+=1
    @torch.no_grad()
    def predict_pool(self,x,y,pool,ctx):
        c,h,raw,dis,sig,forecast=super().predict_pool(x,y,pool,ctx)
        i=self.active_id;need(i in self.learners,'CERBEROS missing scientist');s=self.w.ants[i];l=self.learners[i]
        context=legacy.keyhash('observed',np.asarray(x).tolist(),np.asarray(y).tolist())
        self.receive(s,sig.mean(0),context)
        e=np.column_stack([forecast[k] for k in EXPERTS]);weights=np.stack([route(l.rows(),v,context) for v in sig]);mix=(e*weights).sum(1)
        available=[r for r in l.peer.values() if not held(r['context'])]
        ext=np.array([external(available,v,context) for v in sig])
        with torch.no_grad():social=l.social(h).numpy();a=l.a(h).numpy();c_res=l.c(h).numpy();linear=l.linear129(h).numpy()
        fixed=e@PRIOR;paired=[{k:float(np.clip(v,-1,1)) for k,v in zip('ABCD',(fixed[j]+a[j],fixed[j]+a[j]+ext[j],fixed[j]+c_res[j],fixed[j]+c_res[j]+ext[j]))} for j in range(len(pool))]
        result=np.clip(mix+social+ext,-1,1)
        forecast['cerberos_fixed_prior']=(e@PRIOR).tolist();forecast['cerberos_router']=mix.tolist();forecast['cerberos_social_only']=np.clip(mix+social,-1,1).tolist();forecast['cerberos_combined']=result.tolist();forecast['cerberos_129_shadow']=np.clip(mix+linear+ext,-1,1).tolist();forecast['social_large_weights_only']=np.clip(fixed+social,-1,1).tolist();forecast['social_129_weights_only']=np.clip(fixed+linear,-1,1).tolist()
        # Informative route uses disagreement between generations as well as G3 ensemble.
        dis=torch.maximum(dis,torch.tensor(np.std(e,axis=1),dtype=dis.dtype))
        self.pool_meta={'context':context,'weights':weights.tolist(),'experts':e.tolist(),'paired':paired,'hidden':h.tolist(),'peer_available':len(l.peer),'own_available':len(l.own),'predicted_tick':self.w.tick}
        return c,h,torch.tensor(result,dtype=raw.dtype),dis,sig,forecast
    def recommend(self,s,x,y,program,parents):
        self.active_id=s.id;self.pool_meta=None;self.chosen.pop(s.id,None)
        try:
            p,lineage=super().recommend(s,x,y,program,parents)
            if self.pool_meta is not None:
                j=self.extra_pending[s.id]['selected'];m=self.pool_meta
                self.extra_pending[s.id]['forecasts']['cerberos_active']=list(self.extra_pending[s.id]['forecasts']['g3_active'])
                self.chosen[s.id]={'context':m['context'],'weights':m['weights'][j],'expert':m['experts'][j],'h':m['hidden'][j],'paired':m['paired'][j],'peer_available':m['peer_available'],'own_available':m['own_available'],'predicted_tick':m['predicted_tick'],'program':p}
            return p,lineage
        finally:self.active_id=None;self.pool_meta=None
    def observe(self,s,program,primary,confirm):
        selected=self.chosen.pop(s.id,None);item=self.pending.get(s.id);before=len(self.shadow_tools)
        super().observe(s,program,primary,confirm)
        if selected is None or item is None or len(self.shadow_tools)==before:return
        meta=self.shadow_tools[-1];l=self.learners[s.id];base=meta['reference']
        probe=[float(np.clip((v[base]-v['mse'])/max(v[base],v.get('numerical_floor',1e-8),1e-8),-1,1)) for v in (primary,confirm)]
        context=selected['context'];key=legacy.keyhash(context,program)
        # source is determined by the actual metric schema (Universal has normalized_rmse).
        source='sophia' if 'normalized_rmse' in primary else 'hephaestus'
        r={'key':key,'context':context,'program':program,'h':selected['h'],'sig':meta['sig'],'expert':selected['expert'],'probe':probe,'metrics':[{k:float(v[k]) for k in ('mse',base,'numerical_floor') if k in v} for v in (primary,confirm)],'reference':base,'y':meta['observed_gain'],'author':s.id,'tick':self.w.tick,'source':source,'split':'development','scope':self.w.finlab.scope_for(s)}
        if r['scope']!='global':return
        r['digest']=legacy.keyhash(r);validate_row(r)
        meta['cerberos_weights']=selected['weights'];meta['cerberos_active']=meta['forecasts']['g3_active'][meta['selected']]
        # All historical G3 raw predictions remain explicit; alias preserved for legacy audit only.
        meta['cerberos_evidence_key']=key
        if held(context):
            # No update in A/C from held-out contexts, no retrieval of their labels.
            self.assays.append({'key':key,'id':s.id,'tick':self.w.tick,'context':context,'predictions':selected['paired'],'y':r['y'],'peer_available':selected['peer_available'],'own_available':selected['own_available'],'source':source,'update_count':l.attempts,'errors':{k:abs(v-r['y']) for k,v in selected['paired'].items()}})
            if l.last_eval is None:l.last_eval=copy.deepcopy(r);l.retention.append({'key':key,'tick':self.w.tick,'initial':selected['paired']})
            elif l.attempts and len(l.retention)<8:
                old=l.last_eval;pred=l.predict(torch.tensor(old['h']),np.asarray(old['expert']),np.asarray(old['sig']),old['context']);l.retention.append({'key':old['key'],'tick':self.w.tick,'A':pred['A'],'C':pred['C'],'y':old['y']})
        # Archive only first exact case; per-author evidence can still differ in context.
        if key not in self.archive:
            self.archive[key]=r;self.social_counts['published']+=1
            if not held(context):insert(self.bus,r,BUS_CAP)
            self.w.finlab._fact(s,'cerberos_verified_source',{'evidence_digest':r['digest'],'case':key,'source':source,'probes':probe,'scope':'development source only'})
            self.w.event('cerberos_verified_source',id=s.id,key=key,digest=r['digest'],source=source,probes=probe,heldout=held(context))
        if self.w.metis.online and not held(context) and self.archive[key]['author']==s.id:insert(l.own,self.archive[key])
        if self.w.metis.online and self.social_counts['active_updates']<MAX_UPDATES and l.social_attempts<MAX_PRIVATE:
            ar=l.update_social(l.parents_social)
            if ar is not None:
                l.parents_social=[];self.social_counts['active_updates']+=1;self.social_counts['active_accepted']+=int(ar['accepted']);ar.update(id=s.id,tick=self.w.tick);self.active_updates.append(ar);self.w.event('cerberos_social_update',**{k:v for k,v in ar.items() if k!='tick'})
        if not self.w.metis.online or self.social_counts['paired_updates']>=MAX_UPDATES or l.attempts>=MAX_PRIVATE:return
        # Bounded paired fitting, only with new observations; no API or simulation consumed.
        rec=l.update(l.parents)
        if rec is not None:
            l.parents=[]
            self.social_counts['paired_updates']+=1;self.social_counts['accepted_A']+=int(rec['a']['accepted']);self.social_counts['accepted_C']+=int(rec['c']['accepted']);rec.update(id=s.id,tick=self.w.tick);self.social_updates.append(rec);self.w.event('cerberos_paired_update',**{k:v for k,v in rec.items() if k!='tick'})
    @torch.no_grad()
    def freeze(self):
        if self.garden is not None:return
        from athena_hephaestus import task,math_score,new_program
        from metis_generalization import observed_proposals
        rng=random.Random(self.garden_plan['seed']);ids=sorted(self.learners)
        # Include both paired-update and untrained scientists, stratified without looking at exam outcomes.
        updated=[i for i in ids if self.learners[i].attempts];other=[i for i in ids if i not in updated]
        rng.shuffle(updated);rng.shuffle(other);chosen=(updated[:6]+other[:6]);remaining=[i for i in ids if i not in chosen];rng.shuffle(remaining);chosen+=(remaining[:12-len(chosen)])
        snapshot=legacy.keyhash({str(i):self.learners[i].export() for i in ids});rows=[];measured=0
        for j,family in enumerate(self.garden_plan['families']):
            seed=self.garden_plan['seed']+j*100003;x,y=task(seed,family);x=x[:32];y=y[:32]
            programs=[];seen=set()
            for p in [*observed_proposals(x,y,2),*[new_program(rng,'math') for _ in range(4)]]:
                k=legacy.keyhash(p)
                if k not in seen:programs.append(p);seen.add(k)
            pool=[(p,[]) for p in programs];context=legacy.keyhash('observed',x.tolist(),y.tolist());need(all(r['context']!=context for r in self.archive.values()),'CERBEROS final context overlap')
            # Same candidate pool, same independent outcomes, for every condition and every historical head.
            c,h,raw,dis,sig,forecast=g3.Generalist.predict_pool(self,x,y,pool,{'shift':.5,'noise':0.,'budget':.5})
            base='quadratic_mse' if c['baseline_quadratic'] else 'linear_mse';actual=[]
            for p in programs:
                probes=[math_score(p,seed,family),math_score(p,seed+400000,family)];measured+=2
                actual.append(float(np.mean([np.clip((r[base]-r['mse'])/max(r[base],r.get('numerical_floor',1e-8),1e-8),-1,1) for r in probes])))
            e=np.column_stack([forecast[k] for k in EXPERTS])
            for i in chosen:
                l=self.learners[i];pred={k:[] for k in 'ABCD'}
                for k in range(len(pool)):
                    for name,v in l.predict(h[k],e[k],sig[k],context).items():pred[name].append(v)
                pred.update({k:v for k,v in forecast.items() if k!='r8_foundation_rank_only'})
                weights=np.stack([route(l.rows(),v,context) for v in sig]);mix=(e*weights).sum(1);social=l.social(h).numpy();ext=np.array([external([r for r in l.peer.values() if not held(r['context'])],v,context) for v in sig]);pred['cerberos_active']=(np.clip(mix+social+ext,-1,1)+self.private[i]('tool',h).numpy()).tolist()
                # Isolate learned social weights from external retrieval and router differences.
                pred['social_weights_only']=np.clip(e@PRIOR+social,-1,1).tolist();linear=l.linear129(h).numpy();pred['social_129_weights_only']=np.clip(e@PRIOR+linear,-1,1).tolist();pred['cerberos_129_shadow']=np.clip(mix+linear+ext,-1,1).tolist()
                for j,p in enumerate(l.parent_eval):pred['parent_social_'+str(j)]=np.clip(e@PRIOR+p(h).numpy(),-1,1).tolist()
                choices={};utility={}
                for name,values in pred.items():
                    k=int(np.argmax(values));choices[name]=k if values[k]>0 else -1;utility[name]=actual[k] if values[k]>0 else 0.
                rows.append({'id':i,'family':family,'seed':seed,'context':context,'programs':programs,'actual':actual,'predictions':pred,'choices':choices,'utility':utility,'parents':l.parent_ids,'peer_rows':len(l.peer),'paired_updates':l.attempts,'active_updates':l.social_attempts})
        need(snapshot==legacy.keyhash({str(i):self.learners[i].export() for i in ids}),'CERBEROS final training mutation')
        self.garden={'plan':self.garden_plan,'commit':legacy.keyhash(self.garden_plan),'scientists':chosen,'frozen_snapshot':snapshot,'fits':measured,'rows':rows,'utility':{k:float(np.mean([r['utility'][k] for r in rows])) for k in rows[0]['utility'] if not k.startswith('parent_social_')} if rows else {},'biparental_pairs':[{'child':r['id'],'parents':r['parents'],'family':r['family'],'child_utility':r['utility']['social_weights_only'],'parent_utility':[r['utility']['parent_social_'+str(j)] for j in range(2)],'gain_vs_best_parent':r['utility']['social_weights_only']-max(r['utility']['parent_social_0'],r['utility']['parent_social_1'])} for r in rows if len(r['parents'])==2],'scope':'bounded common garden, fresh synthetic seeds in known and transfer families; no reserve feedback, no API'}
        self.w.event('cerberos_garden',commit=self.garden['commit'],scientists=len(chosen),rows=len(rows),fits=measured)
    def checkpoint(self):
        h=super().checkpoint();atomic_json(self.folder/'cerberos.json',{'version':VERSION,'scope':'selected development tools; paired conditional learning, not world-level counterfactual','experts':list(EXPERTS),'prior':PRIOR.tolist(),'counts':dict(self.social_counts),'evidence':list(self.archive.values()),'receipts':self.receipts,'assays':self.assays,'updates':self.social_updates,'active_updates':self.active_updates,'births':self.births_social,'garden':self.garden,'living':{str(i):l.export(self.weight_store) for i,l in self.learners.items()},'retired':self.retired_social});return h
    def summary(self):
        out=super().summary();rows=self.assays
        out['scope']='experimental CERBEROS with G1/G2/G3 instrumental experts, frozen G2 questions; g3_active legacy event alias denotes CERBEROS active, g3_frozen is historical G3 control';out.update(cerberos={'version':VERSION,'sha256':sha(self.folder/'cerberos.json'),'counts':dict(self.social_counts),'paired_heldout':len(rows),'paired_with_peer':sum(r['peer_available']>0 for r in rows),'mae':{k:float(np.mean([r['errors'][k] for r in rows])) if rows else None for k in 'ABCD'},'shared_active_parameters':self.model.counts()['total']+sum(p.numel() for name in EXPERTS[:2] for p in self.model.history[name].tool.parameters()),'extra_private_parameters_active':SOCIAL_PARAMS,'extra_private_parameters_controls':2*SOCIAL_PARAMS+LINEAR_PARAMS,'legacy_129_shadow':True,'experts':list(EXPERTS),'garden_utility':self.garden['utility'] if self.garden else {},'garden_fits':self.garden['fits'] if self.garden else 0,'garden_biparental_pairs':len(self.garden['biparental_pairs']) if self.garden else 0,'scope':'experimental; G1/G2/G3 immutable; paired selected-tool prequential diagnostics'});return out

def audit_runtime(folder,summary):
    audit=g3.audit_runtime(folder,summary);c=summary['cerberos'];p=Path(folder)/'metis_g2/cerberos.json';need(sha(p)==c['sha256'],'CERBEROS state digest');o=json.loads(p.read_text());need(o['version']==VERSION and o['counts']==c['counts'],'CERBEROS summary')
    evidence={r['key']:r for r in o['evidence']};need(len(evidence)==len(o['evidence'])==c['counts'].get('published',0),'CERBEROS evidence inventory')
    for r in evidence.values():validate_row(r)
    # Bind publications and receipts to the actual Oracle/MNEMOSYNE hash-linked ledger.
    import acre_st039_finance_r2 as fin
    db=sqlite3.connect(Path(folder)/'acre_chain.sqlite');facts={}
    try:
        for raw, in db.execute("SELECT event FROM chain"):
            f=json.loads(raw)
            if f.get('kind')=='brain_fact' and f.get('fact_kind') in ('cerberos_verified_source','cerberos_peer_evidence'):facts[(f['ant'],f['fact'])]=f
    finally:db.close()
    for e in evidence.values():
        v={'evidence_digest':e['digest'],'case':e['key'],'source':e['source'],'probes':e['probe'],'scope':'development source only'};need((e['author'],fin.digest(['cerberos_verified_source',v])) in facts,'CERBEROS missing Oracle publication')
    receipt_keys=set()
    for r in o['receipts']:
        e=evidence[r['key']];need(r['author']==e['author']!=r['recipient'] and e['tick']<=r['tick'] and not held(e['context']),'CERBEROS peer provenance')
        v={'source_author':e['author'],'evidence_digest':e['digest'],'case':e['key'],'source_tick':e['tick']};need(r['fact']==fin.digest(['cerberos_peer_evidence',v]) and (r['recipient'],r['fact']) in facts,'CERBEROS receipt ledger');need((r['recipient'],r['key']) not in receipt_keys,'CERBEROS duplicate receipt');receipt_keys.add((r['recipient'],r['key']))
    need(len(o['receipts'])==c['counts'].get('peer_receipts',0),'CERBEROS receipt inventory')
    for r in o['assays']:
        need(held(r['context']) and set(r['predictions'])==set('ABCD') and finite([r['y'],*r['predictions'].values()]),'CERBEROS paired holdout')
        need(all(abs(abs(v-r['y'])-r['errors'][k])<1e-8 for k,v in r['predictions'].items()),'CERBEROS paired error')
    for u in o['updates']:
        tr=[evidence[k] for k in u['train_a']+u['train_c']];va=[evidence[k] for k in u['guard']]
        need(len(u['train_a'])==len(u['train_c']) and all(not held(r['context']) and not replay_guard(r['context']) for r in tr),'CERBEROS train partition')
        need(all(not held(r['context']) and replay_guard(r['context']) for r in va) and not {r['context'] for r in tr}&{r['context'] for r in va},'CERBEROS guard partition')
        for k in ('a','c'):need(not u[k]['accepted'] or u[k]['candidate']<u[k]['before']-1e-7,'CERBEROS guard regression')
    for u in o['active_updates']:
        tr=[evidence[k] for k in u['train']];va=[evidence[k] for k in u['guard']]
        need(all(not held(r['context']) and not replay_guard(r['context']) for r in tr) and all(not held(r['context']) and replay_guard(r['context']) for r in va),'CERBEROS active partitions')
        need(not {r['context'] for r in tr}&{r['context'] for r in va},'CERBEROS active leakage')
        need(not u['accepted'] or (u['candidate']<u['before']-1e-7 and (u['old_local'] is None or u['new_local']<=u['old_local']+.002)),'CERBEROS active guard')
    need(len(o['active_updates'])==c['counts'].get('active_updates',0),'CERBEROS active inventory')
    need(len(o['updates'])==c['counts'].get('paired_updates',0) and len(o['assays'])==c['paired_heldout'],'CERBEROS report inventory')
    garden=o.get('garden')
    if garden:
        need(garden['commit']==legacy.keyhash(garden['plan']) and len(garden['scientists'])<=12,'CERBEROS garden commitment')
        for r in garden['rows']:
            need(r['context'] not in {v['context'] for v in evidence.values()},'CERBEROS garden overlap')
            for k,v in r['choices'].items():need(-1<=v<len(r['actual']) and abs(r['utility'][k]-(r['actual'][v] if v>=0 else 0.))<1e-8,'CERBEROS garden utility')
    store=p.parent/'cerberos_weights';checked=set()
    for entry in [*o['living'].values(),*o['retired'].values(),*[r['initial'] for r in o['births']]]:
        for ref in [entry[k] for k in ('A','C','social','linear129')]+entry['parent_social_at_birth']:
            if ref['sha256'] not in checked:restore_state(ref,store);checked.add(ref['sha256'])
    need(c['extra_private_parameters_active']==SOCIAL_PARAMS,'CERBEROS Large summary')
    return dict(audit,cerberos=True,peer_receipts=len(o['receipts']),paired_heldout=len(o['assays']),paired_updates=len(o['updates']),active_updates=len(o['active_updates']))
