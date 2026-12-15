"""CERBEROS G1 Medium + G2 Warm + TRÊS G3 regime_real da missão R109.
Aplica os especialistas somente a regressões sobre resultados PAPER já conhecidos.
O resíduo Large e o roteamento são locais. Sem permissão de execução ou alteração de saldo.
"""
from collections import defaultdict,Counter
from pathlib import Path
import math,json,hashlib,numpy as np,torch
import legado115 as old
from r111_paper import need,digest,FEE
from decimal import Decimal as D

FOLDER=Path(__file__).resolve().parents[1]/'redes/cerberos'
ST=Path('/mnt/sherlock-ssd/ChainArtex-Cognition/ACRE-ST-040')
R8=ST/'R8-COGNITION/treinamento/fundacao/foundation_r8.pt'
HASH='2edcc73ea8530573304c60e88d2552a71f13e711a0723ea2bc47d54574ec4c56'
PROGRAMS=[[['cross',1,2,7]],[['square',3,1,7]],[['hinge',1,3,7]],[['tanh',1,2,12]]]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def available(path=None):
    p=path or R8
    if not p.exists():return False
    need(p.is_file() and not p.is_symlink() and sha(p)==HASH,'Fundação R8 alterada, CERBEROS não iniciado')
    return True
def load(m,p,checksum,key='state'):
    need(sha(p)==checksum,'Peso CERBEROS divergente')
    data=torch.load(p,weights_only=True,map_location='cpu')
    m.load_state_dict(data[key],strict=True)
    need(all(torch.isfinite(t).all().item() for t in m.state_dict().values()),'Peso CERBEROS não finito')
    return m.eval().requires_grad_(False)
def vector(m,obs,d):
    return [math.tanh(float(obs['momentum5'])*d/float(FEE[m])),float(obs['trade_imbalance'])*d,
            math.tanh(float(obs['volatility'])/float(FEE[m]))]
def raw(v,obs):
    m=v['mercado'];return vector(m,obs,v['direcao']),math.tanh(float(v['retorno'])/(2*float(FEE[m])))
def dataset(samples):
    xy=[raw(*s) for s in samples]
    return np.array([a for a,b in xy]),np.array([b for a,b in xy])
