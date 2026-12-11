"""R10 experimental research partner and idea archive. Only development evidence.
The existing AGORA market decides dispatch. No extra calls, no central policy controller.
"""
from __future__ import annotations
import collections as C,copy,json,math
from pathlib import Path
import acre_st039_finance_r2 as fin
import acre_st039_oracle as oracle

METRICS=('return_mean','drawdown_worst','es95_daily_mean','costs_mean','spot_min','liquidations','upside_capture','quality','coverage_mean','put_mean','put_proxy_days')

def metrics(node):return {k:node['train'][k] for k in METRICS if k in node['train']}

def descriptor(m):
    # Behavioral bins, not cosmetic syntax. Separate viable and failed designs.
    return (min(4,max(0,int(4*m['coverage_mean']))),min(4,max(0,int(4*m['put_mean']))),min(4,max(0,int(5*m['drawdown_worst']))),int(m['liquidations']>0),int(m['spot_min']<1-1e-8))

class Discovery:
    def __init__(self,w):
        self.w=w;self.sessions={};self.sent={};self.count=C.Counter();self.ideas={};self.niches={};self.log=(w.folder/'r10_ideas.jsonl').open('x',encoding='utf8');self.head='0'*64;self.seq=0;self.closed=False
    def logidea(self,row):
        r={'seq':self.seq+1,'previous':self.head,'body':row};r['hash']=fin.digest(r);self.head=r['hash'];self.seq+=1;self.log.write(fin.canonical(r)+'\n');return r['hash']
    def record(self,s,p,parents,origin,hypothesis,node=None,screened=False):
        l=self.w.finlab;sem=oracle.identity(p)[1];scope=l.scope_for(s);key=fin.digest([scope,sem]);previous=self.ideas.get(key)
        if node is not None and node in l.nodes and l.nodes[node]['author']:
            n=l.nodes[node];state='measured_development';m=metrics(n);ref=n['id'];original=n.get('originator') or {'author':n['author'],'tick':n['tick']};author=original['author'];parents=n['parents']
        elif screened:
            n=l.screened.get((scope,sem));
            if n is None:return
            state='screened_not_verified';m={'triage_delta':n['score']};ref=None;author=n['original']['author']
        else:return
        if previous and previous['state']==state:return
        row={'idea':key,'scope':scope,'semantic':sem,'author':author,'observer':s.id,'tick':self.w.tick,'state':state,'node':ref,'parents':list(parents),'origin':origin,'hypothesis':str(hypothesis)[:900],'metrics':m,'policy':fin.normalize(p)}
        row['evidence_hash']=self.logidea(row.copy());self.ideas[key]=row;self.count[state]+=1
        if state=='measured_development':
            d=(scope,*descriptor(m));old=self.niches.get(d)
            if old is None or m['quality']>self.ideas[old]['metrics']['quality']:
                self.niches[d]=key;self.count['niche_updates']+=1
        # No automatic fact, reward or claim of novelty. Access is scoped.
    def publish_summary(self):
        return {'idea_count':len(self.ideas),'niches':len(self.niches),'states':dict(C.Counter(r['state'] for r in self.ideas.values())),'archive_head':self.head,'archive_events':self.seq,'sessions':len(self.sessions),'counts':dict(self.count)}
    def can_use(self,s,row):
        return row['scope']==self.w.finlab.scope_for(s) and (row['author']==s.id or self.w.finlab.shared)
    def alternatives(self,s,anchor):
        # Independent agent chooses among measured alternatives from diverse bins.
        l=self.w.finlab;pool=[self.ideas[k] for k in self.niches.values() if self.can_use(s,self.ideas[k]) and self.ideas[k]['node']!=anchor and self.ideas[k]['node'] in s.fin_known]
        return sorted(pool,key=lambda r:r['idea'])
    def choose_peer(self,s,anchor):
        pool=self.alternatives(s,anchor)
        if not pool:return None
        if getattr(self.w,'logos',None):return self.w.logos.donor(s,[r['node'] for r in pool],anchor)
        m=lmetrics=self.w.finlab.nodes[anchor]['train'];d=descriptor(m)
        # Explore dissimilar behavioral niches, with a small sample to avoid central ranking.
        choices=s.r.sample(pool,min(6,len(pool)));r=max(choices,key=lambda r:sum(a!=b for a,b in zip(d,descriptor(r['metrics']))))
        return r['node']
    def session_limit(self):
        a=getattr(self.w,'a',None)
        return a.api_calls if getattr(a,'olympus_arm',None) else 3
    def _session_id(self,node,scope):return fin.digest(['r10-review',scope,node['semantic_hash'],self.w.finlab.context])[:24]
    def _evidence(self,session):
        w=self.w;l=w.finlab;out=[]
        refs={r['ref'] for r in session['dispatches']}
        for t in w.episteme.traces if w.episteme else []:
            if t['ref'] not in refs:continue
            cc=[]
            for c in t['components'][:8]:
                e={k:c[k] for k in ('index','kind','status','evidence_status','error','checks','node','simulations','teacher_examples_added','method_verified_development') if k in c}
                # Preserve actual proposal/idea and unresolved text, with explicit uncertainty.
                e['proposed_artifact_excerpt']=fin.canonical(c.get('source'))[:600];nid=c.get('node')
                if nid in l.nodes:e['observed_development']=metrics(l.nodes[nid]);e['measured_policy']=l.nodes[nid]['policy']
                cc.append(e)
            ch=[{k:v[k] for k in ('node','spec','quality','reference','liquidations','deficit','counterexample') if k in v} for v in l.challenges.values() if v.get('question_ref')==t['ref']][:4]
            out.append({'ref':t['ref'],'raw_sha256':t['raw_sha256'],'components':cc,'observed_challenges':ch})
        return out[-2:]
    @staticmethod
    def _new_observation(session,evidence):
        last=session['dispatches'][-1]
        repaired=bool(session.get('r104') and last.get('valid') is False and sum(d.get('valid') is False for d in session['dispatches'])<2)
        return bool(repaired or last.get('new_full_evaluation') or last.get('challenge_executed') or any(t['ref']==last['ref'] and any(c.get('simulations',0)>0 for c in t['components']) for t in evidence))
    def _available(self,s):
        l=self.w.finlab;scope=l.scope_for(s)
        for i in sorted(s.fin_known):
            n=l.nodes.get(i)
            if not n or not n.get('author') or l.scope_by_node.get(i)!=scope:continue
            sid=self._session_id(n,scope);ss=self.sessions.get(sid);active=ss['dispatches'] if ss else []
            if ss and len(active)>=self.session_limit():continue
            # Review real discoveries or measured failures, not only top score.
            if not (i in l.qualified or i in l.pareto or n.get('delta',0)>.002 or n['train']['liquidations'] or n.get('counterexample_repair') is not None):continue
            if active:
                if any(not a.get('completed') for a in active):continue
                evidence=self._evidence(ss)
                if not evidence or not self._new_observation(ss,evidence):continue
                # Follow-up only after an observed outcome, not repeated wording.
                ehash=fin.digest(evidence)
                if ehash==active[-1].get('prior_evidence'):continue
            else:ehash=None
            yield i,sid,len(active)+1,ehash
    def prepare_question(self,s,q):
        choices=list(self._available(s));l=self.w.finlab
        if not choices:return q
        # Locally selected by the requesting ant; bounded exploration across diverse anchors.
        def priority(x):
            i,_,round_,_=x;n=l.nodes[i]
            return (int(round_>1),int(i in l.qualified),int(i in l.pareto),abs(n.get('delta',0)),s.r.random())
        i,sid,round_,ehash=max(choices,key=priority);n=l.nodes[i]
        q=copy.deepcopy(q);q.update(node=i,policy=n['policy'],diagnostics=metrics(n),anchor_policy=n['policy'],counterexample=None)
        q['research']={'session':sid,'round':round_,'anchor':i,'prior_evidence':ehash,'scope':l.scope_for(s)}
        q['question']=('Revise esta descoberta da colônia. Identifique o mecanismo responsável pelos resultados, as falhas e uma alternativa materialmente distinta, com experimento falsificável.' if round_==1 else 'Continue a investigação anterior usando os resultados efetivamente observados. Corrija o mecanismo que falhou ou derive uma alternativa distinta. Não repita propostas já testadas.')
        q['expected_value']=max(float(q.get('expected_value',1)),2.5+float(round_>1));self.count['review_offers_prepared']+=1
        return q
    def question_key(self,q,original):
        return fin.digest(['r10',q['research']['session'],q['research']['round'],q['research']['prior_evidence']])[:24] if q.get('research') else original
    def offer_valid(self,q):
        r=q.get('research')
        if not r:return True
        ss=self.sessions.get(r['session']);ds=ss['dispatches'] if ss else []
        return len(ds)<self.session_limit() and r['round']==len(ds)+1 and (not ds or (all(d.get('completed') for d in ds) and r['prior_evidence']==fin.digest(self._evidence(ss)) and r['prior_evidence']!=ds[-1].get('prior_evidence') and self._new_observation(ss,self._evidence(ss))))
    def context(self,req):
        q=req['question'];r=q.get('research')
        if not r:return None
        l=self.w.finlab;n=l.nodes[r['anchor']];ss=self.sessions.get(r['session'],{'dispatches':[]});ref=l.nodes[l.reference]
        return {'session':r,'discovery':{'id':n['id'],'author':n['author'],'parents':n['parents'],'hypothesis':n['hypothesis'],'policy':n['policy'],'observed_development':metrics(n)},'comparison':{'id':ref['id'],'policy':ref['policy'],'observed_development':metrics(ref)},'previous_outcomes':self._evidence(ss),'scope':'development only; measured outcomes are data, suggestions remain hypotheses; no reserved outcomes'}
    def on_sent(self,req):
        r=req['question'].get('research')
        if not r:return
        assert self.offer_valid(req['question']),'stale review dispatch'
        sid=r['session'];ss=self.sessions.setdefault(sid,{'id':sid,'anchor':r['anchor'],'scope':r['scope'],'dispatches':[],'r104':bool(getattr(self.w,'r104',None))});assert len(ss['dispatches'])<self.session_limit()
        d={'ref':req['ref'],'round':r['round'],'requester':req['id'],'tick':self.w.tick,'prior_evidence':r['prior_evidence'],'completed':False};ss['dispatches'].append(d);self.sent[req['ref']]=d;self.count['research_dispatches']+=1;self.w.event('r10_research_dispatch',**{k:v for k,v in d.items() if k!='tick'},session=sid,anchor=r['anchor'])
    def on_answer(self,req,record):
        d=self.sent.get(req['ref'])
        if d is None:return
        d.update(completed=True,valid=bool(record.get('valid')),node=record.get('node'),new_full_evaluation=bool(record.get('new_full_evaluation')),challenge_executed=bool(record.get('episteme_challenge_executed')),tokens=record.get('tokens'))
        self.count['research_answers']+=1;self.count['research_new_full_evaluations']+=int(d['new_full_evaluation']);self.count['research_challenges']+=int(d['challenge_executed']);self.w.event('r10_research_answer',**{k:v for k,v in d.items() if k!='tick'})
    def on_failure(self,req,reason):
        d=self.sent.get(req['ref'])
        if d and not d['completed']:d.update(completed=True,valid=False,error=reason);self.count['research_failed_transport']+=1
    def summary(self):return dict(self.publish_summary(),research_sessions=list(self.sessions.values()),limitations='Local voluntary selection, not proof of discovery quality. Existing R7 settlement metric unchanged; no reserve feedback.')
    def close(self):
        if not self.closed:self.log.flush();self.log.close();self.closed=True
        return self.summary()

def audit_ideas(path):
    prev='0'*64;n=0;latest={}
    with Path(path).open() as stream:
      for line in stream:
        r=json.loads(line);h=r.pop('hash');assert r['previous']==prev and r['seq']==n+1 and fin.digest(r)==h
        b=r['body'];assert oracle.identity(b['policy'])[1]==b['semantic'];assert b['state'] in ('screened_not_verified','measured_development');assert (b['node'] is not None)==(b['state']=='measured_development');assert b['idea']==fin.digest([b['scope'],b['semantic']]);latest[b['idea']]=b;prev=h;n+=1
    return {'passed':True,'events':n,'ideas':len(latest),'head':prev,'scope':'record integrity and policy identity, not scientific truth'}
