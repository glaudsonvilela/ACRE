"""GENESIS R10.2: offline foundation training. No live colony or provider calls.
The original HERMES codec is deterministic; its neural estimator and MEDUZA retain
native checkpoint schemas. DAEDALUS keeps R10.1 architecture, with an explicitly
separate bounded nonfinancial instruction interpretation.
"""
from __future__ import annotations
import argparse, collections, copy, hashlib, json, math, os, random, statistics, time, zipfile
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
import hermes as h
import meduza as m
import daedalus16 as d
import daedalus_r10 as old
import acre_st039_finance_r2 as fin
import genesis_cuda_runtime as accel

ROOT=Path(__file__).resolve().parent
VERSION='genesis/1.0'
SEEDS={'train':102010000,'validation':102310000,'benchmark':102610000}
DOMAINS=('finance','mathematics','control','resource_network')
GOPS=('substitute','blend','shrink','cross','recenter','guard')
FAMILIES={'train':(0,1,2,3),'validation':(4,), 'benchmark':(5,)}
SPLITS=('train','validation')
CHUNK=2048
DCHUNK=128

def need(x,msg):
    if not x: raise ValueError(msg)
def sha(p):return h.filehash(p)
def atomic_json(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);q=p.with_suffix(p.suffix+'.tmp');q.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n');os.replace(q,p)
def save_np(p,**a):
    q=p.with_suffix('.tmp');
    with q.open('wb') as f:np.savez(f,**a)
    os.replace(q,p)
def specfile(folder,spec):
    folder.mkdir(parents=True,exist_ok=True);p=folder/'spec.json'
    if p.exists():need(json.loads(p.read_text())==spec,'currículo/configuração alterado: use outro experimento')
    else:atomic_json(p,spec)
def codes():return {x:sha(ROOT/x) for x in ('genesis_r102.py','hermes.py','meduza.py','daedalus16.py','daedalus_r10.py','athena_hephaestus.py','acre_st039_finance_r2.py','acre_st039_market_r2.py')}
def seed_for(i,split):return SEEDS[split]+i

def snapshot(i,split):
    """Four candidate experiments, shared hypothesis prior and exact public equations."""
    r=random.Random(seed_for(i,split));f=FAMILIES[split][i%len(FAMILIES[split])];b=r.randint(1,5)
    pool=[(g,n) for g in range(3) for n in range(3)];models=r.sample(pool,r.randint(2,6))
    if i%9==0:
        g=r.randrange(3);models=[(g,n) for n in r.sample(range(3),r.randint(2,3))]
    p=h.Public(str(seed_for(i,split)),f,r.randint(2,7),r.randint(1,5),r.randint(-30,30),tuple(models),())
    qs=r.sample([q for q in h.QUERIES if h.cost(q)<=b],4)
    s={'domain':f,'budget':b,'candidates':[{'experiment':h.QUERIES.index(q),'cost':h.cost(q),'rows':h.partition(p,list(range(len(models))),q)} for q in qs]}
    return m.validate(s)

def hm_chunk(start,count,split):
    X=np.empty((count,4,h.DIM),np.float32);Y=np.empty((count,4,2),np.float32);C=np.empty((count,4),np.float32)
    T=np.full((count,m.CONTEXT),m.PAD,np.int16);L=np.empty(count,np.int16);A=np.empty(count,np.int16);U=np.empty((count,5),np.float32)
    for j in range(count):
        s=snapshot(start+j,split);a=m.label(s);seq=m.encode(s,a);T[j,:len(seq)]=seq;L[j]=len(seq);A[j]=a
        for k,c in enumerate(s['candidates']):
            X[j,k]=h.features(c['rows'],c['cost'],s['budget']);_,g,sg=h.stats(c['rows']);Y[j,k]=[g/3,sg];C[j,k]=c['cost']
        U[j,:4]=m.utilities(s);U[j,4]=0.
    return dict(X=X,Y=Y,C=C,T=T,L=L,A=A,U=U)

def load_bank(folder,n,split,kind,chunk_size,build):
    folder.mkdir(parents=True,exist_ok=True); arrays={}; summaries=[]; offset=0;dig=hashlib.sha256()
    for start in range(0,n,chunk_size):
        k=min(n-start,chunk_size);p=folder/f'{start:08d}.npz';proof=p.with_suffix('.sha256')
        if p.exists() and proof.exists():need(sha(p)==proof.read_text().strip(),'chunk corrompido '+str(p))
        else:
            a,meta=build(start,k,split);save_np(p,**a,meta=np.array(json.dumps(meta)));proof.write_text(sha(p)+'\n')
        dig.update(proof.read_text().encode())
        with np.load(p,allow_pickle=False) as z:
            meta=json.loads(str(z['meta']));summaries.append(meta);count=int(meta['rows']);need(count>=0,'chunk rows')
            if not arrays:
                max_rows=n if kind=='hm' else n*3
                arrays={name:np.empty((max_rows,*z[name].shape[1:]),z[name].dtype) for name in z.files if name!='meta'}
            for name,a in arrays.items():
                v=z[name];need(len(v)==count,'chunk length mismatch');a[offset:offset+count]=v
            offset+=count
        if start% (chunk_size*16)==0 or start+k==n:print(f'CURRICULO {kind} {split} {start+k}/{n} exemplos={offset}',flush=True)
    return {k:a[:offset] for k,a in arrays.items()},summaries,dig.hexdigest()

