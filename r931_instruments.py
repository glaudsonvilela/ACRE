"""Safe compositional research affordances; no evaluation of arbitrary code."""
import copy, math
import acre_st039_finance_r2 as fin
MACROS={'loss_cover':2,'capacity':3,'band':3,'lerp':3,'clamp':3,'positive':1}

def lower(expr,depth=0):
    if depth>7:raise ValueError('macro depth')
    if not isinstance(expr,list):return expr
    if not expr or not isinstance(expr[0],str):raise ValueError('macro operator')
    op=expr[0];v=[lower(x,depth+1) for x in expr[1:]]
    if op not in MACROS:return [op,*v]
    if len(v)!=MACROS[op]:raise ValueError('macro arity')
    if op=='positive':return ['max',0,v[0]]
    a,b=v[:2]
    if op=='loss_cover':return ['if',['gt',b,0],['max',0,['min',1,['sub',1,['div',a,b]]]],0]
    c=v[2]
    if op=='capacity':return ['max',0,['min','spot_ratio',['mul',['mul',a,b],['sub',1,c]]]]
    if op=='band':return ['if',['gt',['abs',['sub',a,b]],c],a,b]
    if op=='lerp':return ['add',['mul',a,c],['mul',b,['sub',1,c]]]
    if op=='clamp':return ['max',b,['min',a,c]]
    raise ValueError('unknown macro')

# New workshop tools compose into the same bounded program. a,b,c are genetic operands 0..15.
TOOLS=('margin_cap','margin_guard','loss_target','turnover_band','funding_guard','put_budget','tenor_control','exit_control')

def transform(p,op,a,b,c):
    q=copy.deepcopy(p);r=round(c/15,3)
    if op=='margin_cap':q['short']=['min',q['short'],lower(['capacity','released_cash_btc',q['leverage'],q['reserve']])]
    elif op=='margin_guard':q['short']=['if',['lt','margin_headroom',round(.02+.28*r,4)],['mul',round(b/15,3),q['short']],q['short']]
    elif op=='loss_target':q['short']=lower(['loss_cover',round(.05+.30*a/15,4),round(.30+.40*b/15,4)]);q['short']=['mul',r,q['short']]
    elif op=='turnover_band':q['short']=lower(['band',q['short'],'coverage',round(.01+.24*r,4)])
    elif op=='funding_guard':q['short']=['if',['lt','funding',round(-.002*r,5)],['mul',round(b/15,3),q['short']],q['short']]
    elif op=='put_budget':q['put']=['min',q['put'],['mul','cash_btc',round(1+4*r,3)]]
    elif op=='tenor_control':q['tenor']=30+10*c
    elif op=='exit_control':q['exit_multiple']=round(1.5+10.5*r,3)
    else:raise ValueError('unknown tool')
    return fin.normalize(q)
