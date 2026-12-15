"""Instrumentos causais. Uma linha é o fim UTC exclusivo, abertura, máxima, mínima, fechamento e volume base."""
import math, statistics as st
from collections import defaultdict
from decimal import Decimal as D

PERIODOS={'s10':10000,'m1':60000,'m5':300000,'btc1':60000,'h1':3600000,'d1':86400000}
# Grupo, nome e interpretação da hipótese orientada. Não são probabilidades.
TEC={}
def group(g,items):
    for key,label in items.items():TEC[key]=(g,label)
group('trend',dict(sma='Média simples 20',ema='Médias exponenciais 9 e 21',kama='Média adaptativa de Kaufman 10',macd='Histograma MACD 12/26/9',
    ichimoku='Ichimoku 9/26/52 com nuvem deslocada 26',donchian='Rompimento Donchian 20',regressao='Inclinação linear 20',roc='Retorno em 5 barras',
    estrutura='Máximas e mínimas em dois blocos',elliott='Impulso de cinco ondas por pivôs confirmados · aproximação',correlacao='Correlação de retornos com o Spot × direção do Spot'))
group('reversal',dict(rsi='IFR de Wilder 14',stoch='Estocástico %K 14',cci='CCI 20',boll='Bollinger 20 e 2 desvios',
    keltner='Canal de Keltner 20 e 2 ATR',fibo='Retração de Fibonacci de 61,8% do intervalo anterior',
    suporte='Suporte e resistência 20',divergencia='Divergência do IFR em 5 barras',engolfo='Engolfo de corpos',
    pavio='Rejeição por pavio',wyckoff='Spring e upthrust · aproximação',smc='Varredura e quebra de estrutura · aproximação'))
group('flow',dict(obv='Variação do OBV em 10 barras',vwap='VWAP móvel de preço típico 20 · estimativa',
    perfil='Preço de maior volume em 12 faixas · estimativa',mfi='Money Flow Index 14',chaikin='Fluxo de Chaikin 20'))
group('risk',dict(atr='ATR de Wilder 14',vol='Desvio dos retornos 20',drawdown='Recuo desde o máximo de 20 fechamentos'))
# Campos informados como valor observado, nunca como instruções na entrada local.
FUND={}
def facts(g,items):
    for k,v in items.items():FUND[k]=(g,v)
facts('fundamental',dict(supply='Oferta circulante BTC',marketcap='Capitalização em USD',emissao='Emissão diária BTC',inflacao='Inflação anual da oferta',
    unlock='Desbloqueios previstos em USD',tvl='TVL em USD',receita='Receita de protocolos em USD',juros='Juros básicos',cpi='Inflação ao consumidor',
    dolar='Índice do dólar',macro='Surpresa macroeconômica normalizada',oi='Contratos em aberto BTC USD-M',liquidacoes='Liquidações em USD',
    funding='Taxa de financiamento',base='Prêmio USD-M frente ao Spot'))
facts('onchain',dict(mvrv='MVRV',nupl='NUPL',sopr='SOPR',baleias='Fluxo líquido de grandes endereços em BTC',
    exchanges='Entradas menos saídas de corretoras em BTC',ativos='Endereços ativos',transacoes='Transações confirmadas',
    mempool='Transações pendentes',vbytes='Tamanho da fila em vbytes',taxa_rede='Taxa média da fila em sat/vB',hashrate='Hashrate em EH/s'))
facts('flow',dict(livro='Assimetria de 5 níveis',agressao='Desequilíbrio do volume agressor',ritmo='Volume em BTC por segundo'))
CAT116={**TEC,**FUND}
EXTRA119={n:('flow',title) for n,title in {'pressao5':'Pressão agressora de cinco quadros',
 'absorcao':'Absorção estimada','lote_relativo':'Tamanho médio relativo dos negócios',
 'profundidade':'Profundidade relativa do livro'}.items()}
