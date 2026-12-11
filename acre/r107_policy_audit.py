"""Read-only policy audit; no changes to bounds, evaluation, or identity."""
import random,math
import acre_st039_finance_r2 as fin

def diagnostics(policy,n=48):
    if not 1<=n<=256:raise ValueError('probe count')
    p=fin.normalize(policy);comp=fin.compile_policy(fin.canonical(p));rng=random.Random(107039)
    vals={k:[] for k in p};out={k:[] for k in p};clipped={k:0 for k in p}
    for _ in range(n):
        f={k:rng.uniform(-1,1) for k in fin.FEATURES}
        f.update(price_ratio=rng.uniform(.3,2.5),vol=rng.uniform(.05,1.2),funding=rng.uniform(-.005,.005),
                 basis=rng.uniform(-.04,.04),drawdown=rng.random(),spot_ratio=rng.random(),cash_ratio=rng.random(),
                 margin_ratio=rng.random(),monthly=rng.choice((0,1)),day=rng.random(),stress=rng.random(),
                 coverage=rng.random(),sentiment=rng.random(),short_blocked=rng.choice((0,1)),iv_proxy=rng.uniform(.25,1.8))
        for k,fn in comp.items():
            v=float(fn(f))
            if not math.isfinite(v):raise ValueError('nonfinite policy')
            y=fin.clip(v,*fin.BOUNDS[k]);vals[k].append(v);out[k].append(y);clipped[k]+=int(y!=v)
    def dead(x):
        if not isinstance(x,list):return 0
        op=x[0];n=int(op=='if' and x[2]==x[3] or op=='mul' and (x[1]==0 or x[2]==0))
        return n+sum(dead(z) for z in x[1:])
    return {'probes':n,'fields':{k:{'raw_min':min(vals[k]),'raw_max':max(vals[k]),'clip_fraction':clipped[k]/n,
            'constant_after_clip_on_probes':max(out[k])-min(out[k])<1e-10,'degenerate_subexpressions':dead(p[k])} for k in p},
            'scope':'synthetic sampled inputs, not actual market frequencies or proof of equivalence'}
