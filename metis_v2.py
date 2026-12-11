"""R8 experimental expanded METIS. No mutation to R6/R7 or implicit LLM training."""
from pathlib import Path
import argparse, hashlib, json, time, math
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
import cognition_curriculum as c
import metis_science as old
from metis_neural import Brain,load_foundation,atomic_save,atomic_json,sha
VERSION='metis-v2-r8/1'
class CortexQuant(nn.Module):
    def __init__(self,width=1344,depth=6,actions=26):
        super().__init__();self.cfg=dict(width=width,depth=depth,actions=actions)
        self.entry=nn.Linear(c.DIM,width);self.blocks=nn.ModuleList(nn.Linear(width,width) for _ in range(depth-1))
        self.numeric=nn.Linear(width,1);self.tool=nn.Linear(width,len(old.OPS));self.action=nn.Linear(width,actions);self.claim=nn.Linear(width,1);self.question=nn.Linear(width,2)
    def forward(self,x):
        h=F.silu(self.entry(x))
        for l in self.blocks:h=h+.5*F.silu(l(h))
        return self.numeric(h).squeeze(-1),self.tool(h),self.action(h),self.claim(h).squeeze(-1),self.question(h)
    @property
    def parameters_count(self):return sum(p.numel() for p in self.parameters())

def widen(base,factor=3):
    if factor<1:raise ValueError('factor')
    m=CortexQuant(base.width*factor,base.depth,base.actions)
    with torch.no_grad():
        m.entry.weight[:,:old.DIM].copy_(base.entry.weight.repeat(factor,1));m.entry.bias.copy_(base.entry.bias.repeat(factor))
        # New input columns are separately initialized; break replication symmetry on new tasks.
        for a,b in zip(m.blocks,base.blocks):a.weight.copy_(b.weight.repeat(factor,factor)/factor);a.bias.copy_(b.bias.repeat(factor))
        for key in ('numeric','tool','action','claim'):
            a,b=getattr(m,key),getattr(base,key);a.weight.copy_(b.weight.repeat(1,factor)/factor);a.bias.copy_(b.bias)
        probe=torch.from_numpy(old.numeric(64,820110)[0]);px=F.pad(probe,(0,c.DIM-old.DIM));diff=max(float((a-b).abs().max()) for a,b in zip(m(px)[:4],base(probe)))
        if diff>2e-4:raise RuntimeError(f'Expansão não preservou função: {diff}')
    return m,diff

def build_arrays(counts,seed,shift=False):
    n,a,q,t=counts
    x,y,ids=old.numeric(n,seed,shift);ax,ay,ai=c.advanced(a,seed+1,shift);qx,qy=c.questions(q,seed+2);tx,ty=old.tools(t,seed+3,shift)
    return dict(x=c.pad(x),y=y,ids=ids,ax=ax,ay=ay,ai=ai,qx=qx,qy=qy,tx=c.pad(tx),ty=ty)

def score(m,d):
    dev=next(m.parameters()).device;m.eval()
    def pred(x,head):
        with torch.no_grad():
            return torch.cat([m(torch.as_tensor(y,dtype=torch.float32,device=dev))[head].cpu() for y in np.array_split(x,max(1,math.ceil(len(x)/256)))]).numpy()
    p=pred(d['x'],0);p2=pred(d['ax'],0);q=pred(d['qx'],4);t=pred(d['tx'],1)
    e=np.abs(p-d['y']);e2=np.abs(p2-d['ay']);ty=d['ty'];regret=ty.max(1)-ty[np.arange(len(ty)),t.argmax(1)]
    return dict(legacy_mae=float(e.mean()),legacy_within_005=float((e<=.05).mean()),advanced_mae=float(e2.mean()),advanced_within_005=float((e2<=.05).mean()),question_gain_mae_bits=float(np.abs(q[:,0]-d['qy'][:,0]).mean()*3),question_utility_mae=float(np.abs(q[:,1]-d['qy'][:,1]).mean()),tool_regret=float(regret.mean()),per_advanced={s[0]:{'n':int((d['ai']==i).sum()),'mae':float(e2[d['ai']==i].mean())} for i,s in enumerate(c.TASKS) if (d['ai']==i).any()})

