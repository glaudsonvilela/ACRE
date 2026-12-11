"""SYNERGY/1: voluntary, project-scoped delegation and evidence-derived skill profiles.
No new compute or credits are created by collaboration. Roles are observational labels,
never eligibility restrictions. Every commissioned experiment is an ordinary lab turn.
"""
from __future__ import annotations
import collections as C, copy, hashlib, json, math
import acre_st039_finance_r2 as fin
import acre_st039_native as native

VERSION='acre-synergy/1'
# Historical R3 pilot reference (not a universal scale); mentor regularized fallback for tiny sample.
REFERENCE={'create':16/607,'math':23/1159,'audit':274/1204,'mentor':.05,'coordinate':2/182}

def competence_scores(skills,exposure,reference=REFERENCE):
    return {k:(min(skills.get(k,0),exposure.get(k,0))-exposure.get(k,0)*reference[k])/math.sqrt(2.+exposure.get(k,0)*reference[k]*(1-reference[k])) for k in SKILLS}
SKILLS=('create','math','audit','mentor','coordinate')
LABELS={'general':'Generalista / evidência insuficiente','create':'Criação','math':'Matemática','audit':'Crítica e validação','mentor':'Ensino','coordinate':'Coordenação'}
COLORS={'general':'#f4f4e8','create':'#64b4ef','math':'#b39bec','audit':'#e49483','mentor':'#77d4a5','coordinate':'#ecc16d'}

