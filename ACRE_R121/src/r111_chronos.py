"""CHRONOS technical candidate: causal observation transport, not exchange fidelity.
Single producer, append-only SQLite frames; reader is bounded and never predicts.
A session commitment identifies knowledge before the final tape commitment exists.
"""
from __future__ import annotations
import argparse, asyncio, collections, json, os, shutil, sqlite3, subprocess, sys, time, uuid
from pathlib import Path
from r111_paper import PRODUCTS, canonical, digest, need, validate_frame, validate_spec, trial, load_tape, dec

from saude_chronos import FeedStopped, disk_check, failure
from funding import pause_counts

MAX_FRAMES=7201
MAX_AGE_MS=3500
MAX_GAP=2500
CACHE=384

def now_ms():return time.time_ns()//1_000_000

def atomic(path,obj):
    p=Path(path);q=p.with_name(p.name+'.tmp')
    with q.open('x',encoding='utf8') as f:
        f.write(canonical(obj));f.flush();os.fsync(f.fileno())
    os.replace(q,p)

def frame_check(f,specs,prev=None):
    validate_frame(f,specs,prev)
    need(set(f)=={'seq','available','quotes'},'CHRONOS frame schema')
    need(all(q.get('source')=='binance-public-websocket' for q in f['quotes'].values()),'CHRONOS source')
    for p,q in f['quotes'].items():
        need(type(q.get('depth_received')) is int and 0<=q['received']-q['depth_received']<=5000,'CHRONOS depth reception')
        need(0<=f['available']-q['received']<=1500,'CHRONOS sample skew')
    if prev is None:need(f['seq']==0,'CHRONOS initial sequence');return
    need(f['seq']==prev['seq']+1 and 0<f['available']-prev['available']<=MAX_GAP,'CHRONOS sequence/gap')
    for p,q in f['quotes'].items():
        a=prev['quotes'][p];need(q['update_id']>=a['update_id'] and q['depth_received']>=a['depth_received'],'CHRONOS book rollback')
        if q['update_id']==a['update_id']:need(q['bids']==a['bids'] and q['asks']==a['asks'],'CHRONOS book changed without update')
        need(q['trade_count']>=a['trade_count'] and dec(q['buy_volume'])>=dec(a['buy_volume']) and dec(q['sell_volume'])>=dec(a['sell_volume']),'CHRONOS trade counters')

def frame_hash(session,prev,f):return digest(['chronos-frame/1',session,prev,f])

class Publisher:
    def __init__(self,root,parent):
        self.root=Path(root);self.parent=parent;self.db=None;self.header=None;self.last=None;self.n=0;self.tail=None
        self.wall=now_ms();self.mono=time.monotonic_ns()
    def stopped(self):
        if self.parent and os.getppid()!=self.parent:raise RuntimeError('CHRONOS owner exited')
        return (self.root/'stop.request').is_file()
    def start(self,specs,meta):
        disk_check(self.root)
        for p in PRODUCTS:validate_spec(specs[p])
        self.header={'schema':'r111-chronos/session/1','nonce':uuid.uuid4().hex,'specs':specs,'source_start':meta,'source':'binance-public-websocket','fixture':False,'max_frames':MAX_FRAMES,'interval_seconds':1}
        self.session=digest(self.header);self.tail=self.session
        self.db=sqlite3.connect(self.root/'frames.sqlite',timeout=5)
        self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE frames(seq INTEGER PRIMARY KEY,available INTEGER NOT NULL,body TEXT NOT NULL,prev TEXT NOT NULL,hash TEXT NOT NULL)')
        self.db.commit();atomic(self.root/'session.json',{'header':self.header,'session_id':self.session})
    def append(self,f):
        need(self.n<MAX_FRAMES and f['seq']==self.n,'CHRONOS frame capacity')
        wall=now_ms();elapsed=(time.monotonic_ns()-self.mono)//1_000_000
        need(abs((wall-self.wall)-elapsed)<=1000,'CHRONOS clock changed')
        need(0<=wall-f['available']<=MAX_AGE_MS,'CHRONOS sample delayed')
        frame_check(f,self.header['specs'],self.last)
        if self.n%30==0:disk_check(self.root)
        h=frame_hash(self.session,self.tail,f)
        with self.db:self.db.execute('INSERT INTO frames VALUES(?,?,?,?,?)',(self.n,f['available'],canonical(f),self.tail,h))
        self.tail=h;self.last=f;self.n+=1
    def binding(self,frames):
        need(self.n==len(frames) and self.n>=8,'CHRONOS tape/stream count')
        h=self.session
        for f in frames:h=frame_hash(self.session,h,f)
        need(h==self.tail,'CHRONOS tape/stream mismatch')
        return {'session_id':self.session,'tail':h,'frames':self.n,'header_sha256':digest(self.header),'scope':'prospective observations, deferred IOC accounting; no training authorization'}
    def checkpoint(self):
        need(self.db is not None,'CHRONOS journal missing')
        result=self.db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
        need(result[0]==0,'CHRONOS WAL checkpoint incomplete')
    def close(self):
        if self.db is not None:self.db.close();self.db=None

