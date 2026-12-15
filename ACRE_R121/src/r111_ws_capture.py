#!/usr/bin/env python3
"""R111.3 Binance public WebSocket capture with synchronized local books.
GET-only REST snapshots; public WebSocket streams; no API keys or order endpoints.
A tape is rejected on sequence gaps, stale feeds, queue overflow, or reconnect gaps.
"""
from __future__ import annotations
import argparse, asyncio, gzip, hashlib, json, os, time, urllib.parse, urllib.request, urllib.error, contextlib, socket
from collections import deque
from duplo_cm import DualCM
from funding import TAG, transition, verify_transition
from decimal import Decimal, localcontext
from pathlib import Path

from r111_paper import D, PRODUCTS, need, canonical, digest, validate_spec, validate_frame, validate_tape, text, MAX_GAP_MS

HOSTS = {
    'spot': {'rest':'https://data-api.binance.vision/api/v3','ws':'wss://stream.binance.com:9443/stream','symbol':'BTCUSDT'},
    'um':   {'rest':'https://fapi.binance.com/fapi/v1','ws':'wss://fstream.binance.com/public/stream','ws_market':'wss://fstream.binance.com/market/stream','symbol':'BTCUSDT'},
    'cm':   {'rest':'https://dapi.binance.com/dapi/v1','ws':'wss://dstream.binance.com/stream','symbol':'BTCUSD_PERP'},
}
LEVELS=1000
TOP=20
MAX_QUEUE=20000
MIN_CAPTURE_SECONDS=60
MAX_CAPTURE_SECONDS=7200

class CaptureError(RuntimeError): pass

def now_ms(): return time.time_ns()//1_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CaptureError(f'HTTP redirect rejected: {req.full_url} status={code}')


def http_json(url, timeout=8, cap=16*1024*1024, *, total_timeout=None):
    """Bound bytes and elapsed time independently. No redirects, proxy or retry.

    Socket timeout bounds individual operations; the monotonic deadline is checked
    before and after each bounded read. DNS/socket operations may overrun the
    deadline by their own blocking time; such responses are never admitted.
    """
    deadline_s=timeout+1 if total_timeout is None else total_timeout
    need(0<timeout<=30 and 0<deadline_s<=40 and 0<cap<=32*1024*1024,'HTTP configuration bounds')
    req=urllib.request.Request(url, headers={'Accept':'application/json','Accept-Encoding':'identity','User-Agent':'ACRE-R1113-public-capture/HF1'}, method='GET')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    start=now_ms();mono=time.monotonic_ns();buf=bytearray()
    elapsed=lambda:(time.monotonic_ns()-mono)//1_000_000
    def limit():
        if elapsed()>deadline_s*1000:
            raise CaptureError(f'HTTP elapsed limit: {url} elapsed_ms={elapsed()} limit_ms={deadline_s*1000} bytes={len(buf)}')
    try:
        with opener.open(req, timeout=timeout) as res:
            need(res.status==200 and res.geturl()==url, 'HTTP status/redirect rejected: '+url)
            limit()
            enc=res.headers.get('Content-Encoding','identity').lower()
            need(enc in ('','identity'),'HTTP encoding rejected: '+url)
            announced=res.headers.get('Content-Length')
            if announced is not None:
                need(announced.isdecimal(),'HTTP invalid Content-Length: '+url)
                if int(announced)>cap:
                    raise CaptureError(f'HTTP byte limit: {url} announced_bytes={announced} limit_bytes={cap}')
            while True:
                limit()
                chunk=res.read1(min(65536,cap+1-len(buf)))
                if not chunk:break
                buf.extend(chunk)
                if len(buf)>cap:
                    raise CaptureError(f'HTTP byte limit: {url} received_bytes={len(buf)} limit_bytes={cap}')
                limit()
            if announced is not None:need(len(buf)==int(announced),'HTTP truncated body: '+url)
    except urllib.error.HTTPError as e:
        # Do not retry bans, rate limits, or restricted access via another host.
        code=e.code;retry_after=e.headers.get('Retry-After','') if e.headers else '';e.close()
        raise CaptureError(f'HTTP status={code} url={url} retry_after={retry_after}') from e
    except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
        raise CaptureError(f'HTTP transport: {url} elapsed_ms={elapsed()} bytes={len(buf)} cause={type(e).__name__}: {e}') from e
    limit();received=now_ms();duration=elapsed()
    need(received>=start and abs((received-start)-duration)<=1000, f'HTTP clock changed: {url} wall_ms={received-start} monotonic_ms={duration}')
    try:data=json.loads(buf)
    except (ValueError,UnicodeError) as e:raise CaptureError('HTTP invalid JSON: '+url) from e
    need(isinstance(data,dict),'HTTP JSON object required: '+url)
    need(not (type(data.get('code')) is int and data['code']<0),'HTTP exchange error: '+url+' code='+str(data.get('code')))
    meta={'requested_ms':start,'received_ms':received,'sha256':hashlib.sha256(buf).hexdigest(),'url':url,'bytes':len(buf),'elapsed_ms':duration}
    print(json.dumps({'status':'HTTP_OK','url':url,'bytes':len(buf),'elapsed_ms':duration},ensure_ascii=False),flush=True)
    return data,meta


