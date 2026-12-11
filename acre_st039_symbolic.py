"""Auxiliary symbolic/dimensional diagnostic. Never an equivalence proof for the VM.
Symbols represent documented market features. Bounds, saturation and guarded division
are preserved by the separate conservative oracle canonicalizer, not by SymPy.
"""
from functools import lru_cache
import sympy as sp
import acre_st039_finance_r2 as fin

@lru_cache(maxsize=2048)
def _diagnose(wire):
    import json
    p=json.loads(wire);syms={k:sp.Symbol(k,real=True) for k in fin.FEATURES}
    def expr(x):
        if fin.modular.is_dag(x):raise ValueError("modular VM opaque")
        if type(x) in (int,float):return sp.Rational(str(x))
        if isinstance(x,str):return syms[x]
        op=x[0];a=expr(x[1]);b=expr(x[2]) if len(x)>2 else None
        if op=='add':return a+b
        if op=='sub':return a-b
        if op=='mul':return a*b
        if op=='div':return a/sp.Symbol('guarded_denominator',real=True) if b==0 else a/b
        if op=='abs':return sp.Abs(a)
        if op=='neg':return -a
        if op=='min':return sp.Min(a,b)
        if op=='max':return sp.Max(a,b)
        # Preserve comparisons/branches as uninterpreted functions in the diagnostic.
        return sp.Function('VM_'+op)(*[expr(v) for v in x[1:]])
    fields={}
    def atoms(x):
        if fin.modular.is_dag(x):return set(fin.modular.analyze(x)["features"])
        return {x} if isinstance(x,str) else set().union(*(atoms(v) for v in x[1:])) if isinstance(x,list) else set()
    for k,v in p.items():
        names=sorted(atoms(v));row={'variables':names,'expected_unit':'days' if k=='tenor' else 'dimensionless','vm_nodes':fin.check_expr(v)}
        try:
            e=expr(v);row.update(symbolic_expression=str(e)[:300],symbolic_operations=int(sp.count_ops(e)))
        except (ValueError,TypeError,ZeroDivisionError,NotImplementedError):row['symbolic_expression']='unavailable'
        if k=='tenor' and names:row['unit_warning']='Check conversion of normalized market variables to calendar days.'
        fields[k]=row
    return {'fields':fields,'note':'SymPy diagnostic ignores intermediate saturation and guarded division; not a mathematical equivalence certificate or automatic unit proof.'}

def diagnose(p):return _diagnose(fin.canonical(fin.normalize(p)))
