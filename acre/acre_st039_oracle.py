"""ACRE Oracle V2. Local, content-addressed, auditable registry (not public consensus).
Safe canonicalization respects the bounded financial VM; sampled signatures never merge records.
"""
from __future__ import annotations
import hashlib, json, math, sqlite3
from functools import lru_cache
from pathlib import Path
import acre_st039_finance_r2 as fin

VERSION='acre-oracle/2'
RULES='bounded-vm/1'

def canon(x):return fin.canonical(x)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()

def number(x):
    # The VM converts literals to IEEE binary64. 2, 2.0 and -0.0/0.0 have the same semantics.
    if type(x) in (float,int):
        x=float(x)
        return int(x) if x.is_integer() else x
    if isinstance(x,list):return [number(y) for y in x]
    if isinstance(x,dict):return {k:number(v) for k,v in x.items()}
    return x

def structural(p):return number(fin.normalize(p))

# Only proven input domains. All other variables intentionally unbounded.
DOMAINS={'monthly':(0.,1.),'stress':(0.,1.),'day':(0.,1.),'drawdown':(0.,2.),'memory':(-2.,2.),'spot_ratio':(0.,1.25),'coverage':(0.,1.25),'vol':(0.,math.inf),'sentiment':(0.,1.),'cash_btc':(0.,math.inf),'released_cash_btc':(0.,math.inf),'margin_headroom':(0.,math.inf),'put_coverage':(0.,1.25),'iv_proxy':(0.,math.inf),'short_blocked':(0.,1.)}

def _saturate_interval(lo,hi):
    """Bound symbolic binary-operation intervals, not financial observations.

    +/- infinity are intentional endpoints of unknown feature domains. They
    are not VM values. Indeterminate extended-real arithmetic yields the
    entire saturated output domain. Never send these endpoints to fin.clip,
    which deliberately rejects nonfinite *numeric* values in R10.5.
    """
    if math.isnan(lo) or math.isnan(hi):return -1000.,1000.
    if lo>hi:raise ValueError('invalid symbolic interval')
    return min(1000.,max(-1000.,lo)),min(1000.,max(-1000.,hi))


def bounds(x):
    if fin.modular.is_dag(x):
        fin.modular.analyze(x);return -math.inf,math.inf
    if type(x) in (int,float):return float(x),float(x)
    if isinstance(x,str):return DOMAINS.get(x,(-math.inf,math.inf))
    op=x[0];a,b=bounds(x[1]),bounds(x[2]) if len(x)>2 else (0.,0.)
    if op in ('gt','lt','and','or','not'):return 0.,1.
    if op=='if':
        c=bounds(x[3]);return min(b[0],c[0]),max(b[1],c[1])
    if op=='abs':return (0. if a[0]<=0<=a[1] else min(abs(a[0]),abs(a[1])),max(abs(a[0]),abs(a[1])))
    if op=='neg':return -a[1],-a[0]
    if op in ('sin','cos','tanh'):return -1.,1.
    if op in ('log1p_abs','sqrt_abs','exp_safe'):return 0.,1000.
    if op=='add':lo,hi=a[0]+b[0],a[1]+b[1]
    elif op=='sub':lo,hi=a[0]-b[1],a[1]-b[0]
    elif op=='min':lo,hi=min(a[0],b[0]),min(a[1],b[1])
    elif op=='max':lo,hi=max(a[0],b[0]),max(a[1],b[1])
    else:return -1000.,1000.
    return _saturate_interval(lo,hi)

def safe_simplify(x,proof):
    if fin.modular.is_dag(x):
        # Opaque, conservative identity. No symbolic rewrite across modular VM boundaries.
        fin.modular.analyze(x);return x
    if not isinstance(x,list):return number(x)
    op=x[0];v=[safe_simplify(y,proof) for y in x[1:]];z=[op,*v];out=z;rule=None
    if all(type(y) in (int,float) for y in v):
        q=fin.compile_expr(z)({})
        if math.isfinite(q) and abs(q)<=200:out=number(q);rule='constant_vm'
    elif op=='if':
        lo,hi=bounds(v[0]);
        if v[1]==v[2]:out=v[1];rule='same_branch'
        elif lo>.5:out=v[1];rule='condition_always_true'
        elif hi<=.5:out=v[2];rule='condition_always_false'
    elif op in ('lt','gt'):
        a,b=bounds(v[0]),bounds(v[1]);
        if v[0]==v[1] or (op=='gt' and a[1]<=b[0]) or (op=='lt' and a[0]>=b[1]):out=0;rule='comparison_false'
        elif (op=='gt' and a[0]>b[1]) or (op=='lt' and a[1]<b[0]):out=1;rule='comparison_true'
    elif op=='add' and v[0]==v[1]:out=['mul',*sorted([2,v[0]],key=canon)];rule='double'
    elif op=='sub' and v[0]==v[1]:out=0;rule='finite_x_minus_x'
    elif op=='mul' and 0 in v:out=0;rule='finite_times_zero'
    elif op in ('add','mul','min','max','and','or'):
        # Binary commutativity only; no associative rewrites across saturated operations.
        out=[op,*sorted(v,key=canon)];rule='commutative_order' if out!=z else None
    if rule:proof.append(rule)
    return out