def rest_specs():
    out={};meta={}
    for p in PRODUCTS:
        cfg=HOSTS[p];url=cfg['rest']+'/exchangeInfo'
        if p=='spot':
            url+='?'+urllib.parse.urlencode({'symbol':cfg['symbol'],'showPermissionSets':'false'})
        # Only Spot supports the symbol filter here. Futures return a catalogue.
        data,m=http_json(url,timeout=12,cap=(2 if p=='spot' else 32)*1024*1024,total_timeout=25)
        server_time,tm=http_json(cfg['rest']+'/time',cap=64*1024)
        need(type(server_time.get('serverTime')) is int,'exchange server time missing')
        clock_offset=tm['received_ms']-server_time['serverTime']
        rows=[x for x in data.get('symbols',[]) if x.get('symbol')==cfg['symbol']]
        need(len(rows)==1,'exchangeInfo symbol missing: '+p)
        row=rows[0]
        status=row.get('status',row.get('contractStatus'))
        need(status=='TRADING','instrument not trading: '+p)
        if p=='spot': need(row.get('isSpotTradingAllowed') is True,'spot disabled')
        else: need(row.get('contractType')=='PERPETUAL','only perpetual contracts supported')
        filters={x['filterType']:x for x in row['filters']}
        lot=filters['LOT_SIZE']; market_lot=filters.get('MARKET_LOT_SIZE',lot)
        step_a=D(lot['stepSize']);step_b=D(market_lot['stepSize'])
        step=max(step_a,step_b) if step_b>0 else step_a
        need(step>0 and step % step_a==0 and (step_b==0 or step % step_b==0),'incompatible lot-size steps')
        max_b=D(market_lot['maxQty']);min_b=D(market_lot['minQty'])
        maxq=min(D(lot['maxQty']),max_b) if max_b>0 else D(lot['maxQty'])
        minq=max(D(lot['minQty']),min_b) if min_b>0 else D(lot['minQty'])
        notional=filters.get('NOTIONAL',filters.get('MIN_NOTIONAL',{}))
        min_notional=notional.get('minNotional',notional.get('notional','0'))
        spec=validate_spec({'market':p,'symbol':row['symbol'],'base':row['baseAsset'],'quote':row['quoteAsset'],
            'margin':('BTC' if p=='cm' else row.get('marginAsset',row['quoteAsset'])),'step':text(step),'min_qty':text(minq),
            'max_qty':text(maxq),'min_notional':str(min_notional),
            'contract_size':str(row.get('contractSize',1)),'tick':filters['PRICE_FILTER']['tickSize']})
        out[p]=spec;meta[p]={'exchange_info':m,'server_time':tm,'clock_offset_ms':clock_offset,'symbol_status':status,'contract_type':row.get('contractType'),'filters':filters}
    return out,meta

