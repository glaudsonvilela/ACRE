"""Verified, synthetic quantitative curriculum. No historic price/holdout leakage.
Targets use a fixed per-task scale; this is a numerical model, not a text LLM.
"""
import numpy as np
DIM=96
TASKS=(
 ('algebra_linear','math','a*x+b',2),('quadratic','math','a*x*x+b*x+c',3),
 ('linear_root','math','-b/a',20),('derivative_quadratic','math','2*a*x+b',3),
 ('integral_linear','math','a*x*x/2+b*x',2),('dot3','math','a*d+b*e+c*f',3),
 ('det2','math','a*d-b*c',1),('norm3','math','sqrt(a*a+b*b+c*c)',2),
 ('logarithm','math','ln(a)',3),('exponential','math','exp(a)',3),
 ('sine','math','sin(2*pi*a)',1),('geometric','math','a/(1-b)',20),
 ('expected_value','stats','p*a+(1-p)*b',1),('variance_binary','stats','p*(1-p)*(a-b)^2',.25),
 ('bayes','stats','p*q/(p*q+(1-p)*r)',1),('std_three','stats','std([a,b,c])',.5),
 ('standard_error','stats','a/sqrt(1+99*b)',1),('brier','stats','(p-y)^2',1),
 ('correlation','stats','cov/(sd1*sd2), covariance constructed from rho',1),
 ('ci_halfwidth','stats','1.96*a/sqrt(1+99*b)',2),
 ('simple_return','finance','b/a-1',20),('compound_return','finance','(1+a/10)^n-1',2),
 ('drawdown','finance','max(0,1-b/a)',1),('put_payoff','finance','max(a-b,0)',1),
 ('call_payoff','finance','max(b-a,0)',1),('put_pnl','finance','max(a-b,0)-c/10',1),
 ('hedged_pnl','finance','(b-a)*(1-c)',1),('leveraged_pnl','finance','(b-a)*(1+4*c)',5),
 ('present_value','finance','a/(1+b/5)^n',1),('portfolio_variance','finance','w*w*a*a+(1-w)^2*b*b+2*w*(1-w)*a*b*rho',1),
 ('amm_k','blockchain','a*b',1),('amm_swap','blockchain','b-b*a/(a+c*(1-fee))',1),
 ('lp_impermanent_loss','blockchain','2*sqrt(r)/(1+r)-1',1),('fee_revenue','blockchain','a*b/100',.01),
 ('binary_search_steps','computing','ceil(log2(1+1023*a))',10),('linear_search_cost','computing','a',1),
 ('nested_loop_cost','computing','a*b',1),('xor','logic','bool(a>.5) xor bool(b>.5)',1),
 ('and','logic','bool(a>.5) and bool(b>.5)',1),('precision','science','a/(a+b)',1),
 ('recall','science','a/(a+c)',1),('difference_in_differences','science','(b-a)-(d-c)',2),
 ('absolute_error','science','abs(a-b)',1),('relative_error','science','abs(a-b)/a',20),
 ('quadratic_optimum','math','-b/(2*a)',10),('correlation_risk','finance','sqrt(a*a+b*b+2*a*b*rho)',2),
)
OPS=('square','cross','absolute','hinge','sin','tanh','scale','ridge','robust')
# Reserved vector slots are different from task one-hot; no outputs included.
TOOL=46;ACTION=47;CLAIM=48;NUM_START=50
METRICS=('quality','return_mean','drawdown_worst','spot_min','liquidations','funding_mean','coverage_mean','put_mean','costs_mean')

def numeric(n,seed,shift=False,task_ids=None):
    r=np.random.default_rng(seed);ids=np.arange(n)%len(TASKS) if task_ids is None else np.array(task_ids,dtype=int);assert len(ids)==n
    if task_ids is None:r.shuffle(ids)
    v=r.uniform(.05,.95,(n,6)) if not shift else r.choice([.04,.96],(n,6))+r.uniform(-.025,.025,(n,6))
    a,b,c,d,e,f=v.T;rho=2*d-1;steps=np.floor(1+9*c);A=np.stack([
    a*c+b,a*c*c+b*c+d,-b/a,2*a*c+b,a*c*c/2+b*c,a*d+b*e+c*f,a*d-b*c,np.sqrt(a*a+b*b+c*c),
    np.log(a),np.exp(a),np.sin(2*np.pi*a),a/(1-b),c*a+(1-c)*b,c*(1-c)*(a-b)**2,a*b/(a*b+(1-a)*c),np.std(v[:,:3],axis=1),a/np.sqrt(1+99*b),(a-(b>.5))**2,2*a-1,1.96*a/np.sqrt(1+99*b),
    b/a-1,(1+a/10)**steps-1,np.maximum(0,1-b/a),np.maximum(a-b,0),np.maximum(b-a,0),np.maximum(a-b,0)-c/10,(b-a)*(1-c),(b-a)*(1+4*c),a/(1+b/5)**steps,c*c*a*a+(1-c)**2*b*b+2*c*(1-c)*a*b*rho,
    a*b,b-b*a/(a+c*(1-d/100)),2*np.sqrt(b/a)/(1+b/a)-1,a*b/100,np.ceil(np.log2(1+1023*a)),a,a*b,np.logical_xor(a>.5,b>.5),np.logical_and(a>.5,b>.5),a/(a+b),a/(a+c),(b-a)-(d-c),np.abs(a-b),np.abs(a-b)/a,-b/(2*a),np.sqrt(a*a+b*b+2*a*b*rho)],axis=1)
    x=np.zeros((n,DIM),np.float32);x[np.arange(n),ids]=1;x[:,NUM_START:NUM_START+6]=v;y=A[np.arange(n),ids]/np.array([t[3] for t in TASKS])[ids]
    return x,y.astype(np.float32),ids