CAT={**CAT116,**EXTRA119}
TOKENS=frozenset('fx_'+p+'_'+k for p in PERIODOS for k in TEC)|frozenset('fx_dado_'+k for k in (set(FUND)|set(EXTRA119)))
def refs(expr):
    if isinstance(expr,list):return set().union(*(refs(x) for x in expr[1:]))
    return {expr} if type(expr)==str and expr in TOKENS else set()
def ema(a,n,alpha=None):
    if len(a)<n:return []
    out=[sum(a[:n])/n];b=alpha if alpha is not None else 2/(n+1)
    for x in a[n:]:out.append(out[-1]+b*(x-out[-1]))
    return out
def put(out,k,v,z):
    if math.isfinite(v) and math.isfinite(z):
        out[k]=[float(format(v,'.12g')),round(min(1.,max(-1.,z)),6)]
def signals(b,spot=()):
    out={};n=len(b)
    if n<2:return out
    ts,o,h,l,c,v=map(list,zip(*b));p=c[-1];chg=[y-x for x,y in zip(c,c[1:])]
    ret=[y/x-1 for x,y in zip(c,c[1:])];typ=[(x+y+z)/3 for x,y,z in zip(h,l,c)]
    tr=[max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,n)]
    scale=max(p*.0001,sum(tr[-14:])/min(len(tr),14))
    def push(k,x,z):put(out,k,x,z)
    body=p-o[-1];prev=c[-2]-o[-2]
    eng=1 if body>0>prev and o[-1]<=c[-2] and p>=o[-2] else -1 if body<0<prev and o[-1]>=c[-2] and p<=o[-2] else 0
    push('engolfo',eng,eng)
    if h[-1]>l[-1]:
        wick=(min(o[-1],p)-l[-1]-(h[-1]-max(o[-1],p)))/(h[-1]-l[-1]);push('pavio',wick,wick)
    if n>=6:push('roc',p/c[-6]-1,(p-c[-6])/(2*scale))
    if n>=10:
        hi=max(h[-5:])-max(h[-10:-5]);lo=min(l[-5:])-min(l[-10:-5])
        z=1 if min(hi,lo)>0 else -1 if max(hi,lo)<0 else 0;push('estrutura',z,z)
    if n>=11:
        t=c[9]
        for i in range(10,n):
            er=abs(c[i]-c[i-10])/max(1e-12,sum(abs(x) for x in chg[i-10:i]))
            t+=((er*(2/3-2/31)+2/31)**2)*(c[i]-t)
        push('kama',t,(p-t)/scale)
        if sum(v[-10:])>0:
            a=sum(z*((x>0)-(x<0)) for x,z in zip(chg[-10:],v[-10:]));push('obv',a,a/sum(v[-10:]))
    if n>=14:
        hi=max(h[-14:]);lo=min(l[-14:])
        if hi>lo:
            q=100*(p-lo)/(hi-lo);push('stoch',q,(50-q)/50)
    if n>=15:
        atr=ema(tr,14,1/14)[-1];push('atr',atr,atr/p)
        a=ema([max(x,0) for x in chg],14,1/14);d=ema([max(-x,0) for x in chg],14,1/14)
        rsi=[100*g/(g+r) if g+r else 50. for g,r in zip(a,d)]
        push('rsi',rsi[-1],(50-rsi[-1])/30)
        if n>=20:
            slope=rsi[-1]-rsi[-6];z=(slope>0)-(slope<0) if (p-c[-6])*slope<0 else 0;push('divergencia',z,z)
        flows=[typ[i]*v[i]*((typ[i]>typ[i-1])-(typ[i]<typ[i-1])) for i in range(n-14,n)]
        den=sum(abs(x) for x in flows)
        if den:
            q=100*sum(max(x,0) for x in flows)/den;push('mfi',q,(50-q)/40)
    if n>=20:
        w=c[-20:];avg=sum(w)/20;sd=st.pstdev(w);es=ema(c,20)[-1]
        push('sma',avg,(p-avg)/scale)
        if sd>0:push('boll',(p-avg)/sd,(avg-p)/(2*sd))
        if atr>0:push('keltner',(p-es)/(2*atr),(es-p)/(2*atr))
        mt=sum(typ[-20:])/20;dev=sum(abs(x-mt) for x in typ[-20:])/20
        if dev:
            q=(typ[-1]-mt)/(.015*dev);push('cci',q,-q/150)
        beta=sum((k-9.5)*x for k,x in enumerate(w))/665;push('regressao',beta,5*beta/scale)
        dd=p/max(w)-1;push('drawdown',dd,dd)
        tot=sum(v[-20:])
        if tot>0:
            vol=defaultdict(float);lo=min(l[-20:]);step=(max(h[-20:])-lo)/12
            vw=sum(x*y for x,y in zip(typ[-20:],v[-20:]))/tot;push('vwap',vw,(p-vw)/scale)
            if step>0:
                for x,y in zip(typ[-20:],v[-20:]):vol[min(11,max(0,int((x-lo)/step)))]+=y
                poc=lo+(max(vol,key=vol.get)+.5)*step;push('perfil',poc,(poc-p)/scale)
            flow=sum((2*c[i]-h[i]-l[i])/(h[i]-l[i])*v[i] for i in range(n-20,n) if h[i]>l[i])/tot
            push('chaikin',flow,flow)
    if n>=21:
        q=ema(c,9)[-1]-ema(c,21)[-1];push('ema',q,q/scale)
        hi=max(h[-21:-1]);lo=min(l[-21:-1]);vol=st.pstdev(ret[-20:]);push('vol',vol,vol)
        z=1 if p>hi else -1 if p<lo else 0;push('donchian',z,z)
        if hi>lo:
            pos=(p-lo)/(hi-lo);push('suporte',pos,1-2*pos)
            up=c[-2]>=c[-21];f=hi-.618*(hi-lo) if up else lo+.618*(hi-lo)
            push('fibo',f,(1 if up else -1)*max(0,1-abs(p-f)/scale))
            spring=1 if l[-1]<lo<p<hi else -1 if h[-1]>hi>p>lo else 0
            push('wyckoff',spring,spring)
            bos=1 if l[-2]<min(l[-21:-2]) and p>h[-2] else -1 if h[-2]>max(h[-21:-2]) and p<l[-2] else 0
            push('smc',bos,bos)
        if len(spot)>=21 and ts[-21:]==[q[0] for q in spot[-21:]]:
            a=ret[-20:];b0=[b[4]/a0[4]-1 for a0,b in zip(spot[-21:-1],spot[-20:])]
            if st.pstdev(b0)>0 and vol>0:
                r=st.correlation(a,b0);push('correlacao',r,r*((sum(b0[-5:])>0)-(sum(b0[-5:])<0)))
        piv=[]
        for i in range(2,n-2):
            z=1 if c[i]>max(c[i-2:i]+c[i+1:i+3]) else -1 if c[i]<min(c[i-2:i]+c[i+1:i+3]) else 0
            if not z:continue
            if not piv or piv[-1][0]!=z:piv.append([z,c[i]])
            elif z*(c[i]-piv[-1][1])>0:piv[-1][1]=c[i]
        if len(piv)>=6:
            z=piv[-1][0];a0,b0,c0,d0,e0,f0=[z*x for _,x in piv[-6:]]
            ok=a0<c0<b0<e0<d0<f0 and d0-c0>=min(b0-a0,f0-e0)
            push('elliott',z if ok else 0,-z if ok else 0)
    if n>=34:
        slow=ema(c,26);fast=ema(c,12)[-len(slow):];mac=[x-y for x,y in zip(fast,slow)]
        hist=mac[-1]-ema(mac,9)[-1];push('macd',hist,hist/scale)
    if n>=78:
        def center(size,end):return (max(h[end-size:end])+min(l[end-size:end]))/2
        a=(center(9,n-26)+center(26,n-26))/2;b0=center(52,n-26)
        z=1 if p>max(a,b0) and center(9,n)>center(26,n) else -1 if p<min(a,b0) and center(9,n)<center(26,n) else 0
        push('ichimoku',z,z)
    return out