@lru_cache(maxsize=16384)
def _identity(wire):
    original=json.loads(wire);proof=[];simplified={k:safe_simplify(v,proof) for k,v in original.items()};simplified=structural(simplified)
    return digest(original),digest([RULES,simplified]),simplified,proof

def identity(p):return _identity(canon(structural(p)))

class Registry:
    def __init__(self,path,context):
        self.path=Path(path);self.closed=False;self.context=context;self.batch_size=1;self.batch_count=0;self.transactions=0;self.op_open=False
        self.db=sqlite3.connect(self.path,timeout=20,isolation_level=None)
        self.db.executescript('''PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS objects(scope TEXT, semantic TEXT, structural TEXT, policy TEXT, status TEXT, author INTEGER, lease INTEGER, node TEXT, evidence TEXT, PRIMARY KEY(scope,semantic));
        CREATE TABLE IF NOT EXISTS chain(seq INTEGER PRIMARY KEY, prev TEXT NOT NULL, event TEXT NOT NULL, hash TEXT NOT NULL UNIQUE);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);''')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO meta VALUES(?,?)',('context',context))
        if self.db.execute('SELECT value FROM meta WHERE key="context"').fetchone()[0]!=context:raise ValueError('registry context mismatch')
    def enable_batching(self,n=64):
        self.flush();self.batch_size=max(1,int(n))
    def _begin(self):
        if self.op_open:raise RuntimeError('nested registry operation')
        if not self.db.in_transaction:self.db.execute('BEGIN IMMEDIATE')
        self.db.execute('SAVEPOINT acre_op');self.op_open=True
    def _commit(self):
        self.db.execute('RELEASE acre_op');self.op_open=False;self.batch_count+=1
        if self.batch_count>=self.batch_size:self.flush()
    def _rollback(self):
        if self.op_open:
            self.db.execute('ROLLBACK TO acre_op');self.db.execute('RELEASE acre_op');self.op_open=False
        if self.batch_size==1 and self.db.in_transaction:self.db.rollback();self.batch_count=0
    def flush(self):
        if self.op_open:raise RuntimeError('unfinished registry operation')
        if self.db.in_transaction:self.db.commit();self.transactions+=1
        self.batch_count=0
    def _event(self,kind,**data):
        r=self.db.execute('SELECT seq,hash FROM chain ORDER BY seq DESC LIMIT 1').fetchone();seq,prev=(r[0]+1,r[1]) if r else (1,'GENESIS')
        body={'context':self.context,'kind':kind,**data};h=digest([seq,prev,body]);self.db.execute('INSERT INTO chain VALUES(?,?,?,?)',(seq,prev,canon(body),h));return h
    def event(self,kind,/,**data):
        # The chain envelope is authoritative. Preserve colliding payload fields separately.
        reserved={k:data.pop(k) for k in ('kind','context') if k in data}
        if reserved:
            if 'payload_reserved' in data:raise ValueError('registry reserved payload namespace')
            data['payload_reserved']=reserved
        self._begin()
        try:h=self._event(kind,**data);self._commit();return h
        except BaseException:self._rollback();raise
    def claim(self,scope,p,author,tick,ttl=120,review=False):
        h,sem,simple,proof=identity(p);self._begin()
        try:
            row=self.db.execute('SELECT status,author,lease,node,structural FROM objects WHERE scope=? AND semantic=?',(scope,sem)).fetchone()
            if row is None:
                self.db.execute('INSERT INTO objects VALUES(?,?,?,?,?,?,?,?,?)',(scope,sem,h,canon(structural(p)),'reserved',author,tick+ttl,None,None));status='new'
                self._event('reserve',scope=scope,semantic=sem,structural=h,policy=structural(p),author=author,tick=tick,lease=tick+ttl,proof=proof)
            elif (row[0]=='reserved' and tick>=row[2]) or (row[0]=='screened' and review):
                self.db.execute('UPDATE objects SET status=?,author=?,lease=? WHERE scope=? AND semantic=?',('reserved',author,tick+ttl,scope,sem));status='resumed';self._event('resume',scope=scope,semantic=sem,author=author,tick=tick,lease=tick+ttl)
            else:
                status=row[0];self._event('duplicate',scope=scope,semantic=sem,structural=h,author=author,tick=tick,status=status,node=row[3],equivalence='exact' if row[4]==h else 'proven_vm')
            self._commit();return {'status':status,'semantic':sem,'structural':h,'simple':simple,'proof':proof,'node':None if row is None else row[3],'original_hash':None if row is None else row[4]}
        except BaseException:self._rollback();raise
    def finish(self,scope,sem,author,tick,status,node,evidence):
        if status not in ('screened','validated'):raise ValueError('status')
        self._begin()
        try:
            row=self.db.execute('SELECT status,author FROM objects WHERE scope=? AND semantic=?',(scope,sem)).fetchone()
            if row!=('reserved',author):raise ValueError('claim ownership')
            self.db.execute('UPDATE objects SET status=?,node=?,evidence=? WHERE scope=? AND semantic=?',(status,node,canon(evidence),scope,sem));self._event('finish',scope=scope,semantic=sem,author=author,tick=tick,status=status,node=node,evidence=evidence);self._commit()
        except BaseException:self._rollback();raise
    def head(self):
        r=self.db.execute('SELECT seq,hash FROM chain ORDER BY seq DESC LIMIT 1').fetchone();return {'seq':r[0],'hash':r[1]} if r else {'seq':0,'hash':'GENESIS'}
    def summary(self):
        return dict(self.head(),context=self.context,states=dict(self.db.execute('SELECT status,count(*) FROM objects GROUP BY status')))
    def lookup(self,scope,key):
        row=self.db.execute('SELECT semantic,structural,status,author,node,evidence FROM objects WHERE scope=? AND (semantic=? OR structural=?)',(scope,key,key)).fetchone()
        return dict(zip(('semantic','structural','status','author','node','evidence'),row)) if row else None
    def close(self):
        if self.closed:return
        self.flush();self.db.execute('PRAGMA wal_checkpoint(TRUNCATE)');self.db.close();self.closed=True

