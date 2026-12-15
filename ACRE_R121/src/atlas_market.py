"""Leitura autenticada de um único arquivo de dados públicos já selado."""
from pathlib import Path
import hashlib,sqlite3,json,re
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(x):return hashlib.sha256(x if isinstance(x,bytes) else canonical(x).encode()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)

class Store:
    def __init__(self,root,readonly=True):
        require(readonly,'ATLAS somente leitura')
        self.root=Path(root)
        self.db=sqlite3.connect((self.root/'market.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
        self.db.execute('PRAGMA query_only=ON')
    def close(self):self.db.close()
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
def db_hash(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify_seal(root,cutoff):
    root=Path(root);m=json.loads((root/'seal.json').read_text());require(m['schema']=='atlas-market-seal/1' and m['cutoff_ms']<=cutoff and m['database_sha256']==db_hash(root/'market.sqlite'),'invalid sealed dataset or future cutoff');s=Store(root,readonly=True)
    try:
        require(s.db.execute('SELECT count(*) FROM events WHERE available>?',(cutoff,)).fetchone()[0]==0,'future data');require(s.verify()==m['verification'],'dataset verification differs')
    finally:s.close()
    return m

