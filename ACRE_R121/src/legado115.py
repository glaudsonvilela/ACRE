"""Componentes originais R109. Somente o caminho matemático, sem mundo, rede ou módulos financeiros."""
import hashlib,math,copy,itertools,collections as C
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
SIZES={'medium':(128,256,128)}
LATENT=1344
QDIM=64
TDIM=128
OPS=('square','cross','absolute','hinge','sin','tanh','scale','ridge','robust')
MATH_OPS=OPS
TOOL=46
NUM_START=50
EXTRA=32
DIM=160
ARMS=('regime_real',)
KINDS=('vector','matrix','derivative','integral','grid')
PRIOR=np.array([.10,.60,.30])
def pad(x):return np.pad(x,((0,0),(0,64))).astype(np.float32)

# metis_v2
class CortexQuant(nn.Module):
    def __init__(self,width=1344,depth=6,actions=26):
        super().__init__();self.cfg=dict(width=width,depth=depth,actions=actions)
        self.entry=nn.Linear(160,width);self.blocks=nn.ModuleList(nn.Linear(width,width) for _ in range(depth-1))
        self.numeric=nn.Linear(width,1);self.tool=nn.Linear(width,len(OPS));self.action=nn.Linear(width,actions);self.claim=nn.Linear(width,1);self.question=nn.Linear(width,2)
    def forward(self,x):
        h=F.silu(self.entry(x))
        for l in self.blocks:h=h+.5*F.silu(l(h))
        return self.numeric(h).squeeze(-1),self.tool(h),self.action(h),self.claim(h).squeeze(-1),self.question(h)
    @property
    def parameters_count(self):return sum(p.numel() for p in self.parameters())

# metis_science
def tool_features(x,y):
    """Only the observed fitting sample; no target family name or probe labels."""
    x=np.asarray(x);y=np.asarray(y);z=np.zeros(96,np.float32);z[TOOL]=1
    X=np.column_stack([np.ones(len(x)),x]);res=y-X@np.linalg.lstsq(X,y,rcond=1e-10)[0]
    a,b,c=x.T;pool=[a*a,b*b,c*c,a*b,a*c,b*c,np.abs(a+b),np.abs(a-b),np.maximum(a-b-.2,0),np.maximum(b-c,0),np.sin(a),np.sin(2*a),np.sin(2*b),np.sin(c),np.tanh(a+b),np.tanh(a),a,b,c]
    def corr(v):
        u=v-v.mean();r=res-res.mean();return float(u@r/max(1e-9,np.linalg.norm(u)*np.linalg.norm(r)))
    z[NUM_START:NUM_START+len(pool)]=[corr(p) for p in pool];z[NUM_START+19:NUM_START+26]=[*(x.mean(0)/2),*(x.std(0)/2),np.tanh(np.std(res)/max(.001,np.std(y)))];return z

# cognition_curriculum
def question_features(counts,cost):
    counts=np.array(counts,dtype=float);assert 1<=len(counts)<=8 and counts.sum()>0
    p=np.sort(counts/counts.sum())[::-1];x=np.zeros(DIM,np.float32);x[129]=1;x[130:130+len(p)]=p;x[138]=cost;x[139]=min(1,counts.sum()/64)
    return x

# athena_hephaestus
def validate_program(program,domain):
    ops=MATH_OPS if domain=='math' else ()
    if not isinstance(program,list) or not 1<=len(program)<=12:raise ValueError('method length')
    for op in program:
        if (not isinstance(op,list) or len(op)!=4 or op[0] not in ops or
            any(type(x) is not int for x in op[1:]) or not all(0<=x<=15 for x in op[1:])):raise ValueError('method instruction')
    return program

# athena_hephaestus
def basis(program,x):
    validate_program(program,'math');cols=[np.ones(len(x)),*x.T];ridge=1e-5;robust=0
    for op,a,b,c in program:
        u=cols[a%len(cols)];v=cols[b%len(cols)];t=(c-7)/5
        if op=='ridge':ridge=10**(-5+c/3);continue
        if op=='robust':robust=1+c%3;continue
        if op=='square':z=u*u
        elif op=='cross':z=u*v
        elif op=='absolute':z=np.abs(u+t*v)
        elif op=='hinge':z=np.maximum(u-v-t,0)
        elif op=='sin':z=np.sin((1+c%4)*u+t)
        elif op=='tanh':z=np.tanh(u+t*v)
        else:z=u*(.25+c/5)
        cols.append(np.clip(z,-100,100))
    return np.stack(cols,axis=1),ridge,robust