class Synergy:
    def __init__(self,w):
        self.w=w;self.contracts={};self.by_helper={};self.by_owner=C.defaultdict(set);self.serial=0
        self.count=C.Counter();self.contributions=[];self.skill_evidence=set();self.completed_projects=set();self.profile_history=[];self.people={};self.teach_proven=set();self.review_impact=set();self.contribution_keys=set();self.teachers={};self.mentor_awards=set();self.cohort_evidence=C.Counter();self.cohort_exposure=C.Counter()
    @property
    def enabled(self):return self.w.finlab.shared and self.w.a.max_helpers>0 and self.w.mode not in ('no_culture','no_synergy')
    def event(self,kind,**data):
        self.w.event('synergy_'+kind,**data)
        self.w.finlab.registry.event('synergy_'+kind,scope='global',tick=self.w.tick,**data)
    def register(self,s):
        # Competence is acquired; no specialty/color is inherited.
        s.skills=C.Counter();s.skill_exposure=C.Counter();s.specialty='general';self.people[s.id]={'generation':s.gen,'skills':s.skills,'exposure':s.skill_exposure,'specialty':'general'}
    def evidence(self,s,skill,ref):
        if skill not in SKILLS:raise ValueError('skill')
        key=(s.id,skill,str(ref))
        if key in self.skill_evidence:return False
        self.skill_evidence.add(key);s.skills[skill]+=1;self.cohort_evidence[skill]+=1
        self.w.event('skill_evidence',id=s.id,skill=skill,ref=str(ref));self.count['skill_evidence']+=1
        self.classify(s);return True
    def reference_for(self,s):
        # Historical rates supply a weak prior (40 opportunities). Re-estimate using
        # OTHER agents under R3.1 criteria, including the historical deceased.
        out={}
        for k in SKILLS:
            n=max(0,self.cohort_exposure[k]-s.skill_exposure[k]);e=max(0,self.cohort_evidence[k]-s.skills[k]);out[k]=min(.95,max(.005,(40*REFERENCE[k]+min(e,n))/(40+n)))
        return out
    def classify(self,s):
        # Compare evidence rates with shrinkage; small samples stay white.
        # No quota or fixed distribution. Strongest profile needs independent evidence.
        rates=competence_scores(s.skills,s.skill_exposure,self.reference_for(s))
        ranked=sorted(SKILLS,key=lambda k:(rates[k],s.skills[k],k),reverse=True)
        k,j=ranked[:2];old=s.specialty
        new=k if s.skills[k]>=3 and s.skill_exposure[k]>=3 and rates[k]>=.8 and rates[k]>=rates[j]+.5 else 'general'
        s.specialty=new;self.people[s.id]['specialty']=new
        if new!=old:
            record={'id':s.id,'generation':s.gen,'tick':self.w.tick,'before':old,'after':new,'evidence':dict(s.skills),'exposure':dict(s.skill_exposure)}
            self.profile_history.append(record);self.w.event('skill_changed',**{k:v for k,v in record.items() if k!='tick'});self.count['specialty_changes']+=1
    def profile(self,s):return {'type':s.specialty,'label':LABELS[s.specialty],'color':COLORS[s.specialty],'evidence':dict(s.skills),'exposure':dict(s.skill_exposure),'scores':competence_scores(s.skills,s.skill_exposure,self.reference_for(s)),'reference':self.reference_for(s)}
    def mentor_success(self,student,node,proof):
        teacher=self.teachers.get((student.id,node));s=self.w.ants.get(teacher);key=(teacher,student.id,node)
        if s is None or teacher==student.id or key in self.mentor_awards or key not in self.teach_proven:return False
        self.mentor_awards.add(key);self.w.finlab.count['verified_teaching']+=1;self.evidence(s,'mentor',f'{student.id}:{node}');self.w.reward(s,.06,'finance_reproduced_teaching',f'{student.id}:{node}');self.event('mentor_impact',teacher=teacher,student=student.id,node=node,proof=proof);return True
    def observe(self,s,action,pre):
        w=self.w;l=w.finlab
        mapping={'instrument':'create','math_bench':'math','invent':'create','recombine':'create','reformulate':'math','optimize':'math','sensitivity':'math','symbolic':'math','challenge':'audit','qualify':'audit','review':'audit','replicate':'audit','teach':'mentor','delegate':'coordinate'}
        k=mapping.get(action)
        if k:s.skill_exposure[k]+=1;self.cohort_exposure[k]+=1
        last=s.fin_last or {}
        # Evidence only from measured novelty, meaningful simplification, a new counterexample,
        # independent reproduction or verified qualification. Reading alone does not qualify.
        # Novelty evidence is now issued by add() to the original inventor, not the evaluator.
        if action=='symbolic' and l.count['simplifications']>pre['simplify']:
            self.evidence(s,'math',l.scope_for(s)+':'+l.nodes[s.fin_active]['semantic_hash'])
        if action=='challenge' and l.count['unique_counterexamples']>pre['counter']:
            self.evidence(s,'audit',l.scope_for(s)+':counter:'+str(last.get('semantic_hash')))
        # Qualification skill is recorded at verified completion with explicit attribution.
        self.classify(s)
    def pre(self):
        c=self.w.finlab.count
        return {'novel':c['novel_useful'],'proposals':c['proposals'],'simplify':c['simplifications'],'counter':c['unique_counterexamples'],'qualify':c['qualification_passed']}
    def candidates(self,s):
        w=self.w
        if not self.enabled or s.id in self.by_helper or len(self.by_owner[s.id])>=w.a.max_helpers or s.credits<w.a.synergy_min_credits:return []
        p=s.fin_project
        if not p or p['turns']<w.a.synergy_stall or p.get('qualification_passed') or (p.get('solution') and not p.get('qualification_failed')):return []
        # Invite at most once per scientist per project; no permanent hierarchy or repeated spam.
        used=p.get('synergy_invited',[])
        return [v for v in w.ants.values() if v.id!=s.id and v.id not in used and v.id not in self.by_helper and not self.by_owner.get(v.id) and not v.pending and v.turns_offered>=2]
    def invite(self,s,candidates):
        w=self.w;l=w.finlab;p=s.fin_project
        if not candidates:return -.01
        # Preference for complementary demonstrated skill, but also explore unknown talent.
        sample=s.r.sample(candidates,min(12,len(candidates)))
        def score(v):
            return sum(max(0.,competence_scores(v.skills,v.skill_exposure,self.reference_for(v))[k])/(1+s.skills[k]) for k in ('create','math','audit'))+.15*s.r.random()
        h=max(sample,key=score) if s.r.random()>=w.a.exploration_prob else s.r.choice(sample)
        self.serial+=1;cid='T'+str(self.serial);members=[s.id,h.id]
        packet=native.wire([native.VERSION,native.ACTS['request'],VERSION,cid,s.id,h.id,p['id'],p['anchor'],p['goal'],w.a.synergy_pay,w.tick+w.a.synergy_lease]);decoded=native.unbind(packet)
        if decoded[2:5]!=[VERSION,cid,s.id]:raise RuntimeError('synergy wire')
        c={'id':cid,'owner':s.id,'helper':h.id,'project':p['id'],'anchor':p['anchor'],'goal':p['goal'],'offer_tick':w.tick,'expires':w.tick+w.a.synergy_lease,'price':w.a.synergy_pay,'state':'invited','tasks':0,'wire':packet.hex()}
        self.contracts[cid]=c;self.by_helper[h.id]=cid;self.by_owner[s.id].add(cid);p.setdefault('synergy_invited',[]).append(h.id)
        s.hire_tick=w.tick;s.hire_event='invite';self.count['invites']+=1;self.count['wire_bytes']+=len(packet);self.event('invite',contract=copy.deepcopy(c));l.note(w,s,'synergy_invite',contract=cid,receiver=h.id,project=p['id']);return 0.
    def close(self,c,reason):
        if c['state'] not in ('invited','active'):return
        c['state']='closed';c['reason']=reason;c['end_tick']=self.w.tick
        self.by_helper.pop(c['helper'],None);self.by_owner[c['owner']].discard(c['id']);self.count['closed']+=1;self.count['closed_'+reason]+=1;self.event('close',contract=c['id'],reason=reason,tasks=c['tasks'])
    def remove(self,s,reason='retirement'):
        ids=set(self.by_owner.get(s.id,()))
        if s.id in self.by_helper:ids.add(self.by_helper[s.id])
        for i in sorted(ids):self.close(self.contracts[i],reason)
    def sweep(self):
        for i in list(self.by_helper.values()):
            c=self.contracts[i];o=self.w.ants.get(c['owner']);h=self.w.ants.get(c['helper'])
            if not o or not h or o.fin_project.get('id')!=c['project']:self.close(c,'project_end')
            elif self.w.tick>=c['expires']:self.close(c,'expired')
    def eligible(self,s,remaining):
        if not self.enabled or s.id not in self.by_helper:return None
        c=self.contracts[self.by_helper[s.id]];o=self.w.ants.get(c['owner']);l=self.w.finlab
        if not o or o.fin_project.get('id')!=c['project'] or self.w.tick>=c['expires'] or o.credits<c['price']+2 or s.credits<2 or remaining<max(2,len(l.triage_indices)):return None
        return c
    def assist(self,s,c,remaining):
        w=self.w;l=w.finlab;o=w.ants[c['owner']];p=o.fin_project
        if c['state']=='invited':
            c['state']='active';c['accepted_tick']=w.tick;self.count['accepted']+=1;self.event('accept',contract=c['id'],helper=s.id);s.hire_tick=w.tick;s.hire_event='accept'
        anchor=c['anchor'];base=l.nodes[anchor];l._acquire(w,s,anchor,'synergy_anchor')
        if anchor not in s.fin_known:return -.01
        # The helper independently chooses a permitted scientific method. It retains its
        # own agenda, memory, RNG, NEAT network and learned skill policy.
        choices=['invent','recombine','optimize','challenge'];choices=[k for k in choices if (k!='recombine' or len(s.fin_known)>1) and (k!='challenge' or l._challenge_choices(s,anchor))]
        if not choices:return 0.
        temp={'id':c['project'],'anchor':anchor,'goal':c['goal'],'stage':'explore','turns':p['turns'],'evidence':p['evidence'],'proposals':p['proposals'],'solution':p.get('solution')}
        context=(c['goal'],'explore',min(3,len(s.fin_pages)),remaining>=len(l.paths),bool(s.fin_inbox));method=w.choose(s,choices,{k:.16 for k in choices},context,temp)
        # Explicit delegation scope, not takeover of the helper's own project.
        old_project=s.fin_project;old_active=s.fin_active;old_focus=s.fin_focus
        pre=self.pre();before=l.count['simulations'];seq=l.seq;last=None;members=sorted({o.id,*[self.contracts[i]['helper'] for i in self.by_owner[o.id]]});original={'author':s.id,'generation':s.gen,'tick':w.tick,'origin':'synergy_'+method,'team_members':members,'team_owner':o.id,'team_project':c['project'],'contract':c['id']}
        s.fin_project=temp;s.fin_active=anchor;s.fin_focus=c['goal']
        try:
            if method=='challenge':gain=l.challenge(w,s,anchor)
            else:
                parents=[anchor];other=None
                if method=='recombine':j=s.r.choice(sorted(s.fin_known-{anchor}));parents.append(j);other=l.nodes[j]['policy']
                if method=='optimize':
                    lev=s.r.choice((1.5,2.,3.));reserve=s.r.choice((.1,.2,.35));r=native.hedge_lp(l.paths,lev,reserve,w.a.min_retained);l.tool_record(w,s,'synergy_lp',anchor,r);policy=copy.deepcopy(base['policy']);policy.update(short=round(r['short'],5),sale=round(r['sale'],5),leverage=lev,reserve=reserve,trade=1)
                else:policy=fin.invent(base['policy'],s.r,other)
                gain,_=l.add(w,s,policy,parents,'synergy_'+method,'Subproblema delegado: '+c['goal'],original=original)
            last=copy.deepcopy(s.fin_last)
        finally:s.fin_project=old_project;s.fin_active=old_active;s.fin_focus=old_focus
        spent=l.count['simulations']-before;self.observe(s,method,pre);node='S'+str(l.seq) if l.seq>seq else None
        evidence=bool(spent>0 and last and (node or last.get('kind') in ('screen','challenge')))
        if not evidence:self.count['attempts_without_evidence']+=1;return gain
        # Transfer actual published candidate or bounded evidence. Never pay a second time for identical evidence.
        evidence_hash=fin.digest(last);ref=node or last.get('semantic_hash') or anchor
        if (c['project'],evidence_hash) in self.contribution_keys:return gain
        self.contribution_keys.add((c['project'],evidence_hash))
        payload={'contract':c['id'],'project':c['project'],'owner':o.id,'helper':s.id,'members':members,'method':method,'node':node,'anchor':anchor,'ref':ref,'evidence_hash':evidence_hash,'result':last,'simulations':spent,'tick':w.tick}
        wire=native.wire([native.VERSION,native.ACTS['inform'],VERSION,c['id'],c['project'],ref,bytes.fromhex(evidence_hash)]);ack=native.unbind(wire)
        if ack[-1].hex()!=evidence_hash:raise RuntimeError('synergy evidence wire')
        payload['wire']=wire.hex();self.count['wire_bytes']+=len(wire)
        # Payment from sponsor, not treasury/merit, after evidence; finite capacity checked again.
        amount=min(c['price'],max(0.,o.credits-1),max(0.,w.a.credit_cap-s.credits));payload['balances_before']=[o.credits,s.credits]
        if getattr(w,'r7',None):amount=w.r7.transfer(o,s,amount)
        else:o.credits-=amount;s.credits+=amount
        payload['paid']=amount;payload['balances_after']=[o.credits,s.credits]
        c['tasks']+=1;self.count['tasks']+=1;self.count['simulations']+=spent;self.count['transferred_credits']+=amount
        self.contributions.append(payload);self.event('contribution',**{k:v for k,v in payload.items() if k!='tick'});l._fact(s,'synergy_contribution',{'contract':c['id'],'evidence_hash':evidence_hash,'project':c['project'],'node':node});l._fact(o,'synergy_received',{'contract':c['id'],'evidence_hash':evidence_hash,'project':c['project'],'node':node});p.setdefault('synergy_contributions',[]).append({'contract':c['id'],'helper':s.id,'evidence_hash':evidence_hash,'node':node,'method':method});
        if node:
            l._acquire(w,o,node,'synergy_result')
            if node in o.fin_known:l.record_candidate(w,o,node)
            else:p['evidence']+=1;p['evidence_refs'].append(evidence_hash)
        else:
            p['evidence']+=1;p['experiments']+=1;p['evidence_refs'].append(evidence_hash)
            if last.get('kind')=='challenge' and last.get('finding_id') and last['finding_id'] not in o.fin_findings_seen:
                o.fin_cases.append(copy.deepcopy(last));o.fin_findings_seen.add(last['finding_id'])
        l.note(w,s,'synergy_contribution',contract=c['id'],receiver=o.id,node=node,method=method,project=c['project'],evidence_hash=evidence_hash,paid=amount)
        if c['tasks']>=w.a.synergy_tasks:self.close(c,'tasks_complete')
        return gain
    def project_validated(self,s,p):
        i=p.get('solution')
        if not i or p['id'] in self.completed_projects:return
        # Coordination evidence only for a contributed candidate that actually qualified.
        if any(c['node']==i for c in p.get('synergy_contributions',[])):
            self.completed_projects.add(p['id']);self.count['qualified_team_projects']+=1;self.evidence(s,'coordinate',f"{p['id']}:{i}");self.event('qualified_team_project',owner=s.id,project=p['id'],node=i);self.w.reward(s,.12,'finance_coordination',str(p['id'])+':'+i)
    def summary(self,full=False):
        w=self.w;out={'version':VERSION,'enabled':self.enabled,'counts':dict(self.count),'active':[copy.deepcopy(self.contracts[i]) for i in sorted(self.by_helper.values()) if self.contracts[i]['state']=='active'],'pending':sum(self.contracts[i]['state']=='invited' for i in self.by_helper.values()),'invitations':[copy.deepcopy(self.contracts[i]) for i in sorted(self.by_helper.values()) if self.contracts[i]['state']=='invited'],'specialties':dict(C.Counter(s.specialty for s in w.ants.values())),'skill_calibration':{'historical_prior':REFERENCE,'prior_opportunities':40,'cohort_evidence':dict(self.cohort_evidence),'cohort_exposure':dict(self.cohort_exposure)}}
        if full:out.update(contracts=list(self.contracts.values()),contributions=self.contributions,profiles=self.people,profile_changes=self.profile_history)
        return out