def hm_bank(out,n,val_n):
    folder=out/'curriculum_hm';spec={'version':VERSION,'n':n,'val_n':val_n,'seeds':SEEDS,'families':FAMILIES,'codes':codes()};spec=json.loads(json.dumps(spec));specfile(folder,spec)
    def build(start,k,split):return hm_chunk(start,k,split),{'rows':k}
    a,_,ha=load_bank(folder/'train',n,'train','hm',CHUNK,build);b,_,hb=load_bank(folder/'validation',val_n,'validation','hm',CHUNK,build)
    report={'train_situations':n,'hermes_train_pairs':n*4,'validation_situations':val_n,'train_families':list(FAMILIES['train']),'validation_families':list(FAMILIES['validation']),'benchmark_families':list(FAMILIES['benchmark']),'train_unique_encoded_snapshots':len(np.unique(a['T'],axis=0)) if n<=8192 else None,'note':'Exact synthetic hypothesis partitions. Pair count counts occurrences, not unique meanings. Earlier foundations may have seen all six families. Wire codec is not a neural translator.','hashes':[ha,hb]}
    atomic_json(folder/'report.json',report);return a,b,report

def rank_h(net,bank,bs=1024):
    net.eval();out=[]
    with torch.inference_mode():
        for i in range(0,len(bank['X']),bs):
            x=torch.from_numpy(bank['X'][i:i+bs]);v=net(x).numpy();s=np.clip(v[:,:,0],0,1)+.35*np.clip(v[:,:,1],0,1)-.10*bank['C'][i:i+bs];out.extend(np.argmax(np.column_stack((s,np.zeros(len(s)))),axis=1).tolist())
    return np.asarray(out,dtype=np.int64)
def rank_m(net,bank,bs=32):
    net.eval();out=[]
    with torch.inference_mode():
        for i in range(0,len(bank['T']),bs):
            lengths=bank['L'][i:i+bs].astype(np.int64);dev=accel.model_device(net);x=torch.from_numpy(bank['T'][i:i+bs,:int(lengths.max())-2].astype(np.int64)).to(dev);z=net(x)[torch.arange(len(x),device=dev),torch.from_numpy(lengths-3).to(dev)][:,m.ACTION_IDS];z=z[:,[0,1,2,3,m.STOP]];out.extend(z.argmax(1).cpu().tolist())
    return np.asarray(out,dtype=np.int64)
def choice_metrics(bank,picks):
    U=bank['U'];got=U[np.arange(len(U)),picks];best=U.max(1);active=best>1e-8;optimal=np.abs(best-got)<1e-7
    return {'n':len(U),'mean_regret':float(np.mean(best-got)),'optimal_utility_rate':float(optimal.mean()),'actionable_n':int(active.sum()),'actionable_optimal_rate':float(optimal[active].mean()) if active.any() else None,'false_stop':int(np.sum(active&(picks==4))),'nonpositive_questions':int(np.sum((picks!=4)&(got<=1e-8)))}

def assisted(net,bank,original,bs=1024):
    net.eval();out=[]
    with torch.inference_mode():
        for i in range(0,len(original),bs):
            x=torch.from_numpy(bank['X'][i:i+bs]);v=net(x).numpy();s=np.clip(v[:,:,0],0,1)+.35*np.clip(v[:,:,1],0,1)-.10*bank['C'][i:i+bs];s=np.column_stack((s,np.zeros(len(s))));p=original[i:i+bs];best=s.argmax(1);ov=s[np.arange(len(s)),p];bv=s[np.arange(len(s)),best];out.extend(np.where((ov>0)&(bv-ov<=.02),p,best).tolist())
    return np.asarray(out,dtype=np.int64)

