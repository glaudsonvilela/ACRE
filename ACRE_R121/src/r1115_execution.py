"""EPISTEME paper v1. Independent counterfactual wallets, no order transport.
Frame boundaries, including the last one, are chosen before trading. A limit
is a trigger for an IOC on visible depth. There is no simulated maker queue.
"""
from decimal import Decimal as D, localcontext
from r111_paper import (Account, PRODUCTS, FEE, IM, MM, FEATURES, ZERO, check_expr,
                         evaluate, features, mid, need, digest, dec, floorq, text, canonical)
from r111_wallet import amount
from copy import deepcopy
from funding import unsafe_horizon

VERSION='episteme/1'
MAX_HOLD=300
RULES={'schema':'episteme-rules/1','fee':{p:text(v) for p,v in FEE.items()},
       'initial_margin':text(IM),'maintenance':text(MM),'latency_ms':100,
       'rounding':'fee per visible level, ceil 1e-8 native','calibrated':False}
def validate_rules(r):
    need(type(r) is dict and set(r)==set(RULES) and r['schema']==RULES['schema']
         and r['calibrated'] is False and r['rounding']==RULES['rounding'],'invalid paper rules')
    need(type(r['fee']) is dict and set(r['fee'])==set(PRODUCTS)
         and all(type(x) is str and 0<=dec(x)<=D('.05') for x in r['fee'].values()),'fee domain')
    need(type(r['initial_margin']) is str and type(r['maintenance']) is str
         and 0<dec(r['maintenance'])<dec(r['initial_margin'])<=1,'margin domain')
    need(type(r['latency_ms']) is int and 0<=r['latency_ms']<=5000,'latency domain')
    return deepcopy(r)

API_KEYS={'version','market','signal','hold','exit','entry_ticks','wait','budget'}
def validate(p):
    need(set(p)==API_KEYS
         and p['version']==VERSION and p['market'] in PRODUCTS,'EPISTEME schema')
    need(type(p['hold']) is int and 1<=p['hold']<=MAX_HOLD
         and type(p['wait']) is int and 1<=p['wait']<=min(60,p['hold']),'decision window')
    need(p['entry_ticks'] is None or type(p['entry_ticks']) is int and abs(p['entry_ticks'])<=5000,'limit offset')
    need(type(p['budget']) is str and 0<=dec(p['budget'])<=1000,'budget in quote units')
    need('fx_' not in canonical(p['exit']),'indicadores restritos à entrada na decisão')
    for expr in (p['signal'],p['exit']):
        check_expr(expr)
        wire=canonical(expr)
        need('"volume_rate"' not in wire,'BTC/s not a scalar ratio')
        need(p['market']=='um' or '"basis"' not in wire,'basis needs USD-M')
        need(p['market']!='spot' or '"funding"' not in wire,'no Spot funding')
    return deepcopy(p)

def upgrade(p,**kw):
    return validate({'version':VERSION,'entry_ticks':None,'wait':1,'exit':'0','budget':'100',**p,**kw})

GESTAO='confirmacao/1'
def atraso(job):
    if job.get('gestao')!=GESTAO:return 0
    return (job['decision_ms']-job['decision_available']+job['rules']['latency_ms'])//1000

