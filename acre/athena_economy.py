"""R3.1 shared finite scientific treasury, evidence-keyed awards. No class quotas.
Weights are experimental, not estimates of universal intellectual value.
"""
from __future__ import annotations
import collections as C, math, json
from acre_st039_finance_r2 import digest
VERSION='acre-impact/2'
RULES={
 'finance_retro_contribution':('mentor',1.,.10),
 'finance_verified_gain':('create',1.5,.27),
 'finance_original_proposal_verified':('create',1.5,.27),
 'finance_counterexample':('audit',.25,.0875),
 'finance_qualified_solution':('create',1.,.45),
 'finance_peer_verified':('create',.5,.30),
 'finance_independent_replication':('audit',.25,.03),
 'finance_reproduced_teaching':('mentor',2.,.12),
 'finance_peer_review_verified':('audit',.25,.0075),
 'finance_review_impact':('audit',1.,.09),
 'finance_simplification':('math',1.,.15),
 'hephaestus_math_verified':('math',1.,.12),
 'finance_coordination':('coordinate',1.,.12),
 'finance_qualification_verifier':('audit',.4,.06),
}
CATEGORIES=('create','math','audit','mentor','coordinate')
CREDIT_FACTOR=1.5

def category_for(origin):
    return 'math' if origin in ('reformulate','optimize','sensitivity','native_lp','native_ablation','native_sensitivity','synergy_optimize') or origin.startswith('native_') else 'create'

def award_values(kind,raw,pool,wallet,merit,merit_pool,credit_cap,merit_cap,review_cap):
    _,factor,cap=RULES[kind];value=min(cap,raw*factor)
    credit=min(pool,max(0.,credit_cap-wallet),value*CREDIT_FACTOR)
    if kind=='finance_peer_review_verified':credit=min(credit,review_cap)
    return value,credit,min(value,merit_pool,max(0.,merit_cap-merit))

class Economy:
    def __init__(self,w):
        self.w=w;self.keys=set();self.credits=C.Counter();self.merit=C.Counter();self.count=C.Counter();self.by_agent=C.Counter();self.impact=C.Counter()
    def award(self,s,raw,kind,ref,category=None):
        w=self.w
        if kind not in RULES:raise ValueError('unknown impact source')
        if not ref or not isinstance(ref,str) or not math.isfinite(raw) or raw<0:raise ValueError('impact evidence required')
        k=(s.id,kind,ref);category=category or RULES[kind][0]
        if category not in CATEGORIES or (category!=RULES[kind][0] and not (RULES[kind][0]=='create' and category=='math')):raise ValueError('impact category')
        if raw==0 or w.mode=='no_merit' or k in self.keys:return 0.
        self.keys.add(k);original_raw=raw;factor=1/math.sqrt(1+self.by_agent[s.id,category]/4);raw*=factor;self.by_agent[s.id,category]+=1;value,credit,merit=award_values(kind,raw,w.review_credit_pool,s.credits,s.merit,w.merit_pool,w.a.credit_cap,w.a.merit_cap,w.a.review_credit_reward)
        if getattr(w,'r7',None):credit=w.r7.reward_plan(s,credit)
        e=dict(id=s.id,source=kind,category=category,ref=ref,raw=float(raw),original_raw=original_raw,diminishing_factor=factor,value=value,credit=credit,merit=merit,pool_before=w.review_credit_pool,wallet_before=s.credits,merit_before=s.merit,merit_pool_before=w.merit_pool)
        w.review_credit_pool-=credit
        if getattr(w,'r7',None):
            e['r7_credit_limit']=credit
            paid=w.r7.reward(s,credit);assert abs(paid-credit)<1e-9
        else:s.credits+=credit
        if merit:
            s.merit+=merit;w.merit_pool-=merit;w.merit_awards[kind]+=merit;w.stats['merit_awards']+=1;w.event('merit',id=s.id,amount=merit,source=kind)
        self.credits[category]+=credit;self.merit[category]+=merit;self.count[category]+=1;self.impact[s.id,category]+=value
        w.event('scientific_reward',**e,pool_after=w.review_credit_pool,wallet_after=s.credits);return credit
    def selection_score(self,s):
        # A saturated contribution rate by domain; repeated easy activity cannot dominate by volume alone.
        rates=[self.impact[s.id,k]/max(8,s.skill_exposure.get(k,0)) for k in CATEGORIES]
        return max(rates,default=0.)+.25*sum(rates)/len(CATEGORIES)
    def summary(self):
        w=self.w;return {'version':VERSION,'pool_initial':w.a.review_credit_pool,'pool_remaining':w.review_credit_pool,'credits':dict(self.credits),'merit':dict(self.merit),'awards':dict(self.count),'rules':RULES,'credit_factor':CREDIT_FACTOR,'review_cap':w.a.review_credit_reward,'credit_cap':w.a.credit_cap,'merit_cap':w.a.merit_cap}

def audit_economy(folder,report):
    r=report['economy'];pool=r['pool_initial'];seen=set();credits=C.Counter();merits=C.Counter();counts=C.Counter();wallets={};m=C.Counter();mp=report['merit']['pool_initial'];pending_credit={};pending_merit={};by_agent=C.Counter()
    def eq(a,b):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8)
    with (folder/'runtime_events.jsonl').open() as fh:
        for line in fh:
            row=json.loads(line);e=row['payload'];k=row['event']
            if k=='birth':wallets[e['id']]=e['credits']
            elif k=='retire':wallets.pop(e['id'])
            elif k=='credit_change':wallets[e['id']]=e['after'];pending_credit[e['id']]=e
            elif k=='merit':m[e['id']]+=e['amount'];mp-=e['amount'];pending_merit[e['id']]=e
            elif k=='scientific_reward':
                i=e['id'];key=(i,e['source'],e['ref']);assert i in wallets and key not in seen and e['ref'] and e['category'] in CATEGORIES;seen.add(key)
                factor=1/math.sqrt(1+by_agent[i,e['category']]/4);by_agent[i,e['category']]+=1;assert eq(e['diminishing_factor'],factor) and eq(e['raw'],e['original_raw']*factor)
                assert eq(pool,e['pool_before']) and eq(wallets[i],e['wallet_after']) and eq(e['wallet_before']+e['credit'],e['wallet_after']) and eq(m[i],e['merit_before']+e['merit']) and eq(mp,e['merit_pool_before']-e['merit'])
                v,c,me=award_values(e['source'],e['raw'],pool,e['wallet_before'],e['merit_before'],e['merit_pool_before'],r['credit_cap'],r['merit_cap'],r['review_cap'])
                if 'r7_credit_limit' in e:assert 0<=e['r7_credit_limit']<=c+1e-9;c=e['r7_credit_limit']
                assert all(eq(a,b) for a,b in ((v,e['value']),(c,e['credit']),(me,e['merit'])))
                if c:assert eq(pending_credit[i]['delta'],c) and eq(pending_credit[i]['before'],e['wallet_before'])
                if me:assert eq(pending_merit[i]['amount'],me) and pending_merit[i]['source']==e['source']
                pool-=c;assert eq(pool,e['pool_after']);credits[e['category']]+=c;merits[e['category']]+=me;counts[e['category']]+=1
    assert eq(pool,r['pool_remaining']) and pool>=-1e-8 and dict(counts)==r['awards']
    assert all(eq(credits[k],r['credits'].get(k,0)) and eq(merits[k],r['merit'].get(k,0)) for k in CATEGORIES)
    return {'valid':True,'awards':len(seen),'credits_distributed':r['pool_initial']-pool,'note':'Replay of balances and evidence-key uniqueness; not independent replay of scientific value.'}
