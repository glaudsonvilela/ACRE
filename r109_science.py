"""Bounded research instruments, multiobjective decisions and contribution evidence.
No access to the reserved suite. These are research capabilities, not neural training.
"""
import math, random
import numpy as np
import acre_st039_finance_r2 as f
from r108_logistikos import OBJECTIVES,TOL,vector,diverse_finalists

GOALS={'drawdown':('drawdown_worst',-1),'return':('return_mean',1),'funding':('funding_mean',1),'spot':('spot_min',1),'liquidations':('liquidations',-1)}

def memory_order(nodes,ids,goal):
    ids=sorted(set(ids));good=[i for i in ids if nodes[i].get('admissible',True)];eligible=set(good);bad=[i for i in ids if i not in eligible]
    k,sign=GOALS.get(goal,GOALS['drawdown']);out=[]
    if good:
        for m,d in ((k,sign),*OBJECTIVES):
            best=max(good,key=lambda i:(d*nodes[i]['train'][m],i))
            if best not in out:out.append(best)
    return out+sorted((i for i in good if i not in out),key=lambda i:(sign*nodes[i]['train'][k],i),reverse=True)+sorted(bad,key=lambda i:(-nodes[i]['train']['liquidations'],nodes[i]['train']['spot_min'],i),reverse=True)

def portfolio(nodes,qualified,reference,limit):
    good=sorted(i for i in qualified if nodes[i]['train']['liquidations']==0 and nodes[i].get('admissible',True))
    chosen=diverse_finalists(nodes,good,limit)
    # Legacy report/UI needs one representative. This is not a sole winner or an investment recommendation.
    # The reference is the explicit compatibility representative if no qualified portfolio exists.
    return chosen,(chosen[0] if chosen else reference)

def scientific_gain(candidate,base):
    # Max improvement across predeclared dimensions, normalized by tolerances, bounded.
    # Q is not an admission condition. All safety gates remain external.
    if f.dominates(base,candidate):return 0.
    a,b=vector(candidate),vector(base);scales=(.10,.10,.02,100.,.25,.10,1.)
    return max(0.,min(.18,max((x-y-TOL[k])/scale for (k,_),x,y,scale in zip(OBJECTIVES,a,b,scales))))

def proven_contribution(nodes,candidate,anchor,records,goal):
    """Strict one-field controlled transfer only. Multi-factor ancestry is not causal proof."""
    if not records or not all(r['passed'] for r in records) or not any(r['goal_delta']>1e-6 for r in records):return None
    n=nodes[candidate];a=nodes[anchor];p=n['policy'];base=a['policy'];changed=[k for k in f.FIELDS if f.canonical(p[k])!=f.canonical(base[k])]
    if len(changed)!=1:return None
    field=changed[0];sources=[]
    for j in n['parents']:
        if j==anchor or j not in nodes:continue
        parent=nodes[j];author=parent.get('originator',{}).get('author',parent['author'])
        if author and author!=n.get('originator',{}).get('author',n['author']) and parent.get('origin') not in ('baseline','prior_archive','prometheus') and f.canonical(parent['policy'][field])==f.canonical(p[field]):sources.append((author,j))
    if len({x[0] for x in sources})!=1:return None
    author,j=sorted(sources)[0]
    return {'contributor':author,'parent':j,'field':field,'node':candidate,'anchor':anchor,'goal':goal,'evidence_sha256':f.digest(records),'field_sha256':f.digest(p[field]),'scope':'one field differs from the matched anchor; conditional contribution on the development qualification suite, not universal causality'}