class Reader:
    def __init__(self,root):
        self.root=Path(root);obj=json.loads((self.root/'session.json').read_text());self.header=obj['header'];self.session=obj['session_id']
        need(self.session==digest(self.header) and self.header['schema']=='r111-chronos/session/1' and self.header['source']=='binance-public-websocket' and self.header['fixture'] is False,'CHRONOS session commitment')
        need(set(self.header['specs'])==set(PRODUCTS) and self.header['max_frames']==MAX_FRAMES,'CHRONOS header')
        for p in PRODUCTS:validate_spec(self.header['specs'][p])
        self.db=sqlite3.connect((self.root/'frames.sqlite').resolve().as_uri()+'?mode=ro',uri=True,timeout=5);self.times=[];self.hashes=[];self.tail=self.session;self.cache=collections.OrderedDict();self.last=None
    def refresh(self):
        for seq,available,body,prev,h in self.db.execute('SELECT seq,available,body,prev,hash FROM frames WHERE seq>=? ORDER BY seq',(len(self.times),)):
            need(len(self.times)<MAX_FRAMES and seq==len(self.times) and prev==self.tail and len(body)<=65536,'CHRONOS journal sequence/bound')
            f=json.loads(body);need(canonical(f)==body and f['seq']==seq and f['available']==available and frame_hash(self.session,prev,f)==h,'CHRONOS frame hash')
            frame_check(f,self.header['specs'],self.last)
            self.times.append(available);self.hashes.append(h);self.tail=h;self.last=f;self._cache(seq,f)
        return len(self.times)
    def _cache(self,i,f):
        self.cache[i]=f;self.cache.move_to_end(i)
        while len(self.cache)>CACHE:self.cache.popitem(last=False)
    def __len__(self):return len(self.times)
    def __getitem__(self,i):
        need(type(i) is int,'CHRONOS bounded indexed access only')
        if i<0:i+=len(self)
        if not 0<=i<len(self):raise IndexError(i)
        if i in self.cache:self.cache.move_to_end(i);return self.cache[i]
        row=self.db.execute('SELECT body,prev,hash FROM frames WHERE seq=?',(i,)).fetchone();need(row is not None,'CHRONOS missing frame');f=json.loads(row[0]);prev=self.session if i==0 else self.hashes[i-1]
        need(row[1]==prev and row[2]==self.hashes[i] and frame_hash(self.session,prev,f)==row[2],'CHRONOS changed frame');self._cache(i,f);return f
    def fresh(self,wall=None):
        t=now_ms() if wall is None else wall
        return bool(self.times and 0<=t-self.times[-1]<=MAX_AGE_MS)
    def close(self):self.db.close()

def execute_job(specs,frames,job):
    """The decision precedes the observed entry. A race is a no-fill rejection.
    Account calculation remains retrospective on an already committed window.
    """
    if 'version' in job['policy']:
        from r1115_execution import replay
        return replay(specs,frames,job)
    if 'decision_ms' in job:
        start=job['start'];p=job['policy'];m=p['market'];a=frames[start];b=frames[start+1]
        need(type(job['decision_ms']) is int and job['decision_available']==a['available'] and 0<=job['decision_ms']-a['available']<=MAX_AGE_MS,'CHRONOS decision chronology')
        if not (b['available']>job['decision_ms'] and b['quotes'][m]['depth_received']>job['decision_ms']):
            return {'valid':False,'policy':p,'start':start,'end':job['end'],'reason':'CHRONOS entry quote not observed after decision','fills':[],'teaching_eligible':False,'scope':'invalid episode, no reward or neural label'}
    return trial(specs,frames,job['start'],job['policy'],job['wallet_start']['balance'])

def verify_public_origin(tape):
    from r111_ws_capture import HOSTS
    from urllib.parse import urlsplit
    for p in PRODUCTS:
        cfg=HOSTS[p];meta=tape['source_start'][p];summary=tape['capture']['feeds'][p]
        for url,suffix in ((meta['exchange_info']['url'],'/exchangeInfo'),(meta['server_time']['url'],'/time'),(summary['snapshot']['url'],'/depth')):
            want=urlsplit(cfg['rest']+suffix);actual=urlsplit(url)
            need((actual.scheme,actual.netloc,actual.path)==(want.scheme,want.netloc,want.path),'CHRONOS non-public REST origin')
        from r111_ws_capture import VenueFeed
        need(summary['stream_url']==VenueFeed(p,None).stream_url_build(),'CHRONOS non-public WebSocket origin')
    return True

