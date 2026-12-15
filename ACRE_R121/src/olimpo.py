"""Contrato de modelos, campos causais, gramática e verificação dos cabeçalhos."""
from pathlib import Path
import json, hashlib, os, sys, tempfile, time
import torch
from torch import nn
import torch.nn.functional as F
ROOT=Path(__file__).resolve().parents[1]
from r1115_execution import validate
from r111_paper import OPS
REV='OLYMPUS-II/1.0.0'
HF2='b1ce6cd379c166bafc6f086672f6ee5f8de1fca81f9868d0bd20cfe20d23a458'
NAMES=('hermes','meduza','metis','daedalus')
MARKETS=('spot','um','cm')
T=8
L=32
FIELDS="""spot um cm momentum1 momentum5 imbalance spread volatility cost fee basis funding book_skew depth_ratio
jump flow_mean reversal age query_age outstanding gap novelty stall evidence conflict peer
last_net last_fees refuted reproduction disagreement helper capital frozen funding_pause load
objective_execution objective_cost objective_replication objective_regime objective_mechanism objective_transfer
staleness""".split()
HOLD=(6,12,20,30,45,80)
WAIT=(2,3,4)
BUDGET=(100,200,300,500)
OPS_D='add sub mul min max gt lt neg abs if'.split()
LEAVES='momentum1 momentum5 trade_imbalance spread volatility funding basis 0 0.5 1 2 -1 0.0006 0.001'.split()
VOCAB=['PAD','BOS','EOS']+OPS_D+LEAVES+['h'+str(v) for v in HOLD]+['w'+str(v) for v in WAIT]+['b'+str(v) for v in BUDGET]
IDS={v:i for i,v in enumerate(VOCAB)}
HEADS={
 'hermes':{'focus':'execucao custo replicacao regime mecanismo transferencia'.split(),
           'refute':'profundidade taxas janela_independente inversao sinal_nulo outra_autora'.split()},
 'meduza':{'route':'aguardar local consultar'.split(),
           'reason':'risco pendencia contexto_vencido evidencia_local lacuna'.split()},
 'metis':{'action':'invent archive delegate recombine challenge qualify forecast risk'.split(),
          'constraint':'livre custo capital funding'.split()},
 'daedalus':{'program':VOCAB}}
# d_model, cabeças de atenção, largura de cada bloco FFN
FULL={'hermes':(128,4,[512]*3+[504]*2),'meduza':(192,6,[752]*2+[744]*3),
      'metis':(320,8,[1168]*7+[1160]),'daedalus':(512,8,[2080]*4+[2072])}
SMALL={'hermes':(64,4,[128]*2),'meduza':(80,4,[160]*2),
       'metis':(128,4,[384]*3),'daedalus':(256,8,[1024]*5)}
EXPECTED={'hermes':995708,'meduza':2196192,'metis':9305348,'daedalus':16002752}
def require(ok,reason):
    if not ok:raise ValueError(reason)
