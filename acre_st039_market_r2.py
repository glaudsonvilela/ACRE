"""Daily BTCUSDT replay. Strict CSV, point-in-time signals, archive SHA256 checks.
Data are not secretly fetched by the agents. No account, keys or order endpoints.
Daily funding sums and mark-high execution remain approximations; options are modeled.
"""
from __future__ import annotations
import argparse, calendar, csv, datetime as dt, hashlib, io, json, math, statistics, urllib.request, zipfile, time
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
import acre_st039_finance_r2 as fin
BASE='https://data.binance.vision/'
COLUMNS=('date','open','high','low','close','mark_open','mark_high','mark_low','mark_close','funding')

def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(c,m):
    if not c:raise ValueError(m)
def month_iter(first,last):
    a=dt.date.fromisoformat(first+'-01'); b=dt.date.fromisoformat(last+'-01')
    require(a<=b and (b.year-a.year)*12+b.month-a.month<=120,'month range')
    while a<=b:
        yield a.strftime('%Y-%m');a=dt.date(a.year+(a.month==12),a.month%12+1,1)
def fetch(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'ACRE-research/2.0'}),timeout=30) as r:
                data=r.read(8*1024*1024+1);require(len(data)<=8*1024*1024,'archive too large');return data
        except Exception as exc:
            if isinstance(exc,HTTPError) and exc.code in (404,410):raise
            if i==2:raise
            time.sleep(1+i)
def daily_stamp(v):
    n=int(v);n=n/1_000_000 if n>=10**15 else n/1000 if n>=10**12 else n
    return dt.datetime.fromtimestamp(n,dt.timezone.utc).date().isoformat()
def archive_rows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files=[f for f in z.infolist() if not f.is_dir() and f.filename.endswith('.csv')];require(len(files)==1,'archive layout');require(files[0].file_size<=8*1024*1024,'CSV size');require(z.testzip() is None,'CRC');return list(csv.reader(io.StringIO(z.read(files[0]).decode('utf-8-sig'))))
def parse_klines(data):
    rows=archive_rows(data);out={}
    for row in rows:
        if not row or not row[0].strip().isdigit():continue
        d=daily_stamp(row[0]); vals=tuple(map(float,row[1:5]));require(d not in out,'duplicate day');out[d]=vals
    require(out,'empty klines');return out
def parse_funding(data):
    rows=archive_rows(data);out={};seen=set()
    # Public fundingRate files: calc_time, funding_interval_hours, last_funding_rate.
    for row in rows:
        if not row or not row[0].strip().isdigit():continue
        t=int(row[0]);require(t not in seen,'duplicate funding time');seen.add(t);d=daily_stamp(t);v=float(row[2]);require(math.isfinite(v) and abs(v)<.1,'funding value');out[d]=out.get(d,0.)+v
    require(out,'empty funding');return out

def fetch_one(task,cache):
    month,kind=task
    rel={'spot':f'data/spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-{month}.zip','mark':f'data/futures/um/monthly/markPriceKlines/BTCUSDT/1d/BTCUSDT-1d-{month}.zip','funding':f'data/futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-{month}.zip'}[kind]
    target=cache/f'{kind}-{month}.zip';check=target.with_suffix('.sha256');url=BASE+rel
    if target.is_file() and check.is_file() and hashfile(target)==check.read_text().strip():data=target.read_bytes();expected=check.read_text().strip()
    else:
        expected=fetch(url+'.CHECKSUM').decode('ascii').split()[0].lower();require(len(expected)==64 and all(c in '0123456789abcdef' for c in expected),'checksum format');data=fetch(url);require(hashlib.sha256(data).hexdigest()==expected,'SHA256 archive '+rel);temp=target.with_suffix('.tmp');temp.write_bytes(data);temp.replace(target);check.write_text(expected)
    parsed=parse_funding(data) if kind=='funding' else parse_klines(data)
    print('VERIFICADO',kind,month,len(parsed),flush=True)
    return kind,month,parsed,{'url':url,'sha256':expected}

class IncompleteDay(ValueError):
    """The official archive exists but cannot cover the requested UTC day."""


def checked_recovery_archive(url,target):
    check=target.with_suffix('.sha256')
    if target.is_file() and check.is_file():
        expected=check.read_text().strip().lower()
        if len(expected)==64 and all(c in '0123456789abcdef' for c in expected) and hashfile(target)==expected:
            return target.read_bytes(),expected
    expected=fetch(url+'.CHECKSUM').decode('ascii').split()[0].lower()
    require(len(expected)==64 and all(c in '0123456789abcdef' for c in expected),'recovery checksum format '+url)
    data=fetch(url)
    require(hashlib.sha256(data).hexdigest()==expected,'SHA256 recovery archive '+url)
    tmp=target.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(target);check.write_text(expected)
    return data,expected