# athena_hephaestus
def math_tool(program,x,y,probe):
    X,alpha,robust=basis(program,x);Z,_,_=basis(program,probe);weights=np.ones(len(y));reg=np.eye(X.shape[1])*alpha;reg[0,0]=0
    for _ in range(robust+1):
        A=X.T@(weights[:,None]*X)+reg;b=X.T@(weights*y)
        coef=np.linalg.lstsq(A,b,rcond=1e-10)[0];err=y-X@coef
        scale=max(.001,float(np.median(np.abs(err)))*1.4826);weights=np.minimum(1,1.5*scale/np.maximum(1e-9,np.abs(err)))
    return Z@coef

# athena_hephaestus
def math_baseline(x,y,probe):return np.column_stack([np.ones(len(probe)),probe])@np.linalg.lstsq(np.column_stack([np.ones(len(x)),x]),y,rcond=1e-10)[0]

# athena_hephaestus
def strong_math_baseline(x,y,probe):
    # Conventional quadratic ridge regression, fixed a priori; stronger than linear alone.
    def design(a):
        u,v,z=a.T
        return np.column_stack([np.ones(len(a)),a,u*u,v*v,z*z,u*v,u*z,v*z])
    X=design(x);Z=design(probe);reg=np.eye(X.shape[1])*.001;reg[0,0]=0
    return Z@np.linalg.lstsq(X.T@X+reg,X.T@y,rcond=1e-10)[0]

# metis_heads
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

# metis_heads
class Heads(nn.Module):
    def __init__(self,size):
        super().__init__();self.size=size;self.q=Head(QDIM,size,'q');self.tool=Head(TDIM,size,'tool')
    def counts(self):
        return {'question':sum(p.numel() for p in self.q.parameters()),'instrument':sum(p.numel() for p in self.tool.parameters()),'total':sum(p.numel() for p in self.parameters()),'trainable':sum(p.numel() for p in self.parameters() if p.requires_grad)}

# metis_heads
def encode_body(base,x):
    """Exact pre-head R8 representation. No hooks, no mutation, no gradient."""
    if x.shape[-1]==96:x=F.pad(x,(0,64))
    if x.shape[-1]!=160:raise ValueError('METIS input dimension')
    h=F.silu(base.entry(x))
    for layer in base.blocks:h=h+.5*F.silu(layer(h))
    return h

# metis_heads
def q_features(rows,cost,budget):
    """Joint outcome × goal contingency (8x6), not marginal entropy only."""
    a=np.asarray(rows,dtype=np.float64)
    if a.ndim!=2 or not 1<=a.shape[0]<=8 or not 1<=a.shape[1]<=6 or not np.isfinite(a).all() or (a<0).any() or not np.equal(a,np.floor(a)).all() or (a.sum(1)<=0).any() or not 2<=a.sum()<=64 or not math.isfinite(cost) or not 0<cost<=budget<=5:raise ValueError('joint table domain')
    n=a.sum();a=np.asarray(sorted(a.tolist(),reverse=True));r,c=a.shape;p=a/n;g=p.sum(0);o=p.sum(1)
    z=np.zeros(QDIM,np.float32);table=z[:48].reshape(8,6);table[:r,:c]=p
    z[48:58]=[cost/5,budget/5,n/64,r/8,c/6,(g>0).sum()/6,o.max(),g.max(),(o**2).sum(),(g**2).sum()]
    z[58:58+c]=g
    x=question_features(a.sum(1).tolist(),.10*cost)
    def H(p):p=p[p>0];return float(-(p*np.log2(p)).sum())
    ig=max(0.,H(g)-sum(float(v)*H(row/v) for row,v in zip(p,o)))
    dg=max(0.,float(p.max(1).sum()-g.max()))
    return x,z,np.asarray([ig/3,dg],np.float32)

