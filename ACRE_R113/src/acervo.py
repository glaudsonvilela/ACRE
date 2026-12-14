"""GENIUS externo. Busca por página em referências, sem inserir dados na memória experimental."""
import argparse,datetime,hashlib,json,os,re,subprocess,tempfile,time,unicodedata,urllib.request
import collections
from pathlib import Path
import numpy as np
BASE=Path(__file__).resolve().parents[1]
CAT=BASE/'genius'/'estudos.json'
PAGES=BASE/'genius'/'termos.json'
DOCS=json.loads(CAT.read_text())
def check(x,msg):
    if not x:raise ValueError(msg)
def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def words(s):
    s=unicodedata.normalize('NFKD',s.lower()).encode('ascii','ignore').decode()
    return re.findall(r'[a-z]{3,28}',s)
def source():
    s=json.loads(PAGES.read_text())
    check(hashfile(CAT)==s['catalog_sha'],'catálogo')
    check([(r[0],r[1]) for r in s['rows']]==[(d['id'],i) for d in DOCS for i in range(1,d['paginas']+1)],'páginas')
    return s
ALIASES={'livro':'limit book depth','filas':'queue imbalance','fluxo':'order flow imbalance','liquidez':'liquidity',
        'taxas':'fees costs','execucao':'execution impact','tendencia':'momentum trend','volatilidade':'volatility',
        'futuros':'futures perpetual','perpetuos':'perpetual funding','inventario':'inventory making','sobreajuste':'overfitting backtesting',
        'pares':'pair trading','fragmentacao':'fragmentation cross impact','rebalanceamento':'rebalancing loss',
        'mercado':'market','deslizamento':'slippage','profundidade':'depth','negociacao':'trading'}
def search(query,asof,indexfile=None,k=5):
    src=source()
    date=datetime.date.fromisoformat(asof)
    eligible={d['id']:d for d in DOCS if datetime.date.fromisoformat(d['acervo_desde'])<=date and datetime.date.fromisoformat(d['versao'])<=date}
    if not eligible:return []
    q=set(words(query))-set('como com para dos das que uma por'.split())
    if not q:return []
    q.update(w for v in list(q) for w in ALIASES.get(v,'').split())
    # Referências só entram em consultas com data de disponibilidade autorizada.
    keys={j for j,t in enumerate(src['terms']) if t in q}
    semantic=np.zeros(len(src['rows']))
    if keys and indexfile and len(eligible)==len(DOCS):
        with np.load(indexfile,allow_pickle=False) as f:
            check(f['source'].item()==hashfile(PAGES),'índice de outra revisão')
            ids=sorted(keys)
            v=f['idf'][ids]@f['basis'][ids,:]
            semantic=f['matrix']@(v/max(np.linalg.norm(v),1e-8))
    scores={}
    for j,(tag,i,values) in enumerate(src['rows']):
        if tag not in eligible:continue
        doc=eligible[tag]
        card=set(words(doc['temas']+' '+doc['titulo']))
        base=len(q&card)/len(q)
        lex=sum(1+np.log1p(n) for t,n in values if t in keys)/max(1,len(q))
        if lex==0 and base==0:continue
        score=round(float(base*2.0+lex*.35+semantic[j]*.55),5)
        if tag not in scores or score>scores[tag]['score']:
            scores[tag]=dict(id=tag,titulo=doc['titulo'],pagina=i,score=score,fonte=doc['pdf']+'#page='+str(i),
              hipotese=doc['hipotese_acre'],refutacao=doc['refutacao_acre'],limite=doc['limite'],
              mercado=doc['mercado'],mecanismo=doc['mecanismo'],dados=doc['dados'],medida=doc['medida_acre'],
              custos=doc['custos'],disponivel=doc['acervo_desde'],licenca=doc['licenca'],versao=doc['versao'],
              sha256=doc['sha256'],ensino=False,promovido=False)
    return sorted(scores.values(),key=lambda x:-x['score'])[:k]

def full_search(query,asof,k=8):
    """Busca manual por data civil. A seleção no motor também respeita milissegundos."""
    import biblioteca
    new=biblioteca.search(query,asof)
    old=search(query,asof,BASE/'genius/lsa.npz',k=k)
    return sorted(new+old,key=lambda d:-d['score'])[:k]
