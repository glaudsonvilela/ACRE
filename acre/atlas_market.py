"""ATLAS MARKET: read-only public endpoints, immutable source blobs, point-in-time tape.
No API credentials or trading endpoints. SQLite indexes local observations, not invented ticks.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,hashlib,io,json,math,re,sqlite3,time,urllib.request,urllib.parse,zipfile,shutil
from pathlib import Path

BIN='https://api.binance.com';FUT='https://fapi.binance.com';DER='https://www.deribit.com/api/v2/public/'
ARCH='https://data.binance.vision/data/'
MAX_BYTES=64*1024*1024
ALLOWED={'api.binance.com':{'/api/v3/depth','/api/v3/aggTrades'},'fapi.binance.com':{'/fapi/v1/depth','/fapi/v1/fundingRate','/fapi/v1/premiumIndex'},'www.deribit.com':{'/api/v2/public/get_instruments','/api/v2/public/get_order_book','/api/v2/public/get_last_trades_by_instrument_and_time'}}

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(x):return hashlib.sha256(x if isinstance(x,bytes) else canonical(x).encode()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def ms(x):
    n=int(x);require(n>0,'timestamp');return n//1000 if n>=10**14 else n

def available_ms(x):
    n=int(x);return (n+999)//1000 if n>=10**14 else n

def number(x,positive=False):
    v=float(x);require(math.isfinite(v) and (not positive or v>0),'invalid number');return v

def url_allowed(url):
    u=urllib.parse.urlparse(url);require(u.scheme=='https' and not u.username and not u.password and u.port is None,'unsafe URL')
    if u.hostname=='data.binance.vision':require(re.fullmatch(r'/data/(spot|futures/um)/monthly/(klines|aggTrades|markPriceKlines|indexPriceKlines)/BTCUSDT/(?:1h/)?BTCUSDT-(?:1h-)?\d{4}-\d{2}\.zip(?:\.CHECKSUM)?',u.path) is not None and not u.query,'unsupported archive')
    else:require(u.path in ALLOWED.get(u.hostname,set()),'not public market endpoint')
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('redirect refused')

def fetch(url,limit=MAX_BYTES):
    url_allowed(url)
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(url,headers={'User-Agent':'ACRE-Market-research/1'}),timeout=30) as r:
        data=r.read(limit+1)
    require(len(data)<=limit,'response too large');return data

class Store:
    def __init__(self,root,readonly=False):
        self.root=Path(root);self.readonly=readonly
        if readonly:self.db=sqlite3.connect((self.root/'market.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
        else:
            self.root.mkdir(parents=True,exist_ok=True);(self.root/'blobs').mkdir(exist_ok=True)
            self.db=sqlite3.connect(self.root/'market.sqlite');self.db.executescript('''CREATE TABLE IF NOT EXISTS sources(hash TEXT PRIMARY KEY,url TEXT,retrieved INTEGER,verification TEXT,bytes INTEGER);CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,kind TEXT,venue TEXT,instrument TEXT,t INTEGER,available INTEGER,source TEXT,payload TEXT);CREATE INDEX IF NOT EXISTS asof_idx ON events(kind,instrument,available,t);''')
    def close(self):self.db.close()
    def raw(self,url,data,verification='HTTPS_observed',retrieved=None):
        if url=='local-anvil://pinned-probe':require(verification=='local_Anvil_report','local source type')
        else:url_allowed(url)
        require(not self.readonly,'read only');h=digest(data);p=self.root/'blobs'/h
        if not p.exists():p.write_bytes(data)
        require(digest(p.read_bytes())==h,'blob integrity');self.db.execute('INSERT OR IGNORE INTO sources VALUES(?,?,?,?,?)',(h,url,retrieved or int(time.time()*1000),verification,len(data)));self.db.commit();return h
    def add(self,kind,venue,instrument,t,available,source,payload):
        require(not self.readonly and self.db.execute('SELECT 1 FROM sources WHERE hash=?',(source,)).fetchone(),'missing provenance')
        require(kind in ('bar','trade','book','mark','funding','instrument','settlement','contract') and int(available)>=int(t)>0,'event schema')
        row={'kind':kind,'venue':venue,'instrument':instrument,'t':int(t),'available':int(available),'source':source,'payload':payload};i=digest(row)
        self.db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?)',(i,kind,venue,instrument,t,available,source,canonical(payload)));return i
    def events(self,asof,kind=None,instrument=None,limit=5000,start=0):
        require(1<=limit<=100000,'query bound');q='SELECT id,kind,venue,instrument,t,available,source,payload FROM events WHERE available<=? AND t>=?';a=[asof,start]
        if kind:q+=' AND kind=?';a.append(kind)
        if instrument:q+=' AND instrument=?';a.append(instrument)
        q+=' ORDER BY available,t,id LIMIT ?';a.append(limit)
        return [dict(zip(('id','kind','venue','instrument','t','available','source','payload'),[*r[:-1],json.loads(r[-1])])) for r in self.db.execute(q,a)]
    def coverage(self):
        return [dict(zip(('kind','venue','instrument','rows','first','last'),r)) for r in self.db.execute('SELECT kind,venue,instrument,count(*),min(t),max(t) FROM events GROUP BY kind,venue,instrument ORDER BY kind,venue,instrument')]
    def verify(self):
        n=0
        for h,size in self.db.execute('SELECT hash,bytes FROM sources'):
            require(re.fullmatch('[0-9a-f]{64}',h) is not None,'bad hash');p=self.root/'blobs'/h;require(p.stat().st_size==size and digest(p.read_bytes())==h,'raw hash mismatch');n+=1
        events=0
        for i,kind,venue,instrument,t,available,source,payload in self.db.execute('SELECT id,kind,venue,instrument,t,available,source,payload FROM events'):
            row=dict(kind=kind,venue=venue,instrument=instrument,t=t,available=available,source=source,payload=json.loads(payload))
            require(digest(row)==i and self.db.execute('SELECT 1 FROM sources WHERE hash=?',(source,)).fetchone(),'event hash/source mismatch');events+=1
        return {'sources_verified':n,'events_verified':events,'coverage':self.coverage()}

def get(store,url,params=None):
    full=url+('?' + urllib.parse.urlencode(params) if params else '');b=fetch(full);now=int(time.time()*1000);h=store.raw(full,b,retrieved=now);r=json.loads(b)
    require(not isinstance(r,dict) or 'error' not in r,'provider error');return r.get('result',r) if isinstance(r,dict) else r,h,now

def archive(store,month,market='spot',kind='klines'):
    require(re.fullmatch(r'\d{4}-\d{2}',month) is not None and market in ('spot','futures/um') and kind in ('klines','markPriceKlines','indexPriceKlines','aggTrades'),'archive request')
    require(market!='spot' or kind in ('klines','aggTrades'),'spot archive type')
    interval='' if kind=='aggTrades' else '1h/'
    url=f'{ARCH}{market}/monthly/{kind}/BTCUSDT/{interval}BTCUSDT-{interval.replace("/","-")}{month}.zip'
    checksum=fetch(url+'.CHECKSUM',4096).decode().split()[0];data=fetch(url);require(digest(data)==checksum,'archive checksum mismatch')
    h=store.raw(url,data,'publisher_sha256');venue='binance_spot' if market=='spot' else 'binance_um';instrument=venue+':BTCUSDT'+(':'+kind if kind in ('markPriceKlines','indexPriceKlines') else '');count=0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.infolist())==1 and z.infolist()[0].file_size<=MAX_BYTES*4,'archive size/schema')
        with z.open(z.infolist()[0]) as raw:
            for r in csv.reader(io.TextIOWrapper(raw,encoding='utf-8-sig')):
                if not r:continue
                if not r[0].isdigit():
                    require(count==0,'unexpected CSV row');continue
                if kind=='aggTrades':
                    t=ms(r[5]);p={'price':number(r[1],True),'quantity':number(r[2],True),'trade_id':r[0],'buyer_maker':r[6]};store.add('trade',venue,instrument,t,available_ms(r[5]),h,p)
                else:
                    t=ms(r[0]);end=ms(r[6]);o,hi,lo,c=map(lambda x:number(x,True),r[1:5]);require(lo<=min(o,c)<=max(o,c)<=hi and t<=end,'OHLC');p={'open':o,'high':hi,'low':lo,'close':c,'volume':number(r[5]),'close_ms':end,'series':kind};store.add('bar',venue,instrument,end,available_ms(r[6]),h,p)
                count+=1
    store.db.commit();return count

def funding(store,start,end):
    require(start<end and end-start<=366*86400000,'funding range');n=0
    while start<=end:
        rows,h,now=get(store,FUT+'/fapi/v1/fundingRate',dict(symbol='BTCUSDT',startTime=start,endTime=end,limit=200));require(isinstance(rows,list),'funding schema')
        if not rows:break
        for r in rows:
            t=ms(r['fundingTime']);require(start<=t<=end,'funding range');p={'rate':number(r['fundingRate']),'mark':number(r['markPrice'],True)};store.add('funding','binance_um','binance_um:BTCUSDT',t,t,h,p);n+=1
        start=max(ms(r['fundingTime']) for r in rows)+1;store.db.commit();time.sleep(.3)
        if len(rows)<200:break
    return n

def levels(rows,reverse=False):
    out=sorted(([number(r[0],True),number(r[1],True)] for r in rows),reverse=reverse);require(len(out)<=1000,'book depth');return out

def book(store,venue,instrument,raw,h,now,meta):
    bids,asks=levels(raw.get('bids',[]),True),levels(raw.get('asks',[]));require(not bids or not asks or bids[0][0]<asks[0][0],'crossed book')
    t=ms(raw.get('timestamp') or raw.get('T') or now);require(t<=now+30000,'future provider timestamp')
    if t>now:raise ValueError('clock skew: sync clock')
    p={'bids':bids,'asks':asks,'meta':meta,'mark':raw.get('mark_price'),'state':raw.get('state'),'depth_scope':'snapshot_not_queue','sequence':raw.get('lastUpdateId') or raw.get('change_id')};store.add('book',venue,instrument,t,now,h,p);store.db.commit()

def snapshots(store,option_count=8):
    require(0<=option_count<=24,'option limit');errors=[]
    for venue,base,path,kind in [('binance_spot',BIN,'/api/v3/depth','spot'),('binance_um',FUT,'/fapi/v1/depth','perp')]:
        try:
            r,h,now=get(store,base+path,{'symbol':'BTCUSDT','limit':100});book(store,venue,venue+':BTCUSDT',r,h,now,{'kind':kind,'base':'BTC','quote':'USDT','quantity_unit':'BTC'})
            if kind=='perp':
                r,h,now=get(store,FUT+'/fapi/v1/premiumIndex',{'symbol':'BTCUSDT'});t=ms(r.get('time') or now);store.add('mark',venue,venue+':BTCUSDT',t,max(now,t),h,{'price':number(r['markPrice'],True),'index':number(r['indexPrice'],True),'announced_funding':number(r['lastFundingRate'])});store.db.commit()
        except Exception as e:errors.append([venue,type(e).__name__,str(e)[:180]])
    if option_count:
        try:
            rows,h,now=get(store,DER+'get_instruments',{'currency':'BTC','kind':'option','expired':'false'});eligible=[]
            for r in rows:
                if r.get('option_type')!='put' or r.get('settlement_currency')!='BTC' or not r.get('is_active'):continue
                exp=ms(r['expiration_timestamp']);name=r['instrument_name'];meta={'kind':'option','base':'BTC','quote':'BTC','settlement':'BTC','strike':number(r['strike'],True),'expiry':exp,'option_type':'put','quantity_unit':'BTC_underlying','contract_size':number(r['contract_size'],True),'min_trade_amount':number(r['min_trade_amount'],True)}
                store.add('instrument','deribit','deribit:'+name,now,now,h,meta);eligible.append((name,meta))
            store.db.commit()
            # Diverse expiries and strikes near current observable underlying if available.
            spot=store.events(now,'book','binance_spot:BTCUSDT',limit=100000);mid=(spot[-1]['payload']['bids'][0][0]+spot[-1]['payload']['asks'][0][0])/2 if spot else None
            eligible.sort(key=lambda x:(abs((x[1]['expiry']-now)/86400000-90)+ (100*abs(x[1]['strike']/mid-.95) if mid else 0),x[0]))
            for name,meta in eligible[:option_count]:
                try:
                    r,h,now=get(store,DER+'get_order_book',{'instrument_name':name,'depth':20});require(r.get('state')=='open','option not open');book(store,'deribit','deribit:'+name,r,h,now,meta)
                except Exception as e:errors.append([name,type(e).__name__,str(e)[:180]])
                time.sleep(1.1)
        except Exception as e:errors.append(['deribit',type(e).__name__,str(e)[:180]])
    return {'errors':errors,'coverage':store.coverage()}

def option_trades(store,name,start,end):
    require(re.fullmatch(r'BTC-[A-Z0-9]+-[0-9.]+-[PC]',name) is not None and 0<end-start<=31*86400000,'option request')
    rows,h,now=get(store,DER+'get_last_trades_by_instrument_and_time',dict(instrument_name=name,start_timestamp=start,end_timestamp=end,count=1000,sorting='asc'));count=0
    for r in rows['trades']:
        t=ms(r['timestamp']);require(start<=t<=end,'trade range');available=max(t,ms(r['block_delayed'])) if r.get('block_delayed') else t;store.add('trade','deribit','deribit:'+name,t,available,h,{'price':number(r['price'],True),'quantity':number(r['amount'],True),'trade_id':str(r['trade_id']),'direction':r.get('direction'),'quote':'BTC','not_executable_quote':True});count+=1
    store.db.commit();return {'rows':count,'has_more':rows.get('has_more',None),'complete':rows.get('has_more') is False,'warning':'one bounded page; no book reconstruction from trades'}

def ingest_contract(store,path):
    r=json.loads(Path(path).read_text());h=r.pop('sha256');require(digest(r)==h and r.get('scope')=='local eth_call at pinned block, not stateful transaction','EVM evidence schema/digest');r['sha256']=h
    require(type(r['timestamp']) is int and r['timestamp']>0 and type(r['chain_id']) is int and r['block']>0,'EVM time/block');require(re.fullmatch('0x[0-9a-fA-F]{40}',r['contract']) and re.fullmatch('0x[0-9a-fA-F]{64}',r['block_hash']) and re.fullmatch('[0-9a-f]{64}',r['code_sha256']),'EVM identity')
    t=r['timestamp']*1000;raw=canonical(r).encode();src=store.raw('local-anvil://pinned-probe',raw,'local_Anvil_report');i=store.add('contract','evm:'+str(r['chain_id']),r['contract'].lower(),t,t,src,r);store.db.commit();return {'event':i,'source_sha256':src,'scope':'operator-supplied local fork evidence; block time historical availability approximation; not external authentication'}

def db_hash(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def seal(store,dest,cutoff):
    dest=Path(dest);require(not dest.exists(),'sealed destination already exists')
    verified=store.verify();dest.mkdir(parents=True);(dest/'blobs').mkdir();target=sqlite3.connect(dest/'market.sqlite')
    try:
        store.db.backup(target);target.execute('DELETE FROM events WHERE available>?',(cutoff,));target.execute('DELETE FROM sources WHERE hash NOT IN (SELECT DISTINCT source FROM events)');target.commit();target.execute('VACUUM');target.commit()
        for (h,) in target.execute('SELECT hash FROM sources'):shutil.copy2(store.root/'blobs'/h,dest/'blobs'/h)
    finally:target.close()
    s=Store(dest,readonly=True)
    try:report=s.verify()
    finally:s.close()
    require(report['events_verified']>0,'no eligible events: do not use empty seal')
    m={'schema':'atlas-market-seal/1','cutoff_ms':cutoff,'database_sha256':db_hash(dest/'market.sqlite'),'verification':report,'availability_model':'Historical archives are available at event/bar close under ideal historical replay; snapshots at receipt; delayed trades use reported delay. Publication latencies not reconstructed.'};(dest/'seal.json').write_text(canonical(m));return m

def verify_seal(root,cutoff):
    root=Path(root);m=json.loads((root/'seal.json').read_text());require(m['schema']=='atlas-market-seal/1' and m['cutoff_ms']<=cutoff and m['database_sha256']==db_hash(root/'market.sqlite'),'invalid sealed dataset or future cutoff');s=Store(root,readonly=True)
    try:
        require(s.db.execute('SELECT count(*) FROM events WHERE available>?',(cutoff,)).fetchone()[0]==0,'future data');require(s.verify()==m['verification'],'dataset verification differs')
    finally:s.close()
    return m

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);sub=p.add_subparsers(dest='cmd',required=True);s=sub.add_parser('archive');s.add_argument('month');s.add_argument('--market',default='spot');s.add_argument('--kind',default='klines');s=sub.add_parser('funding');s.add_argument('start',type=int);s.add_argument('end',type=int);s=sub.add_parser('capture');s.add_argument('--rounds',type=int,default=1);s.add_argument('--interval',type=int,default=60);s.add_argument('--options',type=int,default=8);s=sub.add_parser('option-trades');s.add_argument('name');s.add_argument('start',type=int);s.add_argument('end',type=int);sub.add_parser('verify');s=sub.add_parser('ingest-contract');s.add_argument('report',type=Path);s=sub.add_parser('seal');s.add_argument('destination',type=Path);s.add_argument('cutoff',type=int);a=p.parse_args();store=Store(a.root)
    try:
        if a.cmd=='archive':r={'rows':archive(store,a.month,a.market,a.kind)}
        elif a.cmd=='funding':r={'rows':funding(store,a.start,a.end)}
        elif a.cmd=='option-trades':r=option_trades(store,a.name,a.start,a.end)
        elif a.cmd=='verify':r=store.verify()
        elif a.cmd=='ingest-contract':r=ingest_contract(store,a.report)
        elif a.cmd=='seal':r=seal(store,a.destination,a.cutoff)
        else:
            require(1<=a.rounds<=120 and a.interval>=15,'capture bound')
            for i in range(a.rounds):
                r=snapshots(store,a.options);print(canonical(r),flush=True)
                if i+1<a.rounds:time.sleep(a.interval)
        print(json.dumps(r,indent=2),flush=True)
    finally:store.close()
if __name__=='__main__':main()