# metis_heads
def instrument_features(x,y,program,context):
    """Observed fitting sample and candidate instructions only; no probe/label inputs."""
    x=np.asarray(x,dtype=np.float64);y=np.asarray(y,dtype=np.float64)
    if x.ndim!=2 or x.shape[1]!=3 or len(x)!=len(y) or len(x)<12 or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('observations')
    if program:validate_program(program,'math')
    elif program!=[]:raise ValueError('identity encoding')
    if not 0<=float(context['shift'])<=1 or not 0<=float(context['noise'])<=1 or not 0<=float(context['budget'])<=1:raise ValueError('context domain')
    orig=tool_features(x,y);base=pad(orig[None,:])[0]
    z=np.zeros(TDIM,np.float32);z[:26]=orig[NUM_START:NUM_START+26]
    z[26:32]=np.tanh(np.r_[x.min(0),x.max(0)]/2)
    z[32:39]=[len(x)/128,np.tanh(np.mean(y)),np.tanh(np.std(y)),len(program)/12,context['shift'],context['noise'],context['budget']]
    for i,(op,a,b,k) in enumerate(program):
        j=OPS.index(op);z[39+j]+=1/12
        z[48+5*i:53+5*i]=[1,j/8,a/15,b/15,k/15]
    # Position-sensitive encoding, plus reuse and basis size. No target family ID.
    z[108:114]=[float(not program),sum(q[0] in ('ridge','robust') for q in program)/12,sum(q[1]>=4 or q[2]>=4 for q in program)/12,len({q[0] for q in program})/9,np.tanh(np.linalg.norm(x)/max(1,len(x))),float(context.get('baseline_quadratic',False))]
    return base,z,OPS.index(program[-1][0]) if program else -1

# metis_generalization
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

# metis_generalization
def q_input(rows,cost,budget):
    return q_features(canonical_joint(rows),cost,budget)

# metis_generalization
def validate_typed(p):
    if set(p)!={'kind','a','b','k'} or p['kind'] not in KINDS or any(type(p[z]) is not int for z in ('a','b','k')) or not 0<=p['a']<=2 or not 0<=p['b']<=2 or not 0<=p['k']<=15:raise ValueError('typed instrument')
    return p

# metis_generalization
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

# metis_generalization
def fit_predict(p,x,y,probe):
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

# metis_generalization
def mse(a,b):return float(np.mean((a-b)**2))

# metis_generalization
def context_and_folds(x,y,ctx):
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

# metis_generalization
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

# metis_g3
def bounded_gain(base,err,y):
    return float(np.clip((base-err)/max(base,1e-8,1e-4*float(np.var(y))),-1,1))

# metis_g3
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
            b=mse(ref(x[tr],y[tr],x[tail]),y[tail])
            out.append((x[tr],y[tr],x[tail],y[tail],b))
    return out

# metis_g3
def evidence_context(x,y,ctx):
    c,folds,ref=context_and_folds(x,y,ctx)
    return c,folds,ref,regime_folds(x,y,ref)

# metis_g3
def evidence_features(x,y,p,ctx,folds,ref,regimes):
    a,z,old,op=tool_input(x,y,p,ctx,folds)
    ex=np.zeros(EXTRA,np.float32)
    # Label-free functional fingerprint on observed geometry + perturbed queries.
    # Targets are ONLY observed y. No py/probe is passed to this function.
    x=np.asarray(x,float);y=np.asarray(y,float)
    scale=np.maximum(np.std(x,axis=0),.02);sy=max(.02,float(np.std(y)))
    if not p:return a,z,old,ex,op,np.zeros(12,np.float32)
    gs=[];mae=[]
    for tx,ty,vx,vy,b in regimes:
        yh=fit_predict(p,tx,ty,vx)
        gs.append(bounded_gain(b,mse(yh,vy),vy))
        mae.append(float(np.clip(np.sqrt(mse(yh,vy))/max(.02,np.std(vy)),0,4))/4)
    gs=np.array(gs);mae=np.array(mae)
    ex[:6]=gs
    ex[6:12]=[gs.mean(),gs.min(),gs.max(),gs.std(),(gs>0).mean(),mae.mean()]
    # Predictive sensitivities of a fitted instrument versus the reference.
    # Evaluate fixed locations built solely from observed x; no external answers.
    m=np.median(x,axis=0)
    pts=np.vstack([m,m+np.eye(3)*scale,m-np.eye(3)*scale,
                   m+2*np.eye(3)*scale,m-2*np.eye(3)*scale])
    v=fit_predict(p,x,y,pts);b=ref(x,y,pts);delta=(v-b)/sy
    if not np.isfinite(delta).all():raise ValueError("nonfinite sensitivity")
    grad=(delta[1:4]-delta[4:7])/2
    curv=delta[1:4]+delta[4:7]-2*delta[0]
    growth=(np.abs(delta[7:10]-delta[0])+np.abs(delta[10:13]-delta[0]))/2
    ex[12:21]=np.tanh(np.r_[grad,curv,growth])
    # Cross-fit stability of the fitted function on common unlabeled points.
    preds=np.asarray([fit_predict(p,tx,ty,pts) for tx,ty,_,_,_ in regimes])/sy
    std=np.std(preds,axis=0)
    ex[21:25]=np.tanh([std.mean(),std.max(),np.linalg.norm(delta)/np.sqrt(len(delta)),np.max(np.abs(delta))])
    ex[25:28]=np.tanh(np.log(np.maximum(scale,1e-6)))
    with np.errstate(invalid="ignore",divide="ignore"):corr=np.corrcoef(x.T)
    ex[28:31]=np.nan_to_num([corr[0,1],corr[0,2],corr[1,2]],nan=0,posinf=0,neginf=0)
    ex[31]=np.clip(np.log1p(len(x))/5,0,1)
    sig=np.tanh(delta[1:13]).astype(np.float32)
    if not np.isfinite(ex).all():raise ValueError("nonfinite features")
    return a,z,old,ex,op,sig

