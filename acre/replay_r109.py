"""Replay only original Universal development methods. Never read final/holdout."""
import json,sys,collections,time,random
from pathlib import Path
import acre_st039_finance_r2 as f, acre_st039_oracle as oracle
import r108_logistikos as l
from r107_universal import observations

def run(rows,old_rows=None):
    from athena_hephaestus import functional_vector
    counts=collections.Counter();events=[];ref=f.BASELINES['put_proxy'];paths=[f.scenario(109731+i,k,30) for i,k in enumerate(('bear','bull','gap'))];base=f.evaluate(ref,paths)
    for r in rows:
        row={'id':r['id'],'method':r['method'],'source_useful':r['result']['source_useful'],'compositions':[]};events.append(row);counts['methods']+=1
        try:
            (x,y),*_=observations(r['problem']);expr,coef=l.direct_bridge(r['program'],x,y);row['conversion']='accepted';row['graph']=f.modular.analyze(expr);counts['converted']+=1
        except (ValueError,OverflowError) as e:row.update(conversion='rejected',reason=str(e));continue
        for field in ('short','put','reserve'):
            counts['composition_attempts']+=1;c={'field':field};row['compositions'].append(c)
            try:
                p=l.compose_bridge(ref,field,expr);c['policy_sha256']=f.digest(p);c['graph']=f.modular.analyze(p[field]);oracle.identity(p);functional_vector(p);counts['composed']+=1;c['composition']='accepted'
            except (ValueError,OverflowError) as e:c.update(composition='rejected',reason=str(e));continue
            try:
                m=f.evaluate(p,paths);counts['simulated']+=1;c['simulation']='measured';c['liquidations']=m['liquidations'];c['spot_min']=m['spot_min'];c['delta_quality']=m['quality']-base['quality'];c['return_mean']=m['return_mean'];c['drawdown_worst']=m['drawdown_worst'];c['improved_objective']=l.improves(m,base);c['dominates_reference']=f.dominates(m,base);c['admissible']=m['liquidations']==0 and m['spot_min']>=1-1e-8
                counts['admissible']+=int(c['admissible']);counts['admissible_improved']+=int(c['admissible'] and c['improved_objective']);counts['admissible_dominates']+=int(c['admissible'] and c['dominates_reference'])
            except (ValueError,OverflowError) as e:c.update(simulation='rejected',reason=str(e));counts['simulation_rejected']+=1
    return {'scope':'171 original development methods; 3 new synthetic 30-day paths; not a new campaign, not holdout, no model training','counts':dict(counts),'reference':base,'rows':events}
if __name__=='__main__':
    rows=json.loads(Path(sys.argv[1]).read_text());out=run(rows);Path(sys.argv[2]).write_text(json.dumps(out,indent=2,allow_nan=False));print(out['counts'])