class Advisor:
    def __init__(self,mode):
        need(mode in ('completo','g2','cabecas'),'braço CERBEROS')
        self.mode=mode;identity=json.loads((FOLDER/'g3_experimental_identity.json').read_text())
        self.base=None
        if mode!='cabecas':
            need(available(),'Fundação R8 ausente em '+str(R8))
            self.base=load(old.CortexQuant(),R8,HASH)
        self.heads=[]
        for n in ['g1_medium','g2_medium_warm']:
            z=identity['history'][n]
            self.heads.append(load(old.Heads('medium'),FOLDER/z['file'],z['sha256']))
        self.g3=[load(old.Instrument('regime_real'),FOLDER/name,checksum) for name,checksum in sorted(identity['models'].items())]
        need(len(self.g3)==3 and sum(p.numel() for p in old.Residual().parameters())==63985,'CERBEROS Large')
        self.identity=dict(modo=mode,fundacao=HASH if self.base else None,g1='medium',g2='medium_warm',
                            g3=sorted(identity['models']),prior=old.PRIOR.tolist(),social_por_autora=63985,
                            escopo='somente proposta de investigação',manifesto=sha(FOLDER/'g3_experimental_identity.json'))
        self.records=defaultdict(list);self.stats=Counter();self.pools={};self.large={};self.pending={}
    def dataset(self,rows):
        if getattr(self,'relative',False):
            from decisao118 import dataset as new_data
            return new_data(rows)
        return dataset(rows)
    def latent(self,arr):
        if self.base is None:return torch.zeros((len(arr),1344))
        return old.encode_body(self.base,torch.tensor(np.stack([z[0] for z in arr]),dtype=torch.float32))
    @torch.no_grad()
    def predict(self,x,y):
        ctx,fold,ref,regimes=old.evidence_context(x,y,dict(shift=.5,budget=1.))
        arr=[old.evidence_features(x,y,p,ctx,fold,ref,regimes) for p in PROGRAMS]
        h=self.latent(arr);new,prev,extra=[torch.from_numpy(np.stack([r[k] for r in arr])) for k in (1,2,3)]
        g1=self.heads[0].tool(h,prev)[:,0];g2=self.heads[1].tool(h,new)[:,0]
        g3=torch.stack([m(h,new,extra)[:,0] for m in self.g3]).mean(0)
        hidden=torch.stack([m.hidden(h,new,extra) for m in self.g3]).mean(0)
        experts=torch.stack([g1,g2,g3],1).numpy()
        if hasattr(self,'instrumentos117'):experts=self.instrumentos117(h,new,prev,extra)
        need(np.isfinite(experts).all() and torch.isfinite(hidden).all(),'CERBEROS não finito')
        # Cabeça investigativa G2. Escolher qual atributo separa os desfechos já observados.
        qs=[]
        for j in range(3):
            groups=[]
            for ids in (x[:,j]<=np.median(x[:,j]),x[:,j]>np.median(x[:,j])):
                if ids.any():groups.append([int((y[ids]>0).sum()),int((y[ids]<=0).sum())])
            qs.append(old.q_input(groups,1,5))
        output=self.heads[1].q(self.latent(qs),torch.tensor(np.stack([r[1] for r in qs])))
        return experts,hidden.numpy(),[r[5] for r in arr],(output[:,0]+.35*output[:,1]).tolist(),ref
    def refresh(self,e,m,rows):
        # Uma observação por quadro-desenho. Elimina clones e limita a janela a 48 amostras.
        seen=set();data=[]
        for s in reversed(rows):
            v=s[0];k=(v['inicio'],v['direcao'])
            if k in seen:continue
            seen.add(k);data.append(s)
            if len(data)==48:break
        if len(data)<12:return
        data.reverse();ids=[v['id'] for v,_ in data];context=digest(ids)
        if self.pools.get(m,{}).get('context')==context:return
        x,y=self.dataset(data);experts,h,sig,qs,ref=self.predict(x,y)
        weights=np.stack([old.route(self.records[m],v,context) for v in sig])
        prior=experts@old.PRIOR;mix=(weights*experts).sum(1)
        if self.mode=='g2':mix=experts[:,1]
        self.pools[m]=dict(context=context,x=x,y=y,h=h,sig=sig,qs=qs,ref=ref,exp=experts,mix=mix,ate=e.k)
        if hasattr(self,'contexto117'):self.contexto117(m,self.pools[m],weights)
        self.stats['rodadas']+=1
        e.log('cerberos115',dict(mercado=m,ids=ids,ate=e.k,especialistas=experts.tolist(),perguntas=qs,
             pesos=weights.tolist(),mistura=mix.tolist(),fixo=prior.tolist(),modo=self.mode))
    def observe(self,m,v,obs):
        # Avaliação prospectiva apenas no bloco posterior ao ajuste dos instrumentos.
        self._observe_pool(m,v,obs,self.pools.get(m))
    def _observe_pool(self,m,v,obs,pool):
        if not pool or v['inicio']<=pool['ate']:return
        key=(m,pool['context']);q=self.pending.setdefault(key,[])
        if len(q)>=4 or any(r['inicio']==v['inicio'] for r,_ in q):return
        q.append((v,obs))
        if len(q)!=4:return
        x,y=pool['x'],pool['y'];px,py=self.dataset(q);b=old.mse(pool['ref'](x,y,px),py)
        for k,p in enumerate(PROGRAMS):
            truth=old.bounded_gain(b,old.mse(old.math_tool(p,x,y,px),py),py)
            row=dict(key=digest([key,k]),context=key[1],expert=pool['exp'][k].tolist(),sig=pool['sig'][k].tolist(),
                     h=pool['h'][k].tolist(),y=truth)
            self.records[m].append(row)
            for n,val in zip(['G1','G2','G3','mistura'],row['expert']+[float(pool['mix'][k])]):
                self.stats['erro_'+n]+=abs(truth-val)
            self.stats['observacoes']+=1
        self.records[m]=self.records[m][-128:]
    def advise(self,m,obs,d,p,change,actor):
        pool=self.pools.get(m)
        if not pool:return change
        self.stats['consultas']+=1;hist=self.records[m]
        if actor not in self.large:self.large[actor]=(old.Residual(),0)
        model,last=self.large[actor]
        if self.mode!='g2' and len(hist)>=8 and self.stats['observacoes']-last>=8:
            trial=old.train_trial(model,hist[-12:-4])
            if old.errors(trial,hist[-4:])<old.errors(model,hist[-4:]):
                model=trial;self.stats['social_aceito']+=1
            self.large[actor]=model,self.stats['observacoes']
        s=pool['mix'].copy()
        if self.mode!='g2':
            with torch.no_grad():s+=model(torch.from_numpy(pool['h'])).numpy()
            s+=np.array([old.external(hist,sig,pool['context']) for sig in pool['sig']])
        j=int(s.argmax());self.stats['instrumento_'+str(j)]+=1
        if hasattr(self,'sugestoes117'):self.sugestoes117(m,obs,d,p,pool,s)
        if getattr(self,'relative',False):
            edit=self.comparison['mudancas']['adaptado']
            if edit!=change:self.stats['mudancas']+=1
            return edit
        x,y=pool['x'],pool['y'];vx=np.array([vector(m,obs,d)])
        predicted=float(old.math_tool(PROGRAMS[j],x,y,vx)[0])
        focus=int(np.argmax(pool['qs']))
        # Sugestão exclusivamente para o par em laboratório, respeitando o lado permitido no Spot.
        if predicted>=0:edit='saida' if p['exit']!='0' else 'prazo'
        elif focus==2:edit='custo'
        elif m!='spot':edit='lado'
        else:edit='prazo'
        if edit!=change:self.stats['mudancas']+=1
        return edit
    def summary(self):
        return dict(self.identity,**dict(self.stats),**{'mae_'+n:self.stats['erro_'+n]/max(1,self.stats['observacoes']) for n in ['G1','G2','G3','mistura']})|{'rodadas':self.stats['rodadas']}