def canon(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(o):return hashlib.sha256(canon(o).encode()).hexdigest()
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(path,fun):
    path=Path(path)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(path.parent.resolve()==path.parent.absolute() and not path.is_symlink(),'redirecionamento')
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.writing-')
    try:
        with os.fdopen(fd,'w+b') as f:
            fun(f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def write(path,obj):atomic(path,lambda f:f.write((canon(obj)+'\n').encode()))
def read(p):return json.loads(Path(p).read_text())
def contract(name,scale):
    d,h,ffs=(FULL if scale=='full' else SMALL)[name]
    return dict(version=REV,mission='Mercado Vivo PAPER / formacao sintetica I',control=HF2,
        schema='mv43/1',name=name,scale=scale,inputs=FIELDS,history=T,markets=list(MARKETS),
        embedding=d,attention_heads=h,ffn=ffs,head_order=list(HEADS[name]),heads=HEADS[name],
        vocab=VOCAB if name=='daedalus' else [],max_tokens=L if name=='daedalus' else 0,
        semantics='preln-gelu-sdpa-v1',grammar='episteme/1-subset-oii1',trained_on_live=False)
def nparams(model):return sum(p.numel() for p in model.parameters() if p.requires_grad)
class Block(nn.Module):
    def __init__(self,d,h,ff):
        super().__init__()
        self.h=h
        self.norm1=nn.LayerNorm(d)
        self.qkv=nn.Linear(d,d*3)
        self.proj=nn.Linear(d,d)
        self.norm2=nn.LayerNorm(d)
        self.ffn=nn.Sequential(nn.Linear(d,ff),nn.GELU(),nn.Linear(ff,d))
    def forward(self,x,causal):
        b,t,d=x.shape
        q,k,v=self.qkv(self.norm1(x)).view(b,t,3,self.h,d//self.h).permute(2,0,3,1,4).unbind(0)
        y=F.scaled_dot_product_attention(q,k,v,is_causal=causal)
        x=x+self.proj(y.transpose(1,2).reshape(b,t,d))
        return x+self.ffn(self.norm2(x))
class Net(nn.Module):
    def __init__(self,name,scale='full'):
        super().__init__()
        require(scale in ('full','small'),'escala')
        self.spec=contract(name,scale)
        self.name=name
        d=self.spec['embedding']
        self.input=nn.Linear(len(FIELDS),d)
        self.decoder=name=='daedalus'
        if self.decoder:self.word=nn.Embedding(len(VOCAB),d)
        self.position=nn.Parameter(torch.randn(T+self.spec['max_tokens'],d)*.025)
        self.blocks=nn.ModuleList(Block(d,self.spec['attention_heads'],ff) for ff in self.spec['ffn'])
        self.norm=nn.LayerNorm(d)
        self.heads=nn.ModuleDict({tag:nn.Linear(d,len(labels)) for tag,labels in HEADS[name].items()})
        if scale=='full':require(nparams(self)==EXPECTED[name],f'{name} tamanho {nparams(self)}')
    def forward(self,x,tokens=None):
        require(x.shape[1:]==(T,len(FIELDS)),'entrada fora do contrato')
        z=self.input(x)
        if self.decoder:
            require(tokens is not None and 1<=tokens.size(1)<=L,'prefixo ausente')
            z=torch.cat((z,self.word(tokens)),1)
        z=z+self.position[:z.size(1)]
        for layer in self.blocks:z=layer(z,self.decoder)
        z=self.norm(z[:,T:] if self.decoder else z[:,-1])
        return {k:head(z) for k,head in self.heads.items()}
def clean_state(net):
    return {k:v.detach().cpu().clone() for k,v in net.state_dict().items()}
def bind(net,meta,state):
    require(meta==net.spec,'cabeçalho incompatível, rótulos, ordem, vocabulário ou arquitetura')
    target=net.state_dict()
    require(set(state)==set(target),'faltam ou sobram tensores')
    for k,v in state.items():
        require(isinstance(v,torch.Tensor) and v.shape==target[k].shape and v.dtype==target[k].dtype
                and torch.isfinite(v).all().item(),'tensor incompatível ou não finito '+k)
    net.load_state_dict(state,strict=True)
def frozen_file(path,net,run):
    payload=dict(spec=net.spec,spec_sha=digest(net.spec),weights=clean_state(net),run=run,scope='candidate_only')
    atomic(path,lambda f:torch.save(payload,f))
def load_candidate(path,expected,name,scale):
    require(sha(path)==expected,'hash dos pesos')
    ck=torch.load(path,weights_only=True,map_location='cpu')
    net=Net(name,scale)
    require(ck['scope']=='candidate_only' and ck['spec_sha']==digest(ck['spec']),'contrato de exportação')
    bind(net,ck['spec'],ck['weights'])
    return net.eval()

class Grammar:
    """Duas expressões em prefixo e três campos. A pilha determina os próximos tokens legais."""
    def __init__(self,market):
        require(market in MARKETS,'mercado')
        self.market=market
        self.pending=['EOS','b','w','h',0,0]
        self.seq=[]
        self.leaves=[v for v in LEAVES if not ((v=='basis' and market!='um') or (v=='funding' and market=='spot'))]
    def choices(self):
        if not self.pending:return ['PAD']
        x=self.pending[-1]
        if x=='EOS':return ['EOS']
        if type(x)==str:return [x+str(v) for v in {'h':HOLD,'w':WAIT,'b':BUDGET}[x]]
        # A entrada BOS é dada. Há no máximo L-1 tokens de saída, incluindo EOS.
        room=L-1-len(self.seq)-len(self.pending)
        return self.leaves+[o for o in OPS_D if x<4 and OPS[o]<=room]
    def push(self,t):
        require(t in self.choices(),'token proibido '+str(t))
        if not self.pending:return
        x=self.pending.pop()
        self.seq.append(t)
        if t in OPS_D:self.pending.extend([x+1]*OPS[t])
    def policy(self):
        require(not self.pending,'programa incompleto')
        it=iter(self.seq)
        def expr():
            v=next(it)
            return [v]+[expr() for _ in range(OPS[v])] if v in OPS_D else v
        signal=expr()
        out=expr()
        hold,wait,budget=[next(it)[1:] for _ in range(3)]
        require(next(it)=='EOS','fim')
        return validate(dict(version='episteme/1',market=self.market,signal=signal,exit=out,
                             hold=int(hold),wait=int(wait),budget=budget,entry_ticks=None))
@torch.inference_mode()
def generate(net,x,markets):
    require(net.name=='daedalus' and len(x)==len(markets),'decoder')
    net.eval()
    g=[Grammar(m) for m in markets]
    ids=torch.full((len(g),1),IDS['BOS'],device=x.device,dtype=torch.long)
    for _ in range(L-1):
        s=net(x,ids)['program'][:,-1].float().cpu()
        require(torch.isfinite(s).all(),'saída inválida')
        new=[]
        for row,a in zip(s.tolist(),g):
            token=max(a.choices(),key=lambda w:row[IDS[w]])
            a.push(token)
            new.append(IDS[token])
        if all(not a.pending for a in g):break
        ids=torch.cat([ids,torch.tensor(new,device=x.device)[:,None]],1)
    return [a.policy() for a in g]