def timestamp_us(value):
    n=int(value)
    if n>=10**15:return n
    if n>=10**12:return n*1000
    return n*1_000_000


def aggregate_mark_day(data,day,interval):
    """Use all consecutive UTC candles of one verified archive; never interpolate."""
    seconds={'1d':86400,'1h':3600,'5m':300,'1m':60}[interval]
    step=seconds*1_000_000
    start=int(dt.datetime.combine(dt.date.fromisoformat(day),dt.time.min,tzinfo=dt.timezone.utc).timestamp())*1_000_000
    end=start+86400*1_000_000
    found={}
    for row in archive_rows(data):
        if not row or not row[0].strip().isdigit():continue
        stamp=timestamp_us(row[0]);
        if not start<=stamp<end:continue
        require(stamp not in found,'duplicate recovery timestamp '+day)
        require(len(row)>=7,'recovery kline schema '+day)
        vals=tuple(map(float,row[1:5]));o,h,l,c=vals
        require(all(math.isfinite(x) and x>0 for x in vals) and l<=min(o,c)<=max(o,c)<=h,'invalid recovery OHLC '+day)
        # Binance close time is inclusive: 1 ms or 1 us before the next open.
        require(timestamp_us(row[6]) in (stamp+step-1000,stamp+step-1),'recovery close timestamp '+day)
        found[stamp]=vals
    expected=list(range(start,end,step))
    if sorted(found)!=expected:
        raise IncompleteDay(f'{day} {interval}: {len(found)}/{len(expected)} UTC candles')
    vals=[found[t] for t in expected]
    return (vals[0][0],max(x[1] for x in vals),min(x[2] for x in vals),vals[-1][3]),len(vals)


def recover_mark_day(day,cache):
    failures=[]
    # Daily archives are preferred. The monthly 1h archive is an independent fallback
    # when its daily 1h counterpart is absent. No proxy spot/funding is inserted.
    for scope,interval in (('daily','1d'),('daily','1h'),('monthly','1h'),('daily','5m'),('daily','1m')):
        stamp=day if scope=='daily' else day[:7]
        rel=f'data/futures/um/{scope}/markPriceKlines/BTCUSDT/{interval}/BTCUSDT-{interval}-{stamp}.zip'
        url=BASE+rel;target=cache/f'mark-recovery-{scope}-{interval}-{stamp}.zip'
        try:
            data,digest=checked_recovery_archive(url,target)
            vals,n=aggregate_mark_day(data,day,interval)
        except HTTPError as exc:
            if exc.code not in (404,410):raise
            failures.append(f'{scope}/{interval}: HTTP {exc.code}');continue
        except IncompleteDay as exc:
            failures.append(f'{scope}/{interval}: {exc}');continue
        print('RECUPERADO mark',day,scope,interval,n,'velas',flush=True)
        return vals,{'url':url,'sha256':digest,'kind':'mark','recovered_date':day,'interval':interval,'candles':n,'method':'first open, maximum high, minimum low, last close; complete UTC day'}
    raise IncompleteDay(f'mark {day}: no complete verified archive; '+ '; '.join(failures))


