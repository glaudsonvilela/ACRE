"""Mercado • projetos, memória científica, experimentos causais e revisão."""
from __future__ import annotations
from collections import Counter,defaultdict,deque
from decimal import Decimal as D
from dataclasses import dataclass,field
import os,math,time,random,json,copy
from pathlib import Path
from r111_paper import canonical,digest,need,features,PRODUCTS,FEE,mid,check_expr,evaluate
from r111_wallet import WalletBook
from r1115_execution import RULES,Order,replay,upgrade,validate
from r111_chronos import now_ms,MAX_AGE_MS,MAX_GAP
from funding import paused,unsafe_horizon,guarded
from mentes import ID,MISSION,Minds
from agora import Agora
from creditos import UNIT
from r1115_execution import GESTAO,atraso
from sobrevivencia import lab
from fontes import dex_steps

def save(path,data):
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_text(canonical(data)+'\n',encoding='utf8');os.replace(tmp,path)
def pick(scores):return max(scores,key=scores.get)
def size(e):return 1+sum(map(size,e[1:])) if type(e)==list else 1
def compose(op,u,v):
    e=[op,u,v]
    try:check_expr(e);return e
    except ValueError:return None
def money(r):return D(r['flat_delta_native']) if r and r.get('valid') else None
def control(job,policy):
    return dict(job,policy=policy,policy_hash=digest(policy),end=job['start']+1+policy['hold']+atraso(job))
def contrast(order,frames,at):
    return order.advance(frames,at)
def make_policy(m,signal,hold,exit='0',budget='100'):
    return upgrade(dict(market=m,signal=signal,hold=hold),wait=min(hold,4),exit=exit,budget=budget)
def select_operators(ops,rng):
    return rng.choices(list(ops),list(ops.values()),k=1)[0]
def branch_features(m):
    return ['momentum1','momentum5','trade_imbalance','volatility','spread']+(['funding'] if m!='spot' else [])+(['basis'] if m=='um' else [])

@dataclass
class Scientist:
    id:int
    market:str
    rng:object
    credits:float=100.
    project:dict=field(default_factory=dict)
    skills:Counter=field(default_factory=Counter)
    genes:dict=field(default_factory=dict)
    inbox:deque=field(default_factory=lambda:deque(maxlen=40))
    policy:object=None
    suggestion:object=None
    notes:dict=field(default_factory=dict)
    generation:int=0
    parents:tuple=()
    merit:float=0.
    turns:int=0
    age:int=0
    action:str='source'
    hint:dict=field(default_factory=dict)
    candidate:object=None
    def reproduce(self,specs,frames,job,actual,now):
        need(self.id!=job['author'] and actual['settled_at']<=now,'review scope')
        need(replay(specs,frames,job)==actual,'reprodução divergente')
        self.notes['last_review']=job['id']
    def countercheck(self,specs,frames,job,r,other,now):
        need(job['author']!=self.id,'autor')
        if other is not None:
            need(other['settled_at']<=now and replay(specs,frames,control(job,job['alternative']))==other,'controle divergente')
        q=r['account']
        delta=D(q['realized'])+D(q['funding'])-D(q['fees'])
        need(abs(D(q['cash'])-D(q['initial'])-money(r))<D('1e-20') and abs(delta-money(r))<D('1e-20'),'revisão de saldo')
        self.notes['last_contrast']=job['id']
    def score(self):
        return self.merit/math.sqrt(1+self.turns)+.02*len([v for v in self.skills.values() if v])
ROLES={'spot':('Spot','#4cd3b4'),'um':('USD-M','#b8a1ff'),'cm':('COIN-M','#ffab67'),
       'audit':('Revisão','#68c9ef'),'research':('Investigação','#f2d463'),'team':('Cooperação','#ff86b9')}