def depth_snapshot(product):
    cfg=HOSTS[product];url=cfg['rest']+'/depth?'+urllib.parse.urlencode({'symbol':cfg['symbol'],'limit':LEVELS})
    data,meta=http_json(url)
    need(type(data.get('lastUpdateId')) is int,'snapshot missing lastUpdateId')
    return data,meta

class LocalBook:
    def __init__(self, product):
        self.product=product;self.bids={};self.asks={};self.last_id=None;self.synced=False;self.first=True;self.depth_events=0;self.gaps=0
    def snapshot(self,data):
        self.bids={D(p):D(q) for p,q in data['bids'] if D(q)>0}
        self.asks={D(p):D(q) for p,q in data['asks'] if D(q)>0}
        self.last_id=data['lastUpdateId'];self.synced=False;self.first=True
        self._check()
    def _apply_side(self,book,rows):
        for p,q in rows:
            price=D(p);qty=D(q)
            need(price>0 and qty>=0 and price.is_finite() and qty.is_finite(),'invalid depth delta')
            if qty==0:book.pop(price,None)
            else:book[price]=qty
    def apply(self,e):
        need(self.last_id is not None,'snapshot required')
        U=e.get('U');u=e.get('u');need(type(U) is int and type(u) is int and U<=u,'invalid depth sequence')
        if self.product=='spot':
            if u<=self.last_id:return 'stale'
            bridge=self.last_id+1
        else:
            need(type(e.get('pu')) is int,'futures previous update id missing')
            if u<self.last_id:return 'stale'
            bridge=self.last_id
        if self.first:
            if not (U<=bridge<=u):
                self.gaps+=1;raise CaptureError(f'{self.product}: first diff does not bridge snapshot ({U},{u},{self.last_id})')
            self.first=False
        else:
            if u<=self.last_id:return 'stale'
            pu=e.get('pu')
            if self.product!='spot' and pu!=self.last_id:
                self.gaps+=1;raise CaptureError(f'{self.product}: pu discontinuity {pu}!={self.last_id}')
            if self.product=='spot' and U>self.last_id+1:
                self.gaps+=1;raise CaptureError(f'{self.product}: missing depth updates {self.last_id}->{U}')
        self._apply_side(self.bids,e.get('b',[]));self._apply_side(self.asks,e.get('a',[]));self.last_id=u;self.synced=True;self.depth_events+=1;self._check();return 'applied'
    def _check(self):
        need(self.bids and self.asks,'empty order book')
        need(len(self.bids)<=50000 and len(self.asks)<=50000,'local book memory bound')
        bid=max(self.bids);ask=min(self.asks);need(bid<ask,'crossed local order book')
        need(all(v>0 and v.is_finite() for v in self.bids.values()) and all(v>0 and v.is_finite() for v in self.asks.values()),'invalid book quantity')
    def top(self):
        bids=sorted(self.bids.items(),reverse=True)[:TOP];asks=sorted(self.asks.items())[:TOP]
        return [[text(p),text(q)] for p,q in bids],[[text(p),text(q)] for p,q in asks]

