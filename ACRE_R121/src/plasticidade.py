"""R115. Ajuste compartilhado em cópias das redes. Apenas resultados PAPER já fechados e revisados."""
from collections import defaultdict,deque,Counter
from pathlib import Path
import hashlib,math
import torch
from torch.nn import functional as F
import olimpo as oi
from r111_paper import need,digest
from decimal import Decimal as D

NAMES=(*oi.NAMES,'chaos')
def signature(net):
    h=hashlib.sha256()
    for name,v in net.state_dict().items():
        h.update(name.encode());h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def fingerprints(nets):return {n:signature(v) for n,v in nets.items()}
def target(tag,v):return oi.HEADS[tag[0]][tag[1]].index(v)
def detach_sample(e,a,x,c,seq):
    # Tensores de inferência não atravessam a fronteira do autograd.
    a.notes['_mv115']=(x.tolist(),c.tolist(),seq.tolist())

def objective(name,net,samples):
    device=next(net.parameters()).device
    x=torch.tensor([q['x'] for q in samples],device=device,dtype=torch.float32)
    if name=='daedalus':
        toks=torch.tensor([q['seq'] for q in samples],device=device,dtype=torch.long)
        y=toks[:,1:];valid=(y!=oi.IDS['PAD'])
        scores=net(x,toks[:,:-1])['program']
        nll=F.cross_entropy(scores.transpose(1,2),y,reduction='none')
        # Reforço limitado da sequência realmente emitida; sem imitar uma posição perdedora.
        w=torch.tensor([q['recompensa'] for q in samples],device=device)
        return ((nll*valid).sum(1)/valid.sum(1).clamp_min(1)*w).mean()
    if name=='chaos':
        scores,ref=net(x,torch.tensor([q['c'] for q in samples],device=device,dtype=torch.float32))
        return F.cross_entropy(scores,torch.tensor([q['cartao'] for q in samples],device=device))
    scores=net(x)
    return sum(F.cross_entropy(s,torch.tensor([target((name,head),q[head]) for q in samples],device=device))
               for head,s in scores.items())/len(scores)

def step_checked(net,name,train,guard):
    """SGD integral. Guarda posterior, separada por tempo. Um passo rejeitado restaura cada tensor."""
    with torch.no_grad():before=float(objective(name,net,guard))
    need(math.isfinite(before),'guarda inválida')
    net.zero_grad(set_to_none=True)
    with torch.enable_grad():
        loss=objective(name,net,train)
        need(torch.isfinite(loss).item(),'perda não finita')
        loss.backward()
        norm=float(torch.nn.utils.clip_grad_norm_(net.parameters(),.25,error_if_nonfinite=True))
    old=[p.detach().clone() for p in net.parameters()]
    accepted=False
    try:
        with torch.no_grad():
            for p in net.parameters():
                if p.grad is not None:p.add_(p.grad,alpha=-.002)
            after=float(objective(name,net,guard))
            delta=math.sqrt(sum(float((p-q).square().sum()) for p,q in zip(net.parameters(),old)))
            accepted=bool(math.isfinite(after) and 0<delta<=.000501 and after<before-1e-8)
    finally:
        if not accepted:
            with torch.no_grad():
                for p,q in zip(net.parameters(),old):p.copy_(q)
        net.zero_grad(set_to_none=True)
    return dict(rede=name,antes=before,depois_candidato=after,treino=float(loss.detach()),norma=norm,
                delta_l2=delta if accepted else 0.,aceito=accepted)

