"""Peer review room: evidence-based triage rescue, never untested rejection.
Two distinct non-author scientists independently run paired DEVELOPMENT experiments.
Reviews consume the same work/backtest ledger as other scientific actions.
"""
from __future__ import annotations
import collections as C, copy, hashlib, math, json
from contextlib import closing
import acre_st039_finance_r2 as fin
import acre_st039_market_r2 as market
import acre_st039_native as native

VERSION='acre-peer-review/1'
PAIR_COST=4  # two trajectories x (candidate + comparator)

class ReviewRoom:
    def init_review(self):
        self.review_cases={};self.review_tick=-1;self.review_tick_spent=0
        self.review_max_cost=max(PAIR_COST,int(self.a.backtests_per_tick*self.a.review_share)) if self.a.review_share else 0

    def _review_queue(self,w,s,kind,p,parents,anchor,goal,original,*,failed=None,node=None,hypothesis=None):
        scope=self.scope_for(s);sem=self._identity(p)[1]
        key=fin.digest([VERSION,scope,sem,kind,anchor,goal,self.context])
        if key in self.review_cases:return self.review_cases[key]
        case={'id':key,'type':kind,'scope':scope,'semantic':sem,'policy':copy.deepcopy(p),'parents':list(parents),'anchor':anchor,'goal':goal,'originator':copy.deepcopy(original),'excluded_reviewers':sorted(set(original.get('team_members',[]))|set(s.fin_project.get('synergy_invited',[]))|{original['author'],s.id}),'author':original['author'],'submitter':s.id,'created_tick':w.tick,'project_id':s.fin_project.get('id'),'node':node,'hypothesis':hypothesis,'prior_failure':copy.deepcopy(failed),'status':'pending' if self.shared and self.a.review_share else 'pending_private_or_disabled','reviews':[],'rewards':[],'promotion_node':None,'context':self.context}
        self.review_cases[key]=case;self.count['review_cases_opened']+=1
        self.registry.event('peer_review_open',scope=scope,tick=w.tick,case=case);self.note(w,s,'peer_review_open',review_id=key,review_type=kind,node=node,semantic_hash=sem)
        return case

    def review_screen(self,w,s,rec):
        p=s.fin_project;anchor=p.get('anchor') or (rec['parents'][0] if rec['parents'] else self.reference);goal=p.get('goal','drawdown')
        return self._review_queue(w,s,'screen',rec['p'],rec['parents'],anchor,goal,rec['original'],hypothesis=rec['hypothesis'])

    def review_failed_solution(self,w,s):
        """Refute a candidate, not the entire scientific question; archive evidence and explore."""
        p=s.fin_project;i=p.get('solution')
        if not i:return
        n=self.nodes[i];k=(self.scope_for(s),i,p['anchor'],p['goal']);fail=next((r for r in self.qualifications.get(k,[]) if not r['passed']),None)
        if fail is None:raise RuntimeError('qualification failure without evidence')
        orig=n.get('originator') or {'author':n['author'],'generation':n['generation'],'tick':n['tick'],'origin':n['origin']}
        case=self._review_queue(w,s,'qualification',n['policy'],n['parents'],p['anchor'],p['goal'],orig,failed=fail,node=i,hypothesis=n.get('hypothesis'))
        rejected=p.setdefault('failed_candidates',[])
        if i not in rejected:rejected.append(i);self.count['projects_continued_after_candidate_failure']+=1
        if case['id'] not in p.setdefault('review_cases',[]):p['review_cases'].append(case['id'])
        p['solution']=None;p['qualification_failed']=False;p['qualification_passed']=False;p['stage']='explore'
        self.registry.event('project_candidate_failed',scope=self.scope_for(s),tick=w.tick,author=s.id,project=p['id'],node=i,review_id=case['id'],evidence_hash=fin.digest(fail));self.note(w,s,'candidate_failed_continue',node=i,review_id=case['id'])

    def _review_candidates(self,w,s,remaining):
        if not self.shared or not self.review_max_cost:return []
        if self.review_tick!=w.tick:self.review_tick=w.tick;self.review_tick_spent=0
        out=[];capacity=self.review_max_cost-self.review_tick_spent
        for case in self.review_cases.values():
            if case['scope']!=self.scope_for(s) or s.id in case['excluded_reviewers']:continue
            if case['status']=='pending' and capacity>=PAIR_COST and remaining>=PAIR_COST and all(v['reviewer']!=s.id for v in case['reviews']):out.append(case)
            elif case['status']=='supported_pending_full_test' and remaining>=len(self.paths)+1 and (capacity>=len(self.paths)+1 or (self.review_tick_spent==0 and capacity>=PAIR_COST)):out.append(case)
            if len(out)>=24:break
        return out

    def _review_specs(self,w,s,case):
        # Reviewer chooses from distinct stress families, with new deterministic development seeds.
        # The other review's verdict/results are not part of this choice.
        slot=len(case['reviews']);families=(('gap','rally_crash','crash_rebound','bear'),('funding_squeeze','whipsaw','bull','sideways'))[slot]
        kinds=s.r.sample(families,2 if case['type']=='screen' else 1)
        specs=[]
        if case['type']=='qualification':specs.append(copy.deepcopy(case['prior_failure']['spec']))
        for kind in kinds:
            specs.append({'source':'synthetic','seed':int(fin.digest([VERSION,w.seed,case['id'],slot,kind])[:12],16)%10**8,'kind':kind,'days':self.a.market_days,'shock':1.5 if kind in ('gap','rally_crash','funding_squeeze','crash_rebound') else 1.15,'cost':1.8,'execution':'mark_high'})
        if any(fin.digest(x) in self.review_reserved_hashes for x in specs):raise RuntimeError('review attempted reserved path')
        return specs

    def review(self,w,s,candidates):
        if not candidates:return 0.
        # Autonomous action choice is via the existing NEAT/TD policy. Here choose the work item,
        # without looking at another referee's verdict; backlog is oldest first, with bounded exploration.
        case=s.r.choice(candidates[:4]) if s.r.random()<self.a.exploration_prob else candidates[0]
        before=self.count['simulations']
        if case['status']=='supported_pending_full_test':
            rec=self.screened.get((case['scope'],case['semantic']))
            if rec is None:raise RuntimeError('missing supported screened candidate')
            for i in rec['parents']:
                if i not in s.fin_known:self._acquire(w,s,i,'screen_review')
            if not all(i in s.fin_known for i in rec['parents']):return -.02
            gain,i=self.add(w,s,rec['p'],rec['parents'],'oracle_review',rec['hypothesis'],review=True,original=rec['original'])
            if i is not None:
                case['promotion_node']=i;case['status']='fully_evaluated';self.count['review_promoted_full']+=1;self.registry.event('peer_review_promoted',scope=case['scope'],tick=w.tick,case_id=case['id'],node=i,author=s.id);self.note(w,s,'peer_review_promoted',node=i,review_id=case['id'])
            self.review_tick_spent+=self.count['simulations']-before;return gain
        if case['status']!='pending' or s.id in case['excluded_reviewers'] or any(r['reviewer']==s.id for r in case['reviews']) or len(case['reviews'])>=2:raise RuntimeError('review independence')
        if self._remaining()<PAIR_COST:raise RuntimeError('review budget')
        # Exchange actual policy through the established native codec before analysis.
        packet=native.pack_policy('teach','R'+case['id'][:32],case['policy'],True);_,ident,h,policy=native.unpack_policy(packet)
        if h!=fin.digest(case['policy']) or fin.canonical(policy)!=fin.canonical(case['policy']):raise RuntimeError('review transport')
        anchor=self.nodes[case['anchor']]['policy'];specs=self._review_specs(w,s,case);pairs=[];base_rows=[];candidate_rows=[]
        for spec in specs:
            path=market.resolve(spec,self.market);b=fin.simulate(anchor,path);c=fin.simulate(policy,path);self.count['simulations']+=2;self.count['simulated_days']+=2*len(path);base_rows.append(b);candidate_rows.append(c)
            pairs.append({'spec':spec,'anchor_metrics':fin.aggregate([b]),'candidate_metrics':fin.aggregate([c])})
        base=fin.aggregate(base_rows);m=fin.aggregate(candidate_rows);delta=m['quality']-base['quality'];goal_delta=self._goal_delta(case['goal'],base,m)
        safety=bool(m['liquidations']==0 and m['spot_min']>=self.a.min_retained-1e-9)
        verdict='support' if safety and (goal_delta>1e-5 or __import__('r108_logistikos').improves(m,base)) and goal_delta>=-1e-8 and __import__('r108_logistikos').qualifies_tradeoff(m,base) else 'counterexample' if not safety or (__import__('r108_logistikos').dominated(m,base) and goal_delta<=1e-8) else 'inconclusive'
        # Comparisons are verified programmatically, never an arbitrary LLM vote.
        r={'reviewer':s.id,'generation':s.gen,'tick':w.tick,'slot':len(case['reviews']),'specs':specs,'pairs':pairs,'candidate_hash':h,'anchor_hash':fin.digest(anchor),'metrics':m,'comparator':base,'delta_quality':delta,'goal_delta':goal_delta,'safe_in_sample':safety,'verdict':verdict,'context':self.context,'wire_sha256':hashlib.sha256(packet).hexdigest(),'wire_bytes':len(packet)}
        r['evidence_hash']=fin.digest(r);case['reviews'].append(r);self.count['review_tests']+=1;self.count['review_simulations']+=PAIR_COST;self.count['review_verdict_'+verdict]+=1;self.review_tick_spent+=PAIR_COST
        self.registry.event('peer_review_evidence',scope=case['scope'],tick=w.tick,case_id=case['id'],review=r);self._fact(s,'peer_review',{'case_id':case['id'],'evidence_hash':r['evidence_hash'],'verdict':verdict});self.note(w,s,'peer_review_evidence',review_id=case['id'],node=case['node'],verdict=verdict,delta_quality=delta,evidence_hash=r['evidence_hash']);s.fin_last={'kind':'peer_review','review_id':case['id'],'node':case['node'],'verdict':verdict,'delta_quality':delta,'evidence_hash':r['evidence_hash']}
        if len(case['reviews'])==2:
            a,b=(x['verdict'] for x in case['reviews'])
            if a==b=='support':
                case['status']='supported_pending_full_test' if case['type']=='screen' else 'conflicting_prior_failure';self.count['review_pair_support']+=1
            elif a==b=='counterexample':case['status']='refuted_in_review_sample';self.count['review_pair_refuted']+=1
            else:case['status']='inconclusive_review';self.count['review_pair_inconclusive']+=1
            self.count['review_pairs_closed']+=1;self.registry.event('peer_review_decision',scope=case['scope'],tick=w.tick,case_id=case['id'],status=case['status'],reviewers=[x['reviewer'] for x in case['reviews']],evidence=[x['evidence_hash'] for x in case['reviews']]);self.note(w,s,'peer_review_decision',review_id=case['id'],node=case['node'],status=case['status'])
            if a==b and a in ('support','counterexample'):
                for item in case['reviews']:
                    who=w.ants.get(item['reviewer'])
                    # Agreement is operational evidence of completing a review, not expertise.
                    # For a previously fully evaluated candidate, identify a NEW safety failure
                    # in the additional stress trajectory, rather than merely repeating prior failure.
                    if who is not None and a=='counterexample' and case['type']=='qualification':
                        prior=case['prior_failure']['metrics'];new=item['pairs'][-1]['candidate_metrics']
                        novel_risk=(new['liquidations']>0 and prior['liquidations']==0) or (new['spot_min']<self.a.min_retained-1e-9 and prior['spot_min']>=self.a.min_retained-1e-9)
                        if novel_risk:
                            w.synergy.evidence(who,'audit','new_review_risk:'+case['semantic'])
                    if who is not None and w.mode!='no_merit':
                        paid=w.reward_review(who,case,item);case['rewards'].append({'reviewer':who.id,'evidence_hash':item['evidence_hash'],'credits':paid})
            return .012 if a==b and a!='inconclusive' else .003
        return .003

    def review_summary(self):
        states=C.Counter(x['status'] for x in self.review_cases.values())
        return {'version':VERSION,'states':dict(states),'cases':len(self.review_cases),'pending':sum(states[k] for k in ('pending','pending_private_or_disabled','supported_pending_full_test')),'pairs_closed':self.count['review_pairs_closed'],'support':self.count['review_pair_support'],'refuted_sample':self.count['review_pair_refuted'],'inconclusive':self.count['review_pair_inconclusive'],'promoted':self.count['review_promoted_full'],'simulations':self.count['review_simulations']}


