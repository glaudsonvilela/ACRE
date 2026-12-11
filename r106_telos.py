"""TELOS contract: factual mission and per-project brief; never a fitness/death quota."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CONTRACT=json.loads((ROOT/'r106_telos.json').read_text())
DIGEST=hashlib.sha256((ROOT/'r106_telos.json').read_bytes()).hexdigest()

def active(w):return bool(getattr(w.a,'r106',False))
def brief(l,p):
    # Existing measured development anchor and baselines only. No holdout or future-PDF performance.
    metrics=('return_mean','drawdown_worst','drawdown_mean','es95_daily_mean','costs_mean','upside_capture','spot_min','liquidations')
    def row(i):
        if i not in l.nodes:return None
        n=l.nodes[i];return {'id':i,'development':{k:n['train'][k] for k in metrics if k in n['train']}}
    return {'mission_id':CONTRACT['mission_id'],'contract_sha256':DIGEST,'goal':p['goal'],'objective':CONTRACT['goals'].get(p['goal'],CONTRACT['objective']),'paths':list(CONTRACT['paths']),'anchor':row(p['anchor']),'references':{k:row(i) for k,i in l.baselines.items()},'scope':'development_only; costs_mean is trade fees, not all costs; option prices are proxies'}
