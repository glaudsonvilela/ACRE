"""ACRE R8.4: private autoregressive language model over a bounded scientific DSL.
No API, no ANT002 import. All supervision/claims are synthetic and verifiable.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, random, statistics, time, zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import hermes as h

VERSION='meduza/1'; TRAIN=843100; VALID=843101; DEV=843200; TEST=843300; TRANSFER=843400
MAX_CAND=6; CONTEXT=128; WIDTH=192; HEADS=6; LAYERS=4; FF=1024
ROW_VALUES=[(a,b,c) for a in range(7) for b in range(7-a) for c in range(7-a-b) if a+b+c]
VOCAB=['PAD','BOS','EOS','GOAL','BUDGET','CAND','ASK','END','DECIDE','STOP']+[f'DOM{i}' for i in range(7)]+[f'B{i}' for i in range(1,6)]+[f'C{i}' for i in range(1,4)]+[f'Q{i}' for i in range(MAX_CAND)]+[f'EXP{i}' for i in range(len(h.QUERIES))]+[f'R{a}{b}{c}' for a,b,c in ROW_VALUES]
T={s:i for i,s in enumerate(VOCAB)}; PAD=T['PAD']; STOP=MAX_CAND; ACTION_IDS=[T[f'Q{i}'] for i in range(MAX_CAND)]+[T['STOP']]
ROOT=Path(__file__).resolve().parent

def canon(x):return h.canon(x)
def digest(x):return h.digest(x)
def dump(p,x):
    p=Path(p);tmp=p.with_suffix(p.suffix+'.tmp');h.dump(tmp,x);os.replace(tmp,p)
def hashfile(p):return h.filehash(p)
def atomic_save(p,obj):
    p=Path(p);tmp=p.with_suffix(p.suffix+'.tmp');torch.save(obj,tmp);os.replace(tmp,p)

class Block(nn.Module):
    def __init__(self):
        super().__init__();self.ln1=nn.LayerNorm(WIDTH);self.qkv=nn.Linear(WIDTH,3*WIDTH);self.proj=nn.Linear(WIDTH,WIDTH);self.ln2=nn.LayerNorm(WIDTH);self.ff=nn.Sequential(nn.Linear(WIDTH,FF),nn.GELU(approximate='tanh'),nn.Linear(FF,WIDTH))
    def forward(self,x):
        b,s,d=x.shape;q,k,v=self.qkv(self.ln1(x)).reshape(b,s,3,HEADS,d//HEADS).permute(2,0,3,1,4).unbind(0)
        x=x+self.proj(F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).contiguous().reshape(b,s,d));return x+self.ff(self.ln2(x))
class Meduza(nn.Module):
    def __init__(self):
        super().__init__();self.emb=nn.Embedding(len(VOCAB),WIDTH);self.pos=nn.Embedding(CONTEXT,WIDTH);self.blocks=nn.ModuleList([Block() for _ in range(LAYERS)]);self.ln=nn.LayerNorm(WIDTH)
        self.apply(self.init_weights)
    @staticmethod
    def init_weights(m):
        if isinstance(m,(nn.Linear,nn.Embedding)):nn.init.normal_(m.weight,std=.02)
        if isinstance(m,nn.Linear) and m.bias is not None:nn.init.zeros_(m.bias)
    def forward(self,tokens):
        x=self.emb(tokens)+self.pos(torch.arange(tokens.shape[1],device=tokens.device))
        for b in self.blocks:x=b(x)
        return F.linear(self.ln(x),self.emb.weight) # tied next-token language head
    def count(self):return sum(p.numel() for p in self.parameters())

def validate(s):
    if set(s)!= {'domain','budget','candidates'} or type(s['domain']) is not int or not 0<=s['domain']<=6 or type(s['budget']) is not int or not 1<=s['budget']<=5:raise ValueError('snapshot')
    cs=s['candidates'];totals=None;ids=set()
    if not isinstance(cs,list) or not 1<=len(cs)<=MAX_CAND:raise ValueError('candidates')
    for c in cs:
        if set(c)!= {'experiment','cost','rows'} or type(c['experiment']) is not int or not 0<=c['experiment']<len(h.QUERIES) or c['experiment'] in ids or type(c['cost']) is not int or not 1<=c['cost']<=min(3,s['budget']):raise ValueError('candidate')
        ids.add(c['experiment']);rows=c['rows']
        if not isinstance(rows,list) or not 1<=len(rows)<=6 or any(not isinstance(r,list) or len(r)!=3 or any(type(x) is not int or not 0<=x<=6 for x in r) or not 1<=sum(r)<=6 for r in rows):raise ValueError('rows')
        g=tuple(sum(r[i] for r in rows) for i in range(3))
        if not 2<=sum(g)<=6 or totals is not None and g!=totals:raise ValueError('different hypothesis priors')
        totals=g
    return s

def utilities(s):return [h.utility(c['rows'],c['cost']) for c in s['candidates']]
def label(s):
    u=utilities(s);i=max(range(len(u)),key=lambda i:(u[i],-i));return i if u[i]>1e-8 else STOP

def encode(s,answer=None):
    validate(s);tokens=['BOS','GOAL',f'DOM{s["domain"]}','BUDGET',f'B{s["budget"]}']
    for i,c in enumerate(s['candidates']):
        tokens+=['CAND',f'Q{i}',f'EXP{c["experiment"]}',f'C{c["cost"]}']+[f'R{a}{b}{d}' for a,b,d in sorted(c['rows'],reverse=True)]+['END']
    tokens+=['DECIDE'];out=[T[x] for x in tokens]
    if answer is not None:
        if answer!=STOP and not 0<=answer<len(s['candidates']):raise ValueError('answer')
        out += [ACTION_IDS[answer],T['EOS']]
    if len(out)>CONTEXT:raise ValueError('context')
    return out

def synthetic(rng,idx=0,shift=False):
    # Shared public hypothesis prior across all candidates, varying query costs and partitions.
    # No true hidden class or teacher scores are in the input.
    n=rng.randint(2,6);g=[rng.randrange(3) for _ in range(n)]
    if idx%8==0:g=[g[0]]*n # no value in querying a known target
    budget=rng.randint(1,5);cs=[];nq=rng.randint(3,MAX_CAND)
    for k,e in enumerate(rng.sample(range(len(h.QUERIES)),nq)):
        qcost=rng.randint(1,min(budget,3));groups=defaultdict(lambda:[0,0,0])
        mode=(idx+k)%5
        if mode==0:y=g # causal discriminator
        elif mode==1:y=[rng.randrange(2) for _ in g] # noisy nuisance
        elif mode==2:y=[0]*n
        elif mode==3:y=list(range(n)) # total discrimination, may be expensive
        else:y=[rng.randrange(1+(3 if shift else rng.randint(1,5))) for _ in g]
        # Shift: make discriminating queries less frequent and shuffle class identities.
        if shift and rng.random()<.4:y=[rng.randrange(2) for _ in g]
        for a,b in zip(y,g):groups[a][b]+=1
        cs.append(dict(experiment=e,cost=qcost,rows=sorted(groups.values(),reverse=True)))
    rng.shuffle(cs);return dict(domain=rng.randrange(7),budget=budget,candidates=cs)

def data(seed,n,shift=False):
    rng=random.Random(seed);return [synthetic(rng,i,shift) for i in range(n)]

def batch_tokens(rows,answers):
    seq=[encode(s,a) for s,a in zip(rows,answers)];l=max(map(len,seq));a=torch.full((len(seq),l),PAD,dtype=torch.long);pos=[]
    for i,r in enumerate(seq):a[i,:len(r)]=torch.tensor(r);pos.append(len(r)-3) # DECIDE predicts choice
    return a[:,:-1],a[:,1:],torch.tensor(pos)

def action_logits(logits,pos,rows):
    z=logits[torch.arange(len(rows),device=logits.device),pos][:,ACTION_IDS]
    mask=torch.tensor([[i<len(s['candidates']) or i==STOP for i in range(MAX_CAND+1)] for s in rows],device=z.device)
    return z.masked_fill(~mask,-1e9)

def choose_many(m,rows,bs=32):
    out=[];m.eval()
    with torch.inference_mode():
        for start in range(0,len(rows),bs):
            r=rows[start:start+bs];seq=[encode(s) for s in r];l=max(map(len,seq));x=torch.full((len(r),l),PAD,dtype=torch.long);p=[]
            for i,v in enumerate(seq):x[i,:len(v)]=torch.tensor(v);p.append(len(v)-1)
            dev=next(m.parameters()).device;z=action_logits(m(x.to(dev)),torch.tensor(p,device=dev),r);out+=z.argmax(1).cpu().tolist()
    return out

def choose(m,s):return choose_many(m,[s])[0]

def metrics(rows,choices):
    regrets=[];correct=0;false_stop=0;waste=0;ties=0
    for s,i in zip(rows,choices):
        u=utilities(s);best=max(0.,max(u));got=0. if i==STOP else u[i];regrets.append(best-got);correct+=i==label(s);ties+=abs(best-got)<1e-8;false_stop+=i==STOP and best>1e-8;waste+=i!=STOP and got<=1e-8
    return dict(n=len(rows),exact_id_accuracy=correct/len(rows),optimal_utility_rate=ties/len(rows),mean_regret=statistics.mean(regrets),false_stop=false_stop,nonpositive_queries=waste)

def step(m,opt,rows,teacher_probs=None):
    a=[label(s) for s in rows];x,y,p=batch_tokens(rows,a);dev=next(m.parameters()).device;x,y,p=x.to(dev),y.to(dev),p.to(dev);z=m(x);pred=action_logits(z,p,rows)
    # Actual autoregressive next-token loss + explicit scientific choice supervision.
    lm=F.cross_entropy(z.reshape(-1,z.shape[-1]),y.reshape(-1),ignore_index=PAD);sel=F.cross_entropy(pred,torch.tensor(a,device=dev));loss=.25*lm+sel
    if teacher_probs is not None:loss=loss+.5*F.kl_div(F.log_softmax(pred,dim=1),teacher_probs.to(dev),reduction='batchmean')
    opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step();return float(loss.detach()),float(lm.detach())

def config():return dict(version=VERSION,vocabulary=VOCAB,context=CONTEXT,width=WIDTH,heads=HEADS,layers=LAYERS,ff=FF)
def load(path):
    d=torch.load(path,map_location='cpu',weights_only=True)
    if d['config']!=config():raise ValueError('MEDUZA checkpoint incompatível')
    m=Meduza();m.load_state_dict(d['state']);return m.eval(),d

def train(folder,examples=100000,epochs=4,batch=32,device='cpu',seed=TRAIN,val_n=1024,init=None):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);settings=dict(examples=examples,batch=batch,seed=seed,val_n=val_n,device=device,init_sha256=hashfile(init) if init else None);p=folder/'checkpoint.pt';torch.manual_seed(seed);m=Meduza().to(device);
    if init is not None and not p.exists():m.load_state_dict(load(init)[0].state_dict())
    opt=torch.optim.AdamW(m.parameters(),lr=3e-4);history=[];start_ep=0
    if p.exists():
        d=torch.load(p,map_location='cpu',weights_only=True)
        if d['config']!=config() or d['settings']!=settings:raise ValueError('Configuração de retomada divergente; use outro treino')
        m.load_state_dict(d['state']);opt.load_state_dict(d['optimizer']);history=d['history'];start_ep=d['epoch']
    if epochs<start_ep:raise ValueError('Épocas solicitadas inferiores ao checkpoint')
    val=data(VALID,val_n);start=time.perf_counter()
    if start_ep==0:history=[dict(epoch=0,validation=metrics(val,choose_many(m,val)))]
    rows=data(seed,examples) # regenerated deterministically; no holdout
    for ep in range(start_ep,epochs):
        t=time.perf_counter();m.train();order=list(range(examples));random.Random(seed+ep).shuffle(order);loss=[];lm=[]
        for j in range(0,examples,batch):
            r=[rows[i] for i in order[j:j+batch]];v,l=step(m,opt,r);loss.append(v);lm.append(l)
            if (j//batch+1)%100==0:print(f'ep {ep+1} {min(j+batch,examples)}/{examples} loss={v:.4f}',flush=True)
        v=metrics(val,choose_many(m,val));entry=dict(epoch=ep+1,loss=statistics.mean(loss),next_token_loss=statistics.mean(lm),validation=v,seconds=time.perf_counter()-t);history.append(entry)
        obj=dict(config=config(),settings=settings,epoch=ep+1,state=m.state_dict(),history=history);atomic_save(p,dict(**obj,optimizer=opt.state_dict()));atomic_save(folder/'foundation_meduza.pt',obj);dump(folder/'training.json',dict(parameters=m.count(),settings=settings,history=history,completed_epochs=ep+1,foundation_sha256=hashfile(folder/'foundation_meduza.pt'),note='Synthetic DSL snapshots; not open language or general science. Validation in same generator family.'));print(canon(entry),flush=True)
    # recover foundation from completed checkpoint if previous export was interrupted
    if start_ep==epochs:
        atomic_save(folder/'foundation_meduza.pt',dict(config=config(),settings=settings,epoch=start_ep,state=m.state_dict(),history=history));dump(folder/'training.json',dict(parameters=m.count(),settings=settings,history=history,completed_epochs=start_ep,foundation_sha256=hashfile(folder/'foundation_meduza.pt'),note='Synthetic DSL snapshots.'))
    return json.loads((folder/'training.json').read_text())

def hermes_scores(net,s):
    with torch.inference_mode():v=net(torch.from_numpy(np.stack([h.features(c['rows'],c['cost'],s['budget']) for c in s['candidates']]))).numpy()
    return [float(np.clip(x[0],0,1)+.35*np.clip(x[1],0,1)-.10*c['cost']) for c,x in zip(s['candidates'],v)]
def hermes_choice(net,s):
    u=hermes_scores(net,s);i=max(range(len(u)),key=lambda j:u[j]);return i if u[i]>0 else STOP
def assisted_choice(net,s,original):
    u=hermes_scores(net,s);i=max(range(len(u)),key=lambda j:u[j]);v=0. if original==STOP else u[original]
    if u[i]<=0:return STOP
    return original if u[i]-v<=.02 and v>0 else i

def metis_choice(net,s):
    import cognition_curriculum as c
    with torch.inference_mode():v=net(torch.from_numpy(np.stack([c.question_features([sum(t) for t in a['rows']],.10*a['cost']) for a in s['candidates']])))[4].numpy()
    u=[float(z[1]) for z in v];i=max(range(len(u)),key=lambda j:u[j]);return i if u[i]>0 else STOP

def candidate_snapshot(p,obs,b,net,metis,rng):
    el=h.compatible(p,obs);seen={canon(q) for q,v in obs};qs=[q for q in h.QUERIES if h.cost(q)<=b and canon(q) not in seen]
    if len({p.goal(i) for i in el})<=1 or not qs:return None,el
    # identical shortlist for every policy at the SAME state. Includes HERMES proposal,
    # METIS proposal when available, plus random distinct candidates; no exact teacher ranking.
    r,_=h.rank(p,obs,b,'goal_neural',net);chosen=[r[0][0]]
    if metis is not None:
        r,_=h.rank(p,obs,b,'metis',metis=metis)
        if r[0][0] not in chosen:chosen.append(r[0][0])
    others=[q for q in qs if q not in chosen];chosen+=rng.sample(others,min(MAX_CAND-len(chosen),len(others)));rng.shuffle(chosen)
    s=dict(domain=p.family,budget=b,candidates=[dict(experiment=h.QUERIES.index(q),cost=h.cost(q),rows=h.partition(p,el,q)) for q in chosen]);return validate(s),el

def benchmark(m,net,metis=None,per_family=12,n=512):
    # A new seed, still known HERMES families; never ANT002. Single-step same-state comparison
    # on fresh synthetic and public HERMES cases; multi-step end-to-end separately.
    sdata=data(TEST,n,True);arms=['hermes','meduza','exact']+(['metis','metis_hermes'] if metis is not None else []);reports={};records=[]
    def all_choices(rows):
        d={'hermes':[hermes_choice(net,s) for s in rows],'meduza':choose_many(m,rows),'exact':[label(s) for s in rows]}
        if metis is not None:
            d['metis']=[metis_choice(metis,s) for s in rows];d['metis_hermes']=[assisted_choice(net,s,i) for s,i in zip(rows,d['metis'])]
        return d
    for name,rows in [('shifted_partitions',sdata)]:
        cs=all_choices(rows);reports[name]={k:metrics(rows,v) for k,v in cs.items()}
        records += [dict(bank=name,snapshot=s,choices={k:v[i] for k,v in cs.items()},exact=label(s)) for i,s in enumerate(rows)]
    cases=h.cases(TRANSFER,per_family);public_rows=[]
    for o in cases:
        s,_=candidate_snapshot(o.public,o.public.initial,h.BUDGET,net,metis,random.Random(o.public.id))
        if s:public_rows.append(s)
    cs=all_choices(public_rows);reports['hermes_new_seed']={k:metrics(public_rows,v) for k,v in cs.items()}
    records += [dict(bank='hermes_new_seed',snapshot=s,choices={k:v[i] for k,v in cs.items()},exact=label(s)) for i,s in enumerate(public_rows)]
    episodes=[]
    for o in cases:
        for arm in arms:
            p=o.public;obs=list(p.initial);b=h.BUDGET;trace=[];decisions=[];t=time.perf_counter()
            for j in range(h.STEPS):
                s,el=candidate_snapshot(p,obs,b,net,metis,random.Random(p.id+str(j)))
                if s is None:break
                original=metis_choice(metis,s) if metis is not None else None
                i=choose(m,s) if arm=='meduza' else label(s) if arm=='exact' else original if arm=='metis' else assisted_choice(net,s,original) if arm=='metis_hermes' else hermes_choice(net,s)
                decisions.append(dict(snapshot=s,choice=i,metis_choice=original,hermes_choice=hermes_choice(net,s),exact_choice=label(s)))
                if i==STOP:break
                q=h.QUERIES[s['candidates'][i]['experiment']];v=o.answer(q);req=h.request(p,obs,b,q,'ANT-001',arm,h.QUERIES[s['candidates'][original]['experiment']] if original is not None and original!=STOP else None);packet,back=h.envelope('request','hermes.request.v1',req);assert canon(back)==canon(req)
                trace.append(dict(snapshot=s,choice=i,metis_choice=original,hermes_choice=hermes_choice(net,s),exact_choice=label(s),question=h.text(req),query=q,observed=v,utility=utilities(s)[i],best_utility=max(0.,max(utilities(s))),wire_bytes=len(packet)));obs.append((q,v));b-=h.cost(q)
            goals={p.goal(i) for i in h.compatible(p,obs)};sub=next(iter(goals)) if len(goals)==1 else None
            episodes.append(dict(case=p.id,arm=arm,correct=o.grade(sub),open_set=o.open_set,submission=sub,spent=h.BUDGET-b,trace=trace,decisions=decisions,wall_s=time.perf_counter()-t))
    audit_episodes(cases,episodes,arms)
    summary={a:dict(episodes=len(cases),correct=sum(e['correct'] for e in episodes if e['arm']==a),questions=sum(len(e['trace']) for e in episodes if e['arm']==a),nonpositive=sum(t['utility']<=0 for e in episodes if e['arm']==a for t in e['trace']),wall_s=sum(e['wall_s'] for e in episodes if e['arm']==a)) for a in arms}
    return dict(status='completed',audit='passed',cases=len(cases),one_step=reports,episode_summary=summary,limitations='Same-state comparison on bounded shortlist; METIS+HERMES uses the 0.02 margin on the common shortlist; no autonomous hypothesis generation. Episode stop/submission instrumental. No external API.'),records,episodes

def audit_episodes(cases,episodes,arms):
    by={o.public.id:o for o in cases};assert len(episodes)==len(cases)*len(arms)==len({(e['case'],e['arm']) for e in episodes})
    for e in episodes:
        o=by[e['case']];p=o.public;obs=list(p.initial);b=h.BUDGET
        assert e['arm'] in arms and len(e['trace'])<=h.STEPS
        for d,t in zip(e['decisions'],e['trace']):
            s=validate(d['snapshot']);assert s==t['snapshot'] and s['budget']==b and d['choice']==t['choice'] and d['choice']!=STOP
            el=h.compatible(p,obs)
            for c in s['candidates']:
                q=h.QUERIES[c['experiment']];assert c['cost']==h.cost(q) and c['rows']==h.partition(p,el,q) and canon(q) not in {canon(k) for k,v in obs}
            q=h.QUERIES[s['candidates'][t['choice']]['experiment']];assert q==t['query'] and t['observed']==o.answer(q) and abs(t['utility']-utilities(s)[t['choice']])<1e-10
            obs.append((q,t['observed']));b-=h.cost(q)
        assert b>=0 and e['spent']==h.BUDGET-b
        goals={p.goal(i) for i in h.compatible(p,obs)};sub=next(iter(goals)) if len(goals)==1 else None
        assert e['submission']==sub and e['correct']==o.grade(sub)
        if len(e['decisions'])>len(e['trace']):assert len(e['decisions'])==len(e['trace'])+1 and e['decisions'][-1]['choice']==STOP
    return True

class OracleBus:
    """Local addressed messages; public analytic proof, not decentralized consensus."""
    def __init__(self,agents):
        if len(set(agents))!=len(agents):raise ValueError('duplicate identities')
        self.agents=tuple(agents);self.mail={a:[] for a in agents};self.log=[];self.ids=set();self.head='0'*64
    def publish(self,sender,recipients,snapshot,proposal,verified_label):
        validate(snapshot)
        if sender not in self.mail or not recipients or len(set(recipients))!=len(recipients) or any(a not in self.mail or a==sender for a in recipients):raise ValueError('address')
        if type(proposal) is not int or not (proposal==STOP or 0<=proposal<len(snapshot['candidates'])) or type(verified_label) is not int or verified_label!=label(snapshot):raise ValueError('proof mismatch')
        body=dict(sender=sender,recipients=list(recipients),snapshot=snapshot,proposal=proposal,verified_label=verified_label,proof='public_exact_goal_utility_v1');mid=digest(body)
        if mid in self.ids:raise ValueError('duplicate message')
        packet,back=h.envelope('teach','meduza.verified.v1',dict(**body,id=mid));entry=dict(body=back,prev=self.head,wire_bytes=len(packet));entry['hash']=digest(entry);self.head=entry['hash'];self.log.append(entry);self.ids.add(mid)
        for a in recipients:self.mail[a].append(len(self.log)-1)
        return mid
    def receive(self,agent):
        if agent not in self.mail:raise ValueError('address')
        out=[copy.deepcopy(self.log[j]['body']) for j in self.mail[agent]];self.mail[agent].clear();return out
    def audit(self):
        prev='0'*64;seen=set()
        for entry in self.log:
            e=dict(entry);hash_=e.pop('hash');assert e['prev']==prev and digest(e)==hash_;b=dict(e['body']);mid=b.pop('id');assert digest(b)==mid and mid not in seen and label(b['snapshot'])==b['verified_label'];assert b['sender'] in self.agents and all(x in self.agents and x!=b['sender'] for x in b['recipients']);seen.add(mid);prev=hash_
        assert self.head==prev;return True

def state_hash(m):
    out=hashlib.sha256()
    for k,t in m.state_dict().items():out.update(k.encode());out.update(t.detach().cpu().contiguous().numpy().tobytes())
    return out.hexdigest()

def clone(m):
    c=Meduza();c.load_state_dict(m.state_dict());return c.eval()
def save_agent(folder,ident,m,foundation,parents=(),extra=None):
    f=Path(folder)/ident;f.mkdir(parents=True,exist_ok=False);weights=f/'weights.pt';atomic_save(weights,dict(config=config(),state=m.state_dict(),epoch=0));genome=dict(id=ident,architecture=config(),foundation_sha256=foundation,private_state_sha256=state_hash(m),weights_sha256=hashfile(weights),parents=list(parents),learning_rate=1e-4,inheritance='parental_distillation' if parents else 'common_foundation',extra=extra or {});dump(f/'genome.json',genome);return genome

def learn(m,rows,steps,teacher=None,lr=1e-4,batch=8):
    opt=torch.optim.SGD(m.parameters(),lr=lr);m.train();loss=[]
    for i in range(steps):
        r=[rows[(i*batch+j)%len(rows)] for j in range(batch)];prob=None
        if teacher:
            ps=[]
            x,y,p=batch_tokens(r,[label(s) for s in r])
            with torch.no_grad():
                for parent in teacher:ps.append(F.softmax(action_logits(parent(x),p,r),dim=1))
            prob=torch.stack(ps).mean(0)
        l,_=step(m,opt,r,prob);loss.append(l)
    return loss

def network(m,foundation,out,steps=16):
    # Matched training steps and samples: A local only vs A receiving verified B examples.
    # Parent and child test examples never enter training or messages.
    out=Path(out);out.mkdir(parents=True,exist_ok=True);a_data=data(DEV+11,64);b_data=data(DEV+12,64,True);eval_rows=data(DEV+199,128,True);base=state_hash(m)
    a=clone(m);b=clone(m);isolated=clone(m);bus=OracleBus(['A','B','ISO','CHILD','CONTROL'])
    # Proposals authored by each MEDUZA before local teacher feedback, verified exact labels attached by bus.
    for sender,other,model,rows in [('A','B',a,a_data),('B','A',b,b_data)]:
        for s,choice in zip(rows,choose_many(model,rows)):
            bus.publish(sender,[other,'CHILD'],s,choice,label(s))
    a_in=bus.receive('A');b_in=bus.receive('B');child_in=bus.receive('CHILD');assert not bus.receive('ISO') and not bus.receive('CONTROL')
    assert len(a_in)==len(b_in)==64 and len(child_in)==128
    def mix(local,incoming):
        # 75% private experiences and 25% peer evidence; distinct parent corpora.
        return [r for j in range(16) for r in [*local[3*j:3*j+3],incoming[j]['snapshot']]]
    a_mix=mix(a_data,a_in);b_mix=mix(b_data,b_in)
    isolated_loss=learn(isolated,a_data,steps);a_loss=learn(a,a_mix,steps);b_loss=learn(b,b_mix,steps)
    pa=save_agent(out,'A',a,foundation,extra={'learning':'peer_verified','messages':len(a_in)});pb=save_agent(out,'B',b,foundation,extra={'learning':'peer_verified','messages':len(b_in)});save_agent(out,'ISO',isolated,foundation,extra={'learning':'local_only'})
    child=clone(m);control=clone(m);child_rows=[x['snapshot'] for x in child_in];loss_child=learn(child,child_rows,steps,teacher=[a,b]);loss_control=learn(control,child_rows,steps);parent_refs=[{'id':p['id'],'weights_sha256':p['weights_sha256'],'private_state_sha256':p['private_state_sha256']} for p in (pa,pb)]
    save_agent(out,'CHILD',child,foundation,parent_refs,{'learning':'exact_plus_parent_KL','messages':len(child_in)});save_agent(out,'CONTROL',control,foundation,extra={'learning':'same_examples_exact_only'});assert state_hash(m)==base and bus.audit()
    assert len({next(x.parameters()).data_ptr() for x in (m,a,b,child,control,isolated)})==6
    scores={k:metrics(eval_rows,choose_many(v,eval_rows)) for k,v in [('foundation',m),('isolated_A',isolated),('peer_A',a),('peer_B',b),('child',child),('same_data_no_parents',control)]}
    dump(out/'oracle_log.json',bus.log);return dict(status='completed',messages=len(bus.log),deliveries=sum(len(e['body']['recipients']) for e in bus.log),chain_head=bus.head,audit='passed',training_steps_per_model=steps,examples_per_step=8,peer_fraction=.25,eval_seed=DEV+199,eval_count=len(eval_rows),scores=scores,losses=dict(isolated=isolated_loss,A=a_loss,B=b_loss,child=loss_child,control=loss_control),note='Private weights and addressed communication, verified public utility labels; supervised updates, not natural discovery or Darwin/NEAT. Child distillation vs same labels/steps without parents. Single pairing, not causal evidence of hereditary intelligence. Parent genomes and actual weights saved; no ANT002.')

def scale(m,foundation,out,pops=(10,30,100,200)):
    # Independent disk snapshots at birth; load one at a time. No extra METIS per identity.
    out=Path(out);out.mkdir(parents=True,exist_ok=True);n=max(pops);ids=[f'ANT-{i:03d}' for i in range(1,n+1)];bus=OracleBus(ids);rows=data(DEV+155,n,True);records=[];start=time.perf_counter();ref=state_hash(m)
    for i,(ident,s) in enumerate(zip(ids,rows)):
        st=time.perf_counter();c=clone(m);assert next(c.parameters()).data_ptr()!=next(m.parameters()).data_ptr();gen=save_agent(out,ident,c,foundation);write_s=time.perf_counter()-st;del c
        st=time.perf_counter();q,_=load(out/ident/'weights.pt');load_s=time.perf_counter()-st;assert state_hash(q)==ref
        st=time.perf_counter();choice=choose(q,s);inference_s=time.perf_counter()-st;del q
        st=time.perf_counter();other=ids[(i+1)%n];mid=bus.publish(ident,[other],s,choice,label(s));received=bus.receive(other);assert len(received)==1 and received[0]['id']==mid;wire_s=time.perf_counter()-st
        records.append(dict(agent=ident,choice=choice,write_s=write_s,load_s=load_s,inference_s=inference_s,wire_s=wire_s,elapsed_s=time.perf_counter()-start,bytes=(out/ident/'weights.pt').stat().st_size))
        if i+1 in pops:print(f'{i+1}/{n} MEDUZAS privadas processadas',flush=True)
    assert bus.audit();dump(out/'oracle_log.json',bus.log);dump(out/'scale_records.json',records)
    return dict(status='completed',mode='private_birth_snapshots_serial',rows=[dict(population=n_,elapsed_s=records[n_-1]['elapsed_s'],p50_inference_ms=1000*statistics.median(x['inference_s'] for x in records[:n_]),p95_inference_ms=1000*float(np.percentile([x['inference_s'] for x in records[:n_]],95)),weights_disk_bytes=sum(x['bytes'] for x in records[:n_]),p50_load_ms=1000*statistics.median(x['load_s'] for x in records[:n_]),p50_wire_ms=1000*statistics.median(x['wire_s'] for x in records[:n_])) for n_ in pops],audit='passed',note='Actual independent snapshots with identical initial weights; one-at-a-time CPU inference, not 200 simultaneous neural updates, not 200 private METIS or full colony. Directed ring messages, all identities reachable through bus. Weights stay on disk.')

def export(out,files):
    with zipfile.ZipFile(out/'meduza_resumo.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.is_file():z.write(f,f.relative_to(out))
    print('RESULTADO:',out/'meduza_resumo.zip',flush=True)

def main():
    from storage_meduza import guard,verify,BASE
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=('train','bench','network','scale'));ap.add_argument('--out',type=Path,required=True);ap.add_argument('--foundation',type=Path);ap.add_argument('--init',type=Path);ap.add_argument('--examples',type=int,default=100000);ap.add_argument('--epochs',type=int,default=4);ap.add_argument('--batch',type=int,default=16);ap.add_argument('--threads',type=int,default=4);ap.add_argument('--device',choices=('cpu','cuda'),default='cpu');ap.add_argument('--steps',type=int,default=16);ap.add_argument('--max-pop',type=int,choices=(10,30,100,200),default=200);a=ap.parse_args();guard(a.out);r8_sha=verify();torch.set_num_threads(a.threads)
    if not 1<=a.threads<=16 or not 1<=a.epochs<=100 or not 16<=a.examples<=1000000 or not 1<=a.batch<=128 or not 1<=a.steps<=128:raise SystemExit('Limites inválidos')
    if a.device=='cuda' and not torch.cuda.is_available():raise SystemExit('CUDA indisponível; use CPU')
    if a.mode=='train':
        if a.init:guard(a.init)
        r=train(a.out,a.examples,a.epochs,a.batch,a.device,seed=TRAIN+5 if a.init else TRAIN,init=a.init);export(a.out,[a.out/'training.json']);return
    if not a.foundation:raise SystemExit('Informe --foundation (fundação treinada).')
    guard(a.foundation);m,_=load(a.foundation);f=hashfile(a.foundation);a.out.mkdir(parents=True,exist_ok=False)
    if a.mode=='bench':
        from metis_v2 import load_r8
        metis,_=load_r8(BASE/'R8-COGNITION/treinamento/fundacao/foundation_r8.pt');net=h.load(BASE/'R8-HERMES/weights/hermes.pt');r,records,episodes=benchmark(m,net,metis);dump(a.out/'decisions.json',records);dump(a.out/'episodes.json',episodes)
    elif a.mode=='network':r=network(m,f,a.out/'agents',a.steps)
    else:r=scale(m,f,a.out/'agents',tuple(x for x in (10,30,100,200) if x<=a.max_pop))
    r.update(version=VERSION,parameters=m.count(),meduza_foundation_sha256=f,metis_foundation_sha256=r8_sha);dump(a.out/'report.json',r);export(a.out,list(a.out.rglob('*.json')))
if __name__=='__main__':main()
