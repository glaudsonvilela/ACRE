"""R117. Cópias dos cinco especialistas de instrumentos e guarda temporal independente."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import os
import numpy as np
import torch
from torch.nn import functional as F
from plasticidade import fingerprints,signature
from r111_paper import need,digest
from cerberos115 import PROGRAMS,old,sha

NAMES=('G1','G2','G3_11091','G3_11092','G3_11093')
TOTAL=1380751
RATE=.002
TOL=.002
NORM=.25
MAX_DRIFT=.02
def pack(h,arr):
    new,prev,extra=[torch.from_numpy(np.stack([r[k] for r in arr])) for k in (1,2,3)]
    return (h.detach(),new,prev,extra)
def infer(net,name,X):
    h,new,prev,extra=X
    args=(h,prev) if name=='G1' else (h,new) if name=='G2' else (h,new,extra)
    return net(*args)[:,0]
def merge(rows):
    return tuple(torch.cat(x) for x in zip(*(q.X for q in rows))),torch.cat([q.y for q in rows])
def error(net,name,batch):
    with torch.no_grad():return float((infer(net,name,batch[0])-batch[1]).abs().mean())
def distance(net,ref):
    with torch.no_grad():
        return sum(float((a-b).square().sum()) for a,b in zip(net.parameters(),ref.parameters()))**.5
@dataclass
class Group:
    context:str
    before:int
    after:int
    X:tuple
    y:torch.Tensor
def mathematical(advisor,seed=117319):
    """Sonda de retenção. Etiquetas calculadas em consultas disjuntas do ajuste de cada regressão."""
    rng=np.random.default_rng(seed);arr=[];truth=[]
    for j in range(16):
        x=rng.normal(0,.72,(72,3))
        a,b,c=x.T
        u=[a*b,c*c,np.maximum(a-c,0),np.tanh(a+b),np.sin(2*a),b+c,a*c+b*b,np.abs(b-c)][j%8]
        y=np.tanh(.15*a-.1*b+.75*u+.03*rng.normal(size=72))
        px,py=x[36:],y[36:];x,y=x[:36],y[:36]
        ctx=old.evidence_context(x,y,dict(shift=.5,budget=1.))
        b0=old.mse(ctx[2](x,y,px),py)
        for p in PROGRAMS:
            arr.append(old.evidence_features(x,y,p,*ctx))
            truth.append(old.bounded_gain(b0,old.mse(old.math_tool(p,x,y,px),py),py))
    with torch.no_grad():return pack(advisor.latent(arr),arr),torch.tensor(truth,dtype=torch.float32)
def update(name,net,origin,learning,validation,bench,limit):
    initial=signature(net)
    before=error(net,name,validation)
    trial=deepcopy(net)
    trial.zero_grad(set_to_none=True)
    with torch.enable_grad():
        loss=F.smooth_l1_loss(infer(trial,name,learning[0]),learning[1],beta=.08)
        if not torch.isfinite(loss):return dict(aceito=False,motivo='nao_finito',sha_antes=initial,sha_depois=initial)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(trial.parameters(),NORM)
        if not torch.isfinite(norm):return dict(aceito=False,motivo='nao_finito',sha_antes=initial,sha_depois=initial)
        with torch.no_grad():
            for p in trial.parameters():
                if p.grad is not None:p.add_(p.grad,alpha=-RATE)
    delta=distance(trial,net);drift=distance(trial,origin)
    after=error(trial,name,validation);ret=error(trial,name,bench)
    if not np.isfinite([delta,drift,after,ret,before]).all():
        return dict(aceito=False,motivo='nao_finito',sha_antes=initial,sha_depois=initial)
    why=('norma' if not 0<delta<=.000501 or drift>MAX_DRIFT else 'retencao' if ret>limit+TOL
         else 'validacao' if after>=before-1e-8 else 'aceito')
    if why=='aceito':net.load_state_dict(trial.state_dict(),strict=True)
    return dict(aceito=why=='aceito',motivo=why,antes=before,candidato=after,retencao_candidata=ret,
                norma=float(norm),passo=delta,desvio=drift,sha_antes=initial,sha_depois=signature(net))
def save_weights(file,nets):
    temp=file.with_suffix('.pt.part')
    with temp.open('xb') as f:
        torch.save({n:v.state_dict() for n,v in nets.items()},f)
        f.flush();os.fsync(f.fileno())
    os.replace(temp,file)
    return sha(file)

class Learning:
    def __init__(self,advisor):
        models=[h.tool for h in advisor.heads]+advisor.g3
        self.fixed=dict(zip(NAMES,models,strict=True))
        self.nets={name:deepcopy(net).requires_grad_(True) for name,net in self.fixed.items()}
        need(all(not p.requires_grad for net in [*self.fixed.values(),*[h.q for h in advisor.heads]] for p in net.parameters()),'referências alteradas')
        self.n=sum(p.numel() for net in self.nets.values() for p in net.parameters() if p.requires_grad)
        need(self.n==TOTAL,'dimensões CERBEROS')
        self.bench=mathematical(advisor)
        self.baseline={name:error(net,name,self.bench) for name,net in self.fixed.items()}
        self.retention=dict(self.baseline);self.orig=fingerprints(self.fixed)
        self.initial=dict(self.orig);self.current=dict(self.orig)
        self.history=[];self.seen=set();self.last=-1
        self.accept=Counter();self.tries=Counter();self.reject=Counter()
        self.waits=Counter();self.reason='aquecimento'
        self.previous=None;self.samples=0;self.scores=Counter();self.changed=0
    def restore(self,file,checksum,expected):
        need(not file.is_symlink() and file.is_file() and file.stat().st_size<8000000 and sha(file)==checksum,'CERBEROS corrompido')
        raw=torch.load(file,weights_only=True,map_location='cpu')
        need(set(raw)==set(self.nets),'estado incompleto')
        temp=deepcopy(self.nets)
        for name,net in temp.items():
            net.load_state_dict(raw[name],strict=True)
            need(distance(net,self.fixed[name])<=MAX_DRIFT and error(net,name,self.bench)<=self.baseline[name]+TOL,'retenção incompatível')
        need(fingerprints(temp)==expected,'assinatura do CERBEROS')
        self.nets=temp;self.previous=checksum
        self.initial=dict(expected);self.current=dict(expected)
        self.retention={n:error(v,n,self.bench) for n,v in temp.items()}
    def start(self):
        return dict(treinaveis=self.n,originais=self.orig,sha_inicial=self.initial,restaurado=self.previous,
            referencia_matematica=self.baseline,tolerancia=TOL,limite_desvio=MAX_DRIFT,passo=RATE,casos_matematicos=len(self.bench[1]))
    def score(self,g,original,current):
        need(g.context not in self.seen and g.before<g.after and g.y.numel()==len(PROGRAMS) and torch.isfinite(g.y).all(),'grupo temporal inválido')
        self.seen.add(g.context);self.history.append(g);self.history=self.history[-48:]
        self.samples+=1
        self.changed+=int(np.argmax(original['mistura'])!=np.argmax(current['mistura']))
        for tag,values in [('original',original),('adaptado',current)]:
            for name,z in values.items():
                self.scores[tag+'/'+name]+=float(np.mean(np.abs(z-g.y.numpy())))
    def split(self,now):
        # Se a terceira janela serve para validar as duas primeiras, incluir
        # as três na validação deixaria o treino vazio.
        known=sorted((g for g in self.history if g.after<=now),key=lambda g:(g.after,g.before,g.context))
        fresh=[g for g in known if g.before>=self.last]
        if not fresh:return [],[],'sem_grupo_novo'
        if len(known)<3:return [],[],'menos_de_tres_grupos'
        eligible=[g for g in fresh if known[1].after<g.before]
        if not eligible:return [],[],'sem_dois_grupos_anteriores'
        validation=eligible[-3:]
        prior=[g for g in known if g.after<min(z.before for z in validation)][-10:]
        need(len(prior)>=2 and len({v.context for v in prior+validation})==len(prior)+len(validation),
             'grupos de treino e validação inválidos')
        return prior,validation,'tentativa'
    def step(self,e):
        prior,fresh,self.reason=self.split(e.k)
        if not fresh:
            self.waits[self.reason]+=1
            return
        self.last=e.k
        train,test=merge(prior),merge(fresh);changes={}
        for name,net in self.nets.items():
            z=update(name,net,self.fixed[name],train,test,self.bench,self.baseline[name])
            need(z['sha_antes']==self.current[name],'peso sem procedência')
            self.tries[name]+=1;changes[name]=z
            if z['aceito']:
                self.accept[name]+=1;self.current[name]=z['sha_depois'];self.retention[name]=z['retencao_candidata']
            else:self.reject[z['motivo']]+=1
        e.log('ajuste117',dict(treino=[g.context for g in prior],validacao=[g.context for g in fresh],passos=changes))
    def summary(self):
        return dict(self.start(),sha_final=self.current,tentativas=dict(self.tries),aceitos=dict(self.accept),
            esperas=dict(self.waits),ultima_etapa=self.reason,recusas=dict(self.reject),retencao=self.retention,grupos=self.samples,escolhas_diferentes=self.changed,
            mae={k:v/self.samples for k,v in self.scores.items()})
    def check(self):
        need(fingerprints(self.fixed)==self.orig and fingerprints(self.nets)==self.current,'divergência dos pesos CERBEROS')
        need(all(error(v,n,self.bench)<=self.baseline[n]+TOL for n,v in self.nets.items()),'retenção reprovada')
