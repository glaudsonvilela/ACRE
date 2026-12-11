"""LOGISTIKOS modular VM v1. Scalar financial VM plus bounded typed research nodes.
Legacy expressions are not rewritten unless composed with an explicit DAG.
All inputs are decision-time observables. No Python code or arbitrary calls.
"""
import json, math, numbers
from functools import lru_cache

VERSION=1
MAX_NODES=512
MAX_PATH=64
MAX_COST=8192
MAX_VALUE=1e12
SLOTS=tuple('state'+str(i) for i in range(4))
RAW={'radd':2,'rsub':2,'rmul':2,'rabs':1,'rsin':1,'rtanh':1,'rmax':2,'basis_clip':1}
EXTRA={'vec':None,'mat':None,'dot':2,'norm':1,'matvec':2,'get':2}

def is_dag(x):return isinstance(x,dict) and 'dag' in x

def contains(x):return is_dag(x) or isinstance(x,list) and any(contains(y) for y in x[1:])

def _finite(x,cap=MAX_VALUE):
    if isinstance(x,bool) or not isinstance(x,numbers.Real) or abs(x)>cap or not math.isfinite(x):raise ValueError('DAG_NUMERIC_DOMAIN')
    return float(x)

def _need(ok,reason):
    if not ok:raise ValueError(reason)

def analyze(d):
    import acre_st039_finance_r2 as f
    _need(isinstance(d,dict) and set(d)<= {'dag','nodes','root','state'} and type(d.get('dag')) is int and d['dag']==VERSION,'DAG_SCHEMA')
    ns=d.get('nodes');_need(isinstance(ns,list) and 1<=len(ns)<=MAX_NODES,'DAG_NODE_LIMIT')
    root=d.get('root');state=d.get('state',{});_need(isinstance(state,dict) and set(state)<=set(SLOTS),'DAG_STATE_SCHEMA')
    shapes=[];depths=[];cost=0;features=set();edges=0
    ar={**dict.fromkeys(f.BIN,2),**dict.fromkeys(f.UN,1),'if':3,**RAW,**EXTRA}
    for i,n in enumerate(ns):
        _need(isinstance(n,list) and len(n)>=2 and isinstance(n[0],str),'DAG_NODE')
        op=n[0];args=n[1:]
        if op=='const':
            _need(len(args)==1 and type(args[0]) in (int,float),'DAG_CONST_ARITY');_finite(args[0]);shape=();deps=[]
        elif op=='feature':
            _need(len(args)==1 and isinstance(args[0],str) and args[0] in (*f.FEATURES,*SLOTS),'DAG_FEATURE');features.add(args[0]);shape=();deps=[]
        else:
            _need(op in ar,'DAG_OP');_need(1<=len(args)<=8 if ar[op] is None else len(args)==ar[op],'DAG_ARITY')
            _need(all(type(k) is int and 0<=k<i for k in args),'DAG_REFERENCE_OR_CYCLE');deps=args;ss=[shapes[k] for k in args]
            if op=='vec':_need(all(s==() for s in ss),'DAG_VECTOR_TYPE');shape=(len(ss),)
            elif op=='mat':_need(len(ss[0])==1 and all(s==ss[0] for s in ss),'DAG_MATRIX_TYPE');shape=(len(ss),ss[0][0])
            elif op=='dot':_need(len(ss[0])==1 and ss[0]==ss[1],'DAG_DOT_TYPE');shape=()
            elif op=='norm':_need(len(ss[0])==1,'DAG_NORM_TYPE');shape=()
            elif op=='matvec':_need(len(ss[0])==2 and ss[1]==(ss[0][1],),'DAG_MATVEC_TYPE');shape=(ss[0][0],)
            elif op=='get':
                _need(len(ss[0])==1 and ss[1]==(),'DAG_INDEX_TYPE');index=ns[args[1]];_need(index[0]=='const' and float(index[1]).is_integer() and 0<=index[1]<ss[0][0],'DAG_INDEX_STATIC_RANGE');shape=()
            else:_need(all(s==() for s in ss),'DAG_SCALAR_TYPE');shape=()
        dep=1+max((depths[j] for j in deps),default=0);_need(dep<=MAX_PATH,'DAG_PATH_LIMIT');depths.append(dep);shapes.append(shape)
        edges+=len(deps);cost+=1+sum(math.prod(shapes[j]) for j in deps)+math.prod(shape);_need(cost<=MAX_COST,'DAG_COST_LIMIT')
    roots=[root,*state.values()];_need(all(type(j) is int and 0<=j<len(ns) and shapes[j]==() for j in roots),'DAG_ROOT_TYPE')
    seen=set();stack=roots[:]
    while stack:
        j=stack.pop()
        if j in seen:continue
        seen.add(j);n=ns[j]
        if n[0] not in ('const','feature'):stack.extend(n[1:])
    _need(len(seen)==len(ns),'DAG_UNREACHABLE')
    return {'nodes':len(ns),'edges':edges,'depth':max(depths),'cost':cost,'features':sorted(features),'state':sorted(state)}

