"""METIS G2: features from observations, grouped choices and bounded typed exercises.
No labels from independent probes enter the features. Legacy models stay unchanged.
"""
from __future__ import annotations
import itertools, math, json, random
import numpy as np
import torch
from metis_heads import q_features, instrument_features, encode_body, question_scores
from metis_curriculum import problem as old_problem, random_program

VERSION='metis-r109-g2/1'
FIELDS=('trend','momentum20','funding')
KINDS=('vector','matrix','derivative','integral','grid')
NEW_OOD=('damped_wave','two_thresholds','radial_shell','soft_reciprocal','smooth_gate')

# Canonicalise the column labels without changing semantic information. For the
# native 3-class interface this is exact. For up to 6 classes use all permutations
# only when there are unresolved equal marginal counts; still exact.
def canonical_joint(rows):
    a=np.asarray(rows,dtype=np.float64)
    if not np.isfinite(a).all() or (a<0).any() or not np.equal(a,np.floor(a)).all():raise ValueError("joint counts")
    a=a.astype(np.int64)
    if a.ndim!=2 or not 1<=a.shape[1]<=6:raise ValueError('joint dimensions')
    groups={}
    for j,t in enumerate(a.sum(0)):groups.setdefault(int(t),[]).append(j)
    blocks=[]
    for t in sorted(groups,reverse=True):
        options={tuple(tuple(a[:,j]) for j in p):p for p in itertools.permutations(groups[t])};blocks.append(list(options.values()))
    return [list(r) for r in min(tuple(sorted((tuple(map(int,row[list(p)])) for row in a),reverse=True)) for parts in itertools.product(*blocks) for p in (sum(parts,()),))]

def q_input(rows,cost,budget):
    return q_features(canonical_joint(rows),cost,budget)

