"""Settled native-currency balances, independent of energy and of other wallets.
No cross margin, simultaneous positions or claim of exact exchange settlement.
Unresolved executions freeze the wallet instead of silently refunding capital.
"""
from decimal import Decimal, localcontext
import os, re

PRODUCTS=('spot','um','cm')
INITIAL={'spot':'10000','um':'10000','cm':'0.1'}
CURRENCY={'spot':'USDT','um':'USDT','cm':'BTC'}
MODES=('carry','episode')

def need(ok,msg):
    if not ok:raise ValueError('R111 wallet: '+msg)

def amount(value):
    # Internal balances can have 50 significant digits from inverse PnL.
    # Never use this relaxed exponent bound for external market input.
    need(type(value) in (str,int,Decimal),'exact decimal required')
    s=str(value);need(len(s)<=128 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',s) is not None,'balance encoding')
    v=Decimal(s);need(v.is_finite() and Decimal(0)<=v<=Decimal('1e18'),'balance bounds');return v

def text(v):return format(v,'f')

class WalletBook:
    def __init__(self,mode):
        need(mode in MODES,'mode');self.mode=mode;self.rows={};self.last_end={}
    def state(self,actor,market):
        need(type(actor) is int and actor>=0 and market in PRODUCTS,'wallet identity')
        return dict(self.rows.get((actor,market),{'market':market,'currency':CURRENCY[market],'balance':INITIAL[market],'version':0,'frozen':False,'reason':None,'last_end':None}))
    def can_start(self,actor,market,start):
        s=self.state(actor,market)
        return not s['frozen'] and amount(s['balance'])>0 and start>=self.last_end.get(actor,0)
    def start(self,actor,market,start):
        need(type(start) is int and self.can_start(actor,market,start),'frozen, exhausted or overlapping wallet')
        return self.state(actor,market)
    def settle(self,actor,job,result):
        p=job['policy']['market'];s=self.start(actor,p,job['start']);need(job['wallet_start']==s,'start balance/version mismatch')
        need(type(job['end']) is int and job['end']>job['start'],'chronology')
        need(result['policy']==job['policy'] and result['start']==job['start'] and result['end']==job['end'],'result binding')
        need(result.get('teaching_eligible') is False,'market training forbidden')
        at=job['end']
        if job.get('settlement')=='terminal/1':
            at=result.get('settled_at')
            need(type(at) is int and job['start']<=at<=job['end'] and result['deadline']==job['end'],'actual end')
            need(result['state'] in ('flat','cancelled','closed','invalid'),'nonterminal settlement')
            if result['state']=='closed':need(result['fills'][-1]['seq']==at and result['fills'][-1]['reduce_only'],'exit event')
            if result['state']=='flat':need(at==job['start'] and not result['fills'],'flat event')
        new=dict(s);new['version']+=1;new['last_end']=at
        if result['valid']:
            a=result['account'];need(amount(a['initial'])==amount(s['balance']),'wrong initial capital')
            need(Decimal(a['qty'])==0 and Decimal(a['margin'])==0 and Decimal(a['entry'])==0,'unclosed position')
            with localcontext() as c:
                c.prec=50
                cash=amount(a['cash']);expected=amount(s['balance'])+Decimal(a['realized'])-Decimal(a['fees'])+Decimal(a['funding'])
                need(abs(cash-expected)<=Decimal('1e-38'),'native conservation')
                need(Decimal(result['return_native'])==cash/amount(s['balance'])-1,'return denominator')
                if not result['fills']:need(cash==amount(s['balance']) and Decimal(a['fees'])==0,'no-fill cash mutation')
                if self.mode=='carry':new['balance']=text(cash)
        elif result['fills']:
            # The last settled balance is not a valuation of an unknown open position.
            # Do not let later trials reset or spend this unresolved capital.
            new['frozen']=True;new['reason']=str(result.get('reason','unresolved fill'))[:240]
        if self.mode=='episode':
            # Historical independent-episode control: freeze only in carry mode.
            new['frozen']=False;new['reason']=None
        self.rows[(actor,p)]=new;self.last_end[actor]=at;return dict(new)
    def view(self,actor):return {p:self.state(actor,p) for p in PRODUCTS}
    def report(self):
        return {'mode':self.mode,'initial_per_product':dict(INITIAL),'scope':'settled native balances per scientist/product; frozen balance is last known settlement, not current equity; no cross-margin or crash resume','rows':{f'{i}:{p}':dict(v) for (i,p),v in sorted(self.rows.items())},'frozen':sum(int(v['frozen']) for v in self.rows.values())}
