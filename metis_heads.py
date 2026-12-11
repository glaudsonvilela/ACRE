"""METIS extension: separate candidate heads; never modifies the R8 foundation."""
from __future__ import annotations
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SCHEMA='metis-r109-heads/1'
# Projection width, two hidden layers. Keep all original R8 weights.
SIZES={'small':(24,96,48),'medium':(128,256,128),'large':(224,384,192),'features_only':(128,256,128)}
QDIM=64; TDIM=128; LATENT=1344

class Head(nn.Module):
    def __init__(self,d,size,kind):
        super().__init__();p,a,b=SIZES[size];self.kind=kind;self.use_body=size!='features_only'
        self.projection=nn.Linear(LATENT,p)
        self.layers=nn.Sequential(nn.Linear(p+d,a),nn.SiLU(),nn.Linear(a,b),nn.SiLU(),nn.Linear(b,3))
        if not self.use_body:self.projection.requires_grad_(False)
    def forward(self,h,x):
        z=F.silu(self.projection(h)) if self.use_body else h.new_zeros((len(h),self.projection.out_features))
        z=self.layers(torch.cat((z,x),dim=-1))
        if self.kind=='q':return torch.sigmoid(z)
        return torch.stack((torch.tanh(z[:,0]),torch.sigmoid(z[:,1]),2*torch.sigmoid(z[:,2])),dim=1)

class Heads(nn.Module):
    def __init__(self,size):
        super().__init__();self.size=size;self.q=Head(QDIM,size,'q');self.tool=Head(TDIM,size,'tool')
    def counts(self):
        return {'question':sum(p.numel() for p in self.q.parameters()),'instrument':sum(p.numel() for p in self.tool.parameters()),'total':sum(p.numel() for p in self.parameters()),'trainable':sum(p.numel() for p in self.parameters() if p.requires_grad)}

def encode_body(base,x):
    """Exact pre-head R8 representation. No hooks, no mutation, no gradient."""
    if x.shape[-1]==96:x=F.pad(x,(0,64))
    if x.shape[-1]!=160:raise ValueError('METIS input dimension')
    h=F.silu(base.entry(x))
    for layer in base.blocks:h=h+.5*F.silu(layer(h))
    return h

def question_scores(pred,cost):return pred[:,0]+.35*pred[:,1]-.10*cost

def loss_for(head,h,x,y,kind):
    pred=head(h,x)
    if kind=='q':
        cost=x[:,48]*5
        err=(question_scores(pred,cost)-(y[:,0]+.35*y[:,1]-.10*cost)).detach().abs()
        loss=F.smooth_l1_loss(pred[:,:2],y,beta=.05)+.3*F.smooth_l1_loss(pred[:,2],err,beta=.05)
    else:
        err=(pred[:,0]-y[:,0]).detach().abs()
        loss=F.smooth_l1_loss(pred[:,0],y[:,0],beta=.10)+.5*F.mse_loss(pred[:,1],y[:,1])+.3*F.smooth_l1_loss(pred[:,2],err,beta=.10)
    if not torch.isfinite(loss):raise FloatingPointError('nonfinite training loss')
    return loss

def q_features(rows,cost,budget):
    """Joint outcome × goal contingency (8x6), not marginal entropy only."""
    import cognition_curriculum as old
    a=np.asarray(rows,dtype=np.float64)
    if a.ndim!=2 or not 1<=a.shape[0]<=8 or not 1<=a.shape[1]<=6 or not np.isfinite(a).all() or (a<0).any() or not np.equal(a,np.floor(a)).all() or (a.sum(1)<=0).any() or not 2<=a.sum()<=64 or not math.isfinite(cost) or not 0<cost<=budget<=5:raise ValueError('joint table domain')
    n=a.sum();a=np.asarray(sorted(a.tolist(),reverse=True));r,c=a.shape;p=a/n;g=p.sum(0);o=p.sum(1)
    z=np.zeros(QDIM,np.float32);table=z[:48].reshape(8,6);table[:r,:c]=p
    z[48:58]=[cost/5,budget/5,n/64,r/8,c/6,(g>0).sum()/6,o.max(),g.max(),(o**2).sum(),(g**2).sum()]
    z[58:58+c]=g
    x=old.question_features(a.sum(1).tolist(),.10*cost)
    def H(p):p=p[p>0];return float(-(p*np.log2(p)).sum())
    ig=max(0.,H(g)-sum(float(v)*H(row/v) for row,v in zip(p,o)))
    dg=max(0.,float(p.max(1).sum()-g.max()))
    return x,z,np.asarray([ig/3,dg],np.float32)

