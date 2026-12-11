"""Parameterized instrument definitions, compiled to the existing bounded policy AST."""
import copy,re
import acre_st039_finance_r2 as fin
from r931_instruments import lower,MACROS

def compile_instrument(spec,anchor):
    if not isinstance(spec,dict) or set(spec)-{'kind','title','name','parameters','expression','field','arguments','claims'}:raise ValueError('instrument fields')
    name=spec.get('name');params=spec.get('parameters');expr=spec.get('expression');args=spec.get('arguments');field=spec.get('field')
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,47}',name):raise ValueError('instrument name')
    if not isinstance(params,list) or not 1<=len(params)<=4 or any(not isinstance(x,str) or not re.fullmatch(r'\$[a-z][a-z0-9_]{0,15}',x) for x in params) or len(set(params))!=len(params):raise ValueError('parameter list')
    if not isinstance(args,list) or len(args)!=len(params) or field not in fin.FIELDS:raise ValueError('application schema')
    import athena_gateway as g
    bound=dict(zip(params,[g.expression(a) for a in args]));used=set();count=0
    def expand(x,depth=0):
        nonlocal count
        count+=1
        if depth>7 or count>96:raise ValueError('definition complexity')
        if isinstance(x,str) and x.startswith('$'):
            if x not in bound:raise ValueError('unbound parameter')
            used.add(x);return copy.deepcopy(bound[x])
        if isinstance(x,list):
            if not x or not isinstance(x[0],str) or x[0] not in (*fin.BIN,*fin.UN,'if',*MACROS):raise ValueError('operator')
            return [x[0],*[expand(v,depth+1) for v in x[1:]]]
        return x
    ast=lower(expand(expr));fin.check_expr(ast)
    if used!=set(params):raise ValueError('unused parameter')
    p=fin.normalize(dict(anchor,**{field:ast}))
    if p==fin.normalize(anchor):raise ValueError('instrument no effect')
    return p