def download(out,first,last,workers=6):
    out=Path(out);cache=out.parent/'binance_cache';cache.mkdir(parents=True,exist_ok=True);months=list(month_iter(first,last));banks={k:{} for k in ('spot','mark','funding')};manifest=[]
    tasks=[(m,k) for m in months for k in banks]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for kind,month,parsed,info in ex.map(lambda t:fetch_one(t,cache),tasks):
            require(not set(banks[kind])&set(parsed),'overlap in '+kind);banks[kind].update(parsed);manifest.append(info)
    start=dt.date.fromisoformat(months[0]+'-01');end0=dt.date.fromisoformat(months[-1]+'-01');end=end0.replace(day=calendar.monthrange(end0.year,end0.month)[1]);days=[(start+dt.timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
    missing=sorted(set(days)-set(banks['mark']));recoveries=[]
    if missing:print('MARK: recuperando',len(missing),'dias ausentes:',', '.join(missing),flush=True)
    for day in missing:
        vals,info=recover_mark_day(day,cache);require(day not in banks['mark'],'duplicate recovered day');banks['mark'][day]=vals;recoveries.append(info);manifest.append(info)
    for k in banks:require(set(days)<=set(banks[k]),f'{k}: missing days '+str(sorted(set(days)-set(banks[k]))[:10]))
    tmp=out.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(COLUMNS)
        for d in days:w.writerow([d,*banks['spot'][d],*banks['mark'][d],banks['funding'][d]])
    read_csv(tmp);tmp.replace(out);(out.with_suffix('.manifest.json')).write_text(json.dumps({'source':BASE,'first':first,'last':last,'csv_sha256':hashfile(out),'archives':manifest,'mark_recovery':recoveries,'missing_day_policy':'verified complete UTC archives only; no interpolation','funding':'sum of rates per UTC date, applied at daily close proxy'},indent=2));print('DATASET:',out,hashfile(out),flush=True)

def read_csv(path):
    rows=[];prev=None
    with Path(path).open(newline='') as f:
        reader=csv.DictReader(f);require(reader.fieldnames==list(COLUMNS),'CSV schema: '+','.join(COLUMNS))
        for r in reader:
            d=dt.date.fromisoformat(r['date']);require(prev is None or d==prev+dt.timedelta(days=1),'noncontiguous dates '+r['date']);prev=d
            v=[float(r[k]) for k in COLUMNS[1:]];require(all(math.isfinite(x) for x in v),'nonfinite')
            o,h,l,c,mo,mh,ml,mc,fund=v
            require(min(o,h,l,c,mo,mh,ml,mc)>0 and l<=min(o,c)<=max(o,c)<=h and ml<=min(mo,mc)<=max(mo,mc)<=mh and abs(fund)<.2,'OHLC/funding '+r['date']);rows.append((d,*v))
    require(len(rows)>=400,'at least 400 contiguous days incl warmup');return rows

class Market:
    def __init__(self,path):
        self.path=Path(path);self.digest=hashfile(path);self.rows=read_csv(path);self.days={};closes=[];returns=[];months=[];last=None;prior_funding=0.
        for d,o,h,l,c,mo,mh,ml,mc,fund in self.rows:
            if last is not None and (d.year,d.month)!=(last.year,last.month):months.append(closes[-1])
            if len(months)>=10 and len(closes)>=50 and len(returns)>=20:
                m=months[-1]/statistics.mean(months[-10:]);mom=closes[-1]/closes[-21]-1;vol=statistics.pstdev(returns[-20:])*math.sqrt(365);ma=closes[-1]/statistics.mean(closes[-50:])-1
                f={'price_ratio':m,'trend':m-1,'momentum20':mom,'ma50':ma,'vol':vol,'funding':prior_funding,'basis':mo/o-1,'sentiment':fin.clip(.5+2*mom,0,1),'monthly':float(d.day==1),'day':0.,'stress':float(vol>.035*math.sqrt(365))}
                iv=fin.clip(vol+.2,.25,1.8);self.days[d]=fin.Day(o,h,l,c,mo,mh,mc,fund,iv,.0005,.0002,f,True)
            if closes:returns.append(math.log(c/closes[-1]))
            closes.append(c);last=d;prior_funding=fund
        require(self.days,'warmup insufficient')
    def specs(self,lo,hi,length,limit=8):
        lo=max(dt.date.fromisoformat(lo),min(self.days));hi=min(dt.date.fromisoformat(hi),max(self.days));out=[];start=lo
        while start+dt.timedelta(days=length-1)<=hi and len(out)<limit:
            out.append({'source':'historical','start':start.isoformat(),'days':length,'cost':1.,'sha256':self.digest});start+=dt.timedelta(days=length)
        return out
    def scenario(self,spec):
        require(spec['sha256']==self.digest,'historical source hash');start=dt.date.fromisoformat(spec['start']);n=int(spec['days']);cost=float(spec['cost']);require(1<=n<=800 and .5<=cost<=5,'historical spec');out=[];ratio=80000/self.days[start].open
        for i in range(n):
            x=self.days[start+dt.timedelta(days=i)];f=dict(x.f,day=i/max(1,n-1));out.append(fin.Day(x.open*ratio,x.high*ratio,x.low*ratio,x.close*ratio,x.mark_open*ratio,x.mark_high*ratio,x.mark_close*ratio,x.funding,x.iv,x.fee*cost,x.slip*cost,f,True))
        return tuple(out)

def resolve(spec,market=None):
    if spec.get('source')=='historical':
        require(market is not None,'historical source not available');return market.scenario(spec)
    path=fin.scenario(**{k:v for k,v in spec.items() if k not in ('source','execution')})
    return tuple(replace(x,conservative=True) for x in path) if spec.get('execution')=='mark_high' else path

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--first',default='2021-01');p.add_argument('--last',default='2025-12');p.add_argument('--workers',type=int,default=6);a=p.parse_args();download(a.out,a.first,a.last,a.workers)