# metis_g3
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

# r109_cerberos
def closest(rows,sig,context,limit=12):
    # Never retrieve labels of the very same observation context for prediction.
    rows=[r for r in rows if r['context']!=context]
    if not rows:return []
    d=np.linalg.norm(np.asarray([r['sig'] for r in rows],dtype=np.float64)-np.asarray(sig,dtype=np.float64),axis=1)
    order=np.lexsort((np.asarray([r['key'] for r in rows]),d))[:limit]
    return [rows[int(i)] for i in order]

# r109_cerberos
def route(rows,sig,context):
    local=closest(rows,sig,context)
    # Prior regularization prevents one lucky experiment from deleting a competence.
    if not local:return PRIOR.copy()
    dist=np.array([np.linalg.norm(np.asarray(r['sig'])-sig)/np.sqrt(12) for r in local]);a=np.exp(-3*dist)
    e=np.array([np.abs(np.asarray(r['expert'])-r['y']) for r in local]);loss=(a[:,None]*e).sum(0)/(2+a.sum())
    w=PRIOR*np.exp(-4*loss);w=w/w.sum();return .94*w+.06/3

# r109_cerberos
def base_score(r):return float(PRIOR@np.asarray(r['expert']))

# r109_cerberos
def external(rows,sig,context):
    n=closest(rows,sig,context,4)
    if not n:return 0.
    weights=np.exp(-4*np.array([np.linalg.norm(np.asarray(r['sig'])-sig)/np.sqrt(12) for r in n]))
    residual=np.array([r['y']-base_score(r) for r in n])
    return float(np.clip(weights@residual/(2+weights.sum()),-.25,.25))

# r109_cerberos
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

# r109_cerberos
def tensor_rows(rows):
    return torch.tensor([r['h'] for r in rows],dtype=torch.float32),torch.tensor([base_score(r) for r in rows],dtype=torch.float32),torch.tensor([r['y'] for r in rows],dtype=torch.float32)

# r109_cerberos
def errors(model,rows):
    if not rows:return None
    h,p,y=tensor_rows(rows)
    with torch.no_grad():return float((p+model(h)-y).abs().mean())

# r109_cerberos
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

# r109_cerberos
def train_trial(model,rows,teachers=()):
    trial=copy.deepcopy(model);h,p,y=tensor_rows(rows)
    with torch.no_grad():t=torch.stack([m(h) for m in teachers]).mean(0) if teachers else None
    for _ in range(3):
        d=trial(h);loss=F.smooth_l1_loss(p+d,y,beta=.08)+.05*d.square().mean()
        if t is not None:loss=loss+.2*F.mse_loss(d,t)
        trial.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(trial.parameters(),.5,error_if_nonfinite=True)
        with torch.no_grad():
            for v in trial.parameters():v.add_(v.grad,alpha=-.04)
    return trial
