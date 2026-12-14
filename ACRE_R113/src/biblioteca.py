"""GENIUS 84. Índice local adicional. Os filtros são experimentos ACRE em PAPER."""
from decimal import Decimal as D
from pathlib import Path
from functools import lru_cache
import datetime, json, re, unicodedata
from r111_paper import digest,need,FEE

PATH=Path(__file__).resolve().parents[1]/'genius/biblioteca.json'
DATA=json.loads(PATH.read_text())
START=DATA['desde_ms']
DOCS=DATA['fichas']
SHA=digest(DATA)
INDEX={d['id']:d for d in DOCS}
FILTERS={'G004','G006','G011','G013','G016','G019','G021','G026'}
TAGS={'livro':'profundidade','taxas':'spread','sobreajuste':'reversao','pares':'basis'}
need(len(DOCS)==len(INDEX)==len({d['fonte'] for d in DOCS})==72,'biblioteca incompleta')
need({d['id'] for d in DOCS if d['filtro_paper']}==FILTERS,'filtros')
for doc in DOCS:
    need(doc['sha256']==digest({k:v for k,v in doc.items() if k!='sha256'}) and
         doc['fonte'].startswith('https://') and not(doc['ensino'] or doc['promovido']),'ficha divergente')

def tokens(s):
    t=unicodedata.normalize('NFKD',s.casefold()).encode('ascii','ignore').decode()
    t=t.replace('on-chain','onchain').replace('on chain','onchain').replace('block chain','blockchain')
    forms={'negociacoes':'negociacao','negociar':'negociacao','trade':'trading','trader':'trading','traders':'trading',
           'trades':'trading','ordens':'ordem','criptomoedas':'cripto','criptoativos':'cripto','blokcchain':'blockchain',
           'futuro':'futuros','derivativos':'futuros','bitcoin':'btc','taxa':'taxas',
           'opcao':'opcoes','stablecoins':'stablecoin','liquidacoes':'liquidacao','mercados':'mercado',
           'saldos':'saldo','carteiras':'carteira','swings':'swing','blocos':'bloco','protecoes':'protecao'}
    return {forms.get(w,w) for w in re.findall(r'[a-z0-9]{2,}',t)}-set('da de do em um uma das dos por para como que com no na os as ou the and'.split())

@lru_cache(None)
def fields(code):
    d=INDEX[code]
    return [tokens(d['id']+' '+d['titulo']),tokens(d['temas']),tokens(d['area']+' '+d['referencia']+' '+d['publicador_web']),
            tokens(' '.join(d[k] for k in ['mecanismo','hipotese','dados','limite']))]

def search(query,asof):
    date=datetime.date.fromisoformat(asof)
    q=tokens(query)
    if not q:return []
    if len(q)>1:q.discard('mercado')
    rows=[]
    for d in DOCS:
        if date<datetime.date.fromisoformat(d['disponivel']):continue
        title,tag,area,body=fields(d['id'])
        score=sum(5 if w in title else 3.5 if w in tag else 2 if w in area else .6 if w in body else 0 for w in q)/len(q)
        if 'futuros' in q and d['area']=='Derivativos e hedge':score+=1.25
        if 'negociacao' in q and (d['area']=='Ordens e execução' or d['id']=='G072'):score+=1.25
        if score:rows.append(dict(d,score=round(score,5)))
    return sorted(rows,key=lambda d:-d['score'])

def topic(h):
    return h['chaos'].get('associacao',{'execucao':'livro','custo':'taxas','mecanismo':'fluxo',
        'regime':'tendencia','replicacao':'sobreajuste','transferencia':'pares'}[h['focus']])

@lru_cache(64)
def group(theme):
    dom=TAGS.get(theme,theme)
    return tuple(d for d in DOCS if dom in d['dominios'])

def choose(theme,actor,ordinal,stamp,variant):
    """Canal adicional em parte das consultas. O restante usa o índice científico anterior."""
    if stamp<START or variant in ('genius12','genius12_rotativo','sem_busca','sessao','vazio'):return None
    if (actor+ordinal)%2:return None
    n=ordinal//2
    # Uma leitura transversal em quatro leituras novas. A seleção não consome o RNG do motor.
    if (actor+n)%4==0:
        return DOCS[(actor*13+17*(n//4))%len(DOCS)]
    pool=group(theme) or DOCS
    return pool[(actor*7+n)%len(pool)]

def gate(doc,market,base,frames,k,specs):
    """None significa que faltam condições ou que a pergunta requer outro experimento."""
    code=doc['id']
    if code not in FILTERS:return None
    q=frames[k]['quotes'][market]
    if code=='G004':return ['gt',['mul','momentum1','momentum5'],'0']
    if code=='G006':
        keys=('trade_count','buy_volume','sell_volume')
        prev=frames[k-1]['quotes'][market]
        if not all(key in r for key in keys for r in (q,prev)) or q['trade_count']<=prev['trade_count']:return None
        return ['gt',['mul','trade_imbalance','momentum5'],'0']
    if code=='G011':return ['lt','spread','volatility']
    if code=='G013':return ['gt',['abs','momentum5'],['add','spread',format(2*FEE[market],'f')]]
    if code in ('G016','G019'):
        if min(len(q[s]) for s in ('asks','bids'))<5:return None
        if code=='G016':
            sizes=[sum(D(size) for px,size in q[s][:5]) for s in ('asks','bids')]
            return '1' if min(sizes)*2>=max(sizes) else '0'
        price=lambda px:D(specs[market]['contract_size']) if market=='cm' else D(px)
        capacity=min(sum(D(size)*price(px) for px,size in q[s][:5]) for s in ('asks','bids'))
        return '1' if capacity>=D(base['budget']) else '0'
    if code=='G021' and market=='um':return ['gt',['abs','basis'],'spread']
    if code=='G026' and market in ('um','cm') and 'funding' in q:
        return ['lt',['mul','funding',base['signal']],'0'] if D(q['funding']) else None
    return None

def describe(reads,scheduled,closed):
    return dict(acervo=84,desde_ms=START,hash_fichas=SHA,consultas=sum(reads.values()),fontes_distintas=len(reads),
       novas_distintas=sum(i in INDEX for i in reads),por_fonte={code:dict(leituras=n,agendadas=scheduled[code],
       operacoes_fechadas=closed[code]) for code,n in sorted(reads.items())})

# Alternativas semânticas para o índice original. Aplicadas só após a incorporação.
ANGLES={'profundidade':('profundidade','filas','deeplob'),'fluxo':('fluxo','metaorder','filas'),
        'spread':('inventario','metaorder','fragmentacao'),'tendencia':('tendencia','alphas'),
        'reversao':('reversao','alphas'),'volatilidade':('volatilidade','rebalanceamento','sobreajuste'),
        'basis':('fragmentacao','futuros','pares'),'funding':('funding','futuros')}

def wording(theme,actor,ordinal,stamp,variant):
    if stamp<START or variant=='genius12':return theme
    options=ANGLES.get(TAGS.get(theme,theme),(theme,))
    return options[(actor+ordinal//2)%len(options)]