def train_loop(folder,net,opt,spec,epochs,bs,n,step_fn,val_fn,foundation_fn,save_every=100,patience=3):
    """Deterministic permutations; resume latest batch boundary, best weights exported separately."""
    folder.mkdir(parents=True,exist_ok=True);ck=folder/'checkpoint.pt';reportp=folder/'training.json';spec=json.loads(json.dumps(spec));ep=step=stale=0;history=[];best=None;best_epoch=0
    if ck.exists():
        a=torch.load(ck,map_location='cpu',weights_only=True);need(a['spec']==spec,'checkpoint settings mismatch');net.load_state_dict(a['state']);opt.load_state_dict(a['optimizer']);ep,step,stale=a['epoch'],a['step'],a['stale'];history=a['history'];best=a['best'];best_epoch=a['best_epoch'];del a
        if (ep>=epochs or stale>=patience) and reportp.is_file():
            done=json.loads(reportp.read_text());fp=folder/'foundation.pt'
            if done.get('status')=='completed' and done.get('settings')==spec and fp.is_file() and done.get('foundation_sha256')==sha(fp) and done.get('checkpoint_sha256')==sha(ck):
                print('COMPLETED — preservando pesos existentes',folder,flush=True);return done
    else:
        v=val_fn(net);best=float(v['objective']);history=[{'epoch':0,'validation':v}];accel.atomic_save(folder/'best-000.pt',{'state':net.state_dict(),'epoch':0,'objective':best});print('INITIAL',folder.name,v,flush=True)
    # Best checkpoints are epoch-addressed. Old best is removed only after the latest
    # checkpoint commits, so a crash before commit leaves the old best available.
    bestp=folder/f'best-{best_epoch:03d}.pt';obj=torch.load(bestp,map_location='cpu',weights_only=True);need(obj['epoch']==best_epoch and abs(obj['objective']-best)<1e-10,'best/checkpoint mismatch: restore previous checkpoint or start new experiment');del obj
    def save():accel.atomic_save(ck,{'spec':spec,'state':net.state_dict(),'optimizer':opt.state_dict(),'epoch':ep,'step':step,'stale':stale,'history':history,'best':best,'best_epoch':best_epoch})
    if not ck.exists():save()
    accel.runtime_record(folder,net,ep,step)
    while ep<epochs and stale<patience:
        order=torch.randperm(n,generator=torch.Generator().manual_seed(SEEDS['train']+ep));nb=math.ceil(n/bs);net.train();t=time.monotonic();segment_start=step
        for j in range(step,nb):
            idx=order[j*bs:(j+1)*bs].numpy();loss=step_fn(net,opt,idx);need(math.isfinite(loss),'nonfinite loss');step=j+1
            if step%save_every==0:
                save();rate=(step-segment_start)*bs/max(1e-6,time.monotonic()-t);print(f'{folder.name} época {ep+1}/{epochs} lote {step}/{nb} loss {loss:.4f} | {rate:.2f} exemplos/s | backend {accel.model_device(net)}',flush=True)
        v=val_fn(net);ep+=1;step=0;history.append({'epoch':ep,'validation':v,'seconds_this_segment':time.monotonic()-t})
        if float(v['objective'])<best-1e-8:
            best=float(v['objective']);best_epoch=ep;stale=0;bestp=folder/f'best-{best_epoch:03d}.pt';accel.atomic_save(bestp,{'state':net.state_dict(),'epoch':ep,'objective':best})
        else:stale+=1
        save();
        for old_best in folder.glob('best-*.pt'):
            if old_best!=bestp:old_best.unlink()
        print(folder.name,'EPOCH',ep,v,'best',best_epoch,flush=True)
    obj=torch.load(bestp,map_location='cpu',weights_only=True);net.load_state_dict(obj['state']);foundation=folder/'foundation.pt';foundation_fn(foundation,net,best_epoch,spec);report={'status':'completed','parameters':sum(p.numel() for p in net.parameters()),'settings':spec,'completed_epochs':ep,'best_epoch':best_epoch,'early_stop':stale>=patience,'history':history,'foundation_sha256':sha(foundation),'checkpoint_sha256':sha(ck),'live_allowed':False};atomic_json(reportp,report);return report

def train_hm(out,model,init,n=250000,epochs=20,val_n=2048,bs=16,save_every=100):
    a,b,report=hm_bank(out,n,val_n);torch.manual_seed(SEEDS['train']);s={'version':VERSION,'model':model,'n':n,'epochs':epochs,'val_n':val_n,'bs':bs,'init_sha256':sha(init),'bank':report['hashes'],'codes':codes(),'patience':3}
    if model=='hermes':
        net=h.load(init);opt=torch.optim.AdamW(net.parameters(),lr=.0003);X=a['X'].reshape(-1,h.DIM);Y=a['Y'].reshape(-1,2)
        def step(net,opt,idx):
            opt.zero_grad(set_to_none=True);l=(net(torch.from_numpy(X[idx]))-torch.from_numpy(Y[idx])).square().mean();l.backward();opt.step();return float(l.detach())
        def val(net):
            q=choice_metrics(b,rank_h(net,b));q['objective']=q['mean_regret'];return q
        def export(p,net,ep,s):accel.atomic_save(p,{'version':h.VERSION,'state':net.state_dict(),'seed':SEEDS['train'],'epochs':ep,'n':n*4,'genesis':s})
        return train_loop(out/model,net,opt,s,epochs,bs,n*4,step,val,export,save_every)
    net,_=m.load(init);net.to(accel.device());opt=torch.optim.AdamW(net.parameters(),lr=1e-4,foreach=False)
    def step(net,opt,idx):
        dev=accel.model_device(net);ll=a['L'][idx].astype(np.int64);seq=torch.from_numpy(a['T'][idx,:int(ll.max())].astype(np.int64)).to(dev);z=net(seq[:,:-1]);y=seq[:,1:];logits=z[torch.arange(len(idx),device=dev),torch.from_numpy(ll-3).to(dev)][:,m.ACTION_IDS][:,[0,1,2,3,m.STOP]];labels=torch.from_numpy(np.where(a['A'][idx]==m.STOP,4,a['A'][idx]).astype(np.int64)).to(dev);loss=.25*F.cross_entropy(z.reshape(-1,z.shape[-1]),y.reshape(-1),ignore_index=m.PAD)+F.cross_entropy(logits,labels);opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();return float(loss.detach())
    def val(net):
        q=choice_metrics(b,rank_m(net,b));q['objective']=q['mean_regret'];return q
    def export(p,net,ep,s):accel.atomic_save(p,{'config':m.config(),'state':net.state_dict(),'epoch':ep,'settings':s})
    return train_loop(out/model,net,opt,s,epochs,bs,n,step,val,export,save_every)

# Nonfinancial six-coordinate policy language. Uses a subset of existing op tokens,
# with an explicit context discriminator and separate evaluator (never finance execution).
def generic_program(r):return [[r.choice(GOPS),r.randrange(16),r.randrange(16),r.randrange(16)] for _ in range(r.randint(1,3))]
def apply_generic(program,anchor,donor):
    need(1<=len(program)<=4,'generic program length');q=np.array(anchor,dtype=np.int64).copy();b=np.asarray(donor,dtype=np.int64)
    for op,a,c,e in program:
        need(op in GOPS and all(type(x)is int and 0<=x<16 for x in (a,c,e)),'generic instruction');i=a%6;j=c%6
        if op=='substitute':q[i]=c
        elif op=='blend':q[i]=round((q[i]*(15-e)+b[i]*e)/15)
        elif op=='shrink':q[i]=round(q[i]*e/15)
        elif op=='cross':q[i]=b[j]
        elif op=='recenter':q[i]=min(15,max(0,int(q[i])+c-7))
        elif op=='guard':q[i]=min(q[i],c) if e%2 else max(q[i],c)
    return q.tolist()
