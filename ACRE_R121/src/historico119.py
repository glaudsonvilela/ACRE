"""Laboratório separado de candles Spot. Não simula filas nem produz saldo ou prêmios."""
from collections import Counter
from concurrent.futures import Future
from math import tanh
from r111_paper import digest,FEE,need
from tecnica116 import signals

PERIODS={'btc1':[('scalp',3)],'h1':[('day',2),('swing',72)],'d1':[('position',30)]}
TOOLS=('ema','regressao','rsi','suporte','obv','kama','macd','vwap','boll','donchian')
SLIP=.0002
def compare(bars):
    # Cinco fatias no preço de abertura. As proporções de volume são estimadas
    # pelas cinco barras anteriores ao compromisso, sem volumes futuros.
    rows=[]
    for k in range(5,len(bars)-4,5):
        past=[r[5] for r in bars[k-5:k]];prices=[r[1] for r in bars[k:k+5]]
        if sum(past)<=0:continue
        rows.append([bars[k-1][0],round((sum(prices)/5/prices[0]-1)*1e4,6),
                     round((sum(a*b for a,b in zip(prices,past))/sum(past)/prices[0]-1)*1e4,6)])
    return dict(janelas=len(rows),twap_bps=round(sum(z[1] for z in rows)/max(1,len(rows)),6),
                volume_bps=round(sum(z[2] for z in rows)/max(1,len(rows)),6),sha=digest(rows))
def series(tf,bars):
    fee=float(FEE['spot']);allrows=[];est={}
    # Pesquisa em janelas não sobrepostas por ferramenta e horizonte.
    # O sinal vê até i, entrada na abertura seguinte, saída no fechamento de i+h.
    for profile,h in PERIODS[tf]:
        total={};events=[]
        for i in range(24,len(bars)-h,h):
            obs=signals(bars[max(0,i-99):i+1])
            net=(bars[i+h][4]*(1-fee)*(1-SLIP))/(bars[i+1][1]*(1+fee)*(1+SLIP))-1
            for tool in TOOLS:
                if tool not in obs or obs[tool][1]<=.1:continue
                row=total.setdefault(tool,[0,0,0.])
                row[0]+=1;row[1]+=int(net>0);row[2]+=net
                events.append([tool,bars[i][0],bars[i+1][0],bars[i+h][0],round(net,10)])
        for v in total.values():v[2]=round(v[2],10)
        est[profile]=dict(barras=h,n=len(events),por_ferramenta=total,sha=digest(events))
        allrows.extend(events)
    return dict(ate=bars[-1][0],barras=len(bars),avaliacoes=len(allrows),perfis=est,execucao=compare(bars))
def calculate(groups):
    return {tf:series(tf,v) for tf,v in groups.items()}

class Archive:
    def __init__(self,pool=None):
        self.pool=pool;self.pending=None;self.stamps={};self.data={};self.cycles=0
    def sync(self):
        if self.pending is not None:
            self.data.update(self.pending.result());self.pending=None
    def step(self,feed,k):
        self.sync()
        refs={}
        for slot,item in feed.known(k):
            tf=item['tipo']
            if tf not in PERIODS:continue
            stamp=(item['fim_ms'],item['disponivel_ms'])
            if tf not in refs or stamp>refs[tf][0]:refs[tf]=(stamp,item['barras'])
        changed={}
        for tf,(stamp,bars) in refs.items():
            if self.stamps.get(tf)!=stamp:
                self.stamps[tf]=stamp;changed[tf]=bars
        # Efeito sempre adiado para o próximo ciclo, inclusive durante a auditoria.
        if changed:
            self.cycles+=1
            if self.pool:self.pending=self.pool.submit(calculate,changed)
            else:
                self.pending=Future();self.pending.set_result(calculate(changed))
        return digest(self.data)
    def weight(self,profile,tool):
        for c in self.data.values():
            row=c['perfis'].get(profile,{}).get('por_ferramenta',{}).get(tool)
            if row and row[0]>=3:
                n,w,net=row
                return 1+.22*tanh(net/(.005*(n+6)))*n/(n+6)
        return 1.
    def report(self):
        return dict(cargas=self.cycles,series=self.data,avaliacoes=sum(v['avaliacoes'] for v in self.data.values()),
            escopo='Última janela por série. Hipóteses Spot em barras fechadas, sem saldo ou mérito.',
            taxa_lado=str(FEE['spot']),deslizamento_lado=SLIP)