def q_group(r,n,ood=False):
    # Priors and choices shared; never leak the answer in candidate features.
    k=int(r.integers(2,7)) if r.random()<.55 else int(r.integers(7,65));g=3 if k<=6 else int(r.integers(2,7));o=min(8,k);budget=int(r.integers(1,6))
    classes=r.choice(g,k,p=r.dirichlet(np.full(g,.55 if ood else 1.3)));latent=r.integers(0,o,k);rows=[]
    for j in range(n):
        cost=int(r.integers(1,min(budget,3)+1));mode=int(r.integers(0,6));noise=float(r.uniform(.02,.96))
        if mode==0:obs=np.zeros(k,int)
        elif mode==1:obs=latent
        elif ood and mode==2:obs=(classes*classes+latent)%o
        elif ood and mode==3:obs=np.where(latent%3==0,classes,(classes+latent)//2)%o
        elif ood and mode==4:obs=(classes//2+latent*(latent>o//2))%o
        elif mode==2:obs=classes%o
        elif mode==3:obs=np.where(r.random(k)<noise,classes,latent)%o
        elif mode==4:obs=(classes//2+latent%2)%o
        else:obs=(classes+latent*(r.random(k)<noise))%o
        a=np.zeros((o,g),int);np.add.at(a,(obs,classes),1);a=a[a.sum(1)>0];a=a[:,r.permutation(g)];raw=sorted(a.tolist(),reverse=True)
        x,z,y=q_input(raw,cost,budget);_,old,_=q_features(raw,cost,budget);rows.append((x,z,old,y,0))
    return rows

def problem(r,ood=False):
    if not ood:return old_problem(r,int(r.integers(7)),bool(r.random()<.35))
    f=str(r.choice(NEW_OOD));a=r.uniform(.4,1.8,5);n=int(r.choice([24,32,40,48,64]));noise=float(r.choice([0,.02,.10,.30]));shift=float(r.uniform(.3,1))
    def sample(n,w,center):
        x=r.uniform(-w,w,(n,3))+center;u,v,z=x.T;linear=a[0]*u+a[1]*v-a[2]*z
        term={'damped_wave':np.sin(2*u+v)/(1+z*z),'two_thresholds':np.maximum(u-v-.2,0)-np.maximum(v-z+.1,0),'radial_shell':np.exp(-2*(np.sqrt(u*u+v*v)-1)**2),'soft_reciprocal':(u-z)/(1+np.abs(v+u)),'smooth_gate':np.tanh(3*z)*np.sin(u-v)}[f]
        return x,linear+a[3]*term+r.normal(0,noise,n)
    x,y=sample(n,1.6,0);return x,y,[sample(32,1.6,0),sample(32,2.1,.2*shift),sample(32,2.6,.5*shift)],dict(shift=shift,noise=0.,budget=float(r.uniform(.2,1))),f

def typed(r,kind=None):
    return {'kind':kind or str(r.choice(KINDS)),'a':int(r.integers(0,3)),'b':int(r.integers(0,3)),'k':int(r.integers(0,16))}

def validate_typed(p):
    if set(p)!={'kind','a','b','k'} or p['kind'] not in KINDS or any(type(p[z]) is not int for z in ('a','b','k')) or not 0<=p['a']<=2 or not 0<=p['b']<=2 or not 0<=p['k']<=15:raise ValueError('typed instrument')
    return p

def graph(p):
    from r109_modular import Builder
    validate_typed(p);b=Builder();n=b.node;c=lambda v:n('const',float(v));u=n('feature',FIELDS[p['a']]);v=n('feature',FIELDS[p['b']]);t=(p['k']-7)/5
    if p['kind']=='vector':root=n('dot',n('vec',u,v),n('vec',v,n('rmul',c(t),u)))
    elif p['kind']=='matrix':root=n('get',n('matvec',n('mat',n('vec',u,c(t)),n('vec',c(1),v)),n('vec',v,u)),c(0))
    else:root=n('rsin',n('radd',n('rmul',c(1+p['k']%4),u),n('rmul',c(t),v)))
    return b.finish(root)

def column(p,x):
    # Vectorised exact raw-VM algebra and the same central difference/trapezoid
    # algorithm as r109_science (tested against the original VM). No arbitrary code.
    validate_typed(p);u=x[:,p['a']];v=x[:,p['b']];t=(p['k']-7)/5;f=1+p['k']%4
    if p['kind']=='vector':return u*v+t*u*v
    if p['kind']=='matrix':return u*v+t*u
    if p['kind']=='grid':return np.sin(f*u+t*v)
    def at(z):return np.sin(f*z+t*(z if p['a']==p['b'] else v))
    if p['kind']=='derivative':return (at(u+.0005)-at(u-.0005))/.001
    # variable interval [u-0.5,u+0.5] within domain [-10,10]
    return sum((.5 if i in (0,16) else 1)*at(u-.5+i/16) for i in range(17))/16

def fit_predict(p,x,y,probe):
    from athena_hephaestus import math_tool
    if isinstance(p,list):return math_tool(p,x,y,probe)
    validate_typed(p)
    X=np.column_stack((np.ones(len(x)),x,column(p,x)));Z=np.column_stack((np.ones(len(probe)),probe,column(p,probe)))
    def fit(A,b,lam):
        reg=np.eye(A.shape[1])*lam;reg[0,0]=0.;return np.linalg.lstsq(A.T@A+reg,A.T@b,rcond=1e-10)[0]
    lam=.001
    if p['kind']=='grid':
        # Candidate optimisation: choose regularisation on internal validation only.
        k=max(8,len(x)*2//3);lam=min((1e-5,.001,.01,.1,1.),key=lambda l:float(np.mean((X[k:]@fit(X[:k],y[:k],l)-y[k:])**2)))
    return Z@fit(X,y,lam)

def mse(a,b):return float(np.mean((a-b)**2))

def context_and_folds(x,y,ctx):
    from athena_hephaestus import math_baseline,strong_math_baseline
    # Fixed partitions of observed samples. No future/external outcome access.
    folds=[];losses=[[],[]]
    for ids in np.array_split(np.arange(len(x)),3):
        train=np.setdiff1d(np.arange(len(x)),ids);lx,ly=x[train],y[train];vx,vy=x[ids],y[ids]
        if len(train)<8:raise ValueError('insufficient observations')
        ls=[mse(fn(lx,ly,vx),vy) for fn in (math_baseline,strong_math_baseline)]
        for j in range(2):losses[j].append(ls[j])
        folds.append((lx,ly,vx,vy,ls))
    quad=bool(np.mean(losses[1])<np.mean(losses[0]));ref=strong_math_baseline if quad else math_baseline
    return dict(ctx,baseline_quadratic=quad,noise=float(np.clip(np.sqrt(np.mean(losses[int(quad)]))/max(.01,np.std(y)),0,1))),folds,ref

def tool_input(x,y,p,ctx,folds=None):
    if folds is None:ctx,folds,_=context_and_folds(x,y,ctx)
    typedp=isinstance(p,dict)
    # Keep 114 legacy slots for ordinary HEPHAESTUS. Typed candidates get a
    # reserved kind encoding; never masquerade as a legacy program.
    a,z,op=instrument_features(x,y,[] if typedp else p,ctx);old=z.copy();old_kind=op
    if typedp:
        validate_typed(p);z[39:114]=0;z[39+KINDS.index(p['kind'])]=1.;z[48:53]=[2.,(KINDS.index(p['kind'])+1)/5,p['a']/2,p['b']/2,p['k']/15];z[108]=0;op=9+KINDS.index(p['kind'])
    if not p:return a,z,old,op
    gains=[];raw=[];lin=[]
    for lx,ly,vx,vy,ls in folds:
        base=ls[int(ctx['baseline_quadratic'])];floor=max(1e-8,1e-4*np.var(vy));err=mse(fit_predict(p,lx,ly,vx),vy)
        gains.append(float(np.clip((base-err)/max(base,floor),-1,1)));raw.append(float(np.clip(np.sqrt(err)/max(.01,np.std(vy)),0,4))/4);lin.append(float(np.clip((ls[0]-err)/max(ls[0],floor),-1,1)))
    z[114:128]=[np.mean(gains),min(gains),max(gains),np.std(gains),np.mean(np.array(gains)>0),*gains,np.mean(raw),max(raw),np.mean(lin),min(lin),float(typedp),float(ctx['baseline_quadratic'])]
    if not np.isfinite(z).all():raise ValueError('nonfinite observed features')
    return a,z,old,op

def observed_proposals(x,y,n=3):
    """Propose nonlinear primitives by their residual association on observations.
    The proposal heuristic has no access to probe labels. Preserve random alternatives.
    """
    from athena_hephaestus import basis
    X=np.column_stack((np.ones(len(x)),x));pinv=np.linalg.pinv(X,rcond=1e-10);res=y-X@(pinv@y);out=[]
    templates=[[["square",a,0,0]] for a in range(1,4)]
    templates += [[["cross",a,b,0]] for a in range(1,4) for b in range(a+1,4)]
    templates += [[[op,a,b,k]] for op in ("hinge","absolute","tanh","sin") for a in range(1,4) for b in ([0] if op=="sin" else [j for j in range(1,4) if j!=a]) for k in (3,7,11)]
    for p in templates:
        z=basis(p,x)[0][:,-1];z=z-X@(pinv@z);den=float(np.linalg.norm(z)*np.linalg.norm(res));score=abs(float(z@res))/den if den>1e-10 else 0.;out.append((score,p))
    return [p for _,p in sorted(out,key=lambda v:(-v[0],json.dumps(v[1])))[:n]]

def proposals(r,n,allow_typed=True):
    # Deliberately include plausible and close-but-wrong methods without giving
    # the latent family or independent probe labels to the proposal generator.
    pool=[];seen=set()
    while len(pool)<n:
        if allow_typed and r.random()<.30:p=typed(r)
        elif r.random()<.65:
            op=str(r.choice(('square','cross','absolute','hinge','sin','tanh','ridge','robust','scale')));p=[[op,int(r.integers(1,4)),int(r.integers(1,4)),int(r.integers(0,16))]]
            if r.random()<.35:p+=random_program(r,4,[])[:2]
        else:p=random_program(r,4,[])
        k=json.dumps(p,sort_keys=True)
        if k not in seen:seen.add(k);pool.append(p)
    return pool

def tool_group(r,n,ood=False,training=False,allow_typed=True):
    x,y,probes,ctx,f=problem(r,ood);ctx,folds,ref=context_and_folds(x,y,ctx)
    # Select from a proposal pool by observed CV, not by probe ground truth.
    pool=proposals(r,n+4 if training else n-1,allow_typed)
    # Keep typed and randomly generated candidates; observational proposals are
    # generated identically in development and evaluation.
    obs=observed_proposals(x,y,2)
    if training:pool[:2]=obs
    else:pool[:1]=obs[:1]
    if allow_typed and not any(isinstance(p,dict) for p in pool):pool[-1]=typed(r)
    unique={json.dumps(p,sort_keys=True):p for p in pool};want=n+4 if training else n-1
    while len(unique)<want:
        p=proposals(r,1,allow_typed)[0];unique.setdefault(json.dumps(p,sort_keys=True),p)
    pool=list(unique.values())
    encoded=[tool_input(x,y,p,ctx,folds) for p in pool]
    if training:
        order=sorted(range(len(pool)),key=lambda j:encoded[j][1][114],reverse=True);chosen=[order[0],order[-1]];rest=[j for j in order[1:-1]];r.shuffle(rest);chosen+=rest[:n-3]
    else:chosen=list(range(n-1))
    ps=[[]]+[pool[j] for j in chosen];r.shuffle(ps);out=[]
    for p in ps:
        a,z,old,op=tool_input(x,y,p,ctx,folds)
        if not p:gains=np.zeros(len(probes))
        else:
            vals=[]
            for px,py in probes:
                base=mse(ref(x,y,px),py);err=mse(fit_predict(p,x,y,px),py);vals.append(float(np.clip((base-err)/max(base,1e-8,1e-4*np.var(py)),-1,1)))
            gains=np.asarray(vals)
        out.append((a,z,old,np.array([gains.mean(),(gains<-.002).mean()],np.float32),op))
    return out,f

# Exploration policy: uniform branch independent of predictions; no neural veto
# in voluntarily chosen experiments. Exploit by predicted gain, not gain-risk.
def select_program(scores,prng,exploration=.30):
    scores=np.asarray(scores,dtype=float)
    if scores.ndim!=1 or not 1<=len(scores)<=16 or not np.isfinite(scores).all() or not .20<=exploration<=1:raise ValueError('exploration policy')
    if prng.random()<exploration:return prng.randrange(len(scores)),'free_exploration'
    # Even all-negative predictions cannot suppress a chosen experiment.
    return int(scores.argmax()),'neural_rank'

def grouped_loss(head,h,z,y,kind):
    # Input shape [G,C,D]. Pairwise utility comparisons within the same problem.
    from metis_heads import loss_for
    n,c=h.shape[:2];hp=h.flatten(0,1);zp=z.flatten(0,1);yp=y.flatten(0,1);p=head(hp,zp).reshape(n,c,3)
    base=loss_for(head,hp,zp,yp,kind)
    if kind=='q':target=y[:,:,0]+.35*y[:,:,1]-.5*z[:,:,48];pred=p[:,:,0]+.35*p[:,:,1]-.5*z[:,:,48]
    else:
        target=y[:,:,0];pred=torch.where(z[:,:,108]>.5,torch.zeros_like(p[:,:,0]),p[:,:,0])
        # Positive and negative cases both matter. Bounded reweighting, not false labels.
        weight=torch.where(target>.002,2.,1.);base=base+.5*(weight*torch.nn.functional.smooth_l1_loss(p[:,:,0],target,reduction='none',beta=.1)).mean()
    t=target[:,:,None]-target[:,None,:];d=pred[:,:,None]-pred[:,None,:];mask=t.abs()>.005
    rank=(torch.nn.functional.softplus(-t.sign()*d*8)*t.abs())[mask].mean() if mask.any() else base*0
    return base+.5*rank
