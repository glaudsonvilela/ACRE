"""Event-oriented research broker. Snapshot replay, not venue matching or real trading.
All wallets are virtual; each instrument's native settlement currency is kept separate.
No network access. No execution using historical candle closes or print prices.
"""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from atlas_market import Store,require,digest,number

class Broker:
    def __init__(self,balances,fee=.0005,initial_margin=.34,maintenance=.01,max_age_ms=30000):
        self.cash={k:number(v) for k,v in balances.items()};require(all(v>=0 for v in self.cash.values()),'negative initial balance');require(0<=fee<.1 and 0<maintenance<initial_margin<=1 and max_age_ms>0,'risk configuration')
        self.fee=fee;self.im=initial_margin;self.mm=maintenance;self.max_age=max_age_ms;self.books={};self.positions={};self.options={};self.mark={};self.clock=0;self.events=[];self.liquidations=0;self.deficit=0.;self.fills=[];self.funded=set();self.seen=set()
    def bal(self,c):return self.cash.get(c,0.)
    def debit(self,c,v):require(v>=0 and self.bal(c)+1e-10>=v,'insufficient balance');self.cash[c]=max(0.,self.bal(c)-v)
    def credit(self,c,v):require(v>=0,'invalid credit');self.cash[c]=self.bal(c)+v
    def apply(self,e):
        t=int(e['available']);require(t>=self.clock and int(e['t'])<=t,'chronology');self.clock=t;key=e.get('id') or digest(e);require(key not in self.seen,'duplicate event');self.seen.add(key);k=e['instrument'];p=e['payload'];kind=e['kind']
        if kind=='book':
            b=copy.deepcopy(p);b['event']=key;b['t']=int(e['t']);b['available']=t
            for side in ('bids','asks'):
                require(all(len(x)==2 and all(math.isfinite(v) and v>0 for v in x) for x in b[side]),'invalid depth')
            require(b['bids']==sorted(b['bids'],reverse=True) and b['asks']==sorted(b['asks']),'depth order');require(not b['asks'] or not b['bids'] or b['bids'][0][0]<b['asks'][0][0],'crossed book')
            self.books[k]=b
        elif kind=='mark':self.mark[k]=number(p['price'],True);self._risk(k)
        elif kind=='funding':
            require((k,e['t']) not in self.funded,'duplicate funding');self.funded.add((k,e['t']))
            if k in self.positions:
                pos=self.positions[k];pos['margin']-=pos['q']*number(p['mark'],True)*number(p['rate']);self.mark[k]=number(p['mark'],True);self._risk(k)
        elif kind=='settlement':
            if k in self.options:
                o=self.options[k];require(t>=o['meta']['expiry'],'premature settlement');idx=number(p['index'],True);m=o['meta'];require(m['option_type'] in ('put','call') and m['settlement']=='BTC','option spec');pay=max(0.,(m['strike']-idx) if m['option_type']=='put' else (idx-m['strike']))/idx*o['q'];self.credit('BTC',pay);del self.options[k]
        self.events.append(key)
    def _risk(self,k):
        if k not in self.positions or k not in self.mark:return
        p=self.positions[k];m=self.mark[k];equity=p['margin']+p['q']*(m-p['entry'])
        if equity<=abs(p['q'])*m*self.mm:
            self.liquidations+=1;self.deficit+=max(0.,-equity);del self.positions[k] # conservative loss of whole isolated collateral; not venue liquidation engine
    def _trade(self,k,side,q,p,meta):
        quote=meta['quote'];typ=meta['kind'];cost=q*p;fee=cost*self.fee
        if typ=='spot':
            if side=='buy':self.debit(quote,cost+fee);self.credit(meta['base'],q)
            else:self.debit(meta['base'],q);self.credit(quote,cost-fee)
        elif typ=='option':
            require(meta['settlement']=='BTC' and quote=='BTC' and self.clock<meta['expiry'],'option not supported/expired')
            old=self.options.get(k,{'q':0.,'meta':meta});require(old['meta']==meta,'contract change')
            if side=='buy':self.debit(quote,cost+fee);old['q']+=q
            else:require(old['q']+1e-10>=q,'only covered long options');old['q']-=q;self.credit(quote,cost-fee)
            if old['q']>1e-10:self.options[k]=old
            else:self.options.pop(k,None)
        elif typ=='perp':
            require(k in self.mark,'mark required');sign=1 if side=='buy' else -1;old=self.positions.get(k,{'q':0.,'entry':p,'margin':0.,'quote':quote});oq=old['q'];require(old['quote']==quote,'quote change')
            if oq*sign<0:
                require(q<=abs(oq)+1e-10,'close before reversal');frac=min(1.,q/abs(oq));released=old['margin']*frac;net=released+math.copysign(q,oq)*(p-old['entry'])-fee
                require(net>=0,'close would exceed isolated collateral');self.credit(quote,net);old['margin']-=released;old['q']+=sign*q
            else:
                margin=cost*self.im;self.debit(quote,margin+fee);old['entry']=(abs(oq)*old['entry']+q*p)/(abs(oq)+q);old['margin']+=margin;old['q']+=sign*q
            if abs(old['q'])<=1e-10:self.positions.pop(k,None)
            else:self.positions[k]=old
            self._risk(k)
        else:raise ValueError('instrument type')
    def order(self,k,side,quantity,limit=None):
        require(side in ('buy','sell') and number(quantity,True)>0,'order');require(k in self.books,'no executable depth');book=self.books[k];require(self.clock-book['t']<=self.max_age and self.clock-book['available']<=self.max_age,'stale quote');require(book.get('state') in (None,'open'),'market closed');meta=book['meta'];remaining=float(quantity);out=[];best=book['asks' if side=='buy' else 'bids'];reason='depth exhausted'
        if limit is not None:number(limit,True)
        for level in best:
            price,avail=level
            if limit is not None and ((side=='buy' and price>limit) or (side=='sell' and price<limit)):reason='limit';break
            q=min(remaining,avail)
            if q<=1e-12:continue
            if meta['kind']=='option':
                lot=meta['min_trade_amount'];q=math.floor((q+1e-12)/lot)*lot
                if q<=0:reason='minimum amount';continue
            try:self._trade(k,side,q,price,meta)
            except ValueError as e:reason=str(e);break
            level[1]-=q;remaining-=q;row={'instrument':k,'side':side,'quantity':q,'price':price,'fee':q*price*self.fee,'currency':meta['quote'],'event':book['event'],'t':self.clock};out.append(row);self.fills.append(row)
            if remaining<=1e-10:reason='filled';break
        return {'fills':out,'unfilled':max(0.,remaining),'status':reason,'order_type':'market IOC' if limit is None else 'marketable limit IOC'}
    def summary(self):return {'cash':self.cash,'isolated_positions':self.positions,'long_options':self.options,'fills':self.fills,'liquidations':self.liquidations,'uncovered_gap_proxy':self.deficit,'scope':'virtual balances by native currency; no cross-venue FX, no queue, no verified venue risk tiers, funding only when supplied, no real orders'}

