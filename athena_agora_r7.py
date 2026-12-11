"""ATHENA R7 candidate: shared integer-cent treasury and AGORA market.
Original PAIDEIA neural task policies are not finance policies. This adapter
uses the original market and tax functions, and native ATHENA evidence receipts.
"""
from __future__ import annotations
import collections as C, json, math, time, hashlib, copy
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
from statistics import median
from types import SimpleNamespace
from pathlib import Path
from economia.market import Market, split, clip, gini
from economia.fiscal_v3 import tax_amount, FUNDS
from athena_core import Cost
from acre_st039_finance_r2 import digest, canonical
import acre_st039_memory_r4 as mem


def floorc(v): return max(0,int((Decimal(str(v))*100).to_integral_value(rounding=ROUND_FLOOR)))
def ceilc(v): return max(0,int((Decimal(str(v))*100).to_integral_value(rounding=ROUND_CEILING)))
def ac(i): return 'a:'+str(i)
def esc(i): return 'esc:'+str(i)
def fund(f): return 'fund:'+f

class Book:
    """One finite monetary stock. Audit replays all monetary operations exactly."""
    def __init__(self,n,arm='D',path=None):
        assert n>0 and arm in ('A','B','C','D','E')
        self.n=n;self.arm=arm;self.initial=10000*n+10000*n//3;self.accounts={'treasury':self.initial,'tax_buffer':0,**{fund(f):0 for f in FUNDS}};self.live=set();self.income=C.Counter();self.cost=C.Counter();self.loss=C.Counter();self.tax=C.Counter();self.rewards=C.Counter();self.paid=C.Counter();self.wins=C.Counter();self.base=Fraction(10000);self.period=0;self.minute=-1;self.ordinary=0;self.extra=0;self.seq=0;self.head='0'*64;self.last=None;self.stream=Path(path).open('x',encoding='utf-8') if path else None
        self.requests=C.Counter();self.idle_paid=C.Counter();self.operating=C.Counter();self.circulated=C.Counter();self.discounted=0;self.log_seconds=0.;self.state_hash_seconds=0.;self.log('init',dict(n=n,arm=arm))
    def state(self):
        r=dict(accounts=dict(self.accounts),live=sorted(self.live),income=dict(self.income),cost=dict(self.cost),loss=dict(self.loss),tax=dict(self.tax),rewards=dict(self.rewards),paid=dict(self.paid),wins=dict(self.wins),base=[self.base.numerator,self.base.denominator],period=self.period,minute=self.minute,ordinary=self.ordinary,extra=self.extra,initial=self.initial)
        if self.arm=='E':r.update(requests=dict(self.requests),idle_paid=dict(self.idle_paid),operating=dict(self.operating),circulated=dict(self.circulated),discounted=self.discounted)
        return r
    def check(self):
        assert all(type(v)==int and v>=0 for v in self.accounts.values()) and sum(self.accounts.values())==self.initial and self.accounts['tax_buffer']==0,'conservação inteira'
        assert all(self.accounts[ac(i)]>=0 and esc(i) in self.accounts for i in self.live)
        assert all(self.accounts[k]==0 for k in self.accounts if k.startswith(('a:','esc:')) and int(k.split(':')[1]) not in self.live)
    def log(self,kind,args,result=None):
        t=time.monotonic();self.check();st=time.monotonic();state_hash=digest(self.state());self.state_hash_seconds+=time.monotonic()-st;r=dict(seq=self.seq+1,prev=self.head,kind=kind,args=args,result=result,state_sha256=state_hash);r['hash']=digest(r);self.seq+=1;self.head=r['hash'];self.last=r
        if self.stream:self.stream.write(canonical(r)+'\n')
        self.log_seconds+=time.monotonic()-t;return result
    def move(self,a,b,n):
        assert type(n)==int and n>=0 and a!=b and self.accounts[a]>=n
        self.accounts[a]-=n;self.accounts[b]=self.accounts.get(b,0)+n
    def balance(self,i):return self.accounts[ac(i)]
    def escrow(self,i):return self.accounts.get(esc(i),0)
    def liquidity(self):return sum(self.balance(i) for i in self.live)/self.initial
    def birth(self,i,founder):
        assert i>0 and ac(i) not in self.accounts and (not founder or i<=self.n)
        self.accounts[ac(i)]=self.accounts[esc(i)]=0;self.live.add(i)
        target=2000
        if self.arm=='E' and not founder:
            previous=[self.balance(x) for x in self.live if x!=i];target=max(2000,min(10000,3*self.initial//(4*len(self.live)),int(median(previous)) if previous else 10000))
        n=10000 if founder else min(target,self.accounts[fund('birth')]+self.accounts['treasury']);part=0 if founder else min(n,self.accounts[fund('birth')]);self.move(fund('birth'),ac(i),part);self.move('treasury',ac(i),n-part)
        return self.log('birth',dict(i=i,founder=founder),n)
    def debit(self,i,n):
        assert i in self.live and 0<=n<=self.balance(i);paid=n
        if self.arm=='E':
            # Monetary fee is not the physical work budget. Protect five energies.
            factor=min(Fraction(1),max(Fraction(3,20),Fraction(4*sum(self.balance(x) for x in self.live),3*self.initial)))
            paid=min(n,max(0,self.balance(i)-500),int(n*factor));self.discounted+=n-paid
        self.move(ac(i),'treasury',paid);self.cost[i]+=paid;return self.log('debit',dict(i=i,n=n),paid)
    def transfer(self,i,j,n):
        assert i in self.live and j in self.live;self.move(ac(i),ac(j),n);self.cost[i]+=n;self.income[j]+=n;return self.log('transfer',dict(i=i,j=j,n=n),n)
    def accrue(self,i,n):
        assert self.arm=='E' and i in self.live and type(n)==int and n>=0
        self.requests[i]+=n;return self.log('accrue',dict(i=i,n=n),n)
    def recirculate(self):
        # Deterministic capped release: operating capital is not merit/income.
        deficit=max(0,3*self.initial//4-sum(self.balance(i) for i in self.live))
        cap=min(deficit,self.accounts['treasury']//20)
        needs={i:max(0,500-self.balance(i)) for i in sorted(self.live)}
        total=sum(needs.values());alloc={}
        if total and cap:
            vals=split(min(total,cap),list(needs.values()))
            for i,n in zip(needs,vals):
                if n:self.move('treasury',ac(i),n);self.operating[i]+=n;alloc[i]=n
        deficit=max(0,3*self.initial//4-sum(self.balance(i) for i in self.live))
        # Only unique, evidence-keyed scientific award requests count. No payment for arbitrary activity.
        claims={i:min(8*self.requests[i],max(0,20000-self.balance(i))) for i in sorted(self.live) if self.requests[i]>0}
        available=min(deficit,sum(claims.values()),self.accounts['treasury']//5+self.accounts[fund('research')]);bonus={}
        if available and sum(claims.values()):
            vals=split(available,list(claims.values()))
            for i,n in zip(claims,vals):
                if n:
                    a=min(n,self.accounts[fund('research')]);self.move(fund('research'),ac(i),a);self.move('treasury',ac(i),n-a);self.income[i]+=n;self.rewards[i]+=n;self.circulated[i]+=n;bonus[i]=n
        self.requests.clear();return {'operating':alloc,'merit':bonus}
    def begin_minute(self,k):
        assert k>self.minute;self.minute=k;released=self.recirculate() if self.arm=='E' else None;treasury=self.accounts['treasury'];liquid=self.liquidity();gap=max(0.,.75-liquid);self.ordinary=round(.02*treasury*clip(1+2*(.75-liquid),.25,2));self.extra=round(.08*treasury*min(1.,gap/.25)) if self.arm in ('C','D','E') else 0
        return self.log('begin_minute',dict(k=k),[self.ordinary,self.extra,released] if self.arm=='E' else [self.ordinary,self.extra])
    def reward_plan(self,i,requested,emergency=False):
        assert i in self.live and requested>=0;available=self.accounts['treasury'];original=min(requested,self.ordinary,available);extra=min(requested-original,self.extra,available-original,max(0,3*self.initial//4-sum(self.balance(x) for x in self.live)-original));plan={'treasury':original+extra};remaining=requested-original-extra
        for f in ('research','access','emergency'):
            eligible=f=='research' or self.balance(i)<self.base and (f=='access' or emergency)
            part=min(remaining,self.accounts[fund(f)]) if eligible else 0;plan[fund(f)]=part;remaining-=part
        return plan,original,extra
    def reward(self,i,requested,emergency=False):
        plan,original,extra=self.reward_plan(i,requested,emergency);self.ordinary-=original;self.extra-=extra
        for source,n in plan.items():self.move(source,ac(i),n)
        amount=sum(plan.values());self.income[i]+=amount;self.rewards[i]+=amount
        return self.log('reward',dict(i=i,requested=requested,emergency=emergency),dict(amount=amount,plan=plan))
    def lock(self,parts):
        assert all(self.escrow(i)==0 for i in self.live) and parts
        for i,n in parts:
            assert i in self.live and 0<n<=self.balance(i)//4;self.move(ac(i),esc(i),n)
        return self.log('lock',dict(parts=parts),sum(n for i,n in parts))
    def settle(self,failed):
        parts=[(i,self.escrow(i)) for i in sorted(self.live) if self.escrow(i)]
        assert parts
        for i,n in parts:
            self.move(esc(i),ac(i) if failed else 'treasury',n)
            if not failed:self.cost[i]+=n;self.paid[i]+=n;self.wins[i]+=1
        return self.log('settle',dict(failed=failed),parts)
    def _tax(self,i):
        r,c,l=self.income[i],self.cost[i],self.loss[i];net=r-c;gain=max(0,net-l);self.loss[i]=max(0,l-net);due=tax_amount(gain,self.base) if self.arm in ('B','D','E') else 0;charged=min(due,self.balance(i));self.tax[i]+=charged
        if charged:self.move(ac(i),'tax_buffer',charged)
        self.income[i]=self.cost[i]=0
        return dict(agent=i,rewards=r,costs=c,prior_loss=l,gain=gain,loss=self.loss[i],due=due,charged=charged,uncollected=due-charged)
    def distribute_tax(self):
        n=self.accounts['tax_buffer']
        for f,x in zip(FUNDS,split(n,[40,30,20,10])):self.move('tax_buffer',fund(f),x)
    def idle(self,i):
        # Marginal charge on surplus remaining after eligible recorded spending; fixed minimum scale.
        ref=max(Fraction(2000),self.base);surplus=Fraction(max(0,self.balance(i)-500-self.cost[i]));tax=Fraction(0);lo=Fraction(0)
        for hi,rate in ((ref,Fraction(1,400)),(2*ref,Fraction(1,200)),(5*ref,Fraction(1,100)),(max(5*ref,surplus),Fraction(1,50))):
            tax+=max(Fraction(0),min(surplus,hi)-lo)*rate;lo=hi
        n=min(int(tax),max(0,self.balance(i)-500));self.move(ac(i),fund('research'),n);self.idle_paid[i]+=n;return {'agent':i,'surplus':int(surplus),'charged':n}
    def close_period(self,scheduled,effective):
        assert not any(self.escrow(i) for i in self.live);base=self.base;idle=[self.idle(i) for i in sorted(self.live)] if self.arm=='E' else None;entries=[self._tax(i) for i in sorted(self.live)];self.distribute_tax();self.base=Fraction(median([self.balance(i) for i in self.live])) if self.live else Fraction(0);self.period+=1
        out=dict(period=self.period,base=[base.numerator,base.denominator],entries=entries,collected=sum(x['charged'] for x in entries))
        if idle is not None:out.update(idle=idle,idle_collected=sum(x['charged'] for x in idle))
        return self.log('close_period',dict(scheduled=scheduled,effective=effective),out)
    def retire(self,i):
        assert i in self.live and not self.escrow(i);tax=self._tax(i);self.distribute_tax();n=self.balance(i);self.move(ac(i),'treasury',n);self.live.remove(i);return self.log('retire',dict(i=i),dict(returned=n,tax=tax))
    def flush(self):
        if self.stream:self.stream.flush()
    def close(self):
        if self.stream and not self.stream.closed:self.stream.close()


def audit_book(path,expected=None):
    b=None
    with Path(path).open(encoding='utf-8') as f:
        for line in f:
            r=json.loads(line);k=r['kind'];a=r['args']
            if k=='init':assert b is None;b=Book(**a)
            else:
                assert b is not None and k in ('birth','debit','transfer','begin_minute','reward','lock','settle','close_period','retire','accrue');getattr(b,k)(**a)
            assert canonical(json.loads(canonical(b.last)))==canonical(r),'ledger replay '+str(r['seq'])
    assert b is not None
    if expected:assert b.head==expected['head'] and b.seq==expected['events'] and digest(b.state())==expected['state_sha256']
    return {'passed':True,'events':b.seq,'head':b.head,'total_cents':b.initial,'state_sha256':digest(b.state()),'final':b.state()}

class AgoraFull:
    def __init__(self,w):
        self.w=w;self.clock=time.monotonic;self.start=self.clock();self.book=Book(w.a.population,w.a.agora_arm,w.folder/'r7_ledger.jsonl');self.market=Market(w.a.population,'clearing_adaptativo');self.learn={};self.used=C.Counter();self.offers={};self.auction=None;self.rounds=[];self.last_send=-1e9;self.last_slot=-1;self.minute=-1;self.next_fiscal=300.;self.tax_periods=[];self.demand=0;self.history=[];self.activity=C.defaultdict(lambda:C.deque(maxlen=128));self.activity_seq=0;self.agent_scene_seq=C.Counter();self.stream=(w.folder/'r7_activity.jsonl').open('x',encoding='utf-8');self.stats=C.Counter();self.proofs=set();self.public=[];self.public_seen=set();self.public_methods=[];self.method_seen=set();self.public_facts=[];self.fact_seen=set();self.push_cursor=C.defaultdict(lambda:[0,0,0]);self.monetary_start=False;self.finalized=False;self.inflight=None;self.last_chart=-1;self.closing=False
    def elapsed(self):return max(0.,self.clock()-self.start)
    def cap(self,t=None):
        t=self.elapsed() if t is None else t
        if self.closing:return 0
        if self.w.a.mock_api:return 4
        if t>=self.w.a.minutes*60*(1-self.w.a.evaluation_reserve):return 0
        return min(4,self.w.a.rpm)
    def project(self,s):
        before=s._credits;after=self.book.balance(s.id)/100;delta=after-before
        if delta:self.w.event('credit_change',id=s.id,before=before,after=after,delta=delta);self.w.debits-=delta;s._credits=after
    def birth(self,s):
        self.book.birth(s.id,not s.parents);s._credits=self.book.balance(s.id)/100
    def debit(self,s,value):
        # Positive credit is possible only through explicit book transfer.
        assert value<=s._credits+1e-9,'unfunded credit mutation'
        # Difference of decimal text, with epsilon for binary noise on exact cents.
        d=Decimal(str(s._credits))-Decimal(str(value));n=max(0,int((d*100-Decimal('0.00000001')).to_integral_value(rounding=ROUND_CEILING)));n=min(n,self.book.balance(s.id))
        if n:self.book.debit(s.id,n);self.project(s)
    def reward_plan(self,s,c):
        # R6 evidence cap is retained; V3 cash release and fiscal eligibility limit it further.
        if self.book.minute<0:self.book.begin_minute(0)
        if self.book.arm=='E' and c>0:self.book.accrue(s.id,ceilc(c))
        p,_,_=self.book.reward_plan(s.id,floorc(c),False);return sum(p.values())/100
    def reward(self,s,c):
        p=self.book.reward(s.id,floorc(c),False);self.project(s)
        if any(n for k,n in p['plan'].items() if k.startswith('fund:')):self.scene(s.id,'funding',amount=p['amount'],plan=p['plan'])
        return p['amount']/100
    def transfer(self,o,s,amount):
        n=floorc(amount);self.book.transfer(o.id,s.id,n);self.project(o);self.project(s);return n/100
    def retire(self,s):
        # Tax/return is an account closure, not a negative credit event for already retired ID.
        self.book.retire(s.id);self.offers.pop(s.id,None)
    def tick(self):
        w=self.w;t=self.elapsed();m=int(t//60)
        if not self.monetary_start:self.start=self.clock();t=0.;m=0;self.monetary_start=True
        if m>self.minute:
            self.sync_market()
            if self.minute>=0:self.market.update(self.demand,min(3,self.cap(max(0,t-60))))
            self.demand=0;self.used.clear();self.minute=m
            if self.book.minute<m:
                self.book.begin_minute(m)
                for s in w.ants.values():self.project(s)
        while t>=self.next_fiscal and self.inflight is None:self.close_tax(self.next_fiscal,t);self.next_fiscal+=300
        self.prune();self.push()
    def close_tax(self,scheduled,t):
        r=self.book.close_period(scheduled,t);self.tax_periods.append(r)
        for s in self.w.ants.values():
            self.project(s)
            if any(e['agent']==s.id and e['charged'] for e in r['entries']+r.get('idle',[])):self.scene(s.id,'tax',period=r['period'])
        self.w.event('r7_fiscal_close',period=r['period'],collected=r['collected'],scheduled=scheduled,effective=t,ledger_head=self.book.head)
    def finalize(self):
        if self.finalized:return
        assert self.inflight is None
        t=self.elapsed();self.close_tax(min(self.next_fiscal,t),t);self.book.check();self.book.flush();self.stream.flush();self.finalized=True
    def check_projection(self):
        self.book.check();assert set(self.w.ants)==self.book.live and all(abs(s.credits-self.book.balance(i)/100)<1e-9 for i,s in self.w.ants.items())
    def scene(self,i,action,**detail):
        if type(i)!=int or i<=0:return
        self.activity_seq+=1;self.agent_scene_seq[i]+=1;r={'seq':self.activity_seq,'agent_seq':self.agent_scene_seq[i],'id':i,'tick':self.w.tick,'elapsed':round(self.elapsed(),3),'action':action,**detail};self.activity[i].append(r);self.stream.write(canonical(r)+'\n')
    def event(self,k,p):
        # Only actual operations, not generic project endings. Store every scene event.
        i=p.get('id');a=None
        if k=='turn' and p.get('completed'):a=p.get('action')
        elif k=='fin_activity':return # turn carries the actual action once
        elif k=='fin_api_answer':a='api_answer'
        elif k=='fin_bargain':return
        elif k=='metis_birth':a='neural_birth'
        elif k=='metis_quantitative':a='neural'
        elif k=='birth':a='birth'
        elif k=='fin_oracle_fetch' and p.get('reason')=='synapse_push':a='synapse'
        if a:self.scene(i,a,kind=self.w.ants[i].fin_last.get('kind') if a=='assist' and i in self.w.ants and isinstance(self.w.ants[i].fin_last,dict) else None)
        # Native proof receipts: development/replication only, never held-out as training.
        if k in ('fin_qualification','fin_challenge','hephaestus_trial','fin_replicate'):
            if k=='hephaestus_trial':good=bool(p.get('success'));i=p.get('author')
            elif k=='fin_qualification':good=bool(p.get('passed'))
            elif k=='fin_challenge':good=bool(p.get('counterexample'))
            else:good=bool(p.get('match'))
            if good:
                h=digest([k,p]);
                if h not in self.proofs:
                    self.proofs.add(h);self.stats['proof_receipts']+=1
                    body={'proof':h,'source_event':k,'source_seq':self.w.journal.seq,'author':i,'scope':'development','evidence':p}
                    self.w.event('r7_pok',**body);self.w.finlab.registry.event('r7_pok',tick=self.w.tick,**body)
                    self.public_facts.append(body)
        if k in ('fin_oracle_publish','fin_qualification','fin_replicate'):
            node=p.get('node');l=self.w.finlab
            if node and node in l.nodes and (node in l.qualified or node in l.peer_confirmed):
                if node not in self.public_seen:self.public_seen.add(node);self.public.append(node)
    def push(self):
        w=self.w;l=w.finlab
        if not l.shared:return
        import acre_st039_native as native
        for i in sorted(set(l.qualified)|set(l.peer_confirmed)):
            if i not in self.public_seen:self.public_seen.add(i);self.public.append(i)
        for domain,methods in w.workshop.shared.items():
            for k in methods:
                if k not in self.method_seen:self.method_seen.add(k);self.public_methods.append(k)
        for s in w.ants.values():
            pos=self.push_cursor[s.id];old=s.fin_active
            for i in self.public[pos[0]:]:
                if i in s.fin_brain:continue
                node=l.nodes[i];source=l.brain_source;l.brain_source='synapse_push';l.brain_tick=w.tick
                try:l.remember(s,i,node['train'])
                finally:l.brain_source=source;s.fin_active=old
                self.stats['push_refs']+=1;self.scene(s.id,'synapse',node=i,author=node['author']);w.event('r7_push_policy',id=s.id,node=i,author=node['author'],scope='development')
            for k in self.public_methods[pos[1]:]:
                if k in w.workshop.local[s.id]:continue
                m=w.workshop.methods[k]
                if m['scope']!='global' or not m['successes']:continue
                wire=native.wire([native.VERSION,native.ACTS['teach'],'hephaestus-method/1',k,m['program']]);assert native.unbind(wire)[3]==k
                # Local immutable reference distribution, not a paid instrument trial.
                w.workshop.local[s.id][k]=0.;w.workshop.count['method_acquisitions']+=1;w.workshop.event('acquisition',author=s.id,method=k,source=m['author'],wire=wire.hex(),scope='global',reason='synapse_push');l._fact(s,'method_received',{'id':k,'author':m['author'],'scope':'global'});self.stats['push_methods']+=1;self.scene(s.id,'synapse',method=k,author=m['author'])
            for body in self.public_facts[pos[2]:]:
                # Preserve provenance and contradiction, not automatic belief.
                l._fact(s,'r7_verified_evidence',{'proof':body['proof'],'source':body['source_event'],'author':body['author'],'scope':body['scope']});self.stats['push_facts']+=1
            pos[:]=[len(self.public),len(self.public_methods),len(self.public_facts)]
            assert s.fin_active==old
    def challenge_choice(self,s,choices):
        if getattr(self.w,'meduza',None):
            chosen=self.w.meduza.challenge(s,choices)
            if chosen is not None:return chosen
        return self.legacy_challenge_choice(s,choices)
    def legacy_challenge_choice(self,s,choices):
        """SOCRATES-inspired empirical information score in the finance domain.
        Uses only previously observed development results for known alternatives.
        No additional simulations or access to reserved data. Fallback exploration.
        """
        l=self.w.finlab;known={l.nodes[i]['semantic_hash'] for i in s.fin_brain if i in l.nodes};scope=l.scope_for(s);counts=C.defaultdict(list)
        for key,row in l.challenges.items():
            sc,sem,*spec=key
            if sc==scope and sem in known:counts[tuple(spec)].append(bool(row['counterexample']))
        scored=[]
        for spec in choices:
            vals=counts.get(spec,[]);n=len(vals)
            if n<2:continue
            q=(sum(vals)+1)/(n+2);h=-q*math.log2(q)-(1-q)*math.log2(1-q);scored.append((h*n/(n+2),spec,n,q))
        if not scored or s.r.random()<.2:
            self.stats['socrates_explore']+=1;return s.r.choice(choices)
        score=max(x[0] for x in scored);best=s.r.choice([x for x in scored if x[0]==score]);self.stats['socrates_information_choices']+=1;self.w.event('r7_information_choice',id=s.id,score=best[0],spec=list(best[1]),observations=best[2],posterior=best[3]);return best[1]
    def offer(self,s):
        w=self.w;q=s.fin_question
        reason=next((k for k,v in [('no_question',not q),('quota_or_inactive',not w.api_can_request()),('research_closed',self.cap()==0),('already_offered',s.id in self.offers)] if v),None)
        if reason:self.stats['offer_block_'+reason]+=1;return False
        if getattr(w,'discovery',None) and not w.discovery.offer_valid(q):s.fin_question=None;return False
        if q['key'] in w.finlab.question_cache:return None # original cached path
        if q['key'] in w.finlab.pending_keys:return False
        # Normalize native uncertainty signals; not PAIDEIA's fixed-bank entropy.
        p=s.fin_project;uncertainty=clip(.25+.12*min(5,s.fin_stagnation)+.12*bool(p.get('qualification_failed')),.1,1.);benefit=clip(float(q['expected_value'])/5,.1,1.);public=1. if w.finlab.shared else .5
        self.offers[s.id]={'id':s.id,'scope':q['key'],'question':copy.deepcopy(q),'at':self.elapsed(),'uncertainty':uncertainty,'benefit':benefit,'public_value':public,'domain':str(q.get('lens',s.fin_focus)),'need_hypothesis':not bool(p.get('solution'))};s.fin_question=None;s.ask_after=w.tick+20;self.scene(s.id,'auction_offer');w.event('r7_offer',id=s.id,scope=q['key'],uncertainty=uncertainty,benefit=benefit,public_value=public);return False
    def prune(self):
        for i,o in list(self.offers.items()):
            s=self.w.ants.get(i)
            if (getattr(self.w,'discovery',None) and not self.w.discovery.offer_valid(o['question'])) or not s or self.elapsed()-o['at']>45 or o['scope'] in self.w.finlab.question_cache or s.fin_project.get('id')!=o['question'].get('project',{}).get('id'):
                self.offers.pop(i,None);self.stats['expired_offers']+=1
    def sync_market(self):
        ids=sorted(self.book.live);self.ids=ids;self.market.wallet=SimpleNamespace(energy=[self.book.balance(i) for i in ids]);self.market.used=[self.used[i] for i in ids];self.market.wins=[self.book.wins[i] for i in ids];self.market.learn={(j,domain):v for j,i in enumerate(ids) for (ident,domain),v in self.learn.items() if ident==i};return ids
    def dispatch(self,now,allowed_calls):
        w=self.w;t=self.elapsed();cap=self.cap(t);slot=int(t//15)
        blockers=[('no_offers',not self.offers),('inflight',bool(self.inflight is not None or w.pending_jobs or w.ready or w.api_queue)),('inactive',not w.oracle_active),('fiscal',t>=self.next_fiscal),('research_closed',cap==0),('slot_or_rate',slot==self.last_slot or now-self.last_send<15.5 or len(w.api_times)>=w.a.rpm),('call_budget',w.api_attempts>=allowed_calls)]
        reason=next((k for k,v in blockers if v),None)
        if reason:self.stats['dispatch_block_'+reason]+=1;return
        self.prune();ids=self.sync_market();rows=[]
        for i,o in sorted(self.offers.items()):
            s=w.ants.get(i)
            if s and not s.pending and i in ids and self.book.balance(i)>0 and o['scope'] not in w.finlab.pending_keys:rows.append({k:o[k] for k in ('scope','uncertainty','benefit','public_value','domain','need_hypothesis')}|{'brain':ids.index(i)})
        raw=self.market.candidates(rows);self.demand=max(self.demand,sum(x['bid']>=self.market.price for x in raw));kind='reserve' if slot%4==3 else 'ordinary';remaining=1 if cap==1 else 4-slot%4;win,candidates,price,parts=self.market.select(rows,True,kind=='reserve',remaining)
        if not win:self.stats['dispatch_block_no_market_match']+=1;return
        rep=ids[win['representative']['brain']];s=w.ants[rep];o=self.offers[rep];q=o['question'];maxsim=len(w.finlab.paths)+3
        if w.budget.available.simulations<maxsim:self.stats['dispatch_block_simulation_budget']+=1;return
        from athena_sophia import TIERS
        available=[(j,z) for j,z in enumerate(TIERS) if getattr(self.w,"episteme",None) or s.turns_offered+s.life_spent+z[1]+1<s.career_limit]
        if not available:self.offers.pop(rep,None);return
        tier,(_,life,tokens)=max(available,key=lambda z:q['expected_value']*math.log2(1+z[1][2]/128)-.025*z[1][1]);p=[(i,v) for i,v in zip(ids,parts) if v];rid=f'{slot}:{len(self.rounds)+1}'
        if q.get('research'):tokens=max(tokens,4096)
        if getattr(w.a,'olympus_arm',None):tokens=w.a.prometheus_max_output
        bids=[{'scope':x['scope'],'bid':x['bid']/100,'members':[ids[y['brain']] for y in x['members']]} for x in candidates];commits=[]
        for r in rows:
            salt=digest([w.seed,rid,ids[r['brain']],'local-salt']);commits.append({'brain':ids[r['brain']],'body':r,'bid':self.market.bid(r),'salt':salt,'commit':digest([rid,r,self.market.bid(r),salt])})
        w.event('r7_commit',round=rid,commits=[{'brain':x['brain'],'commit':x['commit']} for x in commits]);w.event('r7_reveal',round=rid,reveals=commits)
        self.book.lock(p)
        for i,v in p:self.project(w.ants[i]);self.scene(i,'auction',round=rid)
        s.life_spent+=life;s.questions+=1;s.ask_after=w.tick+max(20,life+10);s.question=copy.deepcopy(q);s.fin_query_attempts[q['key']]+=1
        ref=w.event('oracle_question',id=rep,question=q,generation=s.gen);s.pending=ref;w.finlab.pending_keys.add(q['key']);s.fin_question=None;w.event('sophia_payment',id=rep,question_ref=ref,credits=price/100,life=life,level=tier+1,max_tokens=tokens,key=q['key'],coalition=p);w.stats['sophia_paid']+=1;w.stats['sophia_energy_paid']+=price/100;w.stats['sophia_life_paid']+=life
        reserve_job='r7-response:'+str(ref);assert w.budget.reserve(reserve_job,Cost(simulations=maxsim));req={'id':rep,'ref':ref,'question':q,'tick':w.tick,'credits':price/100,'life':life,'max_tokens':tokens,'key':q['key'],'level':tier+1,'paid':True,'queued_at':now,'r7':True,'reserve_job':reserve_job}
        roundrec={'id':rid,'scope':q['key'],'kind':kind,'capacity':cap,'elapsed':t,'slot':slot,'ids':ids,'balances':[self.book.balance(i)+dict(p).get(i,0) for i in ids],'used':[self.used[i] for i in ids],'learn':[[i,d,*v] for (i,d),v in sorted(self.learn.items())],'q':self.market.q,'median':self.market.med,'remaining':remaining,'commits':commits,'price':price/100,'reserve':self.market.effective_reserve/100,'bids':bids,'winner':[i for i,v in p],'parts':p,'status':'escrow','ref':ref,'sent':None};self.rounds.append(roundrec);self.auction=roundrec;self.inflight=(req,win,ids);self.last_slot=slot
        for i in list(self.offers):
            if self.offers[i]['scope']==q['key']:self.offers.pop(i,None)
        w.api_queue.append(req);w.stats['oracle_enqueued']+=1;w.finlab.note(w,s,'bargain',question_ref=ref,level=tier+1,credits=price/100)
    def sent(self,req,now):
        if req.get('r7'):self.last_send=now;self.auction['sent']=round(self.elapsed(),6);self.stats['sent']+=1
    def release_response(self,req):
        job=req.get('reserve_job');w=self.w
        if job and job in w.budget.reservations:w.budget.settle(job,Cost());return True
        return False
    def settlement(self,req,failed,utility=False):
        if not req.get('paid') or not req.get('r7'):return False
        assert self.inflight and self.inflight[0]['ref']==req['ref'];_,win,ids=self.inflight;parts=self.book.settle(bool(failed));
        for i,n in parts:
            s=self.w.ants[i];self.project(s)
            if not failed:
                self.used[i]+=1;domain=win['representative']['domain'];a,b=self.learn.get((i,domain),(2,2));self.learn[i,domain]=(a+int(utility),b+int(not utility))
        self.auction['status']='refunded' if failed else 'settled';self.auction['productive']=bool(utility);self.inflight=None;req['paid']=False;self.release_response(req);self.stats['refunded' if failed else 'settled']+=1;self.stats['productive']+=int(utility and not failed);return True
    def snapshot(self):
        b=self.book;self.check_projection();t=self.elapsed();li=b.liquidity();gi=gini([b.balance(i) for i in b.live]);total=b.initial/100;price=self.market.price/100
        if int(t//5)>self.last_chart:self.last_chart=int(t//5);self.history.append({'tick':self.w.tick,'elapsed':t,'liquidity':li,'gini':gi,'price':price,'tax':sum(b.tax.values())/100,'proofs':len(self.proofs)});self.history=self.history[-720:]
        return dict(supply_policy='continuous_research/1',elapsed=t,duration=self.w.a.minutes*60,liquid=li,gini=gi,treasury=b.accounts['treasury']/100,total=total,escrow=sum(b.escrow(i) for i in b.live)/100,price=price,supply=self.cap(),demand=len(self.offers),calls=self.w.api_attempts,api_quota=self.w.a.api_calls,productive=self.stats['productive'],tax=sum(b.tax.values())/100,tax_period=b.period,next_fiscal=self.next_fiscal,funds={f:b.accounts[fund(f)]/100 for f in FUNDS},auction=self.auction,history=self.history,conserved=True,head=b.head,events=b.seq,state_sha256=digest(b.state()),proofs=len(self.proofs),push_refs=self.stats['push_refs'],push_methods=self.stats['push_methods'],push_facts=self.stats['push_facts'],phase='sem novos envios' if self.cap()==0 else 'escassez' if self.cap()==1 else 'oferta normal',top_win_share=max(b.wins.values(),default=0)/max(1,sum(b.wins.values())),last_tax=self.tax_periods[-1] if self.tax_periods else None)
    def frame(self,f):
        f['agora_r7']=self.snapshot();b=self.book
        for a in f['ants']:
            i=a['id'];a['v3']={'balance':b.balance(i)/100,'paid':b.paid[i]/100,'tax':b.tax[i]/100,'reward':b.rewards[i]/100,'wins':b.wins[i],'loss':b.loss[i]/100};a['scene_events']=list(self.activity[i]);a['scene_last']=a['scene_events'][-1] if a['scene_events'] else None;a['scene_count']=self.agent_scene_seq[i]
        if b.arm=='E':f['agora_r7'].update(idle_paid=sum(b.idle_paid.values())/100,operating=sum(b.operating.values())/100,circulated=sum(b.circulated.values())/100,discounted=b.discounted/100)
        return f
    def report(self):
        self.book.flush();self.stream.flush();return {**self.snapshot(),**({'idle_paid':sum(self.book.idle_paid.values())/100,'operating':sum(self.book.operating.values())/100,'circulated':sum(self.book.circulated.values())/100,'discounted':self.book.discounted/100} if self.book.arm=='E' else {}),'arm':self.book.arm,'rounds':self.rounds,'tax_periods':self.tax_periods,'book':self.book.state(),'stats':dict(self.stats),'notes':['R6 finance/engineering scientific engine with native evidence push and native verification receipts. Not the original PAIDEIA Meta/PushBus/LOGOS grammar; no claim of exact transfer of those trained policies.','V3 formulas, adapted per-minute release with R6 evidence caps; cents and conservative rounding; no per-tick emission.']}
    def close(self):
        self.book.close()
        if not self.stream.closed:self.stream.close()


def audit_campaign(folder, report):
    """Recompute market allocations, match escrow transactions and source receipts."""
    folder=Path(folder);e=report['agora_r7'];a=audit_book(folder/'r7_ledger.jsonl',e)
    assert canonical(json.loads(canonical(a['final'])))==canonical(json.loads(canonical(e['book']))),'saldo final divergente'
    locks=[];settlements=[]
    with (folder/'r7_ledger.jsonl').open() as stream:
        for line in stream:
            r=json.loads(line)
            if r['kind']=='lock':locks.append(r['args']['parts'])
            elif r['kind']=='settle':settlements.append(r)
    rounds=e['rounds'];assert len(rounds)==len(locks)==len(settlements)
    sent=[];slots=set();commits={};reveals={};sources={};proofs=set();api_refs=[]
    with (folder/'runtime_events.jsonl').open() as stream:
        for line in stream:
            row=json.loads(line);p=row['payload'];k=row['event'];sources[row['seq']]=(k,p)
            if k=='r7_commit':commits[p['round']]=(row['seq'],p['commits'])
            elif k=='r7_reveal':reveals[p['round']]=(row['seq'],p['reveals'])
            elif k=='oracle_api_call':api_refs.append(p['question_ref'])
            elif k=='r7_pok':
                assert sources[p['source_seq']]==(p['source_event'],p['evidence']) and p['source_seq']<row['seq'] and digest([p['source_event'],p['evidence']])==p['proof'] and p['proof'] not in proofs
                proofs.add(p['proof'])
    for r,lock,settle in zip(rounds,locks,settlements):
        ids=r['ids'];m=Market(len(ids),'clearing_adaptativo');m.wallet.energy=r['balances'];m.used=r['used'];m.q=r['q'];m.med=r['median'];m.learn={(ids.index(i),d):(x,y) for i,d,x,y in r['learn'] if i in ids};rows=[]
        assert r['slot'] not in slots and r['slot']==int(r['elapsed']//15)
        if e.get('supply_policy')=='continuous_research/1':assert r['capacity']==4
        else:assert r['capacity'] in (1,4) and (r['capacity']!=1 or r['slot']%4==0)
        slots.add(r['slot'])
        cseq,cl=commits[r['id']];rseq,rl=reveals[r['id']];assert cseq<rseq<r['ref'] and cl==[{'brain':x['brain'],'commit':x['commit']} for x in rl] and rl==r['commits']
        for c in rl:
            o=c['body'];assert ids[o['brain']]==c['brain'] and m.bid(o)==c['bid'] and digest([r['id'],o,c['bid'],c['salt']])==c['commit'];rows.append(o)
        win,candidates,price,parts=m.select(rows,True,r['kind']=='reserve',r['remaining']);expected=[[i,v] for i,v in zip(ids,parts) if v];assert win and win['scope']==r['scope'] and price==round(r['price']*100) and m.effective_reserve==round(r['reserve']*100) and canonical(expected)==canonical(r['parts'])==canonical(lock)==canonical(settle['result'])
        assert r['status']==('refunded' if settle['args']['failed'] else 'settled')
        if r['sent'] is not None:sent.append(r)
    assert [r['ref'] for r in sent]==api_refs and len(sent)==report['api']['calls'] and all(y['sent']-x['sent']>=15.-1e-5 for x,y in zip(sent,sent[1:]))
    assert len(proofs)==e['proofs']
    assert sorted(a['final']['live'])==sorted(s['id'] for s in report['genealogy'])
    assert abs(sum(a['final']['accounts'][ac(i)] for i in a['final']['live'])/100-report['credits']['living'])<1e-7
    a.update(auction_rounds=len(rounds),scheduler_sends=len(sent),proof_receipts=len(proofs),auction_replay=True,scope='Recompute recorded market inputs and ledger; local commit/reveal, not adversarial or truth proof.');return a
