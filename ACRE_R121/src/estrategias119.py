"""Biblioteca executável para testes pareados. Sem identidade presumida de participantes."""
import math,random
from collections import Counter
from r111_paper import digest,mid,need
from r1115_execution import upgrade
from tecnica116 import CAT,put
from horizontes116 import horizon

TOPICS=('tecnica','execucao','microestrutura','grandes_fluxos','derivativos','fundamentos','blockchain','risco')
BUDGET=('conhecida','aperfeicoar','combinar','livre')
TARGET=(40,30,20,10)

def institutional(data,base,k,m,obs):
    if k<6:return
    frames=[base[j]['quotes'][m] for j in range(max(0,k-30),k+1)]
    if not all(all(x in q for x in ('buy_volume','sell_volume','trade_count')) for q in frames):return
    def delta(a,b):
        return tuple(float(b[x])-float(a[x]) for x in ('buy_volume','sell_volume','trade_count'))
    diffs=[delta(a,b) for a,b in zip(frames,frames[1:])]
    if any(min(z)<0 for z in diffs):return
    left,right,count=delta(frames[-6],frames[-1]);total=left+right
    if total<=0 or count<=0:return
    flow=(left-right)/total
    move=float(mid(frames[-1])/mid(frames[-6])-1)
    scale=max(1e-7,float(obs['spread'])+float(obs['volatility']))
    put(data,'pressao5',flow,flow)
    put(data,'absorcao',move,-flow*max(0,1-abs(move)/scale))
    past=diffs[:-5]
    n=sum(z[2] for z in past);v=sum(z[0]+z[1] for z in past)
    if n>0 and v>0 and len(past)>=10:
        ratio=(total/count)/(v/n)
        put(data,'lote_relativo',ratio,flow*math.tanh(max(0,ratio-1)))
    depths=[sum(float(v) for side in ('asks','bids') for _,v in q[side][:5]) for q in frames]
    if min(depths)>0:
        decay=depths[-1]/(sum(depths[:-1])/len(depths[:-1]))
        put(data,'profundidade',decay,math.tanh(decay-1))

def specialization(a):
    g=a.genes
    tags={'tecnica':g['trend']+g['reversal'],'execucao':2*g['patience'],'microestrutura':2*g['confirmation'],
          'grandes_fluxos':2*g['contrarian'],'fundamentos':2*g['fundamental'],'blockchain':2*g['onchain'],
          'risco':2/g['risk']}
    if a.market!='spot':tags['derivativos']=2*g['timeframe']
    return max(tags,key=tags.get)

def menu(values,market,expanded=False):
    # A série mais curta disponível tem prioridade nas hipóteses intradiárias.
    d={}
    for tf in ('d1','h1','btc1','m5','m1','s10','dado'):
        for tag in values:
            if tag.startswith('fx_'+tf+'_'):d[tag.split('_',2)[2]]=tag
    rows=[]
    def add(topic,name,left,right=None):
        if left in d and (not right or right in d):
            rows.append((topic,name,d[left],d.get(right)))
    add('tecnica','tendencia','ema','macd')
    add('tecnica','reversao','rsi','boll')
    add('tecnica','rompimento','donchian','obv')
    add('execucao','desvio_vwap','vwap','agressao')
    add('microestrutura','fluxo_livro','agressao','livro')
    add('microestrutura','absorcao','absorcao','livro')
    add('grandes_fluxos','tamanho_relativo','lote_relativo','pressao5')
    add('grandes_fluxos','fluxo_enderecos','baleias','roc')
    if market!='spot':
        add('derivativos','financiamento','funding','livro')
        add('derivativos','base','base','pressao5')
        add('derivativos','contratos','oi','pressao5')
    for tag in ('macro','juros','cpi','dolar','inflacao','emissao','supply'):add('fundamentos',tag,tag,'ema')
    for tag in ('mempool','vbytes','taxa_rede','sopr','mvrv','exchanges','hashrate'):add('blockchain',tag,tag,'roc')
    add('risco','liquidez','livro','pressao5')
    if expanded:
        for topic,key,left,right in (
            ('tecnica','alinhamento_adaptativo','kama','regressao'),
            ('tecnica','estrutura_nuvem','ichimoku','estrutura'),
            ('tecnica','rejeicao_suporte','pavio','suporte'),
            ('tecnica','reversao_confirmada','divergencia','engolfo'),
            ('tecnica','canal_e_cci','keltner','cci'),
            ('tecnica','oscilador_e_fluxo','stoch','mfi'),
            ('microestrutura','fluxo_acumulado','chaikin','livro'),
            ('microestrutura','pressao_volume','obv','pressao5'),
            ('execucao','retorno_perfil','perfil','vwap'),
            ('grandes_fluxos','lote_e_livro','lote_relativo','livro'),
            ('derivativos','base_e_fluxo','base','agressao'),
            ('blockchain','fila_e_atividade','mempool','vbytes')):
            if topic!='derivativos' or market!='spot':add(topic,key,left,right)
    return rows