class VenueFeed:
    def __init__(self,product,queue,clock_offset_ms=0,event_writer=None,event_lock=None):
        self.product=product;self.queue=queue;self.cfg=HOSTS[product];self.clock_offset_ms=int(clock_offset_ms);self.book=LocalBook(product);self.event_writer=event_writer;self.event_lock=event_lock
        self.previous_sample=None;self.mark=None;self.mark_time=None;self.index=None;self.funding=None;self.next_funding=None
        self.last_trade=None;self.trade_count=0;self.buy_volume=D(0);self.sell_volume=D(0);self.last_event=0;self.last_received=0;self.last_depth_received=0
        self.snapshot_meta=None;self.stream_url=None;self.connected=False;self.reconnects=0
        self.dual=None;self.failure_info=None
    def stream_url_build(self):
        symbol=self.cfg['symbol'].lower();depth=symbol+'@depth@100ms';market=[symbol+'@aggTrade']
        if self.product!='spot':market.append(symbol+'@markPrice@1s')
        if 'ws_market' in self.cfg:return [self.cfg['ws']+'?streams='+depth,self.cfg['ws_market']+'?streams='+'/'.join(market)]
        return [self.cfg['ws']+'?streams='+'/'.join([depth]+market)]
    def _write(self,kind,event,received):
        if self.event_writer is not None:self.event_writer.write(canonical({'market':self.product,'kind':kind,'received_ms':received,'event':event})+'\n')
    async def run(self,seconds,interval,frames,metadata,barrier=None,stopped=None):
        try: import websockets
        except ImportError as e: raise CaptureError('Instale websockets no venv R6: pip install websockets==15.0.1') from e
        self.stream_url=self.stream_url_build();receivers=[]
        async with contextlib.AsyncExitStack() as stack:
            try:
                if self.product=='cm':
                    if self.dual is None:self.dual=DualCM()
                    receivers.extend(asyncio.create_task(self.dual.link(i,websockets.connect,self.stream_url[0],self._receive)) for i in range(2))
                    await self.dual.wait_ready(receivers)
                else:
                    for url in self.stream_url:
                        ws=await stack.enter_async_context(websockets.connect(url,ping_interval=20,ping_timeout=20,close_timeout=5,max_size=4*1024*1024,proxy=None))
                        receivers.append(asyncio.create_task(self._receive(ws)))
                self.connected=True
                await self._sync_snapshot()
                metadata[self.product]={'stream_url':self.stream_url,'snapshot':self.snapshot_meta,'snapshot_update_id':self.book.last_id,'synced':True}
                if barrier is not None:
                    # Continuar processando a fila enquanto os outros livros sincronizam.
                    # Nenhum evento pode ser descartado antes do primeiro quadro.
                    waiter=asyncio.create_task(barrier.wait())
                    try:
                        while not waiter.done():
                            for task in receivers:
                                if task.done():
                                    task.result()
                                    raise CaptureError(self.product+': websocket disconnected')
                            try:item=await asyncio.wait_for(self.queue.get(),timeout=.05)
                            except asyncio.TimeoutError:continue
                            self._consume(item);self._write(*item)
                        await waiter
                    finally:
                        if not waiter.done():
                            waiter.cancel()
                            await asyncio.gather(waiter,return_exceptions=True)
                start=time.monotonic();next_sample=start;end=start+seconds
                while time.monotonic()<end and not (stopped and stopped()):
                    for task in receivers:
                        if task.done():
                            task.result();raise CaptureError(self.product+': websocket disconnected')
                    timeout=max(0.0,min(next_sample-time.monotonic(),0.25))
                    try:item=await asyncio.wait_for(self.queue.get(),timeout=timeout)
                    except asyncio.TimeoutError:item=None
                    if item is not None:self._consume(item);self._write(*item)
                    if self.queue.qsize()>MAX_QUEUE//2:raise CaptureError(self.product+': websocket queue backlog')
                    if time.monotonic()>=next_sample:
                        # Um lote de eventos já recebidos pode conter a marcação
                        # mais recente. Drenar somente os que já estavam na fila.
                        for _ in range(self.queue.qsize() if self.dual else 0):
                            item=self.queue.get_nowait()
                            self._consume(item);self._write(*item)
                        if self.dual:self.dual.record()
                        self._check_fresh();q=self.frame();self._write('sample',q,q['received'])
                        if stopped and self.event_writer is not None:self.event_writer.flush()
                        frames[self.product].append(q);next_sample+=interval
                        if next_sample<time.monotonic()-interval:raise CaptureError(self.product+': sample loop fell behind')
                for task in receivers:
                    if task.done():
                        task.result()
                        raise CaptureError(self.product+': websocket disconnected')
            except Exception:
                if self.failure_info is None:self.failure_info=self._diagnostic(now_ms())
                raise
            finally:
                for task in receivers:task.cancel()
                results=await asyncio.gather(*receivers,return_exceptions=True)
                self.connected=False
                if self.dual:self.dual.record(force=True)
                if self.failure_info is None:
                    for error in results:
                        if isinstance(error,Exception):raise error
    async def _receive(self,ws,slot=None):
        if slot is None:
            return await self._read_messages(ws,slot,None)
        # Se o transporte fica aberto e silencioso, recriá-lo em segundo
        # plano. O limite de uso das cotações continua em cinco segundos.
        async with asyncio.timeout(8) as watchdog:
            await self._read_messages(ws,slot,watchdog)
    async def _read_messages(self,ws,slot,watchdog):
        async for raw in ws:
            received=now_ms()
            if len(raw)>4*1024*1024:raise CaptureError(self.product+': websocket message too large')
            try:msg=json.loads(raw)
            except Exception as e:raise CaptureError(self.product+': invalid websocket JSON') from e
            data=msg.get('data',msg)
            if not isinstance(data,dict):continue
            event=data.get('e')
            if event=='depthUpdate':kind='depth'
            elif event=='markPriceUpdate':kind='mark'
            elif event=='aggTrade':kind='trade'
            else:continue
            if slot is not None:
                accepted=self.dual.admit(slot,kind,data,received)
                times=self.dual.links[slot]['ultima_rx']
                if (kind in ('depth','mark') and
                        all(0 <= received-times.get(k,0) <= 2500 for k in ('depth','mark'))):
                    watchdog.reschedule(asyncio.get_running_loop().time()+8)
                if not accepted:continue
            if self.queue.full():raise CaptureError(self.product+': websocket event queue overflow')
            self.queue.put_nowait((kind,data,received))
    async def _sync_snapshot(self):
        # Buffer from open socket; a rejected bridge never enters the admitted journal.
        for attempt in range(3):
            snap,meta=await asyncio.to_thread(depth_snapshot,self.product)
            self.book=LocalBook(self.product);self.book.snapshot(snap);self.snapshot_meta=meta
            buffered=[]
            # Wait briefly for the first covering event; retry a new snapshot if missed.
            until=time.monotonic()+2.0
            try:
                while time.monotonic()<until:
                    try:item=await asyncio.wait_for(self.queue.get(),timeout=.25)
                    except asyncio.TimeoutError:continue
                    buffered.append(item)
                    kind,event,received=item
                    if kind=='depth':self.book.apply(event)
                    if self.book.synced and (self.product=='spot' or any(x[0]=='mark' for x in buffered)):break
                if not self.book.synced:raise CaptureError(self.product+': no diff bridged the REST snapshot')
                if self.product!='spot' and not any(x[0]=='mark' for x in buffered):raise CaptureError('mark missing during warmup')
                self.book=LocalBook(self.product);self.book.snapshot(snap)
                self._write('snapshot',snap,meta['received_ms'])
                for item in buffered:self._consume(item);self._write(*item)
                return
            except CaptureError:
                if attempt==2:raise
                await asyncio.sleep(.25*(attempt+1))
        raise CaptureError(self.product+': snapshot synchronization failed')
    def _consume(self,item):
        kind,e,received=item
        if kind=='depth':
            applied=self.book.apply(e)
            if applied=='applied':self.last_depth_received=received;self.last_event=e.get('E',0)
            self.last_received=max(self.last_received,received)
        elif kind=='mark':
            self.mark=e.get('p');self.index=e.get('i');self.funding=e.get('r')
            due=e.get('T')
            need(type(due) is int and due>=0,f'{self.product}: funding time ausente ou malformado')
            self.mark_time=min(int(e.get('E',0))+self.clock_offset_ms,received)
            self.next_funding=due+self.clock_offset_ms if due else 0
            self.last_received=max(self.last_received,received)
        elif kind=='trade':
            qty=D(e['q']);price=D(e['p']);need(qty>0 and price>0,'invalid trade event');self.last_trade={'price':str(e['p']),'qty':str(e['q']),'trade_time':int(e['T'])+self.clock_offset_ms,'event_time':int(e['E'])+self.clock_offset_ms,'buyer_is_maker':bool(e['m'])};self.trade_count+=1
            if e['m']:self.sell_volume+=qty
            else:self.buy_volume+=qty
            self.last_received=max(self.last_received,received)
    def _diagnostic(self,t):
        age=lambda stamp: t-stamp if stamp else None
        details=(f'depth_ms={age(self.last_depth_received)} mark_ms={age(self.mark_time)} '
                 f'fila={self.queue.qsize() if self.queue is not None else None} update_id={self.book.last_id} medido_ms={t}')
        if self.dual:
            for idx,row in enumerate(self.dual.info(t)['conexoes']):
                rx=row['idade_rx_ms']
                details+=f" | cm{idx+1} online={row['online']} depth_rx_ms={rx.get('depth')} mark_rx_ms={rx.get('mark')} quedas={row['quedas']}"
        return details
    def _check_fresh(self,t=None):
        if t is None:t=now_ms()
        try:
            need(self.book.synced and self.book.last_id is not None,'book not synchronized')
            age=t-self.last_depth_received;need(0<=age<=5000,f'{self.product}: feed stale {age}ms')
            if self.product!='spot':need(self.mark is not None and self.mark_time is not None and 0<=t-self.mark_time<=5000,'mark price stale')
        except ValueError:
            self.failure_info=self._diagnostic(t)
            raise
    def frame(self):
        bids,asks=self.book.top();received=now_ms();event_time=min(self.last_event+self.clock_offset_ms,received);q={'status':'TRADING','requested':event_time,'received':received,'update_id':self.book.last_id,'bids':bids,'asks':asks,'event_time':event_time,'depth_received':self.last_depth_received,'last_trade':self.last_trade,'trade_count':self.trade_count,'buy_volume':text(self.buy_volume),'sell_volume':text(self.sell_volume),'source':'binance-public-websocket'}
        if self.dual:
            # Considerar a emissão na origem, além da chegada ao processo.
            self._check_fresh(received)
            need(0<=received-event_time<=5000,'cm: stale websocket depth event')
        if self.product!='spot':
            need(self.mark is not None and self.funding not in (None,''),'derivative mark/funding missing')
            q.update(mark=str(self.mark),mark_time=int(self.mark_time),funding=str(self.funding),next_funding=int(self.next_funding),index=str(self.index) if self.index is not None else None)
            anchor=transition(self.product,q,self.previous_sample,received)
            if anchor is not None:q[TAG]=anchor
            self.previous_sample=q
        return q
    def summary(self):return {'connected':self.connected,'synced':self.book.synced,'stream_url':self.stream_url,'last_update_id':self.book.last_id,'depth_events':self.book.depth_events,'gaps':self.book.gaps,'snapshot':self.snapshot_meta,'trade_count':self.trade_count,'last_trade':self.last_trade,'mark_time':self.mark_time,'next_funding':self.next_funding}