def generic_case(i,split,domain):
    seed=seed_for(i*4+DOMAINS.index(domain),split);r=np.random.default_rng(seed);fam={'train':0,'validation':1,'benchmark':2}[split];anchor=r.integers(0,16,6).tolist();donor=r.integers(0,16,6).tolist();z=r.uniform(.3,1.4,6);mode=d.MODES[i%len(d.MODES)]
    if domain=='mathematics':
        def make(x):
            if fam==0:return z[0]*np.sin(z[1]*x*2)+z[2]*x-z[3]*.5
            if fam==1:return z[0]*np.abs(x-z[1]*.3)+z[2]*x-z[3]*.5
            return z[0]*np.tanh((x-z[1]*.2)*3)+z[2]*x*x-z[3]*.5
        x=np.sort(r.uniform(-1,1,20));xr=np.sort(r.uniform(-1.2,1.2,31));dev=(x,make(x));res=(xr,make(xr));obs=np.r_[x[::3],dev[1][::3]]
    elif domain=='control':
        def make(n,shift):
            t=np.arange(n);ref=np.sin(t*z[1]/5)+(np.where(t>n/2,.5,0) if fam else 0);dist=r.normal(0,.04+shift*.03,n)
            if fam==1:dist+=.12*np.sin(t/3)
            if fam==2:dist+=np.where(t>n/3,.18,-.06)
            return (ref,dist,float(np.clip(.45+.25*z[0]+.08*shift,.2,.94)),float(.35+.1*z[2]))
        dev=make(32,0);res=make(48,1);obs=np.r_[dev[0][::4],dev[2:]]
    else:
        def make(n,shift):
            demand=r.uniform(.1,.8,(n,3))*z[:3];supply=r.uniform(.65,1.1,n)
            if fam==1:demand[n//3:,1]*=1.6
            if fam==2:supply[n//3:n//2]*=.35;demand[:,2]*=1.3
            if shift:demand*=1.12;supply*=.9
            return demand,supply,z[3:]+.5
        dev=make(24,0);res=make(36,1);obs=np.r_[dev[0].mean(0),dev[0].std(0),dev[1].mean(),dev[2]]
    c=dict(seed=seed,domain=domain,mode=mode,a=anchor,b=donor,dev=dev,res=res,obs=obs,family=fam,motif=[]);c['base']=generic_score(c,anchor,'dev');c['ctx']=generic_context(c);return c

def generic_score(c,q,part,with_behavior=False):
    q=np.asarray(q,dtype=float)/15;data=c[part]
    if c['domain']=='mathematics':
        x,y=data;coef=q*4-2;pred=coef[0]+coef[1]*x+coef[2]*x*x+coef[3]*x**3+coef[4]*abs(x)+coef[5]*np.maximum(0,x-.2);loss=float(np.mean((pred-y)**2))+.003*float(np.sum(abs(coef)));profile=pred.tolist()
    elif c['domain']=='control':
        ref,dist,a,b=data;y=integ=last=0.;err=[];energy=[];profile=[]
        for k,target in enumerate(ref):
            e=float(target-y);integ=np.clip(integ*(.5+.49*q[5])+e,-3,3);u=float(np.clip(q[0]*2*e+q[1]*integ+q[2]*(e-last)+q[3]*target,-.25-2*q[4],.25+2*q[4]));y=a*y+b*u+float(dist[k]);err.append((y-target)**2);energy.append(u*u);profile.extend((y,u));last=e
        loss=float(np.mean(err)+.025*np.mean(energy))
    else:
        dem,sup,cap=data;stock=cap*.3;served=[];waste=[];profile=[];w=q[:3]+.05
        for t in range(len(sup)):
            demand=dem[t];weights=w*(1+q[3]*np.maximum(0,cap-stock));weights=weights/(1+q[4]*stock);incoming=sup[t]*weights/weights.sum();available=stock+incoming;use=np.minimum(available,demand);served.append(float(np.sum((demand-use)**2)));rem=available-use;waste.append(float(np.maximum(0,rem-cap).sum()));stock=np.minimum(cap,rem)*(1-.15*q[5]);profile.extend(use.tolist());profile.extend(stock.tolist())
        loss=float(np.mean(served)+.05*np.mean(waste))
    score=-loss/(1+loss);return (score,h.digest(np.round(profile,4).tolist())) if with_behavior else score
def generic_context(c):
    I=d.ID;z=[I['BOS'],I['NONE'],I['Q:'+str(DOMAINS.index(c['domain']))],I['MODE:'+c['mode']]];z += [I['Q:'+str(old.bucket(float(x),-2,3))] for x in c['obs']];z+=[I['Q:'+str(old.bucket(c['base'],-1,0))]];z += [I['A:'+str(x)] for x in c['a']];z += [I['DONOR']]+[I['A:'+str(x)] for x in c['b']]+[I['MOTIF']]+(old.tokens(c['motif'])[:-1] if c['motif'] else [I['NONE']])+[I['CREATE']];return z

def generic_teacher(r,c,j):
    if j%3==0:return generic_program(r)
    i=r.randrange(6);return [['recenter',i,r.choice([0,3,5,9,12,15]),0]] if j%3==1 else [['substitute',i,r.randrange(16),0],['blend',r.randrange(6),0,r.randrange(16)]]
def generic_targets(c,bank):
    r=random.Random(c['seed']+71);a=np.array(c['a']);b=np.array(c['b']);base=c['base'];br=generic_score(c,c['a'],'res');rows=[];seen=set()
    for j in range(bank):
        pr=generic_teacher(r,c,j);q=apply_generic(pr,c['a'],c['b']);gd=generic_score(c,q,'dev')-base;gr=generic_score(c,q,'res')-br;k=tuple(q)
        if k in seen or gd<=1e-7 or gr<-.005:continue
        seen.add(k);v=np.array(q);rows.append({'program':pr,'v':v,'novelty':min(1.,float(min(np.mean(abs(v-a)),np.mean(abs(v-b))))/4),'utility':min(1.,gd/.08),'transfer':max(0.,min(1.,gr/.08)),'efficiency':1-(len(pr)-1)/3})
    result=[];selected=[]
    while rows and len(result)<3:
        for x in rows:
            div=min(1.,min((float(np.mean(abs(x['v']-v))) for v in selected),default=float(np.mean(abs(x['v']-a))))/4);x['reward']=sum(d.WEIGHTS[k]*x[k] for k in ('novelty','utility','transfer','efficiency'))+d.WEIGHTS['diversity']*div
        x=max(rows,key=lambda z:z['reward']);rows=[z for z in rows if z is not x];selected.append(x['v']);result.append({'tokens':old.tokens(x['program']),'reward':x['reward']})
    return {'context':c['ctx'],'targets':result,'simulations':2*bank+2}

def dcase(i,split,hist):
    domain=DOMAINS[i%4];j=i//4
    if domain=='finance':c=d.make_case(j,split,hist);c['domain']=domain;return c
    return generic_case(j,split,domain)
def d_chunk(start,count,split,hist,bank):
    x=np.full((count*3,d.CTX),d.PAD,np.int16);y=np.full_like(x,-100);w=np.zeros(count*3,np.float32);k=0;stats=collections.defaultdict(lambda:dict(contexts=0,demonstrations=0,useful=0,evaluations=0))
    for i in range(start,start+count):
        c=dcase(i,split,hist);r=d.curriculum_case(c,bank) if c['domain']=='finance' else generic_targets(c,bank);s=stats[c['domain']];s['contexts']+=1;s['demonstrations']+=len(r['targets']);s['useful']+=bool(r['targets']);s['evaluations']+=r['simulations']
        for t in r['targets']:
            ctx=r['context'];z=ctx+t['tokens'];need(len(z)-1<=d.CTX,'sequence too long');x[k,:len(z)-1]=z[:-1];y[k,len(ctx)-1:len(z)-1]=t['tokens'];w[k]=.25+.75*t['reward'];k+=1
    return dict(X=x[:k],Y=y[:k],W=w[:k]),{'rows':k,'domains':dict(stats)}
def d_bank(out,n,bank,val_n,hist):
    folder=out/'curriculum_d';spec={'version':VERSION,'n':n,'bank':bank,'val_n':val_n,'codes':codes(),'history_sha':hist.record['sha256'],'domains':DOMAINS,'seeds':SEEDS,'weights':d.WEIGHTS};specfile(folder,json.loads(json.dumps(spec)))
    def build(start,k,split):return d_chunk(start,k,split,hist,bank)
    a,ma,ha=load_bank(folder/'train',n,'train','d',DCHUNK,build);b,mb,hb=load_bank(folder/'validation',val_n,'validation','d',DCHUNK,build)
    def combine(rows):
        s=collections.defaultdict(collections.Counter)
        for r in rows:
            for k,v in r['domains'].items():s[k].update(v)
        return {k:dict(v) for k,v in s.items()}
    report={'train':combine(ma),'validation':combine(mb),'hashes':[ha,hb],'history':hist.describe(),'limitations':'Finance bounded HEPHAESTUS and options proxy. Mathematics, control and resource allocation are explicit synthetic tasks with separate domain semantics, not open-domain science. Training transfer examples are not reserve evaluation.'};atomic_json(folder/'report.json',report);need(len(a['W'])>0 and len(b['W'])>0,'empty curriculum');return a,b,report

def d_tensors(a,idx,device=None):
    y=a['Y'][idx];length=int(np.where(y!=-100,np.arange(y.shape[1])+1,0).max());need(length>0,'empty target');return torch.from_numpy(a['X'][idx,:length].astype(np.int64)).to(device=device),torch.from_numpy(y[:,:length].astype(np.int64)).to(device=device),torch.from_numpy(a['W'][idx]).to(device=device)
def train_d(out,size,n,bank,epochs,val_n,bs,save_every):
    hist=d.History();a,b,r=d_bank(out,n,bank,val_n,hist);torch.manual_seed(SEEDS['train']);net=d.Brain(size).to(accel.device());opt=torch.optim.AdamW(net.parameters(),lr=2e-4,foreach=False);s={'version':VERSION,'size':size,'n':n,'bank':bank,'epochs':epochs,'val_n':val_n,'bs':bs,'hashes':r['hashes'],'codes':codes(),'patience':3}
    def step(net,opt,idx):
        x,y,w=d_tensors(a,idx,accel.model_device(net));opt.zero_grad(set_to_none=True);loss=d.weighted_loss(net,x,y,w);loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();return float(loss.detach())
    def val(net):
        net.eval();total=den=0
        with torch.inference_mode():
            for i in range(0,len(b['W']),bs):
                x,y,w=d_tensors(b,np.arange(i,min(i+bs,len(b['W']))),accel.model_device(net));w.fill_(1);v=float(d.weighted_loss(net,x,y,w));total+=v*len(w);den+=len(w)
        return {'objective':total/den,'validation_nll':total/den,'demonstrations':den}
    def export(p,net,ep,s):accel.atomic_save(p,{'config':d.config(size),'model':net.state_dict(),'genesis_schema':VERSION,'epoch':ep,'training_spec':s})
    return train_loop(out/('daedalus_'+size),net,opt,s,epochs,bs,len(a['W']),step,val,export,save_every)

@torch.inference_mode()
def generate_generic(net,ctx,seeds):
    net.eval();I=d.ID; rng=[torch.Generator().manual_seed(s) for s in seeds];tokens=[list(ctx) for _ in seeds];prog=[[] for _ in seeds];active=list(range(len(seeds)))
    def pick(indices,allowed):
        logits=net(torch.tensor([tokens[i] for i in indices],device=accel.model_device(net)))[:,-1,allowed].cpu();out=[]
        for row,i in enumerate(indices):
            t=allowed[int(torch.multinomial(torch.softmax(logits[row]/(.85+.15*(i%4)),0),1,generator=rng[i]))];tokens[i].append(t);out.append(t)
        return out
    for k in range(4):
        if not active:break
        ids=pick(active,[I['OP:'+p] for p in GOPS]+([d.EOS] if k else []));keep=[(i,t) for i,t in zip(active,ids) if t!=d.EOS];active=[i for i,t in keep]
        for i,t in keep:prog[i].append([d.VOCAB[t][3:]])
        if not active:break
        for _ in range(3):
            for i,t in zip(active,pick(active,[I['A:'+str(j)] for j in range(16)])):prog[i][-1].append(int(d.VOCAB[t][2:]))
    return prog

def verify_export(folder,loader):
    report=json.loads((folder/'training.json').read_text());p=folder/'foundation.pt';need(sha(p)==report['foundation_sha256'],'foundation/report mismatch');return loader(p),report

def audit_wire(n):
    total=raw_bytes=unique=0;hashes=set()
    for i in range(n):
        s=snapshot(i,'benchmark');body={'author':f'ANT-{i%50:03d}','idea_id':str(i),'status':'hypothesis_unverified','snapshot':s,'hypotheses':['H1','H2'],'contraevidence':{'observed':False,'value':None},'method':[['blend',1,3,9]]};p,r=h.envelope('inform','genesis.idea.v1',body);need(h.canon(r)==h.canon(body),'wire lost meaning');total+=len(p);raw_bytes+=len(h.canon(body).encode());hashes.add(h.digest(r))
    return {'pairs':n,'roundtrip_exact':n,'distinct_packets':len(hashes),'wire_bytes':total,'json_bytes':raw_bytes,'note':'Exact deterministic typed serialization, not neural natural-language semantics or learned compression.'}

def hm_bench(out,hi,mi,n):
    bank=hm_chunk(0,n,'benchmark');hn,hr=verify_export(out/'hermes',h.load);mn,mr=verify_export(out/'meduza',m.load);mn=mn[0].to(accel.device());ho=h.load(hi);mo=m.load(mi)[0].to(accel.device());old=rank_m(mo,bank);new=rank_m(mn,bank)
    picks={'hermes_original':rank_h(ho,bank),'hermes_genesis':rank_h(hn,bank),'meduza_original':old,'meduza_genesis':new,'old_tandem':assisted(ho,bank,old),'new_tandem':assisted(hn,bank,new),'exact':bank['U'].argmax(1)}
    return {'cases':n,'family_held_out_from_genesis_training':5,'metrics':{k:choice_metrics(bank,v) for k,v in picks.items()},'wire':audit_wire(n),'weights':{'hermes_original':sha(hi),'meduza_original':sha(mi),'hermes_genesis':hr['foundation_sha256'],'meduza_genesis':mr['foundation_sha256']},'note':'Original checkpoint training may have included all six families. New evaluation uses separate seeds and held-out family for GENESIS fine-tuning.'}

def dev_trial(c,program,seed):
    if c['domain']=='finance':
        p,v=old.trial(program,c['a'],c['b'],c['dev'],seed);g=d.gain(v,c['base'],c['goal']);return dict(program=program,policy=p,delta=g,feasible=d.feasible(v),functional_key=fin.digest(np.round(d.functional_vector(p),3).tolist()),behavior_key=v['signature'])
    q=apply_generic(program,c['a'],c['b']);score,key=generic_score(c,q,'dev',True);g=score-c['base'];return dict(program=program,policy=q,delta=g,feasible=True,functional_key=h.digest(q),behavior_key=key)
def proposals(c,arm,net,budget,seed):
    r=random.Random(seed)
    if arm in ('16m','4m'):
        seeds=[seed+j for j in range(budget)]
        return accel.finance_generate(net,c['ctx'],seeds,[(.85,1.,1.15,1.3)[j%4] for j in range(budget)]) if c['domain']=='finance' else generate_generic(net,c['ctx'],seeds)
    return [(old.random_program(r) if arm=='random' else d.teacher(r,c,j)) if c['domain']=='finance' else (generic_program(r) if arm=='random' else generic_teacher(r,c,j)) for j in range(budget)]
def winner(rows):
    good=[x for x in rows if x['feasible'] and x['delta']>1e-8];return max(good,key=lambda x:x['delta']) if good else None
def heldout(c,rows):
    w=winner(rows);p=w['policy'] if w else c['a']
    if c['domain']=='finance':
        v=fin.evaluate(p,c['res']);b=fin.evaluate(c['a'],c['res']);g=d.gain(v,b,c['goal']);ok=d.feasible(v);dominant=ok and fin.dominates(v,b)
    else:g=generic_score(c,p,'res')-generic_score(c,c['a'],'res');ok=True;dominant=g>1e-8
    return {'reserve_gain':g,'reserve_feasible':ok,'reserve_improved':g>1e-8,'reserve_dominant_or_improved':dominant,'selected_dev_gain':w['delta'] if w else 0.,'selected_program':w['program'] if w else None,'functional_diversity':len({x['functional_key'] for x in rows})/len(rows),'behavior_diversity':len({x['behavior_key'] for x in rows})/len(rows),'proposals':len(rows),'trials':rows}

def cooperative_case(c,net,budget,seed):
    """Matched 2-agent protocol: first researcher contributes a tested donor to second.
    Same first proposals and second RNG, same development data and budget. Neither arm sees reserve.
    Does NOT imply private neural learning or that codec itself creates intelligence.
    """
    n=budget//2;n2=budget-n;first=[dev_trial(c,pr,seed+j) for j,pr in enumerate(proposals(c,'16m',net,n,seed))];w=winner(first);peer=copy.copy(c);bytes_=0;shared=False
    if w:
        body={'source':'ANT-A','recipient':'ANT-B','status':'development_evaluated_not_reserved','donor':w['policy'],'program':w['program'],'development_gain':w['delta']};packet,back=h.envelope('inform','genesis.donor.v1',body);need(h.canon(back)==h.canon(body),'donor roundtrip');peer['b']=back['donor'];peer['motif']=back['program'];bytes_=len(packet);shared=True
        peer['ctx']=d.context(c['goal'],c['mode'],c['a'],peer['b'],c['base'],peer['motif']) if c['domain']=='finance' else generic_context(peer)
    # All proposals and development evaluations are fixed before the reserve is opened.
    isolated=first+[dev_trial(c,p,seed+1000+j) for j,p in enumerate(proposals(c,'16m',net,n2,seed+1000))]
    coop=first+[dev_trial(peer,p,seed+1000+j) for j,p in enumerate(proposals(peer,'16m',net,n2,seed+1000))] if shared else isolated
    return {'isolated':heldout(c,isolated),'shared':heldout(c,coop),'donor_sent':shared,'wire_bytes':bytes_}

def d_bench(out,cases,budget):
    hist=d.History();nets={};hashes={};settings={}
    for size in ('4m','16m'):
        (net,obj),r=verify_export(out/('daedalus_'+size),lambda p:d.load_model(p,size));need(obj['genesis_schema']==VERSION,'not genesis weights');nets[size]=net.to(accel.device());hashes[size]=r['foundation_sha256'];settings[size]=r['settings']
    need(settings['4m']['hashes']==settings['16m']['hashes'] and all(settings['4m'][k]==settings['16m'][k] for k in ('n','bank','epochs','val_n','bs')),'controls use different curriculum or maximum budget')
    arms=['random','heuristic','4m','16m'];records=[];coop=[]
    for i in range(cases):
        c=dcase(i,'benchmark',hist);seed=seed_for(i,'benchmark')+14000;dev={}
        for arm in arms:
            pr=proposals(c,arm,nets.get(arm),budget,seed);dev[arm]=[dev_trial(c,x,seed+j) for j,x in enumerate(pr)]
        for arm in arms:records.append({'case':i,'domain':c['domain'],'arm':arm,**heldout(c,dev[arm])})
        coop.append({'case':i,'domain':c['domain'],**cooperative_case(c,nets['16m'],budget,seed+5000)})
        if (i+1)%4==0 or i+1==cases:print('BENCH DAEDALUS',i+1,cases,flush=True)
    def agg(rows):return {'cases':len(rows),'mean_reserve_gain':statistics.mean(x['reserve_gain'] for x in rows),'improved':sum(x['reserve_improved'] for x in rows),'feasible':sum(x['reserve_feasible'] for x in rows),'functional_diversity':statistics.mean(x['functional_diversity'] for x in rows),'behavior_diversity':statistics.mean(x['behavior_diversity'] for x in rows)}
    strata={domain:{arm:agg([r for r in records if r['domain']==domain and r['arm']==arm]) for arm in arms} for domain in DOMAINS}
    pairs={}
    for domain in DOMAINS:
        subset=[x for x in coop if x['domain']==domain];pairs[domain]={'cases':len(subset),'donors_sent':sum(x['donor_sent'] for x in subset),'isolated':agg([x['isolated'] for x in subset]),'shared':agg([x['shared'] for x in subset]),'mean_paired_gain':statistics.mean(x['shared']['reserve_gain']-x['isolated']['reserve_gain'] for x in subset)}
    summary={'cases':cases,'candidate_budget_per_arm':budget,'foundation_hashes':hashes,'by_domain':strata,'cooperative_donor_ablation':pairs,'limitations':['Synthetic nonfinancial tasks use bounded six-parameter controls, not autonomous general invention.','Financial historical reserve 2024-25 reused and options proxies; not a new independent financial test.','Cooperation test is two sequential proposals through typed communication; no shared optimizer, joint gradient training, private plasticity or inheritance.','Early stopping can lead to different executed epoch counts; same curriculum and maximum budget.','Report is exploratory and must not auto-release live.']}
    atomic_json(out/'benchmark_d_trials.json',records);atomic_json(out/'benchmark_cooperation_trials.json',coop);return summary

def bench(out,hi,mi,hm_cases,cases,budget):
    r={'status':'completed','hermes_meduza':hm_bench(out,hi,mi,hm_cases),'daedalus':d_bench(out,cases,budget),'live_allowed':False,'integration_status':'foundation experiment only; review before any pilot'};atomic_json(out/'benchmark.json',r);return r

def check_paths(p):
    from metis_storage import confined,require_mount,PROJECT
    require_mount(10);need(Path(p).resolve()==Path(p),'redirected path');return confined(p,10)

def main():
    from metis_storage import PROJECT
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['info','hermes','meduza','daedalus','bench','export']);p.add_argument('--experiment',default='full');p.add_argument('--hm-contexts',type=int,default=250000);p.add_argument('--hm-val',type=int,default=2048);p.add_argument('--d-contexts',type=int,default=131072);p.add_argument('--d-val',type=int,default=2048);p.add_argument('--bank',type=int,default=12);p.add_argument('--epochs',type=int);p.add_argument('--size',choices=['16m','4m'],default='16m');p.add_argument('--threads',type=int,default=4);p.add_argument('--batch',type=int);p.add_argument('--save-every',type=int,default=100);p.add_argument('--hm-cases',type=int,default=4096);p.add_argument('--cases',type=int,default=96);p.add_argument('--budget',type=int,default=8);a=p.parse_args()
    need(a.experiment.isascii() and a.experiment.replace('-','').replace('_','').isalnum() and len(a.experiment)<=40,'experiment name');need(16<=a.hm_contexts<=250000 and 16<=a.hm_val<=4096 and 16<=a.d_contexts<=131072 and 16<=a.d_val<=4096 and 4<=a.bank<=24 and 1<=a.threads<=8 and 1<=a.save_every<=1000 and 16<=a.hm_cases<=8192 and 8<=a.cases<=512 and a.cases%4==0 and 4<=a.budget<=16,'configuration bounds');torch.set_num_threads(a.threads)
    out=check_paths(PROJECT/'treinamento/genesis'/a.experiment);out.mkdir(parents=True,exist_ok=True)
    hi=check_paths(PROJECT/'weights/hermes.pt');mi=check_paths(PROJECT.parent/'R8-MEDUZA/treinamento/full/foundation_meduza.pt')
    if a.mode=='info':r={'hermes':sum(x.numel() for x in h.Net().parameters()),'meduza':m.Meduza().count(),'daedalus_16m':d.Brain('16m').count(),'daedalus_4m':d.Brain('4m').count(),'foundations':{'hermes':sha(hi),'meduza':sha(mi)},'live_allowed':False}
    elif a.mode in ('hermes','meduza','daedalus'):
        epochs=a.epochs or {'hermes':30,'meduza':20,'daedalus':15}[a.mode];bs=a.batch or {'hermes':512,'meduza':16,'daedalus':8}[a.mode];need(1<=epochs<=30 and 2<=bs<=({'hermes':2048,'meduza':64,'daedalus':16}[a.mode]),'epochs/batch')
        r=train_d(out,a.size,a.d_contexts,a.bank,epochs,a.d_val,bs,a.save_every) if a.mode=='daedalus' else train_hm(out,a.mode,hi if a.mode=='hermes' else mi,a.hm_contexts,epochs,a.hm_val,bs,a.save_every)
    elif a.mode=='bench':r=bench(out,hi,mi,a.hm_cases,a.cases,a.budget)
    else:
        files=['curriculum_hm/report.json','curriculum_hm/spec.json','curriculum_d/report.json','curriculum_d/spec.json','hermes/training.json','meduza/training.json','daedalus_16m/training.json','daedalus_4m/training.json','benchmark.json','benchmark_d_trials.json','benchmark_cooperation_trials.json','joint/curriculum/report.json','joint/curriculum/spec.json','joint/hermes/training.json','joint/meduza/training.json','joint/daedalus_16m/training.json','joint/benchmark.json','joint/benchmark_trials.json','joint/retention_trials.json'];files+=['hermes/runtime_backends.jsonl','meduza/runtime_backends.jsonl','daedalus_16m/runtime_backends.jsonl','daedalus_4m/runtime_backends.jsonl','joint/hermes/runtime_backends.jsonl','joint/meduza/runtime_backends.jsonl','joint/daedalus_16m/runtime_backends.jsonl'];existing=[out/x for x in files if (out/x).is_file()];need(bool(existing),'no reports');dst=check_paths(out.parent/f'genesis_{a.experiment}_{time.strftime("%Y%m%d-%H%M%S")}.zip')
        with zipfile.ZipFile(dst,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            for x in existing:z.write(check_paths(x),str(x.relative_to(out)))
            for name in ('R10_SHA256SUMS','DAEDALUS16_SHA256SUMS','GENESIS_SHA256SUMS','GENESIS_CUDA_SHA256SUMS'):z.write(check_paths(PROJECT/name),name)
        print('ENVIE:',dst,flush=True);return
    print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),flush=True)
if __name__=='__main__':main()