def audit(path,nodes,expected_head):
    db=sqlite3.connect(path);context=db.execute('SELECT value FROM meta WHERE key="context"').fetchone()[0];prev='GENESIS';seq=0;state={};heads={0:'GENESIS'};published=set();findings={};node_index={}
    for i,p,raw,h in db.execute('SELECT seq,prev,event,hash FROM chain ORDER BY seq'):
        e=json.loads(raw);assert i==seq+1 and p==prev and e['context']==context and digest([i,p,e])==h,'Oracle chain hash';seq=i;prev=h;heads[i]=h;kind=e['kind']
        if kind=='reserve':
            key=(e['scope'],e['semantic']);assert key not in state and identity(e['policy'])[:2]==(e['structural'],e['semantic']);state[key]=dict(status='reserved',author=e['author'],lease=e['lease'],node=None,structural=e['structural'],policy=canon(e['policy']),evidence=None)
        elif kind=='resume':
            key=(e['scope'],e['semantic']);r=state[key];assert r['status']=='screened' or r['status']=='reserved' and e['tick']>=r['lease'];r.update(status='reserved',author=e['author'],lease=e['lease'])
        elif kind=='finish':
            key=(e['scope'],e['semantic']);r=state[key];assert r['status']=='reserved' and r['author']==e['author'];r.update(status=e['status'],node=e['node'],evidence=canon(e['evidence']))
            if e['status']=='validated':
                assert e['node'] in nodes and identity(nodes[e['node']]['policy'])[1]==e['semantic'];assert e['node'] not in node_index;node_index[e['node']]=key
                assert e['evidence']['train']==nodes[e['node']]['train'],'recorded evidence mismatch'
        elif kind=='duplicate':
            r=state[(e['scope'],e['semantic'])];assert e['status']==r['status'] and e['node']==r['node']
        elif kind=='publish':
            assert node_index[e['node']]==(e['scope'],e['semantic_hash']) and nodes[e['node']]['content_hash']==e['content_hash'];assert e['node'] not in published;published.add(e['node'])
        elif kind=='fetch':
            assert e['node'] in node_index and (node_index[e['node']][0] in ('baseline',e['scope'])) and node_index[e['node']][1]==e['semantic']
        elif kind=='challenge' and e.get('finding_id'):
            r=dict(e);r.pop('kind');r.pop('context');h=r.pop('evidence_hash');assert h==fin.digest(r) and e['finding_id'] not in findings;findings[e['finding_id']]=(e['scope'],h)
        elif kind=='finding_fetch':
            assert findings[e['finding_id']]==(e['scope'],e['evidence_hash'])
    actual={(s,k):dict(structural=h,policy=p,status=st,author=a,lease=l,node=n,evidence=e) for s,k,h,p,st,a,l,n,e in db.execute('SELECT * FROM objects')};assert actual==state,'Oracle index projection mismatch';assert expected_head['seq']==seq and expected_head['hash']==prev,'Oracle head mismatch';assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok';db.close();return {'valid':True,'entries':seq,'objects':len(state),'head':prev,'heads':heads}
