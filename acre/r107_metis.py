"""METIS R10.7 communication: retain neural output; verify semantics separately.
The existing question head predicts marginal outcome entropy, not goal-conditioned utility.
No weights are promoted; A neural proposal can improve a MEDUZA/HERMES decision only by verified utility.
"""
import math
from collections import Counter

STOP=6
def checked_advice(snapshot,raw):
    from hermes import utility
    candidates=snapshot['candidates']
    if not candidates or len(candidates)>STOP:raise ValueError('invalid METIS snapshot')
    if type(raw) is not int or not (raw==STOP or 0<=raw<len(candidates)):raise ValueError('invalid METIS choice')
    utilities=[float(utility(c['rows'],c['cost'])) for c in candidates]
    if not all(math.isfinite(v) for v in utilities):raise ValueError('invalid verified utility')
    best=max(range(len(utilities)),key=lambda i:(utilities[i],-i))
    exact=best if utilities[best]>1e-8 else STOP
    raw_value=0. if raw==STOP else utilities[raw]
    # Preserve a useful neural suggestion; otherwise return the verifier's best alternative.
    # This is a deterministic safety adapter, NOT an improvement of learned weights.
    guarded=raw if raw_value>1e-8 else exact
    return {'raw':raw,'guarded':guarded,'reference':exact,'raw_utility':raw_value,
            'guarded_utility':0. if guarded==STOP else utilities[guarded],
            'utilities':utilities,'source':'neural_proposal_plus_goal_conditioned_verifier',
            'fallback':guarded!=raw}

def merge(snapshot,raw,current):
    a=checked_advice(snapshot,raw)
    u=a['utilities']
    if not (current==STOP or 0<=current<len(u)):raise ValueError('invalid current choice')
    value=0. if current==STOP else u[current]
    # Only the actual neural proposal may improve the current choice.
    # A deterministic fallback is diagnostic and is never credited to METIS.
    applied=raw!=STOP and a['raw_utility']>max(1e-8,value+1e-8)
    a.update(previous=current,applied=applied,final=raw if applied else current)
    return a

def summarize(rows):
    c=Counter()
    for row in rows:
        raw=row.get('metis')
        if raw is None:continue
        a=checked_advice(row['snapshot'],raw)
        c['decisions']+=1;c['raw_matches']+=int(raw==a['reference'])
        c['guarded_matches']+=int(a['guarded']==a['reference'])
        c['nonpositive_raw_actions']+=int(raw!=STOP and a['raw_utility']<=1e-8)
        c['fallbacks']+=int(a['fallback'])
        c['verified_neural_contributions']+=int(row.get('metis_verified',{}).get('applied',False))
        c['reference_stop']+=int(a['reference']==STOP);c['raw_stop']+=int(raw==STOP)
        c['raw_regret_sum']+=max(0.,max(a['utilities']))-a['raw_utility']
        c['guarded_regret_sum']+=max(0.,max(a['utilities']))-a['guarded_utility']
    return dict(c)
