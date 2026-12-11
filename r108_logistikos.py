"""R10.8 LOGISTIKOS: bounded calculation and measured cross-lab proposals.
No arbitrary code, market orders, or reserved observations in a proposal.
"""
import math, copy, hashlib
import numpy as np
import acre_st039_finance_r2 as fin

OBJECTIVES=(('return_mean',1),('drawdown_worst',-1),('es95_daily_mean',-1),
            ('costs_mean',-1),('upside_capture',1),('spot_min',1),('liquidations',-1))
# Explicit absolute tolerances in the metric's own units. Not an extra scalar fitness.
TOL={'return_mean':.002,'drawdown_worst':.002,'es95_daily_mean':.0002,'costs_mean':1.,
     'upside_capture':.01,'spot_min':1e-8,'liquidations':0.}
def vector(m):
    out=tuple(sign*float(m[k]) for k,sign in OBJECTIVES)
    if not all(math.isfinite(x) for x in out):raise ValueError('nonfinite objectives')
    return out
def improves(m,ref):
    a,b=vector(m),vector(ref)
    return any(x-y>TOL[k] for (k,_),x,y in zip(OBJECTIVES,a,b))
def no_worse(m,ref):
    return all(x>=y-TOL[k] for (k,_),x,y in zip(OBJECTIVES,vector(m),vector(ref)))
def dominated(m,ref):
    return no_worse(ref,m) and improves(ref,m)
def qualifies_tradeoff(m,ref):
    # Safety is enforced independently by the caller. Reject only clearly dominated.
    return not dominated(m,ref)
def diverse_finalists(nodes,ids,limit):
    ids=sorted(set(ids))
    if not ids or limit<=0:return []
    vec={i:vector(nodes[i]['train']) for i in ids}
    front=[i for i in ids if not any(fin.dominates(nodes[j]['train'],nodes[i]['train']) for j in ids if j!=i)]
    if not front:front=ids
    chosen=[]
    for col in range(len(OBJECTIVES)):
        i=max(front,key=lambda j:(vec[j][col],j))
        if i not in chosen:chosen.append(i)
    if len(chosen)>=limit:return chosen[:limit]
    low=np.min([vec[i] for i in front],axis=0);high=np.max([vec[i] for i in front],axis=0)
    scale=np.maximum(high-low,1e-12)
    x={i:(np.array(vec[i])-low)/scale for i in front}
    while len(chosen)<min(limit,len(front)):
        i=max((j for j in front if j not in chosen),key=lambda j:(min(float(np.linalg.norm(x[j]-x[k])) for k in chosen),j))
        chosen.append(i)
    return chosen

def rotated_indices(n,k,seed):
    if not 1<=k<=n:raise ValueError('screen size')
    # Stable candidate-specific permutation; compare both policies on identical subset.
    import random
    return tuple(sorted(random.Random(seed).sample(range(n),k)))

def legacy_compatible(p):
    def ok(x):
        return not fin.modular.is_dag(x) and (not isinstance(x,list) or (x[0] not in fin.EXTRA_UN and all(ok(y) for y in x[1:])))
    return all(ok(x) for x in p.values())

def balanced_sum(xs):
    if not xs:return 0.
    if len(xs)==1:return xs[0]
    n=len(xs)//2
    return ['add',balanced_sum(xs[:n]),balanced_sum(xs[n:])]
def clamp(x,lo,hi):return ['max',lo,['min',hi,x]]
def bridge_ast(program,x,y,features):
    """Exact HEPHAESTUS basis clipping and fitted coefficients, not VM saturation.
    Source operators have separate finite bounded semantics. Coefficients fitted on source only.
    """
    from athena_hephaestus import basis,validate_program
    validate_program(program,'math')
    if len(features)!=3 or any(k not in fin.FEATURES for k in features):raise ValueError('bridge features')
    X,alpha,robust=basis(program,x);weights=np.ones(len(y));reg=np.eye(X.shape[1])*alpha;reg[0,0]=0
    for _ in range(robust+1):
        coef=np.linalg.lstsq(X.T@(weights[:,None]*X)+reg,X.T@(weights*y),rcond=1e-10)[0]
        err=y-X@coef;scale=max(.001,float(np.median(np.abs(err)))*1.4826)
        weights=np.minimum(1,1.5*scale/np.maximum(1e-9,np.abs(err)))
    if not np.isfinite(coef).all() or np.max(np.abs(coef))>200:raise ValueError('coefficient domain')
    b=fin.modular.Builder();n=b.node;c=lambda x:n('const',float(x));cols=[c(1.),*[n('feature',k) for k in features]]
    for op,a,d,k in program:
        if op in ('ridge','robust'):continue
        u,v=cols[a%len(cols)],cols[d%len(cols)];t=c((k-7)/5)
        if op=='square':z=n('rmul',u,u)
        elif op=='cross':z=n('rmul',u,v)
        elif op=='absolute':z=n('rabs',n('radd',u,n('rmul',t,v)))
        elif op=='hinge':z=n('rmax',c(0),n('rsub',n('rsub',u,v),t))
        elif op=='sin':z=n('rsin',n('radd',n('rmul',c(1+k%4),u),t))
        elif op=='tanh':z=n('rtanh',n('radd',u,n('rmul',t,v)))
        elif op=='scale':z=n('rmul',u,c(.25+k/5))
        else:raise ValueError('bridge op')
        cols.append(n('basis_clip',z))
    # No coefficient truncation, reassociation of saturated VM operations, or refit on target.
    terms=[n('rmul',c(v),j) for v,j in zip(coef,cols) if v!=0]
    root=c(0) if not terms else terms[0]
    for j in terms[1:]:root=n('radd',root,j)
    return b.finish(root),coef.tolist()

