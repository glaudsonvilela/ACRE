"""Read-only investigation adapters. No training, eval of source text or API calls."""
from collections import defaultdict
from decimal import Decimal as D,localcontext
from pathlib import Path
from r111_paper import need,dec,text,features,mid,digest,check_expr,evaluate
from r1115_execution import upgrade
import hashlib,math,json
DATA_SHA='02830dbf99aa2e421a9e2cba49759815761ed227758f3daf764bdccf29ed102d'
CUTOFF=1704067199999
class Atlas:
    def __init__(self,path):
        from atlas_market import verify_seal,Store
        p=Path(path)
        need(p.resolve()==p and all((p/k).resolve()==p/k for k in ('market.sqlite','seal.json')),'ATLAS redirection')
        need(not any((p/('market.sqlite'+s)).exists() for s in ('-wal','-journal')),'ATLAS unsealed pages')
        m=verify_seal(p,CUTOFF)
        need(m['database_sha256']==DATA_SHA and m['cutoff_ms']==CUTOFF and m['source_catalog_schema']=='atlas-market-recovery/2.2','ATLAS V22 seal mismatch')
        self.store=Store(p,readonly=True)
        try:
            self.store.db.execute('PRAGMA query_only=ON')
            self.coverage=self.store.coverage()
            need(sum(v['rows'] for v in self.coverage)==27221,'ATLAS count')
        except BaseException:self.close();raise
    def close(self):self.store.close()
    def query(self,kind,instrument,start,end,observed):
        need(all(type(v) is int for v in [start,end,observed]) and 0<start<=end<=min(observed,CUTOFF)
             and end-start<=32*86400000 and kind in ('bar','funding'),'ATLAS as-of window')
        need(any((v['kind'],v['instrument'])==(kind,instrument) for v in self.coverage),'unknown series')
        query='SELECT id,t,available,payload FROM events WHERE kind=? AND instrument=? AND t>=? AND t<=? AND available<=? ORDER BY t,id LIMIT 1025'
        a=list(self.store.db.execute(query,(kind,instrument,start,end,end)))
        need(len(a)<=1024 and all(t<=av<=end for _,t,av,_ in a),'ATLAS timing')
        rows=[json.loads(z[3],parse_float=D) for z in a]
        field='close' if kind=='bar' else 'rate'
        vals=[dec(x[field],kind=='bar') for x in rows]
        out=dict(kind=kind,instrument=instrument,first=start,asof=end,n=len(a),
                 ids_hash=digest([z[0] for z in a]),database_sha256=DATA_SHA,execution=False,
                 mark_missing=sum(x.get('mark') is None for x in rows) if kind=='funding' else None)
        if vals:
            with localcontext() as ctx:
                ctx.prec=50
                out.update(min=text(min(vals)),max=text(max(vals)),mean=text(sum(vals)/len(vals)),
                           change=text(vals[-1]/vals[0]-1 if kind=='bar' else vals[-1]-vals[0]))
        return out
    def correlate(self,left,right,start,end,observed):
        # Contiguous hourly pairs only. Do not interpolate gaps across venues.
        series=[]
        for instrument in [left,right]:
            self.query('bar',instrument,start,end,observed)
            rows=self.store.db.execute("SELECT t,id,payload FROM events WHERE kind='bar' AND instrument=? AND t>=? AND t<=? AND available<=? ORDER BY t,id LIMIT 1025",(instrument,start,end,end))
            values={}
            for t,i,p in rows:
                need(t not in values,'ambiguous ATLAS bar')
                values[t]=(dec(json.loads(p,parse_float=D)['close'],True),i)
            series.append(values)
        a,b=series
        common=sorted(set(a)&set(b))
        pairs=[(i,j) for i,j in zip(common,common[1:]) if j-i==3600000]
        out=dict(left=left,right=right,n=len(pairs),rho=None,asof=end,execution=False,
                 pairs_sha256=digest([[a[t][1],b[t][1]] for t in common]))
        if len(pairs)<3:return out
        with localcontext() as ctx:
            ctx.prec=50
            x,y=([v[j][0]/v[i][0]-1 for i,j in pairs] for v in series)
            def center(z):
                avg=sum(z)/len(z);return [item-avg for item in z]
            x,y=center(x),center(y)
            den=(sum(v*v for v in x)*sum(v*v for v in y)).sqrt()
            if den:
                rho=sum(u*v for u,v in zip(x,y))/den
                need(abs(rho)<=1+D('1e-40'),'ATLAS correlation bounds')
                out['rho']=text(max(D(-1),min(D(1),rho)))
        return out
    def explore(self,rng,now):
        row=rng.choice([r for r in self.coverage if r['first']<=now])
        end=rng.randint(row['first'],min(row['last'],CUTOFF,now))
        start=max(row['first'],end-rng.randint(8,744)*3600000)
        z=self.query(row['kind'],row['instrument'],start,end,now)
        other=[r['instrument'] for r in self.coverage if r['kind']=='bar' and r['instrument']!=row['instrument']]
        if z['kind']=='bar' and other:
            z['pair']=self.correlate(z['instrument'],rng.choice(other),start,end,now)
        return z

def dex_steps(dex,cert,rng,kind=None):
    """Reuse only validated call programs on the identical fork, no ABI invention."""
    need(dex.manifest['chain_id']==31337 and dex.manifest['rpc_url']=='http://127.0.0.1:18545'
         and dex.manifest['fork_block_hash']==cert['pin']['hash'],'fork scope')
    kind=kind or rng.choice(['aerodrome_swap','aave_supply_withdraw','pool','quote'])
    if kind=='pool':return [{'id':'read_pool_state','args':[]}]
    group='aerodrome_swap' if kind=='quote' else kind
    test=cert['proof']['tests'][group]
    a,b=test['runs']
    need(a['request']==b['request'] and a['valid'] and b['valid'] and a['state_reverted'] and b['state_reverted'],'DEX proof')
    seq=a['request']
    ids={'aerodrome_swap':['wrap_weth','weth_approve','aero_quote','aero_swap','usdc_balance','weth_balance','read_pool_state'],
         'aave_supply_withdraw':['wrap_weth','weth_approve','aave_supply_weth','atoken_balance','weth_balance','aave_withdraw_weth','weth_balance','atoken_balance']}
    need([v['id'] for v in seq]==ids[group],'unexpected DEX batch')
    return [seq[2]] if kind=='quote' else seq