def instrument_features(x,y,program,context):
    """Observed fitting sample and candidate instructions only; no probe/label inputs."""
    import metis_science as old
    import cognition_curriculum as c
    from athena_hephaestus import validate_program
    x=np.asarray(x,dtype=np.float64);y=np.asarray(y,dtype=np.float64)
    if x.ndim!=2 or x.shape[1]!=3 or len(x)!=len(y) or len(x)<12 or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('observations')
    if program:validate_program(program,'math')
    elif program!=[]:raise ValueError('identity encoding')
    if not 0<=float(context['shift'])<=1 or not 0<=float(context['noise'])<=1 or not 0<=float(context['budget'])<=1:raise ValueError('context domain')
    orig=old.tool_features(x,y);base=c.pad(orig[None,:])[0]
    z=np.zeros(TDIM,np.float32);z[:26]=orig[old.NUM_START:old.NUM_START+26]
    z[26:32]=np.tanh(np.r_[x.min(0),x.max(0)]/2)
    z[32:39]=[len(x)/128,np.tanh(np.mean(y)),np.tanh(np.std(y)),len(program)/12,context['shift'],context['noise'],context['budget']]
    for i,(op,a,b,k) in enumerate(program):
        j=old.OPS.index(op);z[39+j]+=1/12
        z[48+5*i:53+5*i]=[1,j/8,a/15,b/15,k/15]
    # Position-sensitive encoding, plus reuse and basis size. No target family ID.
    z[108:114]=[float(not program),sum(q[0] in ('ridge','robust') for q in program)/12,sum(q[1]>=4 or q[2]>=4 for q in program)/12,len({q[0] for q in program})/9,np.tanh(np.linalg.norm(x)/max(1,len(x))),float(context.get('baseline_quadratic',False))]
    return base,z,old.OPS.index(program[-1][0]) if program else -1

def predict_questions(base,heads,snapshot):
    """Read-only adapter for future shadow integration, not installed in live engine."""
    import meduza
    meduza.validate(snapshot)
    arr=[q_features(c['rows'],c['cost'],snapshot['budget']) for c in snapshot['candidates']]
    device=next(base.parameters()).device
    with torch.inference_mode():
        x=torch.as_tensor(np.stack([r[0] for r in arr]),device=device);z=torch.as_tensor(np.stack([r[1] for r in arr]),device=device);p=heads.q(encode_body(base,x),z)
        u=question_scores(p,z[:,48]*5).cpu().numpy();error=p[:,2].cpu().numpy()
    best=int(np.argmax(u));return {'raw':best if u[best]>1e-8 else meduza.STOP,'scores':u.tolist(),'predicted_absolute_error':error.tolist()}

def predict_instruments(base,heads,x,y,programs,context):
    """Ranking proposals in original order; identity [] means no change."""
    if not 1<=len(programs)<=64:raise ValueError('candidate count')
    arr=[instrument_features(x,y,p,context) for p in programs];device=next(base.parameters()).device
    with torch.inference_mode():
        a=torch.as_tensor(np.stack([r[0] for r in arr]),device=device);z=torch.as_tensor(np.stack([r[1] for r in arr]),device=device);v=heads.tool(encode_body(base,a),z).cpu().numpy()
    scores=v[:,0].copy();scores[[not p for p in programs]]=0.;best=int(np.argmax(scores))
    return {'raw':best if scores[best]>1e-8 else None,'expected_gain':scores.tolist(),'negative_rate':v[:,1].tolist(),'predicted_absolute_error':v[:,2].tolist()}
