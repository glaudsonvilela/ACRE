"""CHAOS G3. Propostas experimentais em paralelo, sem acesso ao motor ou à rede."""
import hashlib, json, os, sys, tempfile, time, math
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

ROOT=Path(__file__).resolve().parents[1]
VERSION='ACRE-CHAOS-G3/1.0.0'
OLD='21f163583386953891e118a2bc529d93ce4868e996c8f2da9599b1bdbda74e94'
ORIGINAL='d31479152ae536115519190f7a60ab8e3eaa3c3815574216ed2886fd8f6f595b'
OLD_DIMS={'hermes':995708,'meduza':2196192,'metis':9305348,'daedalus':16002752}
FIELDS="""spot um cm momentum1 momentum5 imbalance spread volatility cost fee basis funding book_skew depth_ratio
jump flow_mean reversal age query_age outstanding gap novelty stall evidence conflict peer
last_net last_fees refuted reproduction disagreement helper capital frozen funding_pause load
objective_execution objective_cost objective_replication objective_regime objective_mechanism objective_transfer
staleness""".split()
DOM=['profundidade','spread','fluxo','tendencia','reversao','volatilidade','funding','basis']
PAIR=[2,3,0,1,6,7,4,5]
CARDS=['origem_'+s for s in DOM]+['associar_'+s for s in DOM]+['redundancia','disponivel','refutada','custo','apoio_independente','incerteza','idade_relativa']
TESTS=['retirar_associacao','inverter_sinal','atrasar_uma_janela','igualar_custos',
       'janela_independente','trocar_autoria','embaralhar_em_blocos']
DESC=[
 'Retirar o segundo fator e medir a diferença pareada frente à hipótese de origem.',
 'Inverter o sinal mantendo o restante da proposta e o orçamento.',
 'Deslocar o segundo fator uma janela para o passado, sem usar observações futuras.',
 'Repetir com custos, exposição e liquidez equiparados.',
 'Repetir em outra janela cronológica sem sobreposição.',
 'Repetir com outra cientista sem acesso ao resultado da primeira.',
 'Permutar blocos da segunda série preservando sua estrutura interna.']
SPLITS=('train','val','test','stress')
PROFILES={'local':[64,32,32,32,2,16,4],'sanity':[256,64,64,64,2,64,4],
          'pilot':[8192,1024,1024,1024,2,256,32],'main':[131072,8192,8192,8192,6,256,256]}
