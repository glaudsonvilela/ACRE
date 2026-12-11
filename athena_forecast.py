"""Prospective BTCUSDT spot close forecasts, paper scientific observations only.
Public read-only exchange data. Local clock and hash commitment are NOT a third-party timestamp.
Never backfill predictions after an event. Settlement is a separate, explicit command.
"""
from __future__ import annotations
import argparse,datetime as dt,json,math,time,statistics as st,urllib.request,urllib.parse
from pathlib import Path
import acre_st039_finance_r2 as fin
from athena_sophia import atomic
BASE='https://data-api.binance.vision/api/v3/'
DAY=86400000

def get(endpoint,**params):
    if endpoint not in ('time','klines'):raise ValueError('read-only endpoint')
    url=BASE+endpoint+('?' + urllib.parse.urlencode(params) if params else '')
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'ACRE-ATHENA-science/4'}),timeout=8) as response:
        return json.loads(response.read(2_000_000))

def bars(raw,now):
    out=[]
    for row in raw:
        t,close,end=int(row[0]),float(row[4]),int(row[6])
        if end!=t+DAY-1 or t%DAY or not math.isfinite(close) or close<=0:raise ValueError('daily bar schema')
        if end<now:out.append({'open_ms':t,'close_ms':end,'close':close})
    if any(b['open_ms']!=a['open_ms']+DAY for a,b in zip(out,out[1:])):raise ValueError('daily bar gaps')
    return out

def snapshot():
    server=int(get('time')['serverTime']);local=int(time.time()*1000)
    if abs(server-local)>120000:raise ValueError('clock mismatch')
    raw=get('klines',symbol='BTCUSDT',interval='1d',limit=181);rows=bars(raw,server)
    if len(rows)<120 or server-rows[-1]['close_ms']>DAY+120000:raise ValueError('stale/insufficient feed')
    return {'source':BASE+'klines','symbol':'BTCUSDT','interval':'1d','server_ms':server,'local_ms':local,'bars':rows}

def estimate(rows,window,horizon,conditional):
    prices=[r['close'] for r in rows];sign=prices[-1]>prices[-2];events=[]
    for i in range(max(1,len(prices)-window-horizon),len(prices)-horizon):
        if not conditional or (prices[i]>prices[i-1])==sign:events.append(int(prices[i+horizon]>prices[i]))
    return (sum(events)+1)/(len(events)+2)

def make_contract(feed,agent,method,tick,now=None):
    now=int(time.time()*1000) if now is None else int(now);rows=feed['bars'];base=rows[-1];target=base['close_ms']+DAY
    # Require the forecast to precede the target by at least an hour; roll forward if necessary.
    if target-now<3600000:target+=DAY
    if now<feed['server_ms']-120000 or now>feed['server_ms']+DAY:raise ValueError('forecast snapshot expired')
    horizon=(target-base['close_ms'])//DAY
    if not 1<=horizon<=2 or target<=now:raise ValueError('target not future')
    window,condition=method
    if window not in (20,60,120) or type(condition) is not bool:raise ValueError('forecast method')
    return {'agent':agent,'tick':tick,'created_ms':now,'target_close_ms':target,'base_close_ms':base['close_ms'],'base_price':base['close'],'event':'BTCUSDT spot daily close > committed base close','probability':estimate(rows,window,horizon,condition),'reference_probability':estimate(rows,120,horizon,False),'method':{'window':window,'conditional':condition},'snapshot_sha256':fin.digest(feed)}

class ForecastBook:
    def __init__(self,w,feed=None):
        self.w=w;self.feed=feed;self.records=[];self.seen=set();self.head='0'*64;self.error=None
        if feed is None and w.a.forecast_live:
            try:self.feed=snapshot()
            except Exception as e:self.error=type(e).__name__;w.event('forecast_feed_unavailable',error=self.error)
    def eligible(self,s):return self.feed is not None and s.id not in self.seen and int(time.time()*1000)<self.feed['server_ms']+DAY
    def act(self,s):
        if not self.eligible(s):return 0.
        self.seen.add(s.id);method=(s.r.choice((20,60,120)),bool(s.r.randrange(2)))
        c=make_contract(self.feed,s.id,method,self.w.tick);c['previous']=self.head;c['hash']=fin.digest(c);self.head=c['hash'];self.records.append(c)
        self.w.event('forecast_committed',contract=c);self.w.finlab.registry.event('forecast_committed',tick=self.w.tick,contract=c);atomic(self.w.folder/'forecast_contracts.json',{'version':'forecast/1','feed':self.feed,'contracts':self.records,'head':self.head});s.fin_last={'kind':'forecast','probability':c['probability'],'target_close_ms':c['target_close_ms'],'contract':c['hash']};return 0.
    def summary(self):return {'enabled':self.w.a.forecast_live,'feed_available':self.feed is not None,'error':self.error,'registered':len(self.records),'settled':0,'head':self.head,'note':'Unsettled future commitments; not prediction accuracy.'}

def verify(book):
    prev='0'*64;seen=set();feed=book['feed']
    for row in book['contracts']:
        c=dict(row);h=c.pop('hash');assert c['previous']==prev and fin.digest(c)==h and c['snapshot_sha256']==fin.digest(feed) and c['created_ms']<c['target_close_ms'] and c['agent'] not in seen
        rebuilt=make_contract(feed,c['agent'],(c['method']['window'],c['method']['conditional']),c['tick'],c['created_ms']);assert all(c[k]==v for k,v in rebuilt.items());prev=h;seen.add(c['agent'])
    assert prev==book['head'];return True

def settle(book,now,fetch):
    verify(book);rows=[];cache={}
    for c in book['contracts']:
        t=c['target_close_ms']
        if now<=t:continue
        if t not in cache:
            raw=fetch(t-DAY+1,t);valid=bars(raw,now);exact=[r for r in valid if r['close_ms']==t]
            if len(exact)!=1:continue
            cache[t]=exact[0]
        observed=cache[t];y=int(observed['close']>c['base_price']);rows.append({'contract':c['hash'],'agent':c['agent'],'target':t,'outcome':y,'observed':observed,'brier':(c['probability']-y)**2,'reference_brier':(c['reference_probability']-y)**2,'chance_brier':(.5-y)**2})
    groups={}
    for r in rows:groups.setdefault(r['target'],[]).append(r)
    return {'head':book['head'],'settled_at_ms':now,'rows':rows,'settled':len(rows),'distinct_event_dates':len(groups),'brier':st.mean(st.mean(r['brier'] for r in rs) for rs in groups.values()) if groups else None,'reference_brier':st.mean(st.mean(r['reference_brier'] for r in rs) for rs in groups.values()) if groups else None,'note':'Predictions for the same target are correlated, not independent trials. Local hash is not external timestamp proof.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--settle',type=Path,required=True);a=p.parse_args();book=json.loads(a.settle.read_text());now=int(get('time')['serverTime']);result=settle(book,now,lambda start,end:get('klines',symbol='BTCUSDT',interval='1d',startTime=start,endTime=end,limit=2));target=a.settle.with_name('forecast_settlement_'+str(now)+'.json');atomic(target,result);print(target);print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False))