def reference(m,d):
    m.eval();x=torch.from_numpy(d['x'][:,:old.DIM]);tx=torch.from_numpy(d['tx'][:,:old.DIM]);
    with torch.no_grad():p=m(x)[0].numpy();t=m(tx)[1].numpy()
    e=np.abs(p-d['y']);ty=d['ty'];return {'legacy_mae':float(e.mean()),'legacy_within_005':float((e<=.05).mean()),'tool_regret':float((ty.max(1)-ty[np.arange(len(ty)),t.argmax(1)]).mean()),'advanced':'not_supported','question':'not_supported'}

def train(folder,source,epochs=8,counts=(28000,16000,4000,2000),val_counts=(1840,960,512,192),batch=128,threads=4,seed=850100,device='cpu',guard=lambda p:None):
    folder=Path(folder);source=Path(source);guard(folder);folder.mkdir(parents=True,exist_ok=True);torch.set_num_threads(threads);torch.manual_seed(seed)
    if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA indisponível; escolha cpu')
    base,_=load_foundation(source);m,diff=widen(base);m.to(device);opt=torch.optim.AdamW(m.parameters(),lr=1e-4,weight_decay=1e-4)
    settings=dict(version=VERSION,source_sha=sha(source),counts=list(counts),validation_counts=list(val_counts),batch=batch,seed=seed,device=device,code_sha={n:sha(Path(__file__).parent/n) for n in ('metis_v2.py','cognition_curriculum.py','metis_science.py','metis_neural.py')},config=m.cfg)
    cp=folder/'checkpoint.pt';ds=folder/'curriculum.npz';history=[];start=0
    if cp.exists():
        d=torch.load(cp,map_location=device,weights_only=True)
        if d['settings']!=settings or sha(ds)!=d['dataset_sha']:raise RuntimeError('Checkpoint ou currículo divergente. Não sobrescrever.')
        m.load_state_dict(d['state']);opt.load_state_dict(d['optimizer']);history=d['history'];start=d['epoch'];initial=d['initial']
        if epochs<start:raise ValueError('Épocas menores que checkpoint')
    else:
        if ds.exists():raise RuntimeError('Currículo órfão; preserve esta pasta e investigue.')
        tr=build_arrays(counts,seed);va=build_arrays(val_counts,seed+1000,True);tmp=ds.with_suffix('.tmp')
        with tmp.open('wb') as f:np.savez_compressed(f,**tr,**{'v_'+k:v for k,v in va.items()})
        tmp.replace(ds);initial={'expanded':score(m,va),'original':reference(base,va),'widen_error':diff}
    with np.load(ds,allow_pickle=False) as a:tr={k:a[k] for k in a.files if not k.startswith('v_')};va={k[2:]:a[k] for k in a.files if k.startswith('v_')}
    digest=sha(ds);X=np.concatenate([tr[k] for k in ('x','ax','qx','tx')]);kind=np.repeat(np.arange(4),[len(tr[k]) for k in ('x','ax','qx','tx')]);idx=np.concatenate([np.arange(len(tr[k])) for k in ('x','ax','qx','tx')]);Y=np.zeros((len(X),len(old.OPS)),np.float32);Y[kind==0,0]=tr['y'];Y[kind==1,0]=tr['ay'];Y[kind==2,:2]=tr['qy'];Y[kind==3]=tr['ty']
    def save(ep):
        guard(folder);atomic_save(cp,dict(settings=settings,dataset_sha=digest,epoch=ep,state=m.state_dict(),optimizer=opt.state_dict(),history=history,initial=initial))
    if not cp.exists():save(0)
    for ep in range(start,epochs):
        guard(folder);begin=time.monotonic();rng=np.random.default_rng(seed+10000+ep);perm=rng.permutation(len(X));m.train();ls=[]
        for off in range(0,len(X),batch):
            z=perm[off:off+batch];out=m(torch.as_tensor(X[z],device=device));y=torch.as_tensor(Y[z],device=device);k=torch.as_tensor(kind[z],device=device);terms=[]
            for j,head in ((0,0),(1,0),(2,4),(3,1)):
                mask=k==j
                if mask.any():
                    target=y[mask,0] if j<2 else y[mask,:2] if j==2 else y[mask];terms.append(F.smooth_l1_loss(out[head][mask],target))
            loss=sum(terms)/len(terms)
            if not torch.isfinite(loss):raise RuntimeError('loss não finita')
            opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.0);opt.step();ls.append(float(loss.detach()))
            if (off//batch+1)%50==0:print(f'Época {ep+1}/{epochs} | {min(off+batch,len(X))}/{len(X)} exemplos | loss média {float(np.mean(ls)):.6f}',flush=True)
        v=score(m,va);row={'epoch':ep+1,'loss':float(np.mean(ls)),'seconds':time.monotonic()-begin,**{k:v[k] for k in ('legacy_mae','advanced_mae','question_gain_mae_bits','tool_regret')}};history.append(row);save(ep+1);print(json.dumps(row),flush=True)
    bundle=folder/'foundation_r8.pt';guard(folder);atomic_save(bundle,dict(version=VERSION,config=m.cfg,state={k:v.detach().cpu() for k,v in m.state_dict().items()},settings=settings,epoch=epochs,dataset_sha=digest));report=dict(version=VERSION,examples=sum(counts),counts=settings['counts'],parameters=m.parameters_count,original_parameters=base.parameters_count,epochs=epochs,initial=initial,validation=score(m,va),history=history,foundation_sha=sha(bundle),source_sha=settings['source_sha'],note='Supervised synthetic quantitative, tool and query-entropy examples; not 50k complete scientific investigations; no LLM training.')
    atomic_json(folder/'training_report.json',report);return report

def load_r8(path):
    d=torch.load(path,map_location='cpu',weights_only=True)
    if d['version']!=VERSION or d['epoch']<1:raise ValueError('Fundação R8 inválida')
    m=CortexQuant(**d['config']);m.load_state_dict(d['state']);m.eval();return m,d

def final_eval(folder,source):
    folder=Path(folder);m,d=load_r8(folder/'foundation_r8.pt');base,_=load_foundation(source)
    if sha(source)!=d['settings']['source_sha']:raise RuntimeError('Fundação original divergente')
    # Final seeds are separate; do not tune on this assessment.
    tr=build_arrays((1840,960,512,192),911700,True);r={'original':reference(base,tr),'expanded':score(m,tr),'foundation_sha':sha(folder/'foundation_r8.pt'),'seed':911700,'limitations':'Synthetic OOD within known formula families; exact solvers can solve all generated numerical labels; no general intelligence claim.'};atomic_json(folder/'final_evaluation.json',r);return r

if __name__=='__main__':
    from storage_r8 import ROOT,OLD,check
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['train','evaluate']);p.add_argument('--epochs',type=int,default=8);p.add_argument('--threads',type=int,default=4);p.add_argument('--device',choices=['cpu','cuda'],default='cpu');a=p.parse_args()
    assert 1<=a.epochs<=1000 and 1<=a.threads<=16
    f=check(ROOT/'treinamento/fundacao');check(OLD);torch.set_num_threads(a.threads)
    r=train(f,OLD,a.epochs,threads=a.threads,device=a.device,guard=check) if a.mode=='train' else final_eval(f,OLD)
    print(json.dumps(r,ensure_ascii=False,indent=2),flush=True)