class Builder:
    def __init__(self):self.nodes=[];self.index={};self.state={}
    def node(self,op,*args):
        key=(op,*args)
        if key not in self.index:
            _need(len(self.nodes)<MAX_NODES,'DAG_BUILD_LIMIT');self.index[key]=len(self.nodes);self.nodes.append(list(key))
        return self.index[key]
    def ast(self,x,depth=0):
        import acre_st039_finance_r2 as f
        _need(depth<=MAX_PATH,'DAG_IMPORT_DEPTH')
        if is_dag(x):
            analyze(x);ids=[]
            for op,*a in x['nodes']:ids.append(self.node(op,*a) if op in ('const','feature') else self.node(op,*[ids[k] for k in a]))
            for slot,j in x.get('state',{}).items():
                k=ids[j];_need(slot not in self.state or self.state[slot]==k,'DAG_STATE_CONFLICT');self.state[slot]=k
            return ids[x['root']]
        if type(x) in (int,float):return self.node('const',_finite(x,200))
        if isinstance(x,str):_need(x in f.FEATURES,'DAG_LEGACY_FEATURE');return self.node('feature',x)
        _need(isinstance(x,list) and x and isinstance(x[0],str),'DAG_IMPORT_AST');op=x[0];a=x[1:]
        _need(op in (*f.BIN,*f.UN,'if') and len(a)==(3 if op=='if' else 1 if op in f.UN else 2),'DAG_IMPORT_OP')
        return self.node(op,*[self.ast(v,depth+1) for v in a])
    def finish(self,root):
        # Prune unused branches of the builder, preserve order; stable under serialization.
        seen=set();stack=[root,*self.state.values()]
        while stack:
            i=stack.pop()
            if i in seen:continue
            seen.add(i);n=self.nodes[i]
            if n[0] not in ('const','feature'):stack.extend(n[1:])
        ids={j:i for i,j in enumerate(sorted(seen))};ns=[]
        for j in sorted(seen):
            op,*a=self.nodes[j];ns.append([op,*a] if op in ('const','feature') else [op,*[ids[k] for k in a]])
        d={'dag':VERSION,'nodes':ns,'root':ids[root]}
        if self.state:d['state']={k:ids[v] for k,v in sorted(self.state.items())}
        analyze(d);return d

def lower(x):
    b=Builder();return b.finish(b.ast(x))

def _scalar(op,u,v=None):
    import acre_st039_finance_r2 as f
    if op in RAW:
        if op=='radd':z=u+v
        elif op=='rsub':z=u-v
        elif op=='rmul':z=u*v
        elif op=='rabs':z=abs(u)
        elif op=='rsin':z=math.sin(u)
        elif op=='rtanh':z=math.tanh(u)
        elif op=='rmax':z=max(u,v)
        else:z=min(100.,max(-100.,u))
        return _finite(z)
    # Delegate to unchanged scalar VM semantics, including protected division and clipping.
    return _legacy_op(op)(dict(a=u,b=v))

@lru_cache(None)
def _legacy_op(op):
    import acre_st039_finance_r2 as f
    return f.compile_expr([op,'a'] if op in f.UN else [op,'a','b'])

class Compiled:
    def __init__(self,d):analyze(d);self.nodes=d['nodes'];self.root=d['root'];self.state=d.get('state',{})
    def evaluate(self,f,include_state=False,branch=None):
        cache={}
        def at(i):
            if i in cache:return cache[i]
            op,*a=self.nodes[i]
            if op=='const':v=float(a[0])
            elif op=='feature':v=_finite(f.get(a[0],0.) if a[0] in SLOTS else f[a[0]])
            elif op=='if':
                taken=at(a[0])>.5
                if branch is not None:branch(i,taken)
                v=at(a[1] if taken else a[2])
            else:
                x=[at(j) for j in a]
                if op in ('vec','mat'):v=tuple(x)
                elif op=='dot':v=_finite(math.fsum(u*v for u,v in zip(*x)))
                elif op=='norm':v=_finite(math.hypot(*x[0]))
                elif op=='matvec':v=tuple(_finite(math.fsum(u*v for u,v in zip(row,x[1]))) for row in x[0])
                elif op=='get':
                    idx=x[1];_need(idx.is_integer() and 0<=idx<len(x[0]),'DAG_INDEX_RANGE');v=x[0][int(idx)]
                else:v=_scalar(op,*x)
            cache[i]=v;return v
        val=at(self.root)
        if not include_state:return val
        # All writes read the same old state; no intra-step dependency on next values.
        return val,{k:max(-2.,min(2.,at(j))) for k,j in self.state.items()}
    def __call__(self,f):return self.evaluate(f)

@lru_cache(maxsize=1024)
def _compiled(wire):return Compiled(json.loads(wire))
def compile_dag(d):
    analyze(d);return _compiled(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False))