async def capture_async(path,seconds,interval,publisher=None):
    need(MIN_CAPTURE_SECONDS<=seconds<=MAX_CAPTURE_SECONDS and 1<=interval<=5,'capture bounds')
    path=Path(path);need(not path.exists(),'refuse overwrite');path.parent.mkdir(parents=True,exist_ok=True)
    specs,specmeta=await asyncio.to_thread(rest_specs)
    if publisher is not None:publisher.start(specs,specmeta)
    queues={p:asyncio.Queue(maxsize=MAX_QUEUE) for p in PRODUCTS};event_paths={p:path.with_name(path.stem+'.'+p+'.events.jsonl.gz') for p in PRODUCTS}
    need(all(not x.exists() for x in event_paths.values()),'refuse overwrite event journals')
    writers={p:gzip.open(event_paths[p],'wt',encoding='utf-8',compresslevel=3) for p in PRODUCTS};event_lock=asyncio.Lock()
    feeds={p:VenueFeed(p,queues[p],specmeta[p]['clock_offset_ms'],writers[p],event_lock) for p in PRODUCTS}
    feeds['cm'].dual=DualCM(path.parent/'saude_cm.json')
    frames_by={p:[] for p in PRODUCTS};metadata={};tasks=[]
    barrier=asyncio.Barrier(len(PRODUCTS)) if publisher is not None else None
    if publisher is not None:
        class Samples(list):
            def append(self,q):
                super().append(q)
                i=publisher.n
                while all(len(frames_by[p])>i for p in PRODUCTS):
                    quotes={p:frames_by[p][i] for p in PRODUCTS}
                    publisher.append({'seq':i,'available':max(q['received'] for q in quotes.values()),'quotes':quotes})
                    i=publisher.n
        frames_by={p:Samples() for p in PRODUCTS}
    async def run_feed(p):
        try:
            await feeds[p].run(seconds,interval,frames_by,metadata,barrier,publisher.stopped if publisher is not None else None)
        except Exception as exc:
            feed=feeds[p]
            details=feed.failure_info or feed._diagnostic(now_ms())
            raise CaptureError(f'{p} | {type(exc).__name__}: {exc} | {details}') from exc
    tasks=[asyncio.create_task(run_feed(p)) for p in PRODUCTS]
    start= time.monotonic()
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for t in tasks:t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        for w in writers.values():w.close()
        # Preserve rejected capture for diagnosis; no sealed tape is produced.
        for ep in event_paths.values():
            if ep.exists():ep.rename(ep.with_name(ep.name+'.rejected'))
        raise
    for w in writers.values():w.close()
    event_journals={}
    for p,ep in event_paths.items():
        with ep.open('rb') as raw:h=hashlib.file_digest(raw,'sha256').hexdigest()
        count=0;last=0
        with gzip.open(ep,'rt',encoding='utf-8') as f:
            for line in f:
                x=json.loads(line);need(x['market']==p,'event journal venue');count+=1
        need(count>0,'empty websocket event journal')
        event_journals[p]={'file':ep.name,'sha256':h,'events':count,'compressed_bytes':ep.stat().st_size}
    # Align samples by index and reject missing/out-of-order/stale observations.
    n=min(len(frames_by[p]) for p in PRODUCTS);need(n>=8,'insufficient aligned frames')
    frames=[]
    for i in range(n):
        quotes={p:frames_by[p][i] for p in PRODUCTS};times_received=[q['received'] for q in quotes.values()];need(max(times_received)-min(times_received)<=1500,'cross-venue sample skew exceeds 1.5s');available=max(times_received)
        f={'seq':i,'available':available,'quotes':quotes};validate_frame(f,specs,frames[-1] if frames else None);frames.append(f)
        if i and not (0<frames[i]['available']-frames[i-1]['available']<=MAX_GAP_MS):raise CaptureError('aligned capture gap')
    tape={'version':'r111-paper/2','fixture':False,'source':'binance-public-websocket','specs':specs,'frames':frames,
          'source_start':specmeta,'source_end':{p:feeds[p].summary() for p in PRODUCTS},
          'capture':{'mode':'websocket-diff-depth','started_monotonic':str(start),'duration_seconds':str(time.monotonic()-start),'interval_seconds':interval,'levels_snapshot':LEVELS,'levels_replayed':TOP,'venues':metadata,'feeds':{p:feeds[p].summary() for p in PRODUCTS},'event_journals':event_journals,'reconnects':0,'gaps':0}}
    # 'reconnects' conta reinícios do fluxo lógico. Reconexões de uma
    # via física são registradas separadamente. Uma perda total é fatal.
    if feeds['cm'].dual.outage:raise CaptureError('cm: websocket disconnected on both links')
    tape['capture']['redundancia_cm']=feeds['cm'].dual.info(now_ms())
    if publisher is not None:tape['chronos']=publisher.binding(frames)
    tape['commitment']=digest(tape);validate_tape(tape);verify_event_journals(path,tape)
    path=Path(path);need(not path.exists(),'refuse overwrite');path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.partial')
    with tmp.open('x',encoding='utf-8') as f:f.write(canonical(tape));f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    print(json.dumps({'status':'TAPE_OK','path':str(path),'frames':len(frames),'duration_seconds':tape['capture']['duration_seconds'],'commitment':tape['commitment'],'source':tape['source'],'markets':list(PRODUCTS),'feed_summary':tape['capture']['feeds']},ensure_ascii=False),flush=True)