def audit_reviews(folder,report):
    """Reconstruct review decisions and treasury from the Oracle hash chain."""
    import sqlite3
    f=report['finance'];cases={};rewards={};nodes=f['nodes'];pool=report['review_credits'];retention=pool['min_retained'];reserved=set()
    if f.get('blind'):reserved={fin.digest(s) for s in f['blind']['revealed_specs']}
    with closing(sqlite3.connect(folder/'acre_chain.sqlite')) as db:
        for raw, in db.execute('SELECT event FROM chain ORDER BY seq'):
            e=json.loads(raw);k=e['kind']
            if k=='peer_review_open':
                c=e['case'];i=c['id'];assert i not in cases and c['scope']==e['scope'] and c['context']==e['context'] and c['anchor'] in nodes and not c['reviews'] and not c['rewards'],'review open';cases[i]=c
            elif k=='peer_review_evidence':
                c=cases[e['case_id']];v=e['review'];r=v['reviewer'];assert c['status']=='pending' and r not in c['excluded_reviewers'] and r not in [x['reviewer'] for x in c['reviews']] and v['slot']==len(c['reviews'])<2,'reviewer independence'
                assert v['context']==c['context']==e['context'] and e['scope']==c['scope'] and v['candidate_hash']==fin.digest(c['policy']) and v['anchor_hash']==fin.digest(nodes[c['anchor']]['policy']),'review artifact identity'
                assert v['evidence_hash']==fin.digest({k:x for k,x in v.items() if k!='evidence_hash'}),'review evidence hash'
                assert len(v['specs'])==2 and len(v['pairs'])==2 and all(fin.digest(x) not in reserved for x in v['specs']) and [x['spec'] for x in v['pairs']]==v['specs'],'review scenario scope'
                b,m=v['comparator'],v['metrics'];delta=m['quality']-b['quality'];metric={'liquidations':'liquidations','drawdown':'drawdown_worst','funding':'funding_mean','return':'return_mean','spot':'spot_min'}[c['goal']];g=(-1 if c['goal'] in ('liquidations','drawdown') else 1)*(m[metric]-b[metric]);safe=m['liquidations']==0 and m['spot_min']>=retention-1e-9
                verdict='support' if safe and (g>1e-5 or __import__('r108_logistikos').improves(m,b)) and g>=-1e-8 and __import__('r108_logistikos').qualifies_tradeoff(m,b) else 'counterexample' if not safe or (__import__('r108_logistikos').dominated(m,b) and g<=1e-8) else 'inconclusive'
                assert abs(delta-v['delta_quality'])<1e-9 and abs(g-v['goal_delta'])<1e-9 and safe==v['safe_in_sample'] and verdict==v['verdict'],'review verdict math'
                packet=native.pack_policy('teach','R'+c['id'][:32],c['policy'],True);assert v['wire_sha256']==hashlib.sha256(packet).hexdigest() and v['wire_bytes']==len(packet),'review native wire'
                c['reviews'].append(v)
            elif k=='peer_review_decision':
                c=cases[e['case_id']];assert c['status']=='pending' and len(c['reviews'])==2,'premature decision';a,b=(v['verdict'] for v in c['reviews']);expected=('supported_pending_full_test' if c['type']=='screen' else 'conflicting_prior_failure') if a==b=='support' else 'refuted_in_review_sample' if a==b=='counterexample' else 'inconclusive_review';assert expected==e['status'] and e['reviewers']==[v['reviewer'] for v in c['reviews']] and e['evidence']==[v['evidence_hash'] for v in c['reviews']],'review decision';c['status']=expected
            elif k=='peer_review_reward':
                c=cases[e['case_id']];key=(c['id'],e['reviewer']);assert key not in rewards and len(c['reviews'])==2 and all(v['verdict']==e['verdict'] for v in c['reviews']) and e['verdict'] in ('support','counterexample') and any(v['reviewer']==e['reviewer'] and v['evidence_hash']==e['evidence_hash'] for v in c['reviews']) and 0<=e['credits']<=pool['credit_reward'],'review reward';rewards[key]=e['credits'];c['rewards'].append({'reviewer':e['reviewer'],'evidence_hash':e['evidence_hash'],'credits':e['credits']})
            elif k=='peer_review_promoted':
                c=cases[e['case_id']];assert c['status']=='supported_pending_full_test' and e['node'] in nodes and fin.digest(nodes[e['node']]['policy'])==fin.digest(c['policy']),'review promotion';c['status']='fully_evaluated';c['promotion_node']=e['node']
    assert cases=={x['id']:x for x in f['peer_review_cases']},'review projection'
    assert sum(len(c['reviews']) for c in cases.values())*PAIR_COST==f['stats'].get('review_simulations',0),'review simulation count'
    current=pool['pool_initial'];seen=set();impact={}
    with (folder/'runtime_events.jsonl').open() as fh:
        for line in fh:
            row=json.loads(line);e=row['payload']
            if row['event']=='scientific_reward':
                assert abs(e['pool_before']-current)<1e-8 and abs(e['pool_after']-current+e['credit'])<1e-8;current=e['pool_after']
                if e['source']=='finance_peer_review_verified':impact[e['id'],e['ref']]=e
            if row['event']=='peer_review_reward':
                key=(e['case_id'],e['id']);v=impact.pop((e['id'],e['case_id']+':'+e['evidence_hash']));assert key not in seen and key in rewards and rewards[key]==e['amount']==v['credit'] and abs(e['pool_before']-v['pool_before'])<1e-8 and abs(e['pool_after']-v['pool_after'])<1e-8;seen.add(key)
    assert not impact and seen==set(rewards) and abs(current-pool['pool_remaining'])<1e-8,'review reward projection'
    return {'valid':True,'cases':len(cases),'reviews':sum(len(c['reviews']) for c in cases.values()),'pairs':sum(len(c['reviews'])==2 for c in cases.values()),'rewards':len(rewards),'credits_awarded':sum(rewards.values()),'note':'Recorded evidence and shared treasury verified; simulations not replayed by this audit.'}