def audit_synergy(folder,report):
    """Reconstruct lifecycle, exclusivity, messages, payments and evidence links from journal."""
    seen={};owner=C.defaultdict(set);helpers={};tasks=[];skills=C.Counter();live=set();credits={};max_helpers=report['synergy_settings']['max_helpers'];pending_transfer=None;qualification=set();nodes=report['finance']['nodes']
    with (folder/'runtime_events.jsonl').open() as journal:
        return _audit_rows(journal,report,seen,owner,helpers,tasks,skills,live,credits,max_helpers,qualification,nodes)

def _audit_rows(journal,report,seen,owner,helpers,tasks,skills,live,credits,max_helpers,qualification,nodes):
    recent_credit=C.deque(maxlen=2);skill_keys=set()
    for line in journal:
        r=json.loads(line);e=r['payload'];k=r['event']
        if k=='birth':live.add(e['id']);credits[e['id']]=e['credits']
        elif k=='retire':assert e['id'] not in helpers and not owner[e['id']];live.remove(e['id']);credits.pop(e['id'])
        elif k=='credit_change':credits[e['id']]=e['after'];recent_credit.append(e)
        elif k=='skill_evidence':
            key=(e['id'],e['skill'],e['ref']);assert key not in skill_keys and e['id'] in live and e['skill'] in SKILLS;skill_keys.add(key);skills[e['id'],e['skill']]+=1
        elif k=='synergy_invite':
            c=e['contract'];i=c['id'];o,h=c['owner'],c['helper'];assert i not in seen and o!=h and o in live and h in live and h not in helpers and o not in helpers and not owner[h] and len(owner[o])<max_helpers;packet=native.unbind(bytes.fromhex(c['wire']));assert packet==[native.VERSION,native.ACTS['request'],VERSION,i,o,h,c['project'],c['anchor'],c['goal'],c['price'],c['expires']];seen[i]=copy.deepcopy(c);owner[o].add(i);helpers[h]=i
        elif k=='synergy_accept':
            c=seen[e['contract']];assert c['state']=='invited' and c['helper']==e['helper'];c['state']='active';c['accepted_tick']=r['tick']
        elif k=='synergy_contribution':
            c=seen[e['contract']];assert c['state']=='active' and c['owner']==e['owner'] and c['helper']==e['helper'] and c['project']==e['project'] and c['anchor']==e['anchor'];assert 0<=e['paid']<=c['price'] and e['simulations']>0 and fin.digest(e['result'])==e['evidence_hash'];wire=native.unbind(bytes.fromhex(e['wire']));assert wire==[native.VERSION,native.ACTS['inform'],VERSION,c['id'],c['project'],e['ref'],bytes.fromhex(e['evidence_hash'])]
            assert abs(e['balances_after'][0]-e['balances_before'][0]+e['paid'])<1e-8 and abs(e['balances_after'][1]-e['balances_before'][1]-e['paid'])<1e-8 and e['balances_after']==[credits[c['owner']],credits[c['helper']]]
            if e['paid']>0:assert len(recent_credit)==2 and [x['id'] for x in recent_credit]==[c['owner'],c['helper']] and all(abs(x['delta']-delta)<1e-8 for x,delta in zip(recent_credit,[-e['paid'],e['paid']]))
            if e['node']:assert nodes[e['node']]['author']==c['helper'] and nodes[e['node']]['originator']['contract']==c['id']
            c['tasks']+=1;tasks.append(dict(e,tick=r['tick']))
        elif k=='synergy_close':
            c=seen[e['contract']];assert c['state'] in ('active','invited') and c['tasks']==e['tasks'];c.update(state='closed',reason=e['reason'],end_tick=r['tick']);owner[c['owner']].remove(c['id']);helpers.pop(c['helper'])
        elif k=='synergy_qualified_team_project':qualification.add((e['project'],e['node']))
    s=report['synergy'];assert not helpers and seen=={x['id']:x for x in s['contracts']} and tasks==s['contributions'];assert abs(sum(x['paid'] for x in tasks)-s['counts'].get('transferred_credits',0))<1e-7;assert sum(x['simulations'] for x in tasks)==s['counts'].get('simulations',0)
    for i,v in s['profiles'].items():
        for k,n in v['skills'].items():assert skills[int(i),k]==n
    assert len(qualification)==s['counts'].get('qualified_team_projects',0)
    return {'valid':True,'contracts':len(seen),'contributions':len(tasks),'skill_evidence':sum(skills.values()),'qualified_team_projects':len(qualification),'note':'Lifecycle and recorded evidence verified; no independent replay of each backtest.'}