def calculus(d,feature,context,*,step=1e-3,interval=None):
    """Partial derivative or composite trapezoidal integral of a scalar graph.
    Independent observable varied hypothetically; no market time or future observations.
    """
    if feature not in f.FEATURES or not math.isfinite(step) or not 1e-6<=step<=.1:raise ValueError('CALCULUS_DOMAIN')
    info=f.modular.analyze(d)
    if info['state'] or feature not in info['features']:raise ValueError('CALCULUS_STATE_OR_FEATURE')
    comp=f.modular.compile_dag(d);x=float(context[feature]);ev=lambda z:comp(dict(context,**{feature:float(z)}))
    if interval is None:
        a=(ev(x+step)-ev(x-step))/(2*step);b=(ev(x+step/2)-ev(x-step/2))/step
        return {'kind':'central_difference','value':b,'coarse':a,'discrepancy':abs(a-b),'evaluations':4,'feature':feature,'step':step/2}
    lo,hi=map(float,interval)
    if not -10<=lo<hi<=10:raise ValueError('CALCULUS_INTERVAL')
    def trap(n):
        h=(hi-lo)/n;return h*(.5*(ev(lo)+ev(hi))+math.fsum(ev(lo+j*h) for j in range(1,n)))
    a,b=trap(8),trap(16)
    return {'kind':'trapezoid','value':b,'coarse':a,'discrepancy':abs(a-b),'evaluations':26,'feature':feature,'interval':[lo,hi]}

def optimize_grid(points,weights,constraints):
    """Scientist-specified bounded objective over observed development results only.
    Explicit metrics, signs and scales; no arbitrary code, holdout or external orders.
    """
    if not 1<=len(points)<=512 or not isinstance(weights,dict) or not 1<=len(weights)<=len(OBJECTIVES):raise ValueError('OPTIMIZER_SIZE')
    scales=dict(zip((k for k,_ in OBJECTIVES),(.10,.10,.02,100.,.25,.10,1.)))
    signs=dict(OBJECTIVES)
    if any(k not in scales or type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<=1 for k,v in weights.items()) or not sum(weights.values())>0:raise ValueError('OPTIMIZER_WEIGHTS')
    if not isinstance(constraints,dict) or any(k not in signs or type(v) not in (float,int) or not math.isfinite(v) for k,v in constraints.items()):raise ValueError('OPTIMIZER_CONSTRAINTS')
    feasible=[]
    for ident,m in points:
        vector(m)
        if m['liquidations']!=0 or m['spot_min']<1-1e-8:continue
        if any(signs[k]*(m[k]-v)<-1e-9 for k,v in constraints.items()):continue
        score=math.fsum(weights[k]*signs[k]*m[k]/scales[k] for k in weights);feasible.append((score,ident))
    return {'selected':max(feasible)[1] if feasible else None,'feasible':len(feasible),'weights':weights,'constraints':constraints,'scope':'finite grid over evaluated development points; no guarantee of global optimum'}

def experimental_memory(policy,r):
    """Optional procedural invention: vary memory state and readout, not a prescribed strategy.
    Can retain, replace or compose the previous memory. Legacy outputs remain unchanged unless chosen.
    """
    b=f.modular.Builder();root=b.ast(policy['memory']);n=b.node;c=lambda x:n('const',float(x));slot=r.choice(f.modular.SLOTS)
    prev=n('feature',slot);signal=n('feature',r.choice(f.FEATURES));gain=c(r.uniform(-1.,1.));op=r.choice(('add','sub','mul','max','min'))
    b.state[slot]=n(op,prev,n('mul',gain,signal));mem=b.finish(root)
    d=f.modular.Builder();field=r.choice(('short','put','reserve','trade','strike'));base=d.ast(policy[field]);read=d.node('feature',slot);read=d.node(r.choice(('tanh','abs','sin')),read);out=d.node('add',base,d.node('mul',d.node('const',r.uniform(-.25,.25)),read));q=dict(policy,memory=mem);q[field]=d.finish(out);return f.normalize(q)


def experimental_vector(policy,r):
    # Explicitly bounded two-feature vector/matrix projection. Coefficients and operators evolve.
    field=r.choice(('short','put','reserve','trade','strike'));b=f.modular.Builder();n=b.node;c=lambda x:n('const',float(x));old=b.ast(policy[field]);features=r.sample(list(f.FEATURES),2);v=n('vec',*[n('feature',k) for k in features]);w=n('vec',c(r.uniform(-1,1)),c(r.uniform(-1,1)))
    if r.random()<.5:out=n('dot',v,w)
    else:
        w2=n('vec',c(r.uniform(-1,1)),c(r.uniform(-1,1)));out=n('get',n('matvec',n('mat',w,w2),v),c(r.randrange(2)))
    val=n('add',old,n('mul',c(r.uniform(-.2,.2)),n('tanh',out)));q=dict(policy);q[field]=b.finish(val);return f.normalize(q)
