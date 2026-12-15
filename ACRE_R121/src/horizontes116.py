"""Cadernos PAPER de BTC Spot. Saldos virtuais isolados, sem crédito na carteira curta.
A entrada e a saída exigem uma observação posterior à decisão. Não há execução presumida durante lacunas.
"""
from decimal import Decimal as D, ROUND_DOWN
from copy import deepcopy
from r111_paper import need,FEE,digest
from tecnica116 import CAT
H=3600000
def horizon(genes):
    z=genes['timeframe']*.70+genes['patience']*.30
    return ('scalp',0) if z<.72 else ('day',2*H) if z<1.02 else ('swing',72*H) if z<1.29 else ('position',30*24*H)
def signal(name,g,vals,archive=None):
    tf={'day':['m1','btc1','m5'],'swing':['h1','m5'],'position':['d1']}[name]
    opts=[(k,z[1]) for k,z in vals.items() if k.split('_',2)[1] in tf and k.split('_',2)[2] in ('ema','regressao','macd','rsi','suporte','obv','kama')]
    if not opts:return None
    selected=next(p for p in tf if any(k.startswith('fx_'+p+'_') for k,v in opts))
    opts=[(k,z) for k,z in opts if k.startswith('fx_'+selected+'_')]
    if len(opts)<2:return None
    more=[(k,v[1]) for k,v in vals.items() if k.startswith('fx_dado_') and CAT[k.split('_',2)[2]][0] in ('fundamental','onchain') and k not in ('fx_dado_oi','fx_dado_base','fx_dado_funding')]
    terms=[]
    for key,value in opts+more:
        family=CAT[key.split('_',2)[2]][0]
        w=g.get(family,1.)*(.35 if family in ('fundamental','onchain') else 1)
        if archive is not None:w*=archive.weight(name,key.split('_',2)[2])
        terms.append((key,w,value))
    vote=sum(w*v for _,w,v in terms)/sum(w for _,w,v in terms)
    return dict(serie=selected,score=round(vote,7),termos=[k for k,_,_ in terms])
class Portfolio:
    def __init__(self,source=None):
        self.slots=deepcopy(source or {});self.records=[]
        for z in self.slots.values():
            need(D(z['cash'])>=0 and not z.get('buy') and z['perfil'] in ('day','swing','position','scalp'),'caderno incompatível')
    def note(self,seat,t,kind,**extra):
        self.records.append(dict(vaga=seat,ms=t,tipo=kind,**extra))
    def step(self,slot,actor,g,frame,values,spec):
        key=str(slot);t=frame['available'];q=frame['quotes']['spot'];fee=FEE['spot']
        name,dur=horizon(g)
        z=self.slots.setdefault(key,dict(cash='1000',perfil=name,realizado='0',fechadas=0,positivas=0,pico='1000',queda='0',ultima=0))
        need(z['ultima']<t,'quadro de caderno repetido')
        if z['ultima'] and t-z['ultima']>120000 and z.get('pos'):
            self.note(slot,t,'retomada',intervalo_ms=t-z['ultima'])
        z['ultima']=t;z['ator']=actor
        cash=D(z['cash']);bid=D(q['bids'][0][0]);ask=D(q['asks'][0][0]);pos=z.get('pos')
        if not pos:z['perfil']=name
        if pos and pos.get('vender_em') and t>pos['vender_em']:
            qty=D(pos['qty'])
            if D(q['bids'][0][1])>=qty and bid*qty>=D(spec['min_notional']):
                net=qty*bid*(1-fee);pnl=net-D(pos['custo']);cash+=net
                z.update(cash=str(cash),realizado=str(D(z['realizado'])+pnl),fechadas=z['fechadas']+1,positivas=z['positivas']+int(pnl>0),descanso=t+H)
                self.note(slot,t,'saida',origem=pos['abertura'],preco=str(bid),motivo=pos['motivo'],taxa=str(qty*bid*fee),liquido=str(pnl),perfil=pos['perfil'])
                del z['pos'];pos=None
        if z.get('buy') and t>z['buy']['ms']:
            plan=z.pop('buy')
            if t-plan['ms']<=90000:
                step=D(spec['step']);qty=(D(plan['tamanho'])/ask/step).to_integral_value(rounding=ROUND_DOWN)*step
                cost=qty*ask*(1+fee)
                if (D(spec['min_qty'])<=qty<=min(D(spec['max_qty']),D(q['asks'][0][1])) and
                    ask*qty>=D(spec['min_notional']) and cost<=cash and not pos):
                    cash-=cost
                    pos=dict(perfil=plan['perfil'],abertura=t,decisao=plan['ms'],autor=plan['autor'],preco=str(ask),qty=str(qty),
                        custo=str(cost),prazo=t+plan['dur'],stop=plan['stop'],sinal=plan['sinal'])
                    z.update(cash=str(cash),pos=pos,perfil=plan['perfil'])
                    self.note(slot,t,'entrada',pos=deepcopy(pos),taxa=str(ask*qty*fee))
        eq=cash+(D(pos['qty'])*bid*(1-fee) if pos else D(0))
        z.update(marcado=str(eq),pico=str(max(D(z['pico']),eq)))
        z['queda']=str(max(D(z['queda']),D(z['pico'])-eq))
        name=z['perfil'];v=signal(name,g,values,getattr(self,'archive119',None)) if name!='scalp' else None
        z['sinal']=v
        if pos:
            reason='prazo' if t>=pos['prazo'] else 'protecao' if bid<=D(pos['preco'])*(1-D(pos['stop'])) else None
            if not reason and v and v['score']<-.32 and t-pos['abertura']>(pos['prazo']-pos['abertura'])//5:reason='inversao'
            if reason and not pos.get('vender_em'):
                pos.update(vender_em=t,motivo=reason);self.note(slot,t,'ordem_saida',motivo=reason)
        elif (v and v['score']>.10*g['confirmation'] and t>=z.get('descanso',0) and not z.get('buy')
                and (ask-bid)/ask<D('.003') and D(z['queda'])<D('100')):
            z['buy']=dict(ms=t,perfil=name,autor=actor,dur=dur,sinal=v,stop=str(round(min(.08,.02*g['risk']),5)),tamanho=round(min(200,105*g['risk'])))
            self.note(slot,t,'ordem_entrada',plano=deepcopy(z['buy']))
    def finish(self):
        for z in self.slots.values():z.pop('buy',None)
        return self.slots
    def summary(self):
        return dict(abertas=sum(bool(z.get('pos')) for z in self.slots.values()),encerradas=sum(z['fechadas'] for z in self.slots.values()),
            positivas=sum(z['positivas'] for z in self.slots.values()),realizado=str(sum((D(z['realizado']) for z in self.slots.values()),D(0))),
            marcado=str(sum((D(z.get('marcado','1000'))-1000 for z in self.slots.values()),D(0))),
            eventos=len(self.records),assinatura=digest(self.records),escopo='Simulações individuais BTC Spot em USDT, sem prêmio')