class Trainer:
    def __init__(self,e,enabled):
        self.e=e;self.enabled=enabled;self.bank=defaultdict(lambda:deque(maxlen=256))
        self.wait={};self.accept=Counter();self.attempt=Counter();self.last=Counter()
        for model in e.minds.nets.values():model.requires_grad_(enabled)
        self.start=fingerprints(e.minds.nets);self.current=dict(self.start)
        self.n=sum(p.numel() for model in e.minds.nets.values() for p in model.parameters() if p.requires_grad)
        e.log('pesos_iniciais',dict(sha=self.start,treinaveis=self.n))
    def planned(self,j,a):
        if self.enabled:self.wait[j['id']]=a.notes['_mv115']
    def observe(self,j,r,other,diagnosis):
        raw=self.wait.pop(j['id'],None)
        if raw is None or not r['valid'] or not diagnosis.get('proof'):return
        if r['state']=='flat' and j['origin']=='chaos' and other and other['valid'] and other['state']=='closed':
            import g3
            x,c,seq=raw
            dest=g3.DOM.index(j['research']['g3']['associacao'])
            idx=next(i for i,v in enumerate(c) if v[8+dest])
            self.bank['chaos'].append(dict(id=j['id'],inicio=j['start'],publicacao=self.e.k,x=x,c=c,
                      cartao=idx if D(other['flat_delta_native'])<0 else 6))
        if r['state']!='closed':return
        x,c,seq=raw
        net=D(r['flat_delta_native']);win=net>0;fees=D(r['account']['fees'])
        cost=not win and net+fees>0
        vague=other is None or not other.get('valid') or other['state']!='closed'
        improve=not vague and net>D(other['flat_delta_native'])
        why=j['origin']
        op={'peer_recombine':'recombine','genius':'archive','qualification':'qualify','contract':'delegate',
            'counter_signal':'challenge','replica115':'qualify','refutacao115':'challenge'}.get(why,'invent')
        row=dict(id=j['id'],proof=diagnosis['proof'],inicio=j['start'],publicacao=self.e.k,x=x,c=c,seq=seq,
                 recompensa=max(-1.,min(1.,float(net/max(fees,D('1e-12'))))),
                 focus='replicacao' if win else 'custo' if cost else 'regime',
                 refute='outra_autora' if win else 'taxas' if cost else 'inversao',
                 route='local' if win or cost or not vague else 'consultar',
                 reason='evidencia_local' if win or cost or not vague else 'lacuna',
                 action=op if win and improve else 'qualify' if win else 'risk' if cost else 'challenge',
                 constraint='livre' if win else 'custo' if cost else 'livre')
        for n in oi.NAMES[:3]:self.bank[n].append(row)
        if why=='daedalus' and digest(j['policy'])==j['research']['program']:
            self.bank['daedalus'].append(row)
        if why=='chaos' and not vague and net!=D(other['flat_delta_native']):
            import g3
            dest=g3.DOM.index(j['research']['g3']['associacao'])
            idx=next(i for i,v in enumerate(c) if v[8+dest])
            row['cartao']=idx if improve and win else 6
            self.bank['chaos'].append(row)
    def train(self):
        e=self.e
        if not self.enabled or e.tick%10:return
        for name in NAMES:
            bank=list(self.bank[name])
            if len(bank)<4:continue
            # Lotes separados por início e publicação; nunca ajustar em episódio aberto.
            end=max(v['inicio'] for v in bank)
            if end<=self.last[name]:continue
            valid=[v for v in bank if v['inicio']>=end-25][-6:]
            prior=[v for v in bank if v['publicacao']<min(u['inicio'] for u in valid)]
            if len(prior)<2:continue
            train=prior[-12:];self.last[name]=end
            net=e.minds.nets[name];self.attempt[name]+=1
            if getattr(self.e,'runtime119',None):
                self.e.runtime119.submit(self,name,train,valid)
                continue
            row=step_checked(net,name,train,valid)
            row['sha_antes']=self.current[name]
            if row['aceito']:
                self.accept[name]+=1;self.current[name]=signature(net)
            row.update(sha_depois=self.current[name],ajuste=[q['id'] for q in train],
                       guarda=[q['id'] for q in valid])
            e.log('gradiente',row)
    def summary(self):
        return dict(ativos=self.enabled,parametros=self.n,tentativas=dict(self.attempt),aceitos=dict(self.accept),
                    sha_inicial=self.start,sha_final=self.current,escopo='PAPER derivado de provas liquidadas, com guarda temporal')