def bucket(a,n,stats):
    # Orçamento entre os projetos financeiros. Sucesso só conta com saldo positivo acima do controle.
    w=[]
    for group,weight in zip(BUDGET,TARGET):
        trials,quality=stats.get(group,[0,0])
        w.append(weight*(1+max(-.25,min(.25,quality/(12+trials)))))
    return random.Random(n*10000019+a.id*117).choices(BUDGET,w)[0]

def plan(a,turn,seed,values,learned,archive,stats,school=None):
    from genetica116 import branch
    rows=menu(values,a.market,school is not None);spec=specialization(a);g=a.genes
    budget=bucket(a,turn+seed,stats)
    if not rows or budget=='livre':
        pair=branch(a,turn,seed,values,learned)
        if not pair:return
        if school:
            pair=tuple(dict(p,budget=school.budget(a.id,p['budget'])) for p in pair)
        return (*pair,dict(tipo='livre',tema='livre',nome='expressao_genetica',especialidade=spec))
    rng=random.Random(seed*100000007+turn*100007+a.id)
    def rank(row):
        topic,name,tag,right=row
        n,w=learned.get(tag,[0,0])
        hist=archive.weight(horizon(g)[0],tag.split('_',2)[2]) if a.market=='spot' else 1.
        personal=school.weight(a.id,name) if school else 1.
        return personal*(3 if topic==spec else 1)*(.2+abs(values[tag][1]))*hist*math.exp(max(-1,min(1,w/(n+4))))
    weights=list(map(rank,rows))
    topic,name,tag,right=rng.choices(rows,weights)[0]
    def agree(x,y):return ['if',['gt',['mul',x,y],'0'],x,'0']
    signal=agree(tag,right) if right else tag
    if topic=='risco' and 'fx_dado_profundidade' in values:
        signal=['if',['gt','fx_dado_profundidade','-0.3'],signal,'0']
    base='momentum5'
    if budget=='aperfeicoar':
        base=signal;signal=['if',['gt',['abs',tag],str(round(.16*g['confirmation'],6))],signal,'0']
    elif budget=='combinar':
        pool=[r for r in rows if r[0]!=topic and r[2] not in (tag,right)]
        if pool:
            second=rng.choice(pool);base=signal;signal=['if',['gt',['mul',tag,second[2]],'0'],signal,'0'];name+='+'+second[1]
        else:budget='conhecida'
    h=max(30,min(240,round(120*g['patience'])))
    p=upgrade(dict(market=a.market,signal=signal,hold=h,wait=3,budget='100' if g['risk']<=1 else '200'))
    if school:p=dict(p,budget=school.budget(a.id,p['budget']))
    alt=upgrade(dict(p,signal=base))
    return p,alt,dict(tipo=budget,tema=topic,nome=name,especialidade=spec)

def learn(stats,job,r,other):
    from decimal import Decimal as D
    from funding import guarded
    if job['origin']!='financeiro116' or not other or not r['valid'] or not other['valid'] or guarded(r) or guarded(other):return
    z=stats.setdefault(job['research']['curso119']['tipo'],[0,0])
    x,y=D(r['flat_delta_native']),D(other['flat_delta_native'])
    z[0]+=1;z[1]+=int(x>0 and x>y)-int(x<0 or x<y)
