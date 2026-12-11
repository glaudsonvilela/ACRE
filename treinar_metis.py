#!/usr/bin/env python3
"""Offline pretraining. Production entrypoint fails closed on the Sherlock SSD.
Call train() directly from tests with an isolated temp directory only.
"""
from pathlib import Path
import argparse, fcntl, json, sys, time
import numpy as np
import torch
import torch.nn.functional as F
from metis_neural import Brain,VERSION,atomic_save,atomic_json,sha,tensor,evaluate
import metis_science as sci

def reference_scores(arrays):
    x,y,ids=arrays['x'],arrays['y'],arrays['ids'];vx,vy,vi=arrays['vx'],arrays['vy'],arrays['vi'];mean=np.zeros_like(vy);lin=np.zeros_like(vy)
    for i in np.unique(vi):
        a=ids==i;b=vi==i;mean[b]=y[a].mean();X=np.column_stack([np.ones(a.sum()),x[a,50:56]]);V=np.column_stack([np.ones(b.sum()),vx[b,50:56]]);lin[b]=V@np.linalg.lstsq(X,y[a],rcond=None)[0]
    best=int(arrays['ty'].mean(0).argmax());ty=arrays['vty'];return {'numeric_mean_per_task_mae':float(np.abs(mean-vy).mean()),'numeric_linear_per_task_mae':float(np.abs(lin-vy).mean()),'fixed_best_training_primitive':sci.OPS[best],'fixed_primitive_regret':float((ty.max(1)-ty[:,best]).mean()),'random_primitive_regret':float((ty.max(1)-ty.mean(1)).mean())}

def train(folder,*,width=448,depth=6,examples=48000,methods=3600,epochs=16,batch=256,seed=610041,device='cpu',threads=2,guard=False):
    folder=Path(folder)
    def check():
        if guard:
            from metis_storage import confined
            confined(folder,2)
    check();folder.mkdir(parents=True,exist_ok=True);torch.set_num_threads(threads);torch.manual_seed(seed)
    if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA indisponível: use --device cpu')
    params=dict(width=width,depth=depth,actions=26);settings=dict(config=params,examples=examples,methods=methods,batch=batch,seed=seed,version=VERSION,curriculum_sha256=sha(Path(sci.__file__)))
    with (folder/'training.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=folder/'training_checkpoint.pt';dataset=folder/'curriculum.npz';model=Brain(**params).to(device);opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0001);start=0;history=[]
        if path.exists():
            d=torch.load(path,map_location=device,weights_only=True)
            if d['settings']!=settings or not dataset.exists() or sha(dataset)!=d['dataset_sha256']:raise RuntimeError('Configuração/dataset divergente; use outra pasta, não sobrescreva treino existente.')
            model.load_state_dict(d['state']);opt.load_state_dict(d['optimizer']);start=d['epoch'];history=d['history'];baseline=d['untrained']
            if epochs<start:raise RuntimeError('epochs inferior ao checkpoint existente')
        else:
            if dataset.exists():raise RuntimeError('Dataset sem checkpoint; preserve-o e use uma nova pasta.')
            x,y,ids=sci.numeric(examples,seed);tx,ty=sci.tools(methods,seed+1);vx,vy,vi=sci.numeric(max(920,examples//12),seed+2);vtx,vty=sci.tools(max(96,methods//10),seed+3,True)
            check();tmp=folder/'curriculum.tmp';
            with tmp.open('wb') as f:np.savez_compressed(f,x=x,y=y,ids=ids,tx=tx,ty=ty,vx=vx,vy=vy,vi=vi,vtx=vtx,vty=vty);f.flush()
            tmp.replace(dataset);baseline=evaluate(model,(vx,vy,vi,vtx,vty))
        with np.load(dataset,allow_pickle=False) as d:arrays={k:d[k] for k in d.files}
        x,y,tx,ty=[tensor(arrays[k]).to(device) for k in ('x','y','tx','ty')];validation=tuple(arrays[k] for k in ('vx','vy','vi','vtx','vty'));digest=sha(dataset)
        def checkpoint(epoch):
            check();atomic_save(path,{'settings':settings,'epoch':epoch,'state':model.state_dict(),'optimizer':opt.state_dict(),'history':history,'untrained':baseline,'dataset_sha256':digest})
        if not path.exists():checkpoint(0)
        for ep in range(start,epochs):
            check();beg=time.monotonic();model.train();rng=np.random.default_rng(seed+10000+ep);perm=rng.permutation(len(x));losses=[]
            for off in range(0,len(x),batch):
                j=perm[off:off+batch];k=rng.integers(0,len(tx),min(batch//4,len(tx)));pred=model(x[j])[0];out=model(tx[k])[1];loss=F.mse_loss(pred,y[j])+.5*F.mse_loss(out,ty[k]);opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),2.0);opt.step();losses.append(float(loss.detach()))
            model.eval();v=evaluate(model,validation);row={'epoch':ep+1,'loss':float(np.mean(losses)),'numeric_mae':v['numeric_mae'],'tool_mae':v['tool_mae'],'tool_regret':v['tool_regret'],'seconds':time.monotonic()-beg};history.append(row);checkpoint(ep+1);print(json.dumps(row),flush=True)
        model.eval();report={'version':VERSION,'settings':settings,'epochs':epochs,'parameters':model.parameters_count,'dataset_sha256':digest,'untrained':baseline,'conventional_baselines':reference_scores(arrays),'validation':evaluate(model,validation),'history':history,'tasks':[{'id':x[0],'domain':x[1],'formula':x[2],'scale':x[3]} for x in sci.TASKS],'note':'Synthetic numerical curriculum and tool utility, validation independent from training. Not natural-language pretraining.'}
        check();foundation=folder/'foundation.pt';atomic_save(foundation,{'version':VERSION,'config':params,'state':{k:v.detach().cpu() for k,v in model.state_dict().items()},'seed':seed,'tasks':[t[0] for t in sci.TASKS],'ops':list(sci.OPS),'dataset_sha256':digest,'curriculum_sha256':settings['curriculum_sha256'],'epochs':epochs});report['foundation_sha256']=sha(foundation);atomic_json(folder/'training_report.json',report);return report

def main():
    from metis_storage import STORE,confined
    p=argparse.ArgumentParser();p.add_argument('--store',type=Path,default=STORE/'fundacao');p.add_argument('--width',type=int,default=448);p.add_argument('--depth',type=int,default=6);p.add_argument('--examples',type=int,default=48000);p.add_argument('--methods',type=int,default=3600);p.add_argument('--epochs',type=int,default=16);p.add_argument('--batch',type=int,default=256);p.add_argument('--seed',type=int,default=610041);p.add_argument('--device',choices=['cpu','cuda'],default='cpu');p.add_argument('--threads',type=int,default=2);a=p.parse_args();d=vars(a);folder=confined(d.pop('store'),10)
    if not (32<=a.width<=1024 and 2<=a.depth<=10 and a.examples>=920 and a.methods>=72 and 1<=a.epochs<=10000 and 16<=a.batch<=2048 and 1<=a.threads<=32):p.error('limites de treinamento')
    r=train(folder,**d,guard=True);print('FUNDAÇÃO:',folder/'foundation.pt','parâmetros:',r['parameters']);return 0
if __name__=='__main__':sys.exit(main())
