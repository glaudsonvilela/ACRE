"""Procedural curriculum with disjoint case seeds and explicit OOD mechanisms.
Each example is a scored candidate, not a full scientific investigation.
No market holdout, LLM, network access, or R8 weight changes.
"""
from __future__ import annotations
import collections, json, math, os, hashlib, shutil
from pathlib import Path
import numpy as np
from metis_heads import q_features,instrument_features

CATEGORIES=('matematica_aplicada','estatistica_inferencia','ganho_informacao','selecao_instrumentos','composicao_logistikos','contraprovas_abstencao','transferencia')
FULL=(100000,100000,100000,100000,100000,50000,50000)
QCAT={1,2,5};SEEDS={'train':1097101,'validation':1097201,'test_id':1097301,'test_ood':1097401}
SCHEMA='metis-r109-curriculum/1'
EVIDENCE=Path(__file__).resolve().parent/'evidence'

def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def dump(p,v):
    p=Path(p);t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n');os.replace(t,p)

def question_group(r,n,cat,ood=False):
    native=r.random()<.70 if not ood else r.random()<.40
    k=int(r.integers(2,7)) if native else int(r.integers(7,65));g=3 if native else int(r.integers(2,7));o=min(6,k) if native else 8
    classes=r.choice(g,k,p=r.dirichlet(np.full(g,.7 if cat==1 else 1.4)))
    budget=int(r.integers(1,6));costs=r.integers(1,min(budget,3)+1,n);latent=r.integers(0,o,k);rows=[];out=[]
    for j,cost in enumerate(costs):
        # Same goal prior for every candidate. Multiple mechanisms, including nuisance and costly redundant questions.
        mode=int(r.integers(0,7));noise=float(r.uniform(.02,.95))
        if cat==5 and r.random()<.75:mode=int(r.choice([0,1,2]));noise=.9
        if ood:
            if mode==0:observed=np.zeros(k,dtype=int)
            elif mode==1:observed=(latent**2+int(r.integers(0,o)))%o
            elif mode==2:observed=(classes*latent+latent**2)%o
            else:observed=(classes//2+latent*(r.random(k)<noise))%o
        else:
            if mode==0:observed=np.zeros(k,dtype=int)
            elif mode==1:observed=latent
            elif mode==2:observed=r.integers(0,o,k)
            elif mode==3:observed=classes%o
            elif mode==4:observed=np.where(r.random(k)<noise,latent,classes)%o
            elif mode==5:observed=(classes//2)%o
            else:observed=(classes+latent%2)%o
        a=np.zeros((o,g),int);np.add.at(a,(observed,classes),1);a=a[a.sum(1)>0];rs=sorted(a.tolist(),reverse=True)
        x,z,y=q_features(rs,int(cost),budget);out.append((x,z,y,-1));rows.append(dict(experiment=j,cost=int(cost),rows=rs))
    snap=dict(domain=int(r.integers(0,7)),budget=budget,candidates=rows) if native and n<=6 else None
    return out,snap,'native_joint' if native else 'extended_joint'

FAMILIES=('linear','interaction','threshold','curvature','oscillation','mixed','tanh','robust','heteroscedastic','composite')
OOD=('rational','localized_peak','periodic_product','piecewise_switch','saturation_interaction')

def problem(r,cat,ood):
    f=str(r.choice(OOD if ood else FAMILIES));a=r.uniform(.4,1.8,5);n=int(r.choice([24,32,40,48,64]));noise=float(r.choice([0,.01,.05,.10,.20,.35]));shift=float(r.uniform(.35,1)) if cat==6 or ood else float(r.uniform(0,.3));
    def response(x):
        u,v,z=x.T;linear=a[0]*u+a[1]*v-a[2]*z
        term={'linear':lambda:0,'interaction':lambda:a[3]*u*v,'threshold':lambda:a[3]*np.maximum(u-v-.2,0),'curvature':lambda:a[3]*u*u-a[4]*z*z,'oscillation':lambda:a[3]*np.sin(2*u+.3),'mixed':lambda:a[3]*np.abs(u+v)+a[4]*v*z+.4*np.sin(z),'tanh':lambda:a[3]*np.tanh(u-v),'robust':lambda:a[3]*np.maximum(v-z+.1,0),'heteroscedastic':lambda:a[3]*u*v,'composite':lambda:a[3]*np.tanh(u*v)+a[4]*np.maximum(v-z,.0),'rational':lambda:a[3]*u/(1+v*v),'localized_peak':lambda:a[3]*np.exp(-2*(u-v)**2),'periodic_product':lambda:a[3]*np.sin(u*z)*np.cos(v),'piecewise_switch':lambda:np.where(v>0,a[3]*u*z,a[4]*np.abs(u-z)),'saturation_interaction':lambda:a[3]*np.tanh(u*v*z)}[f]()
        return linear+term
    def sample(n,width,center=0):
        x=r.uniform(-width,width,(n,3))+center;y=response(x)+r.normal(0,noise*(1+np.abs(x[:,0]) if f=='heteroscedastic' else 1),n)
        if f=='robust':y+=r.choice([0.,-4.,4.],n,p=[.90,.05,.05])
        return x,y
    x,y=sample(n,1.6);probes=[sample(32,1.6),sample(32,1.8+.4*shift),sample(32,1.8+.8*shift,shift*.4)];return x,y,probes,dict(shift=shift,noise=0.,budget=float(r.uniform(.2,1))),f

def random_program(r,cat,history):
    from athena_hephaestus import MATH_OPS
    if history and r.random()<.10:return history[int(r.integers(len(history)))]
    # Include identifiable single primitives and multi-step compositions; never force the answer.
    if cat!=4 and r.random()<.55:
        op=str(r.choice(MATH_OPS));return [[op,int(r.integers(1,4)),int(r.integers(1,4)),int(r.integers(0,16))]]
    size=int(r.integers(2,9 if cat==4 else 5));out=[];cols=4
    for _ in range(size):
        op=str(r.choice(MATH_OPS));out.append([op,int(r.integers(min(cols,16))),int(r.integers(min(cols,16))),int(r.integers(16))]);cols+=op not in ('ridge','robust')
    return out

def tool_group(r,n,cat,ood=False,history=()):
    from athena_hephaestus import math_tool,math_baseline,strong_math_baseline
    x,y,probes,ctx,f=problem(r,cat,ood)
    # Reference family is selected using fitting data only, not the probe targets.
    n0=max(12,int(len(x)*.7));lx,ly=x[:n0],y[:n0];vx,vy=x[n0:],y[n0:]
    mse=lambda a,b:float(np.mean((a-b)**2))
    ctx['baseline_quadratic']=mse(strong_math_baseline(lx,ly,vx),vy)<mse(math_baseline(lx,ly,vx),vy)
    # Estimate residual uncertainty from observed data; never give the hidden generative noise parameter.
    ctx['noise']=float(np.clip(np.sqrt(min(mse(strong_math_baseline(lx,ly,vx),vy),mse(math_baseline(lx,ly,vx),vy)))/max(.01,np.std(vy)),0,1))
    ref=strong_math_baseline if ctx['baseline_quadratic'] else math_baseline
    base=np.array([mse(ref(x,y,p),a) for p,a in probes]);den=np.maximum(base,[max(1e-8,.0001*np.var(a)) for _,a in probes]);
    programs=[];seen=set()
    for j in range(n):
        # Identity is handled explicitly as the executable reference with utility 0.
        if j==0:program=[]
        else:
            for _ in range(100):
                program=random_program(r,cat,history);key=json.dumps(program,separators=(',',':'))
                if key not in seen:seen.add(key);break
            else:raise RuntimeError('program generation collision')
        programs.append(program)
    r.shuffle(programs);out=[]
    for program in programs:
        a,z,op=instrument_features(x,y,program,ctx)
        if not program:gain=np.zeros(len(probes))
        else:
            try:err=np.array([mse(math_tool(program,x,y,p),t) for p,t in probes]);gain=np.clip((base-err)/den,-1,1)
            except (ValueError,OverflowError,np.linalg.LinAlgError,FloatingPointError):gain=np.full(len(probes),-1.)
        if not np.isfinite(gain).all():raise FloatingPointError('nonfinite instrument outcome')
        out.append((a,z,np.array([gain.mean(),(gain<-.002).mean()],np.float32),op))
    return out,None,f

def history_questions(limit=None):
    import meduza
    seen=set();out=[];source=0
    for line in (EVIDENCE/'meduza_dev.jsonl').read_text().splitlines():
        s=json.loads(line)['snapshot'];meduza.validate(s);source+=1;k=meduza.digest(s)
        if k in seen:continue
        seen.add(k);out.append(s)
    return out if limit is None else out[:limit],source

def history_programs():
    from athena_hephaestus import validate_program
    rows=json.loads((EVIDENCE/'dev171.json').read_text());return [validate_program(x['program'],'math') for x in rows if x.get('split')=='development']

def group_sizes(n,r):
    while n:
        k=min(n,int(r.integers(2,7)))
        if n-k==1 and k>2:k-=1
        elif n-k==1:k=min(n,k+1)
        yield k;n-=k

def create_split(root,name,counts,small=False):
    root=Path(root);folder=root/name;meta=folder/'manifest.json';hist,source=history_questions(12 if small else None) if name=='train' else ([],0)
    n=sum(counts)+sum(len(s['candidates']) for s in hist);settings={'schema':SCHEMA,'split':name,'counts':list(counts),'seed':SEEDS[name],'history_limit':12 if small else None,'historical_source_rows':source,'historical_snapshots':len(hist),'rows':n,'history_files':{x:digest(EVIDENCE/x) for x in ('meduza_dev.jsonl','dev171.json')}}
    if folder.exists():
        verify_split(folder,settings);return folder
    work=root/(name+'.building');root.mkdir(parents=True,exist_ok=True)
    if work.exists():raise RuntimeError(f'Incomplete split at {work}. Preserve/rename it before restarting generation.')
    work.mkdir();
    def mmap(name,shape,dtype):return np.lib.format.open_memmap(work/(name+'.npy'),mode='w+',dtype=dtype,shape=shape)
    X=mmap('legacy',(n,160),'float32');Z=mmap('features',(n,128),'float32');Y=mmap('labels',(n,2),'float32');K=mmap('category',(n,),'int8');O=mmap('op',(n,),'int8');offsets=[0];families=collections.Counter();at=0;hist_program=history_programs() if name=='train' else []
    def store(rows,category,snap,family,writer):
        nonlocal at
        begin=at
        for a,z,y,op in rows:
            X[at]=a;Z[at]=0;Z[at,:len(z)]=z;Y[at]=y;K[at]=category;O[at]=op;at+=1
        if not (np.isfinite(X[begin:at]).all() and np.isfinite(Z[begin:at]).all() and np.isfinite(Y[begin:at]).all()):raise ValueError('nonfinite dataset')
        offsets.append(at);families[family]+=1
        if snap is not None and name!='train':writer.write(json.dumps({'group':len(offsets)-2,'snapshot':snap},separators=(',',':'))+'\n')
    with (work/'native_snapshots.jsonl').open('w') as writer:
        for cat,total in enumerate(counts):
            r=np.random.default_rng(SEEDS[name]+cat*100003);done=0
            for k in group_sizes(total,r):
                rows,snap,f=question_group(r,k,cat,name=='test_ood') if cat in QCAT else tool_group(r,k,cat,name=='test_ood',hist_program)
                store(rows,cat,snap,f,writer);done+=k
                if done//10000!=(done-k)//10000:print(f'DATA {name} {CATEGORIES[cat]} {done}/{total}',flush=True)
            print(f'DATA {name} {CATEGORIES[cat]} {done}/{total} OK',flush=True)
        for s in hist:
            rows=[(*q_features(c['rows'],c['cost'],s['budget']),-1) for c in s['candidates']];store(rows,5,None,'R108_development',writer)
    assert at==n;np.save(work/'offsets.npy',np.array(offsets,np.int64),allow_pickle=False)
    for a in (X,Z,Y,K,O):a.flush()
    files={p.name:digest(p) for p in sorted(work.iterdir()) if p.is_file()};dump(work/'manifest.json',{'settings':settings,'groups':len(offsets)-1,'families':dict(families),'sha256':files});work.rename(folder);return folder

def verify_split(folder,settings=None):
    m=json.loads((Path(folder)/'manifest.json').read_text())
    if settings is not None and m['settings']!=settings:raise RuntimeError('dataset settings mismatch: '+str(folder))
    for k,h in m['sha256'].items():
        if digest(Path(folder)/k)!=h:raise RuntimeError('dataset hash mismatch: '+k)
    return m