PROFILES={k:dict(zip([*SPLITS,'epochs','batch','checkpoint'],v)) for k,v in PROFILES.items()}
SPEC=dict(version=VERSION,name='chaos_g3',parameters=8_000_000,mission='Mercado Vivo PAPER',scope='shadow_only',
          schema='mv43/1+associacao/1',control_manifest=OLD,control_zip=ORIGINAL,history=8,inputs=FIELDS,
          card_inputs=CARDS,domains=DOM,held_out=PAIR,cards=6,embedding=264,heads_attention=3,blocks=9,
          ffn=1144,architecture='preln-gelu-sdpa-permutation-equivariant/1',
          head_order=['associacao','contraprova'],
          heads={'associacao':['cartao_'+str(i) for i in range(6)]+['abster'],'contraprova':TESTS},
          decision='6 alternativas sem posicao + abster. Contraprova compartilhada por alternativa.',
          hard_filter='market-missing-refuted-expired-capital-pause-frozen/v1',trained_on_live=False)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canon(d):return json.dumps(d,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def digest(obj):return hashlib.sha256(canon(obj).encode()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(p,fn):
    p=Path(p)
    need(p.parent.resolve()==p.parent and not p.is_symlink(),'destino indireto')
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.chaos-')
    try:
        with os.fdopen(fd,'w+b') as f:
            fn(f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,p)
        d=os.open(p.parent,os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def write(p,d):atomic(p,lambda f:f.write((canon(d)+'\n').encode()))
def verify_tree():
    m=ROOT/'SHA256SUMS'
    expected=set()
    for line in m.read_text().splitlines():
        h,k=line.split('  ',1)
        q=ROOT/k
        need(q.resolve()==q and q.is_relative_to(ROOT) and k not in expected and sha(q)==h,'arquivo divergente '+k)
        expected.add(k)
    got=set()
    for q in ROOT.rglob('*'):
        need(not q.is_symlink(),'link dentro do pacote')
        if q.is_file() and q!=m:got.add(q.relative_to(ROOT).as_posix())
    need(got==expected,'inventário alterado')
    need(read(ROOT/'config/contrato.json')==SPEC and read(ROOT/'config/perfis.json')==PROFILES,'contrato ou perfis divergentes')
    return sha(m)
def eligible(x,c):
    m=x[:,-1,:3].argmax(-1,keepdim=True)
    a=c[:,:,:8].argmax(-1)
    b=c[:,:,8:16].argmax(-1)
    live=(x[:,-1,33:34]==0)&(x[:,-1,34:35]==0)&(x[:,-1,32:33]>=.07)
    def valid(j):return (j<6)|((j==6)&(m!=0))|((j==7)&(m==1))
    return live&valid(a)&valid(b)&(a!=b)&(c[:,:,17]==1)&(c[:,:,18]==0)&(c[:,:,22]<=1.)
def held(c):
    a=c[:,:,:8].argmax(-1)
    b=c[:,:,8:16].argmax(-1)
    return torch.tensor(PAIR,device=c.device)[a]==b
class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.n1=nn.LayerNorm(264)
        self.qkv=nn.Linear(264,792)
        self.mix=nn.Linear(264,264)
        self.n2=nn.LayerNorm(264)
        self.ff=nn.Sequential(nn.Linear(264,1144),nn.GELU(),nn.Linear(1144,264))
    def forward(self,x):
        b,t,d=x.shape
        q,k,v=self.qkv(self.n1(x)).reshape(b,t,3,3,88).permute(2,0,3,1,4).unbind(0)
        a=F.scaled_dot_product_attention(q,k,v)
        x=x+self.mix(a.transpose(1,2).reshape(b,t,d))
        return x+self.ff(self.n2(x))
class Chaos(nn.Module):
    def __init__(self):
        super().__init__()
        self.hist=nn.Linear(43,264)
        self.pos=nn.Parameter(torch.randn(8,264)*.02)
        self.card=nn.Linear(23,264)
        self.skip=nn.Parameter(torch.randn(1,1,264)*.02)
        self.blocks=nn.Sequential(*[Block() for _ in range(9)])
        self.norm=nn.LayerNorm(264)
        self.heads=nn.ModuleDict({'associacao':nn.Linear(264,1),'contraprova':nn.Linear(264,7)})
        need(sum(p.numel() for p in self.parameters() if p.requires_grad)==SPEC['parameters'],'contagem incorreta')
    def forward(self,x,c):
        need(x.shape[1:]==(8,43) and c.shape==(len(x),6,23),'formato de entrada')
        ok=eligible(x,c)
        cards=self.card(c).masked_fill(~ok[:,:,None],0)
        z=torch.cat((self.hist(x)+self.pos,cards,self.skip.expand(len(x),1,-1)),dim=1)
        z=self.norm(self.blocks(z)[:,8:])
        # Um viés comum desapareceria no softmax. Ele calibra somente a abstenção.
        h=self.heads['associacao']
        raw=torch.cat((F.linear(z[:,:6],h.weight),h(z[:,6:])),dim=1).float().squeeze(-1)
        scores=raw.masked_fill(~F.pad(ok,(0,1),value=True),-1e6)
        ref=self.heads['contraprova'](z[:,:6]).float()
        return scores,ref
def clean(net):return {k:v.detach().cpu().clone() for k,v in net.state_dict().items()}
def bind(net,spec,weights):
    need(spec==SPEC,'contrato, ordem, classes ou arquitetura incorretos')
    base=net.state_dict()
    need(set(base)==set(weights),'chaves extras ou ausentes')
    for k,w in weights.items():
        need(isinstance(w,torch.Tensor) and base[k].shape==w.shape and w.dtype==base[k].dtype and torch.isfinite(w).all().item(),'tensor inválido '+k)
    net.load_state_dict(weights,strict=True)
def objective(net,b):
    x,c,y,r=b
    rank,ref=net(x,c)
    mask=(r!=-1)
    a=F.cross_entropy(rank,y)
    t=F.cross_entropy(ref.flatten(0,1),r.flatten(),ignore_index=-1,reduction='sum')/mask.sum().clamp_min(1)
    return a,t,rank,ref
@torch.inference_mode()
def shadow(net,x,c):
    need(torch.isfinite(x).all() and torch.isfinite(c).all(),'entrada não finita')
    for a in (x[:,:,:3],c[:,:,:8],c[:,:,8:16]):
        need(((a==0)|(a==1)).all() and (a.sum(-1)==1).all(),'código ambíguo')
    need((x[:,:,:3]==x[:,:1,:3]).all(),'mercados misturados')
    s,r=net.eval()(x,c)
    need(torch.isfinite(s).all() and torch.isfinite(r).all(),'saída inválida')
    out=[]
    for i,k in enumerate(s.argmax(1).tolist()):
        record={'versao':VERSION,'executar':False,'ensinar':False,'promover':False,'acao':'abster'}
        if k!=6:
            need(eligible(x[i:i+1],c[i:i+1])[0,k],'cartão vetado')
            a,b=c[i,k,:8].argmax().item(),c[i,k,8:16].argmax().item()
            t=r[i,k].argmax().item()
            record.update(acao='sugerir',origem=DOM[a],associacao=DOM[b],contraprova=TESTS[t],teste=DESC[t],
                hipotese=f'A relação entre {DOM[a]} e o resultado simulado muda ao condicionar por {DOM[b]}?',
                refutacao='Descartar se não superar o controle pareado em janelas independentes após custos.')
        out.append(record)
    return out