def verify_event_journals(tape_path,tape):
    path=Path(tape_path);journals=tape.get('capture',{}).get('event_journals',{})
    need(set(journals)==set(PRODUCTS),'event journal inventory')
    for market,meta in journals.items():
        name=meta.get('file','');need(Path(name).name==name,'event journal path')
        ep=path.parent/name;need(ep.is_file() and ep.stat().st_size<=512*1024*1024,'event journal missing/size')
        with ep.open('rb') as raw:need(hashlib.file_digest(raw,'sha256').hexdigest()==meta['sha256'],'event journal SHA-256')
        count=0;last=0;sample=0;frames=tape.get('frames');feed=None
        if frames is not None:feed=VenueFeed(market,None,tape['source_start'][market]['clock_offset_ms'])
        cm_check=None
        if market=='cm' and frames is not None and 'redundancia_cm' in tape['capture']:
            dual=tape['capture']['redundancia_cm']
            need(dual['perda_total'] is False and len(dual['conexoes'])==2,'cm: downtime')
            cm_check=DualCM()
            cm_check.opened(0)
        with gzip.open(ep,'rt',encoding='utf-8') as f:
            for line in f:
                need(len(line)<=8*1024*1024,'journal line bound');x=json.loads(line);kind=x.get('kind');received=x.get('received_ms');event=x.get('event');need(x.get('market')==market and type(received) is int,'event journal schema');count+=1
                if feed is None:
                    need(kind in ('depth','trade','mark') and received>=last,'event journal chronology');last=received;continue
                if kind=='snapshot':
                    need(count==1,'unexpected snapshot');feed.book.snapshot(event);continue
                need(feed.book.last_id is not None,'journal snapshot missing')
                if kind=='sample':
                    need(event['received']==received and feed.book.synced,'sample chronology')
                    if cm_check:
                        feed._check_fresh(received)
                        true_time=min(feed.last_event+feed.clock_offset_ms,received)
                        need(event['event_time']==true_time and 0<=received-true_time<=5000,'cm: stale websocket depth event')
                    if 'depth_received' in event:need(event['depth_received']==feed.last_depth_received,'depth reception replay mismatch')
                    bids,asks=feed.book.top();need(event['bids']==bids and event['asks']==asks and event['update_id']==feed.book.last_id,'sample depth replay mismatch')
                    need(event['trade_count']==feed.trade_count and event['buy_volume']==text(feed.buy_volume) and event['sell_volume']==text(feed.sell_volume),'trade replay mismatch')
                    if market!='spot':need(event['mark']==str(feed.mark) and event['funding']==str(feed.funding) and event['next_funding']==feed.next_funding and event['mark_time']==feed.mark_time,'mark/funding replay mismatch')
                    verify_transition(market,event,feed.previous_sample,received)
                    feed.previous_sample=event
                    if sample<len(frames):need(event==frames[sample]['quotes'][market],'tape/journal sample mismatch')
                    sample+=1
                else:
                    need(kind in ('depth','trade','mark') and received>=last,'journal event chronology')
                    if cm_check:need(cm_check.admit(0,kind,event,received),'cm: repeated journal event')
                    last=received;feed._consume((kind,event,received))
        need(count==meta['events'] and count>0,'event journal count')
        if frames is not None:need(sample>=len(frames),'missing replay samples')
    return {'passed':True,'events':sum(x['events'] for x in journals.values()),'journals':journals,'book_replay':tape.get('frames') is not None}

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='mode',required=True)
    c=s.add_parser('capture');c.add_argument('file',type=Path);c.add_argument('--seconds',type=int,default=3720);c.add_argument('--interval',type=int,default=1)
    v=s.add_parser('verify');v.add_argument('file',type=Path)
    a=p.parse_args()
    if a.mode=='capture':asyncio.run(capture_async(a.file,a.seconds,a.interval))
    else:
        from r111_paper import load_tape
        t=load_tape(a.file);need(t['source']=='binance-public-websocket' and not t['fixture'],'live websocket tape required')
        event_audit=verify_event_journals(a.file,t)
        print(json.dumps({'status':'WEBSOCKET_TAPE_OK','frames':len(t['frames']),'duration_ms':t['frames'][-1]['available']-t['frames'][0]['available'],'sha256':t['commitment'],'capture':t.get('capture',{}),'event_audit':event_audit},ensure_ascii=False))
if __name__=='__main__':main()
