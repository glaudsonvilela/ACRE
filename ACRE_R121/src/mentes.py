"""Quatro modelos de linguagem de domínio fechado. Aprendem o protocolo de investigação."""
import json, random, hashlib, copy, math
from pathlib import Path
import numpy as np
import torch
from torch import nn
from r111_paper import canonical,digest,need
BASE=Path(__file__).resolve().parents[1]
torch.set_num_threads(1)
MISSION={'version':'R111.8/1','markets':['spot','um','cm'],'objective':'Investigar mecanismos falsificáveis de mercado, custos, execução e transferência com informação disponível no instante da decisão. Carteiras independentes simuladas.','labels':'procedural-v1','scope':'PAPER'}
ID=digest(MISSION)
# O vocabulário é fechado. Nenhum texto da API entra em treino.
AXES={'market':3,'cost':4,'gap':4,'novelty':4,'stall':4,'evidence':4,'conflict':3,'peer':2,'flow':4,'shock':4}
TARGETS={
 'hermes':[['execucao','custo','replicacao','regime','mecanismo','transferencia']],
 'meduza':[['aguardar','local','consultar']],
 'metis':[['invent','archive','delegate','recombine','challenge','qualify','forecast','risk']],
 'daedalus':[['momentum1','momentum5','trade_imbalance','volatility'],['direto','contraste','condicional','interacao'],['curto','medio','longo']]}
TOK=[k+'='+str(i) for k,n in AXES.items() for i in range(n)]+[v for heads in TARGETS.values() for vs in heads for v in vs]
IDX={v:i for i,v in enumerate(TOK)}
FINGERPRINT=digest([ID,AXES,TOK,TARGETS,'GRU64/1'])
def tokens(state):
    return [IDX[k+'='+str(v)] for k,v in zip(AXES,state,strict=True)]
def teacher(s):
    m,c,g,n,t,e,d,p,f,v=s
    h=2 if d==2 else 1 if c==3 else 3 if v==3 else 5 if p and e>=2 else 0 if g<2 else 4
    u=2*g+n+t+d-e
    z=0 if u<3 else 2 if u>=8 and g>0 else 1
    a=4 if d==2 else 7 if c==3 else 2 if t>=2 and not p else 5 if e==3 else 3 if p and n<2 else 1 if t==1 else 6 if f==3 else 0
    feat=2 if f>=3 else 3 if v==3 else 0 if v>1 else 1
    mode=1 if d==2 else 2 if c>1 else 3 if p and f else 0
    horizon=2 if c==3 else 0 if v==3 else 1
    return dict(hermes=[h],meduza=[z],metis=[a],daedalus=[feat,mode,horizon])
class Language(nn.Module):
    def __init__(self,name):
        super().__init__()
        self.spec=TARGETS[name]
        self.embed=nn.Embedding(len(TOK),24)
        self.recurrent=nn.GRU(24,64,batch_first=True)
        self.proj=nn.ModuleList([nn.Linear(64,len(v)) for v in self.spec])
        self.links=[torch.tensor([IDX[t] for t in vs]) for vs in self.spec]
    def forward(self,words,labels=None):
        _,h=self.recurrent(self.embed(words))
        logits=[]
        for j,head in enumerate(self.proj):
            y=head(h[-1]);logits.append(y)
            if j+1<len(self.proj):
                ix=y.argmax(1) if labels is None else labels[:,j]
                _,h=self.recurrent(self.embed(self.links[j][ix])[:,None,:],h)
        return logits
def curriculum():
    rng=random.Random(118008)
    seen=set()
    for n in [16384,2048,4096,2048]:
        states=[]
        while len(states)<n:
            s=tuple(rng.randrange(k) for k in AXES.values())
            if len(seen)>=22528 and s[1]!=3 and s[-1]!=3:continue
            if s not in seen:states.append(s);seen.add(s)
        yield states
@torch.inference_mode()
def metric(model,pair):
    x,y=pair
    pr=torch.cat([torch.stack([z.argmax(1) for z in model(part)],dim=1) for part in x.split(512)])
    return {'n':len(y),'exact':(pr==y).all(1).float().mean().item(),'per_token':(pr==y).float().mean(0).tolist(),
            'false_wait':int(((pr[:,0]==0)&(y[:,0]==2)).sum()) if model.spec==TARGETS['meduza'] else None}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def train(folder):
    folder=Path(folder);folder.mkdir(exist_ok=True,parents=True)
    need(not list(folder.iterdir()),'Destino de treino deve ser novo')
    torch.use_deterministic_algorithms(True)
    splits=list(curriculum())
    report=dict(mission=ID,vocabulary=FINGERPRINT,origin='random_init',scope='currículo sintético de decisões e gramática, sem resultados de carteira',torch=torch.__version__,splits=[{'n':len(s),'sha':digest(s)} for s in splits],models={})
    for i,name in enumerate(TARGETS):
        seed=111800+i;torch.manual_seed(seed)
        data=[(torch.tensor([tokens(r) for r in split]),torch.tensor([teacher(r)[name] for r in split])) for split in splits]
        net=Language(name)
        pre=metric(net,data[2])
        opt=torch.optim.AdamW(net.parameters(),lr=.005)
        x,y=data[0]; history=[];best=-1
        for epoch in range(1,13):
            net.train()
            for ids in torch.randperm(len(x)).split(256):
                opt.zero_grad(set_to_none=True)
                loss=sum(nn.functional.cross_entropy(o,y[ids,j]) for j,o in enumerate(net(x[ids],y[ids])))
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(),1.0);opt.step()
            net.eval();val=metric(net,data[1])['exact'];history.append(val)
            if val>best:best=val;chosen=epoch;state=copy.deepcopy(net.state_dict())
        net.load_state_dict(state);f=folder/(name+'.npz')
        np.savez_compressed(f,**{k:v.numpy() for k,v in state.items()})
        record=dict(parameters=sum(p.numel() for p in net.parameters()),seed=seed,epochs=history,selected=chosen,initial_test=pre,test=metric(net,data[2]),stress=metric(net,data[3]),sha256=sha(f))
        print(name,record['parameters'],pre['exact'],record['test'],record['stress'],flush=True)
        report['models'][name]=record
    (folder/'treino.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
class Minds:
    def __init__(self,folder=BASE/'pesos'):
        folder=Path(folder)
        self.report=r=json.loads((folder/'treino.json').read_text())
        need(r['mission']==ID and r['vocabulary']==FINGERPRINT and r['origin']=='random_init','Identidade neural')
        self.nets={}
        for name in TARGETS:
            net=Language(name);path=folder/(name+'.npz')
            need(not path.is_symlink() and sha(path)==r['models'][name]['sha256'],'Pesos incompatíveis')
            with np.load(path,allow_pickle=False) as f:
                need(all(np.isfinite(f[k]).all() for k in f.files),'Pesos não finitos')
                net.load_state_dict({k:torch.as_tensor(f[k]) for k in f.files},strict=True)
            self.nets[name]=net.eval()
    @torch.inference_mode()
    def infer(self,states):
        words=torch.tensor([tokens(s) for s in states])
        out=[{} for _ in states]
        for name,net in self.nets.items():
            probs=[o.softmax(1).tolist() for o in net(words)]
            for i,row in enumerate(out):row[name]=[dict(zip(v,b[i])) for v,b in zip(TARGETS[name],probs)]
        return out
if __name__=='__main__':
    import sys
    train(sys.argv[1])
