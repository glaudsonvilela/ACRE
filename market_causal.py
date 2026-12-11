"""Bounded matched interventions on DEVELOPMENT paths, no use of semantic cache.
Preserves legacy VM and reports empirical, not universal, equivalence.
"""
import collections, copy, hashlib, itertools, json, math
import acre_st039_finance_r2 as fin

METRICS=('return','drawdown','es95_daily','costs','put_premiums_paid','put_proceeds','liquidations','spot_min','spot_final','turnover','funding')
# Economic state, not requested but inactive commands. Excludes dormant strike after close.
STATE=('cash','spot','q','entry','margin','lev','pq','strike','expiry','premium','costs','funding','liquidations','defenses','turnover','put_premiums_paid','put_proceeds','put_rolls','blocked')

def branches(expr,path='root'):
    if fin.modular.is_dag(expr):
        return [str(i) for i,n in enumerate(expr['nodes']) if n[0]=='if']
    if isinstance(expr,list):return ([path] if expr[0]=='if' else [])+sum((branches(x,path+'.'+str(i)) for i,x in enumerate(expr[1:],1)),[])
    return []

def dependencies(expr):
    if fin.modular.is_dag(expr):return fin.modular.analyze(expr)['features']
    if isinstance(expr,list):return sorted(set(sum((dependencies(x) for x in expr[1:]),[])))
    return [expr] if isinstance(expr,str) else []

def trace_ast(x,f,emit,path='root'):
    if not isinstance(x,list):return
    if x[0]=='if':
        trace_ast(x[1],f,emit,path+'.1');taken=fin.compile_expr(x[1])(f)>.5;emit(path,taken);i=2 if taken else 3;trace_ast(x[i],f,emit,path+'.'+str(i))
    else:
        for i,y in enumerate(x[1:],1):trace_ast(y,f,emit,path+'.'+str(i))

class Observer:
    def __init__(self,p):
        self.p=p;self.coverage={k:{b:[0,0] for b in branches(v)} for k,v in p.items()};self.h=hashlib.sha256();self.ranges={}
    def decision(self,t,f,p,comp):
        for k,v in p.items():
            lo,hi=self.ranges.get(k,(v,v));self.ranges[k]=(min(lo,v),max(hi,v))
            if not self.coverage[k]:continue
            def emit(i,taken):self.coverage[k][str(i)][int(taken)]+=1
            if fin.modular.is_dag(self.p[k]):comp[k].evaluate(f,include_state=(k=='memory'),branch=emit)
            else:trace_ast(self.p[k],f,emit)
    def outcome(self,t,b,value):
        state={k:getattr(b,k) for k in STATE};state['equity']=value
        if not b.q:
            for k in ('entry','lev'):state[k]=0.
        if not b.pq:
            for k in ('strike','expiry','premium'):state[k]=0.
        self.h.update(fin.canonical([t,state]).encode()+b'\n')

def measure(p,paths,charge=lambda path:None,trace=False):
    rows=[];traces=[]
    for path in paths:
        o=Observer(p) if trace else None
        charge(path);r=fin.simulate(p,path,observer=o);rows.append(r)
        if o:traces.append({'economic_sha256':o.h.hexdigest(),'branches':o.coverage,'ranges':o.ranges})
    return rows,traces

def compare(a,b):
    # b is the intervention; a is the comparator. No scalar merit score.
    return {'delta_mean':{k:math.fsum(y[k]-x[k] for x,y in zip(a,b))/len(a) for k in METRICS},'identical_metrics':all(all(x[k]==y[k] for k in METRICS) for x,y in zip(a,b)),'per_path':[{k:y[k]-x[k] for k in METRICS} for x,y in zip(a,b)]}

def audit(candidate,anchor,paths,*,max_runs=24,charge=lambda path:None,fields=None):
    p,q=fin.normalize(candidate),fin.normalize(anchor);paths=list(paths)
    if not paths or len(paths)>8 or max_runs<2*len(paths):raise ValueError('causal budget')
    changed=[k for k in fin.FIELDS if fin.canonical(p[k])!=fin.canonical(q[k])];selected=list(changed if fields is None else fields)
    if len(set(selected))!=len(selected) or not set(selected)<=set(changed):raise ValueError('causal fields')
    cache={};runs=0
    def run(v):
        nonlocal runs
        key=fin.digest(v)
        if key not in cache:
            if runs+len(paths)>max_runs:return None
            cache[key]=measure(v,paths,charge,trace=True);runs+=len(paths)
        return cache[key]
    full,ft=run(p);base,bt=run(q)
    def contrast(x,y):
        c=compare(x[0],y[0]);c['same_economic_trajectory']=all(a['economic_sha256']==b['economic_sha256'] for a,b in zip(x[1],y[1]));return c
    tests={};singles={};interactions=[]
    for k in selected:
        minus=run(dict(p,**{k:q[k]}));plus=run(dict(q,**{k:p[k]}))
        if minus is not None:tests[k]={'remove_from_candidate':contrast((full,ft),minus),'candidate_without_field':fin.digest(dict(p,**{k:q[k]}))}
        if plus is not None:
            tests.setdefault(k,{})['add_to_anchor']=contrast((base,bt),plus);singles[k]=plus
    for a,b in itertools.combinations(selected,2):
        if a not in singles or b not in singles:continue
        both=run(dict(q,**{a:p[a],b:p[b]}))
        if both is None:break
        da=compare(base,singles[a][0])['delta_mean'];db=compare(base,singles[b][0])['delta_mean'];dab=compare(base,both[0])['delta_mean'];interactions.append({'fields':[a,b],'difference_in_differences':{k:dab[k]-da[k]-db[k] for k in METRICS}})
    coverage={}
    for k in fin.FIELDS:
        coverage[k]={b:[sum(x['branches'][k][b][i] for x in ft) for i in (0,1)] for b in branches(p[k])}
    out={'schema':'market-causal/1','split':'development','candidate':fin.digest(p),'anchor':fin.digest(q),'paths':len(paths),'runs':runs,'changed':changed,'requested':selected,'dependencies':{k:dependencies(v) for k,v in p.items()},'branches_false_true':coverage,'candidate_vs_anchor':contrast((base,bt),(full,ft)),'tests':tests,'interactions':interactions,'unmeasured':[k for k in changed if set(tests.get(k,{}))<{'remove_from_candidate','add_to_anchor'}],'candidate_economic_signatures':[x['economic_sha256'] for x in ft],'limitations':'Matched empirical intervention in unchanged simulator; missing/unvisited branch is not proof of impossibility. No claim about real execution or universal causality.'}
    out['evidence_sha256']=fin.digest(out);return out