def option_probe(events,policy,asof,max_age=120000):
    # Only static requested quantities/terms; refuse to substitute arbitrary dynamic policy or missing data.
    for k in ('put','strike','tenor','short','sale'):
        require(type(policy[k]) in (int,float),'dynamic policy requires explicit market adapter')
    require(policy['short']==0 and policy['sale']==0 and 0<policy['put']<=1,'probe limited to static spot + put')
    latest={}
    for e in events:
        if e['kind']=='book' and e['available']<=asof and asof-e['t']<=max_age:latest[e['instrument']]=e
    spot=latest.get('binance_spot:BTCUSDT');require(spot and spot['payload']['bids'] and spot['payload']['asks'],'missing contemporaneous spot')
    mid=(spot['payload']['bids'][0][0]+spot['payload']['asks'][0][0])/2;want=mid*policy['strike'];expiry=asof+policy['tenor']*86400000
    options=[e for e in latest.values() if e['venue']=='deribit' and e['payload']['meta'].get('option_type')=='put' and e['payload']['meta']['expiry']>asof and e['payload'].get('state')=='open' and e['payload']['asks']]
    require(options,'no contemporaneous option asks');e=min(options,key=lambda e:(abs(e['payload']['meta']['strike']/want-1)+abs(e['payload']['meta']['expiry']-expiry)/(90*86400000),e['instrument']));m=e['payload']['meta']
    broker=Broker({'BTC':10.},max_age_ms=max_age);broker.apply(e);broker.clock=asof;order=broker.order(e['instrument'],'buy',policy['put']);cost=sum(x['quantity']*x['price']+x['fee'] for x in order['fills']);return {'requested_strike':want,'listed_strike':m['strike'],'requested_expiry':expiry,'listed_expiry':m['expiry'],'requested_quantity':policy['put'],'filled':sum(x['quantity'] for x in order['fills']),'premium_and_assumed_fee_btc':cost,'source_events':[spot['id'],e['id']],'quote_probe':True,'order':order,'limitations':'Snapshot depth at observation, simulated IOC, separate virtual BTC premium budget; no full portfolio PnL, no claim of actual fills or future protection.'}

