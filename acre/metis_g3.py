"""G3 structural evidence, training-only features and exploratory selection.
No access to probe labels in features. No changes to the live motor."""
from __future__ import annotations
import math, hashlib, json
from collections import deque
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import metis_generalization as g2
from metis_heads import LATENT

VERSION="metis-r109-g3/1"
G=6
EXTRA=32
DIM=128+EXTRA
TRAIN_FAMILIES=("linear","product","hinge","curvature","oscillation","mixed","tanh","rational","radial","gated","chirp_train")
VALID_FAMILIES=("double_hinge","scaled_rational","smooth_plateau")
OOD_FAMILIES=("log_coupling","rotated_ridge","quadratic_gate","plateau","multiscale_interference")
ARMS=("plain_real","regime_real","plain_random","regime_random","regime_independent")
SEEDS=(11091,11092,11093)
FREE=.10
INFO=.20
def key(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def bounded_gain(base,err,y):
    return float(np.clip((base-err)/max(base,1e-8,1e-4*float(np.var(y))),-1,1))

def regime_folds(x,y,ref):
    """Extreme blocks over observed samples; not a claim about unseen targets."""
    x=np.asarray(x,dtype=float);y=np.asarray(y,dtype=float)
    n=len(x)
    if n<12:raise ValueError("too few observed samples")
    k=max(3,n//4);out=[]
    for j in range(3):
        order=np.argsort(x[:,j],kind="stable")
        for tail in (order[:k],order[-k:]):
            tr=np.setdiff1d(np.arange(n),tail)
            b=g2.mse(ref(x[tr],y[tr],x[tail]),y[tail])
            out.append((x[tr],y[tr],x[tail],y[tail],b))
    return out

def evidence_context(x,y,ctx):
    c,folds,ref=g2.context_and_folds(x,y,ctx)
    return c,folds,ref,regime_folds(x,y,ref)

def evidence_features(x,y,p,ctx,folds,ref,regimes):
    a,z,old,op=g2.tool_input(x,y,p,ctx,folds)
    ex=np.zeros(EXTRA,np.float32)
    # Label-free functional fingerprint on observed geometry + perturbed queries.
    # Targets are ONLY observed y. No py/probe is passed to this function.
    x=np.asarray(x,float);y=np.asarray(y,float)
    scale=np.maximum(np.std(x,axis=0),.02);sy=max(.02,float(np.std(y)))
    if not p:return a,z,old,ex,op,np.zeros(12,np.float32)
    gs=[];mae=[]
    for tx,ty,vx,vy,b in regimes:
        yh=g2.fit_predict(p,tx,ty,vx)
        gs.append(bounded_gain(b,g2.mse(yh,vy),vy))
        mae.append(float(np.clip(np.sqrt(g2.mse(yh,vy))/max(.02,np.std(vy)),0,4))/4)
    gs=np.array(gs);mae=np.array(mae)
    ex[:6]=gs
    ex[6:12]=[gs.mean(),gs.min(),gs.max(),gs.std(),(gs>0).mean(),mae.mean()]
    # Predictive sensitivities of a fitted instrument versus the reference.
    # Evaluate fixed locations built solely from observed x; no external answers.
    m=np.median(x,axis=0)
    pts=np.vstack([m,m+np.eye(3)*scale,m-np.eye(3)*scale,
                   m+2*np.eye(3)*scale,m-2*np.eye(3)*scale])
    v=g2.fit_predict(p,x,y,pts);b=ref(x,y,pts);delta=(v-b)/sy
    if not np.isfinite(delta).all():raise ValueError("nonfinite sensitivity")
    grad=(delta[1:4]-delta[4:7])/2
    curv=delta[1:4]+delta[4:7]-2*delta[0]
    growth=(np.abs(delta[7:10]-delta[0])+np.abs(delta[10:13]-delta[0]))/2
    ex[12:21]=np.tanh(np.r_[grad,curv,growth])
    # Cross-fit stability of the fitted function on common unlabeled points.
    preds=np.asarray([g2.fit_predict(p,tx,ty,pts) for tx,ty,_,_,_ in regimes])/sy
    std=np.std(preds,axis=0)
    ex[21:25]=np.tanh([std.mean(),std.max(),np.linalg.norm(delta)/np.sqrt(len(delta)),np.max(np.abs(delta))])
    ex[25:28]=np.tanh(np.log(np.maximum(scale,1e-6)))
    with np.errstate(invalid="ignore",divide="ignore"):corr=np.corrcoef(x.T)
    ex[28:31]=np.nan_to_num([corr[0,1],corr[0,2],corr[1,2]],nan=0,posinf=0,neginf=0)
    ex[31]=np.clip(np.log1p(len(x))/5,0,1)
    sig=np.tanh(delta[1:13]).astype(np.float32)
    if not np.isfinite(ex).all():raise ValueError("nonfinite features")
    return a,z,old,ex,op,sig

def problem(r,split):
    """Domain randomized regimes for development; distinct held-out mechanisms."""
    f=str(r.choice(OOD_FAMILIES if split=="ood" else VALID_FAMILIES if split=="valid" else TRAIN_FAMILIES))
    a=r.uniform(.4,1.8,5);rot=r.normal(size=3);rot/=max(1e-9,np.linalg.norm(rot))
    # A new scale/shift law in every group, applied to observed and probe domains.
    scales=np.exp(r.uniform(-.65,.65,3));center=r.uniform(-.65,.65,3)
    noise=float(r.choice([0,.01,.05,.15,.30]))
    n=int(r.choice([24,32,40,48,64]));kind=int(r.integers(3))
    def response(x):
        u,v,w=x.T;l=a[0]*u+a[1]*v-a[2]*w;t=x@rot
        if f=="linear":term=0
        elif f=="product":term=u*v
        elif f=="hinge":term=np.maximum(u-v-.2,0)
        elif f=="curvature":term=u*u-.4*w*w
        elif f=="oscillation":term=np.sin(2*u+.3)
        elif f=="mixed":term=np.abs(u+v)+.4*v*w
        elif f=="tanh":term=np.tanh(u-v)
        elif f=="rational":term=u/(1+v*v)
        elif f=="radial":term=np.exp(-.6*(u-v)**2)
        elif f=="gated":term=np.tanh(2*w)*np.sin(u)
        elif f=="chirp_train":term=np.sin(.5*u*u+v)
        elif f=="double_hinge":term=np.maximum(u-v-.1,0)-.5*np.maximum(v-w+.2,0)
        elif f=="scaled_rational":term=(u-w)/(1+.4*(u+v)**2)
        elif f=="smooth_plateau":term=np.tanh(u-v)+.25*np.cos(w)
        elif f=="log_coupling":term=np.log1p((u+v)**2)*np.tanh(w)
        elif f=="rotated_ridge":term=np.maximum(t-.1,0)**2/(1+.1*w*w)
        elif f=="quadratic_gate":term=(u*v)/(1+np.exp(np.clip(-2*w,-30,30)))
        elif f=="plateau":term=np.clip(u-v,-.6,.9)+.4*np.abs(v+w)
        elif f=="multiscale_interference":term=np.sin(u+w)*np.cos(2*v)+.5*np.sin(3*t)
        else:raise ValueError("family")
        return l+a[3]*term
    def sample(n,reg):
        if kind==0:z=r.uniform(-1.6,1.6,(n,3))
        elif kind==1:z=np.clip(r.normal(0,.8,(n,3)),-2,2)
        else:
            z=r.uniform(-1.5,1.5,(n,3));z[:,1]=.7*z[:,0]+.6*z[:,1]
        if reg==1:z=z*1.35+np.array([.35,-.2,.15])
        if reg==2:z=z*1.75+np.array([-.2,.5,-.35])
        x=np.clip(z*scales+center,-6,6)
        y=response(x)+r.normal(0,noise*(1+.15*np.abs(x[:,0])),n)
        return x,y
    x,y=sample(n,0);probes=[sample(32,k) for k in range(3)]
    return x,y,probes,dict(shift=.5,noise=0.,budget=float(r.uniform(.2,1))),f

def make_group(r,split,typed_only=False):
    """All arms get identical observations, proposals and probe outcomes.
    Proposal generator uses observed y, never latent family nor probe labels.
    """
    x,y,probes,ctx,f=problem(r,split)
    c,folds,ref,reg=evidence_context(x,y,ctx)
    candidates=[[]]
    if typed_only:
        candidates += [g2.typed(r,k) for k in g2.KINDS]
    else:
        candidates+=g2.observed_proposals(x,y,2)
        candidates+=g2.proposals(r,3,True)
    uniq={key(p):p for p in candidates}
    while len(uniq)<G:
        p=g2.typed(r) if typed_only else g2.proposals(r,1,True)[0]
        uniq.setdefault(key(p),p)
    ps=list(uniq.values())[:G];r.shuffle(ps)
    ref_errors=[g2.mse(ref(x,y,px),py) for px,py in probes]
    out=[]
    for p in ps:
        a,z,old,ex,op,sig=evidence_features(x,y,p,c,folds,ref,reg)
        gains=np.array([bounded_gain(b,g2.mse(g2.fit_predict(p,x,y,px),py),py) for b,(px,py) in zip(ref_errors,probes)]) if p else np.zeros(3)
        out.append((a,z,old,ex,op,sig,[gains.mean(),(gains<-.002).mean()],gains))
    return out,f

class Instrument(nn.Module):
    """Common architecture for all five arms; separate from frozen G2 question head."""
    def __init__(self,arm):
        super().__init__()
        if arm not in ARMS:raise ValueError(arm)
        self.arm=arm
        self.projection=nn.Linear(LATENT,128)
        self.encoder=nn.Sequential(nn.Linear(128+DIM,256),nn.SiLU(),nn.Linear(256,128),nn.SiLU())
        self.out=nn.Linear(128,3)
    def hidden(self,h,z,e):
        if self.arm=="regime_independent":h=torch.zeros_like(h)
        if self.arm.startswith("plain_"):e=torch.zeros_like(e)
        return self.encoder(torch.cat([F.silu(self.projection(h)),z,e],dim=-1))
    def forward(self,h,z,e):
        o=self.out(self.hidden(h,z,e))
        return torch.stack([torch.tanh(o[:,0]),torch.sigmoid(o[:,1]),2*torch.sigmoid(o[:,2])],dim=-1)

def loss(m,h,z,e,y):
    n,c=h.shape[:2];p=m(h.flatten(0,1),z.flatten(0,1),e.flatten(0,1)).reshape(n,c,3)
    target=y[:,:,0];pred=torch.where(z[:,:,108]>.5,torch.zeros_like(p[:,:,0]),p[:,:,0])
    # Balanced regression, pairwise ranking, calibration. Risk is predicted,
    # not used as a prohibition. No hidden outcomes are supplied at inference.
    weight=torch.where(target>.002,1.5,1.)
    err=(pred-target).detach().abs()
    l=(weight*F.smooth_l1_loss(pred,target,reduction="none",beta=.1)).mean()+.4*F.mse_loss(p[:,:,1],y[:,:,1])+.25*F.smooth_l1_loss(p[:,:,2],err,beta=.1)
    t=target[:,:,None]-target[:,None,:];d=pred[:,:,None]-pred[:,None,:];mask=t.abs()>.005
    if mask.any():l=l+.5*(F.softplus(-t.sign()*d*8)*t.abs())[mask].mean()
    return l

class EvidenceMemory:
    """Bounded exact-context counterproof archive. Never a veto; no holdout use."""
    def __init__(self,capacity=128):
        if not 1<=capacity<=4096:raise ValueError("capacity")
        self.capacity=capacity;self.rows={}
    def observe(self,context,program,signature,gain,split="development"):
        if split!="development":raise ValueError("development evidence only")
        s=np.asarray(signature,float)
        if s.shape!=(12,) or not np.isfinite(s).all() or not math.isfinite(gain):raise ValueError("evidence")
        k=key([context,program])
        if k in self.rows:return False
        if len(self.rows)>=self.capacity:self.rows.pop(next(iter(self.rows)))
        self.rows[k]={"context":key(context),"signature":s.tolist(),"gain":float(gain)}
        return True
    def novelty(self,context,signature):
        s=np.asarray(signature,float)
        rows=[np.asarray(r["signature"]) for r in self.rows.values() if r["context"]==key(context)]
        return float(min(1.,min(np.linalg.norm(s-r)/np.sqrt(len(s)) for r in rows))) if rows else 1.
    def inherit(self,other):
        # Bounded deduplicated cultural replay. Not proof of genetic gains.
        for k,v in other.rows.items():
            if k not in self.rows:
                if len(self.rows)>=self.capacity:self.rows.pop(next(iter(self.rows)))
                self.rows[k]=json.loads(json.dumps(v))

def exploration_distribution(scores,uncertainty,signatures,valid,memory=None,context=None):
    """70% exploit, 20% informative Pareto alternatives, 10% fully free.
    Every valid nonidentity candidate has support even with negative forecasts.
    The two objectives (uncertainty, novelty) are NOT merged into universal Q.
    """
    s=np.asarray(scores,float);u=np.asarray(uncertainty,float);f=np.asarray(signatures,float);v=np.asarray(valid,bool)
    if s.ndim!=1 or u.shape!=s.shape or v.shape!=s.shape or f.shape!=(len(s),12) or not 1<=len(s)<=64 or not all(np.isfinite(a).all() for a in (s,u,f)) or not v.any():raise ValueError("exploration inputs")
    ids=np.flatnonzero(v);p=np.zeros(len(s));p[ids]=FREE/len(ids)
    # Uniform among tied maxima avoids artificial candidate-order preference.
    best=ids[np.isclose(s[ids],s[ids].max(),rtol=0,atol=1e-10)]
    p[best]+=(1-FREE-INFO)/len(best)
    nov=[]
    for i in ids:
        others=ids[ids!=i]
        within=float(np.min(np.linalg.norm(f[others]-f[i],axis=1))/np.sqrt(12)) if len(others) else 1.
        nov.append(memory.novelty(context,f[i]) if memory is not None else within)
    props=np.column_stack([np.maximum(u[ids],0),np.asarray(nov)])
    front=[j for j in range(len(ids)) if not any(np.all(q>=props[j]) and np.any(q>props[j]) for q in props)]
    p[ids[front]]+=INFO/len(front)
    return p