GENES=('explore','team','review','query','archive')
class Colony:
    def __init__(self,out,specs,frames,session,*,seed=42,pop=100,seconds=3600,key=None,limit=96,
                 live=False,atlas=None,dex=None,arm='full',minds=None):
        need(pop>=12 and pop<=100 and arm in ('full','solo','no_memory','no_models','no_selection','base'),'config')
        adaptive=getattr(self,'cfg',{}).get('adaptive',False)
        need((limit is None and adaptive) or (type(limit) is int and 0<=limit<=96),'API scope')
        need(not key or (live and dex and atlas and seconds==3600 and adaptive and limit is None),'API scope')
        if not hasattr(self,'book'):self.book=None
        self.seed=seed;self.rng=random.Random(seed);self.out=Path(out);self.out.mkdir(exist_ok=True,parents=True)
        self.specs=specs;self.frames=frames;self.session=session;self.live=live;self.atlas=atlas;self.dex=dex;self.arm=arm
        self.duration=seconds;self.rules_hash=digest([specs,RULES]);self.tick=0;self.k=0;self.gen=0
        self.with_team=arm not in ('solo','base');self.memory=arm not in ('no_memory','base')
        self.initial_size=pop;self.evolve=False
        self.minds=(minds or Minds()) if arm not in ('no_models','base') else None
        self.api_mock=not bool(key);self.agora=Agora(self,key,limit);self.dex_queue=deque()
        self.c=Counter();self.actions=Counter();self.w=WalletBook('carry')
        self.agents={};self.projects={};self.invitations={};self.contracts={};self.by_owner=defaultdict(list);self.treasury=0.;self.credits_paid=0.
        self.pending={};self.proofs={};self.receipts=set();self.cards={};self.index=defaultdict(list)
        self.turnovers=[];self.wires=deque(maxlen=5000);self.links=0
        self.math={};self.dir=self.out/'GENIUS'/'financas';self.dir.mkdir(parents=True,exist_ok=False)
        self.projdir=self.out/'projetos';self.projdir.mkdir(exist_ok=False)
        self.journal=(self.out/'oracle.jsonl').open('x',encoding='utf8')
        self.ledger=(self.out/'episodios.jsonl').open('x',encoding='utf8')
        self.proposals=(self.out/'agendados.jsonl').open('x',encoding='utf8')
        self.seq=0;self.head=digest([ID,session,seed,arm]);self.total=pop*100
        self.totals={m:dict(closed=0,positive=0,net=D('0'),fees=D('0')) for m in PRODUCTS}
        self.log('init',dict(mission=MISSION,id=ID,arm=arm,population=pop,seed=seed,session=session,models=self.minds.report['vocabulary'] if self.minds else None))
        for i in range(pop):self.birth(PRODUCTS[i%3])
    def log(self,kind,row):
        self.seq+=1
        rec=dict(seq=self.seq,tick=self.tick,frame=self.k,kind=kind,data=row,prev=self.head)
        self.head=digest(rec);self.journal.write(canonical(dict(rec,hash=self.head))+'\n')
        return self.head
    def wire(self,direction,actor):
        self.wires.append(dict(direction=direction,ant=actor,tick=self.tick,seq=self.seq))
    def birth(self,market,parents=(),capital=100.):
        need(not parents and self.tick==0 and self.c['births']<self.initial_size,'população fixa')
        self.c['births']+=1;i=self.c['births'];rng=random.Random(self.seed*100003+i)
        genes={}
        for g in GENES:
            v=rng.choice(parents).genes[g]+rng.gauss(0,.11) if parents else rng.uniform(.55,1.45)
            genes[g]=round(max(.2,min(2.,v)),4)
        if getattr(self,'cfg',{}).get('financas'):
            from genetica116 import genes_add
            genes.update(genes_add(self,i,parents))
        a=Scientist(i,market,rng,capital,genes=genes,generation=self.gen,parents=tuple(p.id for p in parents))
        self.agents[i]=a
        self.log('birth',dict(id=i,market=market,parents=a.parents,genes=genes,generation=self.gen,capital=capital))
        self.open_project(a)
        return a
    def open_project(self,a):
        self.c['projects']+=1
        a.project=p=dict(id='P%06d'%self.c['projects'],author=a.id,mission=ID,market=a.market,
            objective=a.rng.choice(['execucao','custo','replicacao','regime','mecanismo','transferencia']),
            stage='diagnose',start=self.k,attempts=0,stall=0,refuted=0,evidence=[],last=None,best=None,qualified=False)
        self.projects[p['id']]=p
        self.log('project',p);self.save_project(a)
    def save_project(self,a):
        save(self.projdir/(a.project['id']+'.json'),a.project)
    def terminate_project(self,a,status):
        p=a.project;p.update(stage=status,end=self.k);self.save_project(a)
        self.log('project_end',dict(id=p['id'],reason=status))
        self.c['projects_closed']+=1
    def team(self,i):
        return [v for v in self.by_owner[i] if v['status'] not in ('declined','expired','complete','left')]
    def invite(self,a):
        if not self.with_team or len(self.team(a.id))>=2:return False
        other={v['helper'] for v in self.team(a.id)}
        choices=[b for b in self.agents.values() if b.id!=a.id and b.id not in other and
                 b.id not in self.invitations and b.market==a.market and b.id not in self.pending]
        if not choices or a.credits<2:return False
        helper=max(choices,key=lambda b:b.skills['team']*.06+b.rng.random()+b.genes['team']*.25-.05*b.turns)
        fee=round(a.rng.uniform(.12,.42),2);cid=len(self.contracts)+1
        job=getattr(self,'task_only',None) or ('signal' if not self.team(a.id) else 'exit')
        c=dict(id=cid,owner=a.id,helper=helper.id,project=a.project['id'],task=job,tick=self.tick,
               status='invited',offer=fee,deadline=self.tick+7)
        self.contracts[cid]=c;self.by_owner[a.id].append(c);self.invitations[helper.id]=c
        self.c['invites']+=1;self.log('invite',c);return True
    def release(self,c,status):
        c['status']=status
        if self.invitations.get(c['helper']) is c:self.invitations.pop(c['helper'])
        self.by_owner[c['owner']].remove(c)
        self.log('contract_'+status,c)
    def assist(self,b):
        c=self.invitations.get(b.id)
        if not c or c['status'] in ('working','review'):return False
        a=self.agents[c['owner']]
        if self.tick<=c['tick']:return False
        if c['status']=='invited':
            ask=round(.14+.06/b.genes['team']+.06*b.rng.random(),2)
            c['ask']=ask;c['price']=round(max(c['offer'],(ask+c['offer'])/2),2)
            if c['price']<ask-.04 or b.rng.random()>.94:
                self.release(c,'declined');self.c['declined']+=1;b.action='leave_team';return True
            c.update(status='accepted',accepted=self.tick);self.c['accepted']+=1
            self.log('accept',c);b.action='assist';return True
        if c['status']=='accepted':
            alt=self.generate(b,'assist')
            c.update(status='working',submitted=self.tick,proposal=alt,base=digest(a.policy))
            self.c['tasks']+=1;self.log('task',c);b.action='assist';return True
        return False
    def award(self,a,channel,points):
        a.skills[channel]+=1;a.merit+=points
        grant=0 if self.book else min(self.treasury,round(.05*points,6))
        self.treasury-=grant;a.credits+=grant
        self.log('merit',dict(actor=a.id,channel=channel,points=points,credits=grant))
    def record(self,a,p,origin,parents,statement):
        h=digest(p)
        if h not in self.cards:
            self.cards[h]=dict(id=h,mission=ID,domain='finance',market=a.market,policy=p,
                first_frame=self.k,occurrences=[],teaching_eligible=False,verified=0)
            self.index[a.market].append(h)
        row=dict(id=self.c['scheduled'],author=a.id,project=a.project['id'],origin=origin,
                 parents=parents,statement=statement,start=self.k,status='pending',objective=a.project['objective'])
        self.cards[h]['occurrences'].append(row)
        self.persist(h);return row
    def persist(self,h):save(self.dir/(h+'.json'),self.cards[h])
    def search(self,a,peer=False):
        if not self.memory:return
        self.c['searches']+=1
        if peer:
            refs=[(h,proof) for h,proof in a.inbox if (a.id,proof) in self.receipts and self.cards[h]['market']==a.market]
            if not refs:return
            h,pr=a.rng.choice(refs)
        else:
            keys=self.index[a.market]
            if not keys:return
            candidates=[]
            for h in a.rng.sample(keys,min(24,len(keys))):
                card=self.cards[h]
                if not card['verified']:continue
                for row in reversed(card['occurrences']):
                    if row.get('proof') and row['status']=='closed' and row['end']<=self.k:
                        score=(row['objective']==a.project['objective'])+.4*(D(row['net'])>0)+a.rng.random()
                        if getattr(self,'vida',None):
                            score+=3*int(D(row['net'])>0 and row['author']!=a.id)
                        candidates.append((score,h,row['proof']));break
            if not candidates:return
            _,h,pr=max(candidates)
        need(self.proofs[pr]['frame']<=self.k,'causality')
        self.c['hits']+=1;a.candidate=(h,pr)
        self.log('retrieve',dict(actor=a.id,project=a.project['id'],policy=h,proof=pr,peer=peer))
        return self.cards[h]['policy']
    def publish(self,a,h,occ,critics,proof):
        self.c['pok_market_published']+=1
        self.proofs[proof]=dict(frame=self.k,policy=h,author=a.id,reviewers=critics)
        self.wire('publish',critics[0])
        peers=[u for u in self.agents.values() if u.market==a.market and u.id not in critics+[a.id]]
        for b in a.rng.sample(peers,min(3,len(peers))):
            self.receipts.add((b.id,proof));b.inbox.append((h,proof))
            self.log('receipt',dict(id=b.id,sender=critics[0],proof=proof,policy=h))
            self.c['peer_market_evidence_delivered']+=1;self.wire('delivery',b.id)
    def generate(self,a,source):
        rng=a.rng;m=a.market
        feat=rng.choice(branch_features(m));op=rng.choice(['direto','contraste','condicional','interacao'])
        period=rng.choice(['curto','medio','longo'])
        if a.hint and 'daedalus' in a.hint and source in ('daedalus','assist','prometheus_mock'):
            for idx,dist in enumerate(a.hint['daedalus']):
                if rng.random()<.70:
                    if idx==0:feat=pick(dist)
                    if idx==1:op=pick(dist)
                    if idx==2:period=pick(dist)
        alt=rng.choice([f for f in branch_features(m) if f!=feat])
        s={'direto':feat,'contraste':['sub',feat,alt],'condicional':['if',['gt',feat,alt],feat,'0'],'interacao':['mul',feat,alt]}[op]
        if source=='logistikos':
            s=[rng.choice(['sub','add','min','max']),feat,['mul',alt,rng.choice(['0.2','0.6','1.5','2'])]]
        if source=='atlas':
            z=a.notes.get('atlas',{});direction='neg' if D(z.get('change','0'))<0 else 'abs'
            s=[direction,s]
        if rng.random()<.32:s=['neg',s]
        if getattr(self,'cfg',{}).get('tempos'):
            hold=rng.randint(*{'curto':(30,59),'medio':(60,119),'longo':(120,240)}[period])
        else:hold=rng.randint(*{'curto':(6,20),'medio':(21,44),'longo':(45,86)}[period])
        exit=['lt',rng.choice(['momentum5','momentum1','trade_imbalance']),'0'] if rng.random()<.40 else '0'
        return make_policy(m,s,hold,exit,rng.choice(['100','200','300','500']))
    def question(self,a,st,obs):
        focus=pick(a.hint['hermes'][0]) if a.hint else a.project['objective']
        mode=pick(a.hint['meduza'][0]) if a.hint else 'consultar'
        self.c['questions']+=1
        if mode!='consultar' and a.rng.random()>.08:self.c[mode]+=1;return
        self.agora.offer(a,{k:str(v) for k,v in obs.items()},focus,round((st[2]+st[6]+st[4])/8,4),str(2*FEE[a.market]+obs['spread']))
    def prepare(self,a,obs):
        p=a.project;signal=obs['momentum5'];f=abs(obs['trade_imbalance'])
        cost=2*FEE[a.market]+obs['spread']
        # Razão entre custos e variação observada antes da decisão.
        ratio=cost/(abs(signal)+obs['volatility']*5+D('0.0000001'))
        cost_bin=sum(ratio>v for v in (.4,1,4))
        clash=2 if signal*obs['momentum1']<0 else int(obs['trade_imbalance']*signal<0)
        return (PRODUCTS.index(a.market),cost_bin,min(3,p['stall']+int(clash>0)+int(not p['evidence'])),
                max(0,3-len(p['evidence'])),min(3,p['stall']),min(3,len(p['evidence'])),clash,int(bool(a.inbox)),
                min(3,int(4*f)),min(3,int(obs['volatility']*20000)))
    def propose(self,a,action,obs):
        p=a.project;contract=None;ref=None;parents=[];statement=p['objective']
        local=a.policy or self.generate(a,'daedalus')
        alt=None
        if action=='financeiro116':
            branch=self.finance.plan(a)
            if branch is None:return False
            policy,alt,origin,parents,statement=branch
        elif action in ('refutacao115','replica115','heranca115'):
            policy,alt,origin,parents,statement=self.science.branch(a,action)
        elif action=='instrument':
            ref,v=a.suggestion;policy=v['policy'];statement=v['statement'];origin='prometheus'
            alt=local
        elif action in ('associar','literatura'):
            branch=self.branch(a,action,obs)
            if branch is None:return False
            policy,alt,origin,parents,statement=branch
        elif action=='coordinate':
            contract=next(t for t in self.team(a.id) if t['status']=='working')
            task=contract['task'];alt=local;u=contract['proposal']
            if task=='exit' and u['exit']=='0' and size(u['signal'])<=61:
                try:u=validate(dict(u,exit=['lt',u['signal'],'0']))
                except ValueError:self.c['composition_limit']+=1
                contract['submitted_exit']=u['exit']
            if task=='signal':
                sig=compose(a.rng.choice(['add','sub','max']),local['signal'],u['signal'])
                if sig is None:sig=u['signal']
                policy=validate(dict(local,signal=sig))
            else:
                policy=validate(dict(local,exit=u['exit']))
            origin='contract';parents=[digest(local),digest(u)]
        elif action in ('archive','finding','recombine','qualify'):
            retrieved=self.search(a,action=='recombine')
            if not retrieved:return False
            h,pr=a.candidate;parents=[h,pr];origin='genius'
            if action=='recombine':
                sig=compose(a.rng.choice(['max','add','sub','min']),local['signal'],retrieved['signal'])
                if sig is None:self.c['composition_limit']+=1;return False
                policy=validate(dict(local,signal=sig));origin='peer_recombine';alt=local
            elif action=='qualify':
                if self.proofs[pr]['author']==a.id:return False
                policy=retrieved;origin='qualification'
            elif action=='finding':
                policy=validate(dict(retrieved,hold=a.rng.randint(max(30,retrieved['wait']),180) if getattr(self,'cfg',{}).get('tempos') else a.rng.randint(max(8,retrieved['wait']),60)));origin='transfer'
            else:policy=retrieved
        elif action=='challenge':
            s=['neg',local['signal']]
            try:policy=validate(dict(local,signal=s))
            except ValueError:self.c['composition_limit']+=1;return False
            alt=local;origin='counter_signal'
        elif action=='optimize':
            policy=validate(dict(local,hold=a.rng.randint(max(30,local['wait']),240) if getattr(self,'cfg',{}).get('tempos') else a.rng.randint(max(8,local['wait']),90)))
            alt=local;origin='mutate_execution'
        elif action=='risk':
            threshold=2*FEE[a.market]+obs['spread'];origin='cost_screen'
            scale=D(str(round(math.sqrt(local['hold']),4)))
            signal=local['signal'] if abs(obs['momentum5'])+obs['volatility']*scale>=threshold else '0'
            policy=validate(dict(local,signal=signal));alt=local
            if signal=='0':self.c['abstentions']+=1
        else:
            origin='atlas' if action=='prior' else 'logistikos' if action=='symbolic' else 'daedalus'
            policy=self.generate(a,origin)
        start=self.k;stamp=self.frames[start]['available'];decision=now_ms() if self.live else stamp
        if not 0<=decision-stamp<=MAX_AGE_MS:
            self.c['deferred_stale']+=1;return False
        if not self.w.can_start(a.id,a.market,start):return False
        if hasattr(self,'admit'):
            if not self.admit(a,action,policy,obs):return False
        need(a.id not in self.pending and policy['market']==a.market,'schedule')
        if alt is not None:
            # Pareamento de investigações no mesmo instante, mesma carteira e custos.
            if origin=='prometheus':alt=validate(dict(policy,signal=local['signal']))
            if alt==policy:alt=None
        if getattr(self,'finance',None):
            from genetica116 import available
            if not available(policy,obs) or not available(alt,obs):
                self.c['sem_cobertura116']+=1;return False
        hold=max(policy['hold'],alt['hold'] if alt else 0)
        managed=getattr(self,'cfg',{}).get('tempos')
        lag=(decision-stamp+RULES['latency_ms'])//1000 if managed else 0
        if unsafe_horizon(self.frames[start],a.market,1+hold+lag,decision,MAX_GAP):
            self.c['deferred_funding_'+a.market]+=1
            return False
        w=self.w.start(a.id,a.market,start);self.c['scheduled']+=1;h=digest(policy)
        j=dict(id=self.c['scheduled'],author=a.id,project=p['id'],mission=ID,policy=policy,policy_hash=h,wallet_start=w,
               start=start,end=start+1+policy['hold']+lag,rules=RULES,rules_hash=self.rules_hash,decision_ms=decision,
               decision_available=stamp,settlement='terminal/1',origin=origin,parents=parents,api=ref,
               contract=contract['id'] if contract else None,alternative=alt)
        if managed:j['gestao']=GESTAO
        if getattr(self,'vida',None):
            j['destino']=self.vida.marcar(j,obs,self.tick)
            self.c['via_'+j['destino']['via']]+=1
        if self.book:self.book.bind(j,self.tick)
        if hasattr(self,'annotate'):self.annotate(a,j,obs,statement)
        occ=self.record(a,policy,origin,parents,j['research']['statement'] if getattr(self,'science',None) else statement)
        p['stage']='verify';p['attempts']+=1;self.c['scheduled_'+origin]+=1
        self.proposals.write(canonical(j)+'\n')
        proof=self.log('schedule',dict(id=j['id'],author=a.id,project=p['id'],sha=digest(j)))
        self.pending[a.id]=dict(job=j,occ=occ,order=Order(self.specs,self.frames,j),commitment=proof,
             paired=Order(self.specs,self.frames,control(j,alt)) if alt else None,main=None,other=None)
        if contract:contract.update(status='review',job=j['id'])
        if ref:a.suggestion=None;self.agora.apply(ref,j)
        if origin=='peer_recombine':self.c['peer_applied']+=1
        if origin in ('genius','qualification','transfer'):self.c['genius_reuse']+=1
        a.action=action;self.save_project(a);return True
    def review(self,item):
        j=item['job'];a=self.agents[j['author']];r=item['main'];other=item['other']
        c=self.contracts.get(j['contract']);h=j['policy_hash'];p=a.project
        need(p['id']==j['project'],'project drift')
        net=money(r);delta=(net-money(other)) if net is not None and money(other) is not None else None
        if guarded(r) or guarded(other):
            delta=None
            self.c['funding_cancelled']+=1
        row=item['occ'];row.update(status=r['state'],end=r['settled_at'],net=str(net) if net is not None else None)
        proof=None;critics=[]
        if r['valid']:
            # Uma revisora reproduz o episódio. Outra verifica o contrafactual e o livro.
            exclude={a.id}
            if c:exclude.add(c['helper'])
            pool=[b for b in self.agents.values() if b.id not in exclude]
            left,right=a.rng.sample(pool,2);critics=[left.id,right.id]
            left.reproduce(self.specs,self.frames,j,r,self.k)
            right.countercheck(self.specs,self.frames,j,r,other,self.k)
            fact=dict(author=a.id,reviewers=critics,policy=h,job=j['id'],result=digest(r),control=digest(other),
                      flat='0',delta=str(delta) if delta is not None else None,commitment=item['commitment'])
            proof=self.log('review',fact)
            self.c['independent_replays']+=1;self.c['second_reviews']+=1;self.c['ablation_flat']+=1
            if delta is not None:
                self.c['paired']+=1;self.c['better' if delta>0 else 'worse' if delta<0 else 'same']+=1
            row.update(proof=proof,reviewers=critics,delta=fact['delta'])
            if r['state']=='closed':
                self.cards[h]['verified']+=1
                self.publish(a,h,row,critics,proof)
                self.award(left,'audit',.04);self.award(right,'audit',.04)
        self.ledger.write(canonical(dict(id=j['id'],frame=self.k,result=r,other=other,reviewers=critics,proof=proof))+'\n')
        self.c['completed']+=1;self.c['valid' if r['valid'] else 'invalid']+=1
        self.c['terminal_'+r['state']]+=1;p['evidence'].append(j['id'])
        p['last']=dict(status=r['state'],net=row['net'],fees=r.get('account',{}).get('fees'))
        good=bool(proof and r['state']=='closed' and net>0)
        if r['state']=='closed':
            self.c['complete_trades']+=1
            if lab(j):stats=self.shadow[a.market];self.c['laboratorio_fechadas']+=1
            else:stats=self.totals[a.market];self.c['carteira_fechadas']+=1
            stats['closed']+=1;stats['positive']+=int(good);stats['net']+=net;stats['fees']+=D(r['account']['fees'])
            previous=[q for q in self.cards[h]['occurrences'] if q is not row and q.get('proof') and q['status']=='closed' and q['end']<j['start'] and q['author']!=a.id]
            if previous:
                row['replication']='supported' if good and any(D(q['net'])>0 for q in previous) else 'inconclusive_or_refuted'
                p['qualified']=row['replication']=='supported';self.c['qualification_tests']+=1
                self.c['supported']+=int(p['qualified'])
            is_new=self.cards[h]['verified']==1
            if is_new:self.award(a,'research',.09)
            if good and (is_new or p['qualified']):self.award(a,a.market,1.0 if p['qualified'] else .45)
            if delta is not None and delta!=0:self.award(a,'research',.10)
        if good:
            if p['best'] is None or D(p['best']['net'])<net:
                p['best']=dict(policy=h,net=str(net));a.policy=j['policy']
            p['stall']=0
        else:
            p['stall']+=1
            if net is not None and net<0:p['refuted']+=1
            if getattr(self,'vida',None):
                if a.policy==j['policy'] and net is not None and net<0:a.policy=None
            elif not a.policy or p['stall']%3==0:a.policy=j['policy'] if r['state']=='closed' else None
        p['stage']='reformulate' if p['stall'] else 'replicate'
        if self.book:
            record=self.book.settle(j,dict(result=r,other=other,proof=proof),c)
            self.log('settlement',record)
            a.credits=self.book.balance[a.id]/UNIT;self.treasury=self.book.pool/UNIT
            if c:
                b=self.agents[c['helper']]
                b.credits=self.book.balance[b.id]/UNIT
                amount=record['helper_micro']/UNIT
                if amount:
                    self.credits_paid+=amount;self.c['paid_tasks']+=1
                if proof and delta is not None and delta!=0 and self.payable(j,delta,c):
                    self.award(b,'team',.3 if delta>0 else .12)
                c.update(delta=str(delta) if delta is not None else None,paid=amount,proof=proof)
                self.release(c,'complete');self.c['finished_tasks']+=1
        elif c:
            b=self.agents[c['helper']];amount=0
            if proof and delta is not None and delta!=0 and a.credits>=c['price'] and (not hasattr(self,'payable') or self.payable(j,delta,c)):
                # A contraprova também tem valor. O bônus maior depende de melhoria.
                amount=round(c['price'] if delta>0 else c['price']*.4,4)
                a.credits-=amount;b.credits+=amount;self.credits_paid+=amount
                self.c['paid_tasks']+=1;self.award(b,'team',.3 if delta>0 else .12)
            c.update(delta=str(delta) if delta is not None else None,paid=amount,proof=proof)
            self.release(c,'complete');self.c['finished_tasks']+=1
        if j['api']:self.agora.settle(j['api'],r['state'],delta,proof,net,j.get('destino',{}).get('via','carteira'))
        self.log('result',dict(id=j['id'],hash=digest(r),proof=proof,status=r['state'],control=digest(other)))
        self.persist(h);self.save_project(a)
    def advance(self,k):
        need(self.k<=k<len(self.frames),'clock');self.k=k
        for i,item in list(self.pending.items()):
            j=item['job']
            if item['main'] is None:
                item['main']=item['order'].advance(self.frames,k)
                if item['main'] is not None and not lab(j):self.w.settle(i,j,item['main'])
            if item['paired'] and item['other'] is None:item['other']=item['paired'].advance(self.frames,k)
            if item['main'] is None:continue
            if item['paired'] and item['other'] is None:continue
            self.review(item);del self.pending[i]
    def protected(self,i):
        return (i in self.pending or self.team(i) or i in self.invitations or self.agents[i].suggestion
             or (self.agora.pending and self.agora.pending[0]['actor']==i) or i in self.agora.offers)
    def selection(self):
        # A identidade e as contas permanecem durante toda a campanha.
        need(set(self.agents)==set(range(1,self.initial_size+1)) and not self.turnovers,'população alterada')
    def dex_round(self):
        if not self.dex:return
        d,cert=self.dex
        from validar_base_fork import results,gas_signature
        i,kind,ref=self.dex_queue.popleft() if self.dex_queue else (self.rng.choice(list(self.agents)),None,None)
        if i not in self.agents:return
        if ref:
            r=self.agora.rows[ref]
            if self.agents[i].project['id']!=r['project'] or self.k-r['asof']>(40 if self.agora.recente else 90) or paused(self.frames[self.k],r['market']):
                self.c['dex_expired']+=1
                return
        other=self.rng.choice([j for j in self.agents if j!=i])
        steps=dex_steps(d,cert,self.rng,kind)
        rows=[d.execute_batch(w,self.tick,steps) for w in (i,other)]
        need(all(q['valid'] and q['state_reverted'] and q['teaching_eligible'] is False for q in rows),'DEX inválida')
        need(results(rows[0])==results(rows[1]) and gas_signature(rows[0])==gas_signature(rows[1]),'DEX divergente')
        self.c['dex_batches']+=1;self.c['dex_replay_matches']+=1
        if ref:self.c['dex_api']+=1
        self.log('dex',dict(author=i,reviewer=other,rows=rows,ref=ref));self.wire('publish',other)
        self.agents[i].notes['dex']=digest(rows)
    def act(self,a,state,obs):
        a.turns+=1;a.age+=1
        if self.book:
            self.book.turn(a.id,self.tick)
            a.credits=self.book.balance[a.id]/UNIT;self.treasury=self.book.pool/UNIT
        else:
            cost=min(a.credits,.025)
            self.treasury+=cost;a.credits-=cost
        p=a.project
        if not hasattr(self,'before_batch') and (p['attempts']>=8 or p['qualified']) and not self.protected(a.id):
            self.terminate_project(a,'qualified' if p['qualified'] else 'completed')
            self.open_project(a);p=a.project;a.policy=None
        if hasattr(self,'prepare_turn'):self.prepare_turn(a,obs)
        if self.with_team and self.assist(a):return
        free=a.id not in self.pending
        if free and a.suggestion and self.propose(a,'instrument',obs):return
        if free and any(c['status']=='working' for c in self.team(a.id)):
            if self.propose(a,'coordinate',obs):return
        if free and getattr(self,'science',None):
            planned=self.science.decide(a,obs)
            if planned and self.propose(a,planned,obs):return
        g=a.genes;pri=dict(question=.125*g['query'],forecast=.045,source=.06,read=.07,math_bench=.05)
        if self.atlas:pri['doc_compare']=.10
        if self.memory and a.inbox:pri['teach']=.065
        if self.with_team and p['attempts'] and len(self.team(a.id))<2:
            pri['delegate']=g['team']*(.03+.03*min(p['stall'],4))
        if free:
            pri.update(invent=.36*g['explore'],symbolic=.17,challenge=.10,optimize=.08,risk=.10)
            if 'atlas' in a.notes:pri['prior']=.14
            if self.memory and self.index[a.market]:
                pri.update(archive=.09*g['archive'],finding=.07,qualify=.1*g['review'])
                if a.inbox:pri['recombine']=.16
        if a.hint:
            for name,v in a.hint['metis'][0].items():
                if name in pri:pri[name]+=.18*v
        if hasattr(self,'preferences'):self.preferences(a,pri,free)
        action=select_operators(pri,a.rng);a.action=action
        if action=='delegate':
            if self.invite(a):return
            a.action='read'
        elif action=='question':self.question(a,state,obs);return
        elif action=='forecast':
            if 'forecast' not in a.notes:
                a.notes['forecast']=(self.k,self.k+15,1 if obs['momentum5']>0 else -1)
                self.c['forecasts']+=1;self.log('forecast',dict(actor=a.id,forecast=a.notes['forecast']))
            return
        elif action=='doc_compare':
            rec=self.atlas.explore(a.rng,self.frames[self.k]['available'])
            a.notes['atlas']=rec;self.c['atlas']+=1;self.log('atlas',dict(actor=a.id,record=rec));return
        elif action=='teach':
            h,proof=a.rng.choice(a.inbox);other=[u for u in self.agents.values() if u.id!=a.id and a.market==u.market and (u.id,proof) not in self.receipts]
            if other:
                u=a.rng.choice(other);u.inbox.append((h,proof));self.receipts.add((u.id,proof))
                self.log('teach',dict(sender=a.id,id=u.id,proof=proof,policy=h))
                self.c['teach']+=1;self.c['peer_market_evidence_delivered']+=1;self.wire('delivery',u.id)
            return
        elif action=='math_bench':
            if getattr(self,'finance',None):
                from genetica116 import available
                if not available(a.policy,obs):return
            expr=a.policy['signal'] if a.policy else a.rng.choice(branch_features(a.market))
            v=evaluate(expr,obs)
            need(v==evaluate(['neg',['neg',expr]],obs),'invariant')
            h=digest(expr)
            record=self.math.setdefault(h,dict(expression=expr,domain='math',observations=0,author=a.id,first=self.k))
            record['observations']+=1;record['last']=self.k
            self.c['math_tests']+=1;return
        elif action=='read':
            self.search(a,True);return
        elif action=='source':
            a.notes['observation']=digest({k:str(v) for k,v in obs.items()});self.c['source']+=1;return
        elif free:
            if not self.propose(a,action,obs):self.c['not_scheduled']+=1
    def step(self,k,clock):
        need(k>=5,'warmup')
        self.tick+=1;self.advance(k);self.agora.poll()
        if hasattr(self,'on_tick'):self.on_tick()
        for c in list(self.invitations.values()):
            if self.tick>c['deadline'] and c['status']!='review':
                self.c['expired_contracts']+=1;self.release(c,'expired')
        self.selection()
        agents=list(self.agents.values());self.rng.shuffle(agents)
        blocked={m for m in PRODUCTS if paused(self.frames[k],m)}
        if blocked:
            for m in sorted(blocked):
                self.c['paused_funding_'+m]+=1
                self.log('funding_pause',dict(market=m,next_funding=self.frames[k]['quotes'][m]['next_funding']))
            for a in agents:
                if a.market in blocked:a.action='funding_pause'
            agents=[a for a in agents if a.market not in blocked]
        fs={m:features(self.frames,k,m,self.specs) for m in PRODUCTS if m not in blocked}
        if hasattr(self,'before_batch'):self.before_batch(agents)
        states=[self.prepare(a,fs[a.market]) for a in agents]
        hints=self.minds.batch(self,agents,fs) if hasattr(self.minds,'batch') else self.minds.infer(states) if self.minds else [{} for a in agents]
        for a,state,hint in zip(agents,states,hints):
            forecast=a.notes.get('forecast')
            if forecast and forecast[1]<=k:
                start,end,direction=a.notes.pop('forecast')
                change=mid(self.frames[end]['quotes'][a.market])-mid(self.frames[start]['quotes'][a.market])
                self.c['forecast_resolved']+=1;self.c['forecast_correct']+=int(change*direction>0)
                self.log('forecast_result',dict(actor=a.id,start=start,end=end,change=str(change),direction=direction))
            a.hint=hint
            if getattr(self,'science',None):a.action='aguardar'
            self.act(a,state,fs[a.market]);self.actions[a.action]+=1
            if getattr(self,'science',None):
                self.log('acao115',dict(ator=a.id,acao=a.action,projeto=a.project['id'],sugestao=hint['action']))
        self.advance(k)
        self.agora.dispatch(clock)
        self.dex_round()
        self.check_balances()
        for f in (self.journal,self.ledger,self.proposals):f.flush()
    def check_balances(self):
        if self.book:
            need(self.treasury==self.book.pool/UNIT and all(a.credits==self.book.balance[a.id]/UNIT
                 for a in self.agents.values()),'créditos fora do livro')
        need(abs(sum(a.credits for a in self.agents.values())+self.treasury-self.total)<1e-5,'conservação dos créditos')
        need(all(a.credits>=0 and len(self.team(a.id))<=2 for a in self.agents.values()),'limite de contratos')
    def close(self,k):
        self.selection()
        self.advance(k)
        # Se o controle é mais longo, preservar o resultado principal sem inventar o par.
        for i,item in list(self.pending.items()):
            if item['main'] is not None:
                self.c['control_pending']+=1
                self.review(item);del self.pending[i]
        for c in list(self.invitations.values()):
            if c['status']!='review':self.release(c,'expired')
        self.check_balances()
        for a in self.agents.values():self.save_project(a)
        self.agora.close()
        pending={str(i):dict(job=t['job']['id'],state=t['order'].open_state(),control=t['other']) for i,t in self.pending.items()}
        save(self.out/'pendentes.json',pending)
        save(self.out/'api.json',list(self.agora.rows.values()))
        save(self.out/'contratos.json',list(self.contracts.values()))
        save(self.out/'GENIUS'/'catalogo.json',dict(mission=ID,domain='finance',by_market=self.index,eligible_for_teaching=False))
        save(self.out/'GENIUS'/'matematica.json',dict(mission=ID,methods=self.math))
        save(self.out/'selecao.json',self.turnovers)
        need(self.c['completed']+len(pending)==self.c['scheduled'],'agendamentos')
        if hasattr(self,'finish_lab'):self.finish_lab()
        self.log('close',dict(pending=len(pending),counts=self.c))
        for f in (self.journal,self.ledger,self.proposals):f.close()
        return self.report()
    def report(self):
        return dict(mission=ID,version='R111.8',scope='paper',arm=self.arm,session=self.session,tick=self.tick,frame=self.k,
             seed=self.seed,population=len(self.agents),counts=dict(self.c),actions=dict(self.actions),pending=len(self.pending),
             api=dict(simulated=self.api_mock,limit=self.agora.limit,blocked_reason=self.agora.blocked,used_or_reserved=self.agora.spent,**self.agora.c),
             genius=dict(math=len(self.math),finance=len(self.cards),reproduced=sum(t['verified']>0 for t in self.cards.values()),teaching_eligible=0),
             synergy=dict(active=len(self.invitations),paid=round(self.credits_paid,6)),treasury=round(self.treasury,6),
             markets={m:{k:str(v) if isinstance(v,D) else v for k,v in d.items()} for m,d in self.totals.items()},
             wallet=self.w.report(),oracle=dict(head=self.head,events=self.seq),orders_real=False,online_training=False)