def tool_features(x,y):
    """Only the observed fitting sample; no target family name or probe labels."""
    x=np.asarray(x);y=np.asarray(y);z=np.zeros(DIM,np.float32);z[TOOL]=1
    X=np.column_stack([np.ones(len(x)),x]);res=y-X@np.linalg.lstsq(X,y,rcond=1e-10)[0]
    a,b,c=x.T;pool=[a*a,b*b,c*c,a*b,a*c,b*c,np.abs(a+b),np.abs(a-b),np.maximum(a-b-.2,0),np.maximum(b-c,0),np.sin(a),np.sin(2*a),np.sin(2*b),np.sin(c),np.tanh(a+b),np.tanh(a),a,b,c]
    def corr(v):
        u=v-v.mean();r=res-res.mean();return float(u@r/max(1e-9,np.linalg.norm(u)*np.linalg.norm(r)))
    z[NUM_START:NUM_START+len(pool)]=[corr(p) for p in pool];z[NUM_START+19:NUM_START+26]=[*(x.mean(0)/2),*(x.std(0)/2),np.tanh(np.std(res)/max(.001,np.std(y)))];return z

def tools(n,seed,shift=False):
    """Teacher labels = measured utility of actual primitive programs, not family IDs."""
    from athena_hephaestus import task,math_tool,strong_math_baseline,math_baseline
    r=np.random.default_rng(seed);xx=[];yy=[]
    families=('linear','interaction','threshold','curvature','oscillation','mixed') if shift else ('linear','interaction','threshold','curvature')
    templates=[[[[op,a,b,c]] for a,b,c in [(1,2,7),(2,3,8),(3,1,7),(1,2,8)]] for op in OPS]
    # Train on independent synthetic problems, not on the campaign seeds or future market prices.
    for i in range(n):
        x,y=task(int(r.integers(1,2**31-1)),families[i%len(families)],72)
        if shift:y=y+r.normal(0,.12,len(y))
        a,b,p,t=x[:32],y[:32],x[32:],y[32:];ref=min(np.mean((math_baseline(a,b,p)-t)**2),np.mean((strong_math_baseline(a,b,p)-t)**2));floor=max(1e-8,.0001*np.var(t))
        gains=[]
        for options in templates:
            err=min(np.mean((math_tool(pr,a,b,p)-t)**2) for pr in options)
            gains.append(np.clip((ref-err)/max(ref,floor),-1,1))
        xx.append(tool_features(a,b));yy.append(gains)
    return np.array(xx,np.float32),np.array(yy,np.float32)

def action_features(s,project,context):
    z=np.zeros(DIM,np.float32);z[ACTION]=1;goals=('drawdown','return','funding','spot','liquidations');g=project.get('goal')
    if g in goals:z[NUM_START+goals.index(g)]=1
    stages=('diagnose','explore','verify','qualify','review','replicate');stage=str(project.get('stage',''))
    if stage in stages:z[55+stages.index(stage)]=1
    z[62:72]=[min(1,project.get('turns',0)/120),min(1,project.get('evidence',0)/8),min(1,project.get('proposals',0)/8),min(1,len(s.fin_pages)/13),float(bool(s.fin_inbox)),float(context[3]),min(1,s.fin_stagnation/5),min(1,s.credits/40),float(bool(project.get('solution'))),min(1,len(s.fin_known)/96)]
    return z

def claim_features(policy,metric):
    from athena_hephaestus import functional_vector
    import acre_st039_finance_r2 as fin
    if metric not in METRICS:return None
    v=functional_vector(policy).reshape(-1,len(fin.FIELDS));z=np.zeros(DIM,np.float32);z[CLAIM]=1;z[NUM_START+METRICS.index(metric)]=1
    # Normalized policy output means + std; no realized performance in input.
    f=np.r_[v.mean(0),v.std(0)];z[66:66+len(f)]=f;return z