def verify_session(root,tape):
    root=Path(root);r=Reader(root)
    try:
        r.refresh();c=tape['chronos'];need(c['session_id']==r.session and c['tail']==r.tail and c['frames']==len(r)==len(tape['frames']),'CHRONOS seal binding')
        need(tape['specs']==r.header['specs'] and tape['source_start']==r.header['source_start'],'CHRONOS source binding')
        for i,f in enumerate(tape['frames']):need(f==r[i],'CHRONOS frame replay')
        from r111_ws_capture import verify_event_journals
        raw=verify_event_journals(root/'tape.json',tape)
        seal=json.loads((root/'sealed.json').read_text());need(seal=={'status':'SEALED','session_id':r.session,'tape_sha256':tape['commitment'],'tail':r.tail,'frames':len(r)},'CHRONOS seal record')
        return {'passed':True,'session_id':r.session,'frames':len(r),'tail':r.tail,'raw_events':raw['events'],'funding_paused_frames':pause_counts(tape['frames'])}
    finally:r.close()

class Session:
    def __init__(self,root,*,reference=False):
        self.root=Path(root);self.reader=None;self.tape=None;self.closed=False;self.proc=None
        disk_check(self.root)
        log=self.root/'chronos_capture.log'
        with log.open('x',encoding='utf8') as f:
            self.proc=subprocess.Popen([sys.executable,'-B','-u',str(Path(__file__).resolve()),'produce',str(self.root),'--parent',str(os.getpid())]+(['--reference'] if reference else []),stdout=f,stderr=subprocess.STDOUT,env={k:v for k,v in os.environ.items() if k!='NVIDIA_API_KEY'})
        try:
            deadline=time.monotonic()+150
            while time.monotonic()<deadline:
                self.require_process()
                if (self.root/'session.json').is_file():
                    if self.reader is None:self.reader=Reader(self.root)
                    if self.reader.refresh()>=8 and self.reader.fresh():return
                time.sleep(.1)
            raise failure(self.root,self.proc.poll(),'Aquecimento excedeu 150 s')
        except BaseException:self.abort();raise
    def require_process(self):
        rc=self.proc.poll() if self.proc is not None else None
        if self.proc is None or rc is not None or (self.root/'failed.json').exists():
            raise failure(self.root,rc)
    def refresh(self):
        if self.closed:return len(self.reader)
        self.require_process()
        n=self.reader.refresh()
        self.require_process()
        if not self.reader.fresh():
            age=now_ms()-self.reader.times[-1] if n else None
            raise FeedStopped(f'CHRONOS [ATRASO] Último quadro há {age} ms, limite {MAX_AGE_MS} ms | {self.root}',retry=age is not None and age>MAX_AGE_MS)
        return n
    def finish(self,defer_audit=False):
        if self.closed:return self.tape
        (self.root/'stop.request').touch(exist_ok=True)
        try:
            rc=self.proc.wait(timeout=900)
            if rc or (self.root/'failed.json').exists():
                raise failure(self.root,rc)
            self.reader.refresh();self.tape=load_tape(self.root/'tape.json');self.audit=None if defer_audit else verify_session(self.root,self.tape);self.closed=True;return self.tape
        except BaseException:self.abort();raise
    def abort(self):
        if self.proc is not None and self.proc.poll() is None:
            (self.root/'stop.request').touch(exist_ok=True)
            try:self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                try:self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        if self.reader is not None:
            try:self.reader.close()
            except sqlite3.Error:pass
        self.closed=True

def produce(root,parent,reference=False):
    import r111_ws_capture as cap
    root=Path(root);need(root.is_dir() and not (root/'session.json').exists(),'CHRONOS new directory required');pub=Publisher(root,parent)
    try:
        asyncio.run(cap.capture_async(root/'tape.json',4500 if reference else 900,1,publisher=pub))
        t=load_tape(root/'tape.json');pub.checkpoint();atomic(root/'sealed.json',{'status':'SEALED','session_id':pub.session,'tape_sha256':t['commitment'],'tail':pub.tail,'frames':pub.n})
        print('CHRONOS_SEALED',pub.n,flush=True)
    except BaseException as e:
        reason=type(e).__name__+': '+str(e)[:1000]
        print(reason, file=sys.stderr, flush=True)
        try:
            atomic(root/'failed.json',{'status':'FAILED','error':reason,'frames':pub.n,'teaching_eligible':False})
        except OSError as io_error:
            print(f'Falha ao gravar failed.json: {io_error}',file=sys.stderr,flush=True)
        raise
    finally:pub.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['produce']);p.add_argument('root',type=Path);p.add_argument('--parent',type=int,required=True);p.add_argument('--reference',action='store_true');a=p.parse_args();produce(a.root,a.parent,a.reference)