def direct_bridge(program,x,y):
    from athena_hephaestus import math_tool
    expr,coef=bridge_ast(program,x,y,['trend','momentum20','funding'])
    # Source box plus independent wider and boundary probes; no holdout or target refit.
    rng=np.random.default_rng(108)
    probe=np.vstack((rng.uniform(-2,2,(48,3)),rng.uniform(-8,8,(48,3)),np.zeros((1,3)),
                     np.array([[a,b,c] for a in (-2.,2.) for b in (-2.,2.) for c in (-2.,2.)])))
    compiled=fin.compile_expr(expr)
    pred=np.asarray([compiled(dict(zip(('trend','momentum20','funding'),map(float,row)))) for row in probe])
    if not np.allclose(pred,math_tool(program,x,y,probe),rtol=1e-7,atol=1e-7):raise ValueError('bridge fidelity')
    return expr,coef

def compose_bridge(policy,field,expr):
    if field not in ('short','put','reserve'):raise ValueError('bridge field')
    import acre_st039_native as native
    q=fin.normalize(dict(policy,**{field: ['add',policy[field],['mul',.10,['tanh',expr]]]}))
    # Fail before reaching Oracle or spending simulation budget if the real codec cannot carry it.
    if native.unpack_policy(native.pack_policy('teach','bridge-check',q,True))[3]!=q:raise ValueError('bridge codec fidelity')
    return q

def finance_bridge(w,s):
    u=getattr(w,'universal',None);l=w.finlab
    if u is None or not s.fin_project or l._remaining()<len(l.paths)+1:return None
    if l.count['logistikos_bridge_attempts']>=128:return None
    seen=getattr(l,'logistikos_seen',set());l.logistikos_seen=seen
    anchor=s.fin_project['anchor'];p=l.nodes[anchor]['policy']
    pool=[r for r in u.rows if r['author']==s.id or (l.shared and r['method'] in w.workshop.local[s.id])]
    eligible=[r for r in pool if (s.id,anchor,r['method']) not in seen]
    if not eligible:return None
    row=max(s.r.sample(eligible,min(8,len(eligible))),key=lambda r:(r['result']['source_useful'],r['result']['primary']['strong_gain']))
    seen.add((s.id,anchor,row['method']));l.count['logistikos_bridge_attempts']+=1
    from r107_universal import observations
    detail={'id':s.id,'source_trial':row['id'],'method':row['method'],'anchor':anchor,'context':getattr(l,'context',None),
            'source_useful':bool(row['result']['source_useful'])}
    stage='source_observations';outcome='rejected';gain=None
    try:
        (x,y),*_=observations(row['problem']);stage='source_conversion_fidelity'
        expr,coef=direct_bridge(row['program'],x,y);detail['graph']=fin.modular.analyze(expr);detail['method_expression_sha256']=fin.digest(expr)
        l.count['logistikos_bridge_converted']+=1;stage='composition_codec'
        field=s.r.choice(('short','put','reserve'));detail['field']=field
        candidate=compose_bridge(p,field,expr);detail['policy_sha256']=fin.digest(candidate);detail['composition']=fin.modular.analyze(candidate[field]);l.count['logistikos_bridge_composed']+=1
        if candidate==p:outcome='unchanged';return None
        stage='development';before=l.seq
        gain,node=l.add(w,s,candidate,[anchor],'logistikos_transfer',
            'Source mathematical method '+row['method']+'; tested financial adaptation, not proven analogy.')
        detail['node']=node;detail['gain']=gain
        if node and l.seq>before:
            l.nodes[node]['logistikos_source']={'trial':row['id'],'method':row['method'],'field':field,'coefficients':coef}
            l.count['logistikos_bridge_measured']+=1;outcome='measured'
        elif node:outcome='duplicate'
        else:outcome='screened_or_deferred'
        return gain
    except (ValueError,OverflowError,np.linalg.LinAlgError) as e:
        # Never suppress a failure from inside the registry/simulator transaction.
        if stage=='development':
            outcome='engine_error';detail['reason']=type(e).__name__+': '+str(e)[:160];raise
        detail['reason']=type(e).__name__+': '+str(e)[:160];return None
    finally:
        l.count['logistikos_bridge_'+('rejected' if outcome=='rejected' else 'outcome_'+outcome)]+=1
        w.event('logistikos_bridge',stage=stage,outcome=outcome,**detail)

def credit_features(x,credits,cap):
    z=np.asarray(x,dtype=np.float32).copy()
    if not math.isfinite(credits) or not math.isfinite(cap) or cap<=0:raise ValueError('credit scale')
    z[69]=min(1.,max(0.,credits/cap))
    return z
