"""R112. Adaptador experimental para inferência em PAPER. Contratos e pesos congelados."""
from pathlib import Path
from collections import Counter
from decimal import Decimal as D
import math, hashlib, json
import torch
from time import perf_counter
from torch.nn import functional as F
import olimpo as oi, g3
from olimpo import Grammar,L,IDS
from mentes import ID
from funding import paused
from r111_wallet import INITIAL
from r111_paper import features, FEE, need, digest, evaluate
from economia import screen
ROOT=Path(__file__).resolve().parents[1]
NETS=ROOT/'redes'
GOALS=oi.HEADS['hermes']['focus']
DOM=g3.DOM
def load_g3(path,run,expected):
    need(g3.sha(path)==expected,'CHAOS SHA-256')
    ck=torch.load(path,map_location='cpu',weights_only=True)
    need(ck['run']==run and run['profile']=='main' and run['seed']==42 and ck['scope']=='shadow_only'
         and ck['spec_sha']==g3.digest(g3.SPEC),'candidato G3 divergente')
    net=g3.Chaos()
    g3.bind(net,ck['spec'],ck['weights'])
    return net.eval()
def rollout(net,x,market):
    n=len(x)
    g=[Grammar(m) for m in market]
    seq=torch.zeros((n,L),dtype=torch.long,device=x.device)
    seq[:,0]=IDS['BOS']
    cache=[None]*len(net.blocks)
    step=0
    for j in range(1,L):
        z=net.word(seq[:,j-1:j])
        if j==1:z=torch.cat((net.input(x),z),1)
        z=z+net.position[step:step+z.size(1)]
        step+=z.size(1)
        b,t,d=z.shape
        for ix,layer in enumerate(net.blocks):
            q,k,v=layer.qkv(layer.norm1(z)).view(b,t,3,layer.h,d//layer.h).permute(2,0,3,1,4).unbind(0)
            if j!=1:
                pk,pv=cache[ix]
                k=torch.cat((pk,k),2)
                v=torch.cat((pv,v),2)
            cache[ix]=k,v
            y=F.scaled_dot_product_attention(q,k,v,is_causal=(j==1))
            z=z+layer.proj(y.transpose(1,2).reshape(b,t,d))
            z=z+layer.ffn(layer.norm2(z))
        s=net.heads['program'](net.norm(z[:,-1]))
        need(torch.isfinite(s).all(),'logits não finitos do DAEDALUS')
        toks=[]
        for a,row in zip(g,s.tolist()):
            w=max(a.choices(),key=lambda w:row[IDS[w]])
            a.push(w)
            toks.append(IDS[w])
        seq[:,j]=torch.tensor(toks,device=x.device)
        if all(not a.pending for a in g):break
    return seq,[a.policy() for a in g]

def clamp(x):return min(1.,max(0.,x))
def technical(e,m):
    """Janela de oito quadros de fita. Derivadas em pontos-base. Nenhum acesso a k+1."""
    rows=[]
    for k in range(e.k-7,e.k+1):
        q=e.frames[k]['quotes'][m]
        if k:
            z={n:float(v) for n,v in features(e.frames,k,m,e.specs).items()}
        else:
            b,s=float(q['bids'][0][0]),float(q['asks'][0][0])
            z=dict(momentum1=0,momentum5=0,spread=2*(s-b)/(s+b),volatility=0,trade_imbalance=0,funding=float(q.get('funding',0)))
        bid,ask=[sum(float(px)*float(n) if m!='cm' else float(n)*float(e.specs[m]['contract_size']) for px,n in q[side][:5]) for side in ('bids','asks')]
        flow=z['trade_imbalance'];fee=float(FEE[m])*1e4;vol=z['volatility']*1e4
        r=1e4*z['momentum1'];mom=1e4*z['momentum5'];spread=1e4*z['spread']
        rev=r*mom<0
        # Profundidade relativa à média das duas pontas na janela disponível até este quadro.
        rows.append(([m==v for v in oi.MARKETS]+[r/10,mom/25,flow,spread/12,vol/10,(2*fee+spread)/32,
          fee/10,z.get('basis',0)*1e4/15,z['funding']*1e4/6,(bid-ask)/max(bid+ask,1e-9),0,abs(r)>3*vol,0,rev],
          min(bid,ask),2 if rev else int(flow*mom<0)))
        window=rows[-5:]
        rows[-1][0][13]=min(bid,ask)/max(1e-9,sum(t[1] for t in window)/len(window))/6
        rows[-1][0][15]=sum(t[0][5] for t in window)/len(window)
    return rows

def capital(e,a):
    w=e.w.state(a.id,a.market)
    return float(D(w['balance'])/D(INITIAL[a.market])),w['frozen']
def encode(e,a,rows):
    m=a.market;p=a.project
    age=(e.k-p['start'])/600
    pending=e.agora.pending
    own=bool(pending and pending[0]['actor']==a.id)
    qage=(e.k-(pending[0].get('asof',pending[0]['frame']) if own else e.k))/60
    w,frozen=capital(e,a)
    tries=len(p['evidence']);ev=min(3,tries);stall=min(3,p['stall'])
    last=p['last'] or {};v=float(last.get('net') or 0)/float(INITIAL[m])
    # last_fees usa a mesma escala de last_net na R121, em relação ao capital inicial do mercado.
    last_fee=float(FEE[m])*1000 if tries else 0
    if getattr(e,'cfg',{}).get('taxas121'):
        school=getattr(getattr(e,'finance',None),'school',None)
        if school:
            settled=school.books[a.id]['last'] or {}
            last={'net':settled.get('liquido'),'fees':settled.get('taxas')}
            v=float(last.get('net') or 0)/float(INITIAL[m])
        last_fee=min(1.,float(D(last.get('fees') or 0)/D(INITIAL[m]))*10000)
    fixed=[bool(a.inbox),max(-1.,min(1.,v*10000)),last_fee,
       min(p['refuted'],8)/8,p['qualified'],bool(a.notes.get('disagree')),bool(e.team(a.id)),w,frozen,
       paused(e.frames[e.k],m),len(e.pending)/len(e.agents),*[p['objective']==x for x in GOALS],qage>1]
    # Os campos de projeto são contexto corrente, fixo ao longo da janela de mercado, como no treino.
    return [row+[age,qage,own,min(3,stall+int(clash>0)+int(not tries))/3,(3-ev)/3,stall/3,ev/3,clash/2]+fixed for row,_,clash in rows]

def cards(e,a,focus,obs):
    # Seis domínios sem reposição. Permutação reproduzível independente do RNG de ação.
    src={'execucao':0,'custo':1,'replicacao':4,'regime':5,'mecanismo':2,'transferencia':3}[focus]
    dest=sorted((j for j in range(8) if j!=src),key=lambda j:digest([e.seed,e.tick,a.id,j]))[:6]
    past=a.notes.setdefault('associations',Counter());trials=len(a.project['evidence'])
    return [[int(j==src) for j in range(8)]+[int(j==d) for j in range(8)]+[
          min(1.,past[d]/4),1,False,clamp(float(2*FEE[a.market]+obs['spread'])*250),
          min(1.,len({z for _,z in a.inbox})/6),1/(1+trials),min(1.,(e.k-a.project['start'])/600)] for d in dest]

class Ensemble:
    def __init__(self,scale='full',chaos=True):
        need(ID==oi.HF2 and oi.FIELDS==g3.FIELDS and len(oi.FIELDS)==43,'missão ou MV43')
        reg=oi.read(NETS/'par_chaos_s42.json')
        need(reg['controle']==oi.read(NETS/'cuda-main-s42/vinculo.json'),'vínculo entre campanhas')
        self.nets={};self.ids={};self.scale=scale;self.chaos=chaos
        for n in oi.NAMES:
            d=NETS/('main-'+scale+'-s42')/n
            h=reg['controle']['arms'][scale]['weights'][n];m=oi.read(d/'done.json')
            need(m['sha256']==h and m['run']['seed']==42 and m['run']['profile']=='main' and m['spec']==oi.contract(n,scale),'peso principal')
            self.nets[n]=oi.load_candidate(d/'candidate.pt',h,n,scale);self.ids[n]=h
        if chaos:
            d=NETS/'cuda-main-s42'
            self.nets['chaos']=load_g3(d/'CHAOS_G3.pt',oi.read(d/'run.json'),reg['chaos_peso'])
            self.ids['chaos']=reg['chaos_peso']
        n=sum(oi.nparams(v) for v in self.nets.values())
        need(n==(28500000 if scale=='full' else 4676232)+8000000*chaos,'parâmetros')
        self.report=dict(vocabulary=digest([oi.FIELDS,oi.HEADS,g3.SPEC if chaos else None]),parameters=n,
           weights=self.ids,scale=scale,trained_on_live=False,adapter='mv43-paper/1',seed=42)
        for net in self.nets.values():net.requires_grad_(False)
    @torch.inference_mode()
    def batch(self,e,agents,obs):
        if not agents:return []
        need(e.k>=7,'aquecimento')
        t={m:technical(e,m) for m in obs}
        x=torch.tensor([encode(e,a,t[a.market]) for a in agents],dtype=torch.float32).clamp(-4,4)
        need(x.shape==(len(agents),8,43) and torch.isfinite(x).all(),'entrada MV43')
        hints=[{'x_sha':hashlib.sha256(row.numpy().tobytes()).hexdigest()} for row in x]
        runtime=getattr(self,'runtime119',None)
        if runtime:x=x.to(runtime.device)
        for name in oi.NAMES[:3]:
            started=perf_counter()
            scores=self.nets[name](x)
            for h in hints:h[name]=[]
            for head,labels in oi.HEADS[name].items():
                need(torch.isfinite(scores[head]).all(),'logits')
                for h,p in zip(hints,scores[head].softmax(-1).tolist()):h[name].append(dict(zip(labels,p,strict=True)))
            if runtime:runtime.stamp(name,started)
        def pick(d):return max(d,key=d.get)
        # O CHAOS produz uma sugestão. O motor de pesquisa cria a contraprova, nunca uma ordem real.
        if self.chaos:
            c=torch.tensor([cards(e,a,pick(h['hermes'][0]),obs[a.market]) for a,h in zip(agents,hints)],dtype=torch.float32)
            started=perf_counter()
            suggestions=g3.shadow(self.nets['chaos'],x,c.to(x.device))
            if runtime:runtime.stamp('chaos',started)
        else:suggestions=[{'acao':'desligado'}]*len(agents)
        started=perf_counter()
        seq,pol=rollout(self.nets['daedalus'],x,[a.market for a in agents])
        if runtime:runtime.stamp('daedalus',started)
        x=x.cpu();seq=seq.cpu()
        for i,(a,h,v,p) in enumerate(zip(agents,hints,suggestions,pol,strict=True)):
            if getattr(e,'science',None) and e.cfg['gradiente']:
                from plasticidade import detach_sample
                detach_sample(e,a,x[i],c[i],seq[i])
            h.update(chaos=v,bound_project=a.project['id'],program=p,**{k:pick(h[n][l]) for n in oi.NAMES[:3] for l,k in enumerate(oi.HEADS[n])})
            if self.chaos:h['cartoes_sha']=hashlib.sha256(c[i].numpy().tobytes()).hexdigest()
            e.c['g3_'+v['acao']]+=1
            e.c['metis_'+h['constraint']]+=1
            e.c['route_'+h['route']]+=1
        e.c['mv43']+=len(agents)
        e.log('inferencia',dict(primeiro=e.k-7,ultimo=e.k,saidas=[dict(ator=a.id,projeto=a.project['id'],
          **{k:v for k,v in h.items() if k not in oi.NAMES}) for a,h in zip(agents,hints)]))
        return hints