def replay(events,orders,balances,**kw):
    # Events already available by each decision timestamp; each order can only use last observed book.
    b=Broker(balances,**kw);events=iter(sorted(events,key=lambda e:(e['available'],e['t'],e['id'])));e=next(events,None);records=[]
    for o in sorted(orders,key=lambda o:o['t']):
        require(type(o['t']) is int and o['t']>=b.clock,'order chronology')
        while e is not None and e['available']<=o['t']:b.apply(e);e=next(events,None)
        b.clock=o['t'];records.append(b.order(o['instrument'],o['side'],o['quantity'],o.get('limit')))
    while e is not None:b.apply(e);e=next(events,None)
    return {'orders':records,'broker':b.summary()}

def main():
    a=argparse.ArgumentParser();a.add_argument('--root',type=Path,required=True);g=a.add_mutually_exclusive_group(required=True);g.add_argument('--plan',type=Path);g.add_argument('--probe',action='store_true');a.add_argument('--asof',type=int);p=a.parse_args();s=Store(p.root,readonly=True)
    try:
        if p.probe:
            import acre_st039_finance_r2 as f
            asof=p.asof or s.db.execute("SELECT max(available) FROM events WHERE kind='book'").fetchone()[0];require(asof is not None,'no books captured');events=s.events(asof,'book',start=asof-120000,limit=10000);out={'asof_ms':asof,'scope':'paper snapshot only, not historical backtest or real order','strategies':{}}
            for name,policy in [('reference',f.BASELINES['put_proxy']),('S936_equivalent',dict(f.BASELINES['put_proxy'],strike=.95)),('S4093_equivalent',dict(f.BASELINES['put_proxy'],put=.2,strike=.9493))]:
                try:out['strategies'][name]=option_probe(events,policy,asof)
                except ValueError as e:out['strategies'][name]={'blocked':str(e)}
            print(json.dumps(out,indent=2));return
        plan=json.loads(p.plan.read_text());require(plan['start']<=plan['end'] and plan['end']-plan['start']<=31*86400000,'replay period');events=s.events(plan['end'],start=plan['start'],limit=100000);require(len(events)<100000,'event cap reached; narrow period');require(all(plan['start']<=x['t']<=plan['end'] for x in plan['orders']),'order window');print(json.dumps(replay(events,plan['orders'],plan['balances']),indent=2))
    finally:s.close()
if __name__=='__main__':main()