class Order:
    """Only advance() reads subsequent quotes. Each quote is processed once."""
    def __init__(self,specs,frames,job):
        self.specs=specs
        self.p=p=validate(job['policy'])
        self.m=m=p['market']
        self.early=job.get('settlement')=='terminal/1'
        need('settlement' not in job or self.early,'unknown settlement mode')
        self.start=self.at=job['start']
        self.end=job['end']
        need('gestao' not in job or job['gestao']==GESTAO,'gestão desconhecida')
        self.managed='gestao' in job
        self.offset=atraso(job)
        self.confirms=0
        self.tempo_min=min(15,max(2,p['hold']//3))
        need(type(self.start) is int and type(self.end) is int and self.start>=5 and self.end==self.start+1+p['hold']+self.offset,'window binding')
        self.rules=validate_rules(job['rules'])
        need(job['rules_hash']==digest([specs,self.rules]) and job['policy_hash']==digest(p),'decision commitment')
        t=frames[self.start]['available']
        self.decision=job.get('decision_ms',t)
        from r111_chronos import MAX_AGE_MS
        need(type(self.decision) is int and 0<=self.decision-t<=MAX_AGE_MS and t==job['decision_available'],'decision time')
        wallet=job['wallet_start']
        need(wallet['market']==m and wallet['currency']==specs[m]['margin'] and wallet['frozen'] is False,'wallet scope')
        self.a=a=Account(specs[m],wallet['balance'])
        a.fee_rate=dec(self.rules['fee'][m])
        a.im_rate=dec(self.rules['initial_margin'])
        a.mm_rate=dec(self.rules['maintenance'])
        self.events=[]
        self.exit_after=None
        self.error=None
        self.sig=None
        self.status='waiting'
        self.trace=digest(['episteme-economic-path/1',m,a.m['margin'],a.snapshot()])
        self.peak=a.initial
        self.max_equity_decline=ZERO
        self.seen_depth=False
        q=frames[self.at]['quotes'][m]
        self.initial_id=q['update_id']
        if self.guard_funding(frames[self.at],self.at,self.decision):
            return
        with localcontext() as c:
            c.prec=50
            try:
                self.sig=evaluate(p['signal'],features(frames,self.at,m,specs))
                self.side='buy' if self.sig>0 else 'sell' if self.sig<0 and m!='spot' else None
                self.qty=floorq(dec(p['budget'])/(dec(a.m['contract_size']) if m=='cm' else mid(q)),dec(a.m['step']))
                self.limit=None
                if not self.side or not self.qty:
                    self.status='flat'
                elif p['entry_ticks'] is not None:
                    ref=q['asks' if self.side=='buy' else 'bids'][0][0]
                    self.limit=dec(ref)+D(1 if self.side=='buy' else -1)*p['entry_ticks']*dec(a.m['tick'])
                    need(self.limit>0,'nonpositive limit')
            except (ValueError,ArithmeticError) as e:self.fail(e)
    def guard_funding(self,frame,k,decision):
        from r111_chronos import MAX_GAP
        if not unsafe_horizon(frame,self.m,self.end-k,decision,MAX_GAP):
            return False
        # Nenhuma posição aberta é apagada ou marcada como cancelada.
        need(not self.a.qty and not self.a.fills,'funding guard after fill')
        self.status='cancelled'
        self.events.append([k,'funding_guard',frame['quotes'][self.m]['next_funding']])
        return True
    def fail(self,e):
        self.status='invalid'
        self.error=str(e)[:180]
    def _advance(self,frames,k):
        f=frames[k];q=f['quotes'][self.m];a=self.a
        need(f['seq']==k and 0<f['available']-frames[k-1]['available']<=30000,'gap or chronology')
        received=q.get('depth_received',q['received'])
        need(type(received) is int and 0<=f['available']-received<=10000,'depth timestamp')
        if self.status in ('closed','cancelled','invalid','flat'):return
        if self.status=='waiting' and self.guard_funding(f,k,f['available']):return
        a.apply(f)
        if self.status=='waiting':
            if received>self.decision+self.rules['latency_ms'] and q['update_id']>self.initial_id:
                self.seen_depth=True
                res=a.order(self.side,self.qty,limit=self.limit)
                if a.qty:
                    self.status='open'
                    self.events.append([k,'entry',res['filled'],res['unfilled']])
                elif res.get('reason')!='no depth':
                    self.status='cancelled'
                    self.events.append([k,'cancel',res.get('reason')])
            if self.status=='waiting' and k>=self.start+self.p['wait']+self.offset:
                need(self.seen_depth,'no eligible post-decision depth before expiry')
                self.status='cancelled'
                self.events.append([k,'expire'])
        elif self.status=='open':
            if k==self.end or (self.exit_after is not None and received>self.exit_after):
                # Deadline exit is a standing instruction recorded at start.
                need(received>a.fills[-1]['available'] and q['update_id']>a.fills[-1]['update_id'],'stale exit depth')
                res=a.order('sell' if a.qty>0 else 'buy',abs(a.qty),True)
                self.events.append([k,'reduce',res['filled'],res['unfilled']])
                if not a.qty:self.status='closed'
                elif k==self.end:raise ValueError('exit incomplete')
                else:self.exit_after=f['available']+self.rules['latency_ms']
            elif self.exit_after is None:
                if self.managed:
                    # Saída protetiva sempre tem prioridade sobre o tempo de confirmação.
                    px=dec(q['bids' if a.qty>0 else 'asks'][0][0])
                    mov=(px/a.entry-1)*(1 if a.qty>0 else -1)
                    if mov<=-2*a.fee_rate:
                        self.exit_after=f['available']+self.rules['latency_ms']
                        self.events.append([k,'risk_trigger'])
                    elif f['available']-a.fills[0]['available']>=1000*self.tempo_min:
                        hit=evaluate(self.p['exit'],features(frames,k,self.m,self.specs))>0
                        self.confirms=self.confirms+1 if hit else 0
                        if self.confirms>=2:
                            self.exit_after=f['available']+self.rules['latency_ms']
                            self.events.append([k,'exit_trigger'])
                elif evaluate(self.p['exit'],features(frames,k,self.m,self.specs))>0:
                    self.exit_after=f['available']+self.rules['latency_ms']
                    self.events.append([k,'exit_trigger'])
        mark=mid(q) if self.m=='spot' else dec(q['mark'],True)
        equity=a.equity(mark)
        self.peak=max(self.peak,equity)
        self.max_equity_decline=max(self.max_equity_decline,1-equity/self.peak)
        self.trace=digest([self.trace,k,a.snapshot(),text(equity),text(mark)])
    def advance(self,frames,through):
        need(self.at<=through<len(frames),'advance outside tape')
        with localcontext() as c:
            c.prec=50
            if self.early and self.status not in ('waiting','open'):return self.result()
            for k in range(self.at+1,min(through,self.end)+1):
                try:self._advance(frames,k)
                except (ValueError,ArithmeticError) as e:self.fail(e)
                self.at=k
                if self.early and self.status not in ('waiting','open'):return self.result()
            if self.at==self.end:return self.result()
    def open_state(self):
        return {'asof_frame':self.at,'state':self.status,'account':self.a.snapshot(),'fills':deepcopy(self.a.fills),
                'events':deepcopy(self.events),'reason':self.error,'trace':self.trace,'teaching_eligible':False}
    def result(self):
        a=self.a
        r={'valid':self.error is None,'policy':self.p,'start':self.start,'end':self.end,
           'fills':a.fills,'teaching_eligible':False,'state':self.status,'events':self.events,
           'path_hash':self.trace,'scope':'independent counterfactual, visible IOC, paper proxies'}
        if self.early:
            need(self.status not in ('waiting','open'),'unsettled result')
            r.update(settled_at=self.at,deadline=self.end)
        if self.error:return dict(r,reason=self.error,unresolved=a.snapshot())
        need(not a.qty and self.status in ('closed','cancelled','flat'),'unsettled episode')
        a.check()
        return dict(r,account=a.snapshot(),signal=text(self.sig) if self.sig is not None else None,return_native=text(a.cash/a.initial-1),
                    max_equity_decline=text(self.max_equity_decline),flat_delta_native=text(a.cash-a.initial),currency=a.m['margin'])

def replay(specs,frames,job):
    order=Order(specs,frames,job)
    through=min(job['end'],len(frames)-1) if order.early else job['end']
    result=order.advance(frames,through)
    need(result is not None,'result still pending')
    return result

def check_pressure(records,frames):
    # Contention diagnostic, no reallocation or attribution to an actual trader.
    requests={};available={}
    for r in records:
        m=r['job']['policy']['market']
        for fill in r['result']['fills']:
            side='asks' if fill['side']=='buy' else 'bids'
            q=frames[fill['seq']]['quotes'][m]
            need(fill['update_id']==q['update_id'],'depth identity')
            levels={dec(px):dec(size) for px,size in q[side]}
            for size,px in fill['levels']:
                key=(m,q['update_id'],side,dec(px))
                available[key]=levels[dec(px)]
                requests[key]=requests.get(key,ZERO)+dec(size)
    return {'buckets':len(requests),'oversubscribed':sum(v>available[k] for k,v in requests.items()),
            'shared_execution':False}
