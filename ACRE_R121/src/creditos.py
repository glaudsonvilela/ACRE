"""Contabilidade da R113. Créditos internos em milionésimos, nunca USDT ou BTC."""
from collections import Counter
from decimal import Decimal as D, localcontext
from r111_paper import need
from r111_wallet import INITIAL
from funding import guarded

UNIT=1_000_000
TURN=25_000
START=100*UNIT
def units(x):
    return int((D(str(x))*UNIT).to_integral_value())

def comparable(j,main,alt):
    if not alt or not alt['valid'] or guarded(alt) or alt['state']!='closed':return False
    a,b=j['policy'],j['alternative']
    return (bool(b) and all(a[k]==b[k] for k in ('market','hold','wait','entry_ticks'))
            and D(a['budget'])==D(b['budget']) and main['start']==alt['start']==j['start']
            and D(main['account']['initial'])==D(alt['account']['initial'])==D(j['wallet_start']['balance']))

def evaluate_reward(job,main,alt,proof,peak,paid_turn,contract=None):
    """Regra fechada. A contraprova pode devolver no máximo a tarifa do turno."""
    market=job['policy']['market']
    if 'destino' in job and job['destino']['via']=='laboratorio':
        return peak,0,0,0
    origin=D(INITIAL[market])
    peak=max(peak,origin,D(job['wallet_start']['balance']))
    if not proof or not main['valid'] or guarded(main) or main['state'] not in ('flat','closed'):
        return peak,0,0,0
    with localcontext() as ctx:
        ctx.prec=60
        net=D(main['flat_delta_native'])
        cash=D(main['account']['cash'])
        advance=max(D(0),cash-peak)
        peak=max(peak,cash)
        # Cada ponto-base novo sobre o saldo de referência vale 0,1 crédito. Teto de um crédito.
        prize=min(UNIT,int(advance*1000*UNIT/origin)) if net>0 and main['state']=='closed' else 0
        rebate=share=0
        if comparable(job,main,alt):
            baseline=D(alt['flat_delta_native'])
            benefit=net-baseline
            improved=max(0,int(benefit*1000*UNIT/origin))
            if baseline<net<=0 and 'destino' not in job:
                rebate=min(paid_turn,TURN,improved)
            if prize and improved and contract and contract.get('distinct_family'):
                share=min(units(contract['price']),prize//4,improved//4)
        return peak,prize,rebate,share

class Ledger:
    def __init__(self):
        self.balance={}
        self.peak={}
        self.last_fee={}
        self.paid_at={}
        self.account=Counter()
        self.pool=0
        self.seen=set()
    def birth(self,i,m,capital):
        need(i not in self.balance,'conta repetida')
        self.balance[i]=units(capital)
        self.peak[i]=D(INITIAL[m])
    def inherit(self,old,child):
        need(self.balance.pop(old)==self.balance[child],'herança de créditos')
        self.peak[child]=self.peak.pop(old)
    def debit(self,i,expense,fee):
        need(0<=fee<=self.balance[i],'débito sem saldo')
        self.balance[i]-=fee;self.pool+=fee;self.account[expense]+=fee
    def turn(self,i,tick):
        fee=min(TURN,self.balance[i])
        self.debit(i,'turnos',fee)
        self.last_fee[i]=(tick,fee)
    def query(self,i,fee):
        self.debit(i,'consultas',units(fee))
    def bind(self,j,tick):
        charged,cost=self.last_fee[j['author']]
        need(charged==tick and j['id'] not in self.paid_at,'custo do turno')
        self.paid_at[j['id']]=cost
        self.last_fee.pop(j['author'])
    def settle(self,j,row,c):
        i=j['author'];idx=j['id']
        need(idx not in self.seen and idx in self.paid_at,'liquidação de crédito duplicada')
        self.seen.add(idx)
        peak,prize,rebate,share=evaluate_reward(j,row['result'],row['other'],row.get('proof'),
                                              self.peak[i],self.paid_at.pop(idx),c)
        self.peak[i]=peak
        prize=min(self.pool,prize)
        rebate=min(self.pool-prize,rebate)
        share=min(prize//4,share)
        if share:
            need(c['owner']==i and c['helper']!=i and c['id']==j['contract'],'contrato divergente')
            self.balance[c['helper']]+=share
        self.pool-=prize+rebate
        self.balance[i]+=prize-share+rebate
        self.account['lucro_autor']+=prize-share
        self.account['lucro_ajudante']+=share
        self.account['reembolso']+=rebate
        self.account['premios']+=int(prize>0)
        self.account['reembolsos']+=int(rebate>0)
        self.account['contratos_pagos']+=int(share>0)
        return dict(job=idx,actor=i,profit_micro=prize,refund_micro=rebate,helper_micro=share,
                    helper=c['helper'] if share else None,high_water=str(peak),proof=row.get('proof'))
    def report(self):
        available=sum(self.balance.values())
        need(self.pool>=0 and min(self.balance.values())>=0 and available+self.pool==START*len(self.balance),'conservação do livro')
        return dict(regra='maximo_liquido_v1',premios=self.account['premios'],reembolsos=self.account['reembolsos'],
            contratos_pagos=self.account['contratos_pagos'],por_pesquisa=0,por_revisao=0,
            **{name:self.account[name]/UNIT for name in ('lucro_autor','lucro_ajudante','reembolso','turnos','consultas')},
            tesouro=self.pool/UNIT,em_circulacao=available/UNIT,conservado=True,
            ativos={str(i):dict(creditos=x/UNIT,maximo_nativo=str(self.peak[i])) for i,x in sorted(self.balance.items())})

class Audit:
    """Reconstrói os débitos e os prêmios a partir dos eventos, trabalhos e contrafactuais."""
    def __init__(self,out,jobs,done):
        import json
        self.b=Ledger();self.jobs=jobs;self.done=done
        self.contracts={c['id']:c for c in json.loads((out/'contratos.json').read_text())}
        self.prices={};self.paid=set();self.offers={}
    def apply(self,kind,z,tick):
        b=self.b
        if kind=='birth':
            if not z['parents']:need(units(z['capital'])==START,'capital inicial')
            b.birth(z['id'],z['market'],z['capital'])
        elif kind=='selection':b.inherit(z['retired'],z['child'])
        elif kind=='inferencia':
            for agent in z['saidas']:b.turn(agent['ator'],tick)
        elif kind=='offer':
            price=round(min(.25,(b.balance[z['actor']]/UNIT)*.001),4)
            need(price==z['price'],'preço de consulta')
            self.offers[z['actor']]=z
        elif kind=='dispatch':
            offer=self.offers.pop(z['actor'])
            need(offer['price']==z['charge'] and offer['project']==z['project'] and offer['asof']==z['asof'],'cobrança de consulta')
            b.query(z['actor'],z['charge'])
        elif kind=='schedule':b.bind(self.jobs[z['id']],tick)
        elif kind=='merit':need(z['credits']==0,'pagamento de reputação')
        elif kind=='accept':self.prices[z['id']]=z['price']
        elif kind=='settlement':
            j=self.jobs[z['job']];row=self.done[j['id']]
            c=self.contracts.get(j['contract'])
            if j['contract']:
                from pesquisa import family
                need(c and c['job']==j['id'] and c['price']==self.prices[c['id']] and c['owner']==j['author']
                     and c['distinct_family']==(family(j['alternative'] or j['policy'])!=family(j['policy'])),'contrato sem origem')
            expected=b.settle(j,row,c)
            need(expected==z,'crédito sem resultado comprovado')
            if c:need(units(c['paid'])==z['helper_micro'],'pagamento da equipe')
            if z['helper_micro']:self.paid.add(c['id'])
    def finish(self,report):
        b=self.b
        ledger=b.report()
        if report.get('configuration',{}).get('capital'):ledger['regra']='maximo_liquido_sem_reembolso_v2'
        need(b.seen==set(self.done) and set(b.paid_at)==set(self.jobs)-set(self.done),'saldos pendentes')
        need(self.paid=={c['id'] for c in self.contracts.values() if c.get('paid')},'pagamento sem contrato')
        need(ledger==report['economia'] and units(report['treasury'])==b.pool and
             units(report['synergy']['paid'])==b.account['lucro_ajudante'],'divergência de créditos')
