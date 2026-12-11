"""Era pressure and evidence-bound project resolution. No reserved-data feedback or age-based deaths."""
import collections as C, copy, math, time, json
from pathlib import Path
import acre_st039_finance_r2 as fin

class Evolution:
    def __init__(self,w):
        self.w=w;self.era=0;self.last_eval=-1;self.samples={};self.strikes={};self.records=[];self.dossiers=[];self.count=C.Counter();self.recovery={};self.prior_queue=[];self.prior_source=None;self.transfers=C.deque();self.transfer_links={}
        self.load_prior()

    def load_prior(self):
        path=getattr(self.w.a,'r104_prior',None)
        if not path:return
        data=json.loads(Path(path).read_text());body=data['body']
        if data['sha256']!=fin.digest(body):raise ValueError('prior backlog hash mismatch')
        if body['version']=='r104-research-continuity/1':
            items=list(body.get('unassigned_prior',[]));prior_ids={str(p['id']) for p in items}
            for d in body.get('dossiers',[]):
                if d['outcome']!='deferred_insufficient_evidence' or str(d['project']['id']) in body.get('transferred_projects',{}):continue
                p=d['project']
                if str(p.get('prior_project',{}).get('id')) in prior_ids:continue
                items.append({'id':str(body.get('campaign','previous'))+':'+str(p['id']),'author':p['author'],'goal':p['goal'],'anchor':{'id':p['anchor'],'policy':d['anchor_policy']},
                              'candidates':[{'id':r['id'],'policy':r['policy'],'goal_delta':r['goal_delta']} for r in d['measured_candidates']],
                              'solution':p.get('solution'),'evidence':p.get('evidence',0)})
            self.prior_queue=items
        elif body['version']=='r104-prior/1':self.prior_queue=list(body['projects'])
        else:raise ValueError('invalid prior backlog version')
        if len(self.prior_queue)>10000:raise ValueError('prior backlog too large')
        self.prior_source=data['sha256']
        # Previous metrics are used only to select what to re-measure, never as new evidence.
        self.prior_queue.sort(key=lambda p:(bool(p.get('solution')),p.get('evidence',0),str(p['id'])),reverse=True)
    def attach_prior(self,s):
        if self.final_admission_closed() or not self.prior_queue or self.count['prior_projects_admitted']>=self.w.a.r104_prior_limit:return
        p=s.fin_project;src=self.prior_queue.pop(0)
        if src['goal'] not in ('drawdown','return','funding','spot','liquidations'):raise ValueError('prior goal')
        candidates=sorted(src['candidates'],key=lambda r:(r['id']==src.get('solution'),r.get('goal_delta',0)),reverse=True)
        # Re-evaluate a bounded representative set; preserve every original item in the source archive.
        items=[src['anchor'],*candidates[:8]]
        self.recovery[p['id']]={'source':src,'items':items,'cursor':0,'attempts':0}
        p['goal']=src['goal'];p['prior_project']={'id':src['id'],'author':src['author'],'source_sha256':self.prior_source,'planned':len(items),'recovered':0}
        self.count['prior_projects_admitted']+=1
        self.w.event('r104_prior_admitted',id=s.id,project=p['id'],previous_project=src['id'],planned=len(items))
    def recovering(self,s):return s.fin_project.get('id') in self.recovery
    def recover(self,s):
        w=self.w;l=w.finlab;p=s.fin_project;rec=self.recovery[p['id']]
        j=rec['cursor'];item=rec['items'][j];anchor=p['anchor']
        l.remember(s,anchor,l.nodes[anchor]['train'])
        gain,node=l.add(w,s,item['policy'],[anchor],'prior_archive','Prior development policy: re-measured; no inherited evidence or invention credit.',review=True,
            original={'author':0,'generation':0,'tick':0,'origin':'prior_archive','external_node':str(item['id']),'seed_digest':self.prior_source})
        if not node:
            rec['attempts']+=1
            if rec['attempts']<2:return gain
            if j==0:
                p['prior_anchor_failed']=True
                self.recovery.pop(p['id']);self.prior_queue.append(rec['source']);return gain
            self.count['prior_candidates_unavailable']+=1
        elif j==0:
            p['anchor']=node;s.fin_active=node;l.remember(s,node,l.nodes[node]['train'])
        else:
            l.record_candidate(w,s,node);self.count['prior_candidates_remeasured']+=1
        rec['cursor']+=1;rec['attempts']=0;p['prior_project']['recovered']=rec['cursor']
        if rec['cursor']>=len(rec['items']):
            self.recovery.pop(p['id']);self.count['prior_agendas_remeasured']+=1
        return gain
    def transfer(self,s):
        if not self.transfers:return False
        l=self.w.finlab;src=self.transfers.popleft();p=copy.deepcopy(src)
        l.project_seq+=1;p.update(id=l.project_seq,author=s.id,start=self.w.tick,turns=0)
        p['continued_from']=src['id'];p.pop('resolution_started',None)
        self.transfer_links[str(src['id'])]=p['id']
        p['previous_synergy_contributions']=p.pop('synergy_contributions',[]);p.pop('synergy_invited',None)
        l.remember(s,p['anchor'],l.nodes[p['anchor']]['train'])
        s.fin_project=p;s.fin_focus=p['goal'];l.goal_requests[s.id]=p['goal'];l.count['projects_started']+=1
        l.note(self.w,s,'project_start',project=copy.deepcopy(p));l.registry.event('project_start',scope=l.scope_for(s),**p)
        self.count['project_transfers']+=1;self.w.event('r104_project_transfer',id=s.id,project=p['id'],previous_project=src['id']);return True

    def fraction(self):
        w=self.w;a=w.a
        if a.mock_api:return min(1.,max(0.,w.tick/max(1,a.ticks)))
        return min(1.,max(0.,(time.monotonic()-w.api_started_at)/max(1.,a.minutes*60*(1-a.evaluation_reserve))))
    def closing(self):return self.fraction()>=5/6
    def final_admission_closed(self):return self.closing()
    def eligible_candidates(self,s,details=False):
        w=self.w;l=w.finlab;p=s.fin_project
        if not p or p.get('anchor') not in l.nodes:return []
        base=l.nodes[p['anchor']]['train'];scope=l.scope_for(s);rows=[];seen=set()
        for i in dict.fromkeys([*p.get('hypotheses',[]),*p.get('failed_candidates',[]),p.get('solution')]):
            if i not in l.nodes or i==p['anchor'] or l.scope_by_node.get(i) not in (scope,'baseline'):continue
            n=l.nodes[i];m=n['train'];sig=m.get('signature',n['semantic_hash'])
            if n['semantic_hash'] in seen:continue
            seen.add(n['semantic_hash']);g=l._goal_delta(p['goal'],base,m)
            bank=l.qualifications.get((scope,i,p['anchor'],p['goal']),[])
            suitable=bool(l.feasible(m) and m['liquidations']==0 and g>1e-5 and __import__('r108_logistikos').qualifies_tradeoff(m,base))
            state='failed_stress' if any(not z['passed'] for z in bank) else 'qualified' if suitable and len(bank)==len(l.qualification_specs) and bank else 'awaiting_stress' if suitable else 'not_admissible_or_no_goal_gain'
            rows.append({'id':i,'semantic':n['semantic_hash'],'signature':sig,'goal_delta':g,'state':state,
                         'policy':copy.deepcopy(n['policy']) if details else n['policy'],'metrics':copy.deepcopy(m) if details else m,'qualification':copy.deepcopy(bank) if details else bank})
        return rows
    def resolve(self,s,force=False):
        w=self.w;l=w.finlab;p=s.fin_project
        if not p:return False
        if p.get('prior_anchor_failed'):
            l.close_project(w,s,'deferred_insufficient_evidence');return True
        if self.recovering(s):return False
        if not (force or self.closing() or p['turns']>=l.project_turn_limit):return False
        if not p.get('resolution_started'):
            p['resolution_started']=w.tick;self.count['resolution_phases']+=1;w.event('r104_resolution_started',id=s.id,project=p['id'])
        rows=self.eligible_candidates(s)
        passed=[r for r in rows if r['state']=='qualified']
        if passed:
            if not force and self.has_pending(s):return False
            r=max(passed,key=lambda x:(x['goal_delta'],x['id']));p['solution']=r['id'];p['qualification_passed']=True;l.qualified.add(r['id'])
            l.close_project(w,s,'validated_development');return True
        viable=[r for r in rows if r['state']=='awaiting_stress']
        if viable:
            r=max(viable,key=lambda x:(len(x['qualification']),x['goal_delta'],x['id']))
            p['solution']=r['id'];p['qualification_failed']=False;p['stage']='verify';return False
        # This is a bounded negative result, NOT a proof that the goal is impossible.
        if len({r['signature'] for r in rows})>=8 and not self.has_pending(s):
            p['solution']=None;p['qualification_passed']=False
            l.close_project(w,s,'no_qualified_solution_among_tested');return True
        return False
    def has_pending(self,s):
        p=s.fin_project;ep=getattr(self.w,'episteme',None)
        return bool(s.pending or (ep and any(t.get('project_id')==p.get('id') for t,c in ep.pending.get(s.id,[]))))
    def disposition(self,s,outcome):
        p=s.fin_project
        if not p:return outcome
        if outcome.startswith('inconclusive') or outcome=='interrupted_retirement':
            rows=self.eligible_candidates(s)
            if not self.recovering(s) and not p.get('prior_anchor_failed') and not self.has_pending(s) and len({r['signature'] for r in rows})>=8 and all(r['state'] in ('failed_stress','not_admissible_or_no_goal_gain') for r in rows):
                outcome='no_qualified_solution_among_tested'
            else:outcome='deferred_insufficient_evidence'
        return outcome
    def record(self,s,outcome):
        p=s.fin_project;rows=self.eligible_candidates(s,details=True);l=self.w.finlab
        rec={'project':copy.deepcopy(p),'outcome':outcome,'tick':self.w.tick,
             'anchor_policy':copy.deepcopy(l.nodes[p['anchor']]['policy']),
             'anchor_metrics':copy.deepcopy(l.nodes[p['anchor']]['train']),
             'scope':l.scope_for(s),'context':l.context,'measured_candidates':rows,
             'next_action':'re-evaluate anchor and candidates on development before resuming; no reserve results' if outcome=='deferred_insufficient_evidence' else None}
        self.dossiers.append(rec);self.count[outcome]+=1
        pending=self.recovery.pop(p['id'],None)
        if pending:self.prior_queue.append(pending['source'])
        if outcome=='deferred_insufficient_evidence' and getattr(self.w,'r104_retiring',False) and not pending and not p.get('prior_anchor_failed'):
            self.transfers.append(copy.deepcopy(p))
        self.w.event('r104_project_disposition',id=s.id,project=p['id'],outcome=outcome,distinct_measured=len(rows),dossier_sha256=fin.digest(rec))
    def export(self):
        from athena_sophia import atomic
        body={'version':'r104-research-continuity/1','context':self.w.finlab.context,'campaign':str(self.w.folder.name),'dossiers':self.dossiers,'unassigned_prior':self.prior_queue,'transferred_projects':self.transfer_links,'scope':'development only'}
        atomic(self.w.folder/'r104_research_continuity.json',{'body':body,'sha256':fin.digest(body)})
    def snapshot(self,s):
        return (s.turns_offered,dict(s.skills),dict(s.skill_exposure))
    def select(self):
        """Compare demonstrated contributions in rolling era windows, not wealth or raw activity.
        Selection only after two sufficiently observed weak windows; no retirement of nursery,
        pending or active verified candidate, protected rare specialties; no forced deaths."""
        w=self.w;a=w.a
        era=min(3,int(4*self.fraction()))
        if era!=self.era:
            self.era=era;w.event('r104_era',era=era+1,fraction=self.fraction(),population=len(w.ants))
        # Two evaluations per era; one selection window requires enough actual opportunities.
        window=min(7,int(8*self.fraction()))
        if window==self.last_eval:return
        self.last_eval=window
        adults=[s for s in w.ants.values() if not w.episteme.nursery(s.id)]
        eligible=[];groups=C.Counter(s.specialty for s in adults)
        for s in adults:
            old=self.samples.get(s.id);new=self.snapshot(s);self.samples[s.id]=new
            if not old:continue
            turns=new[0]-old[0];skills={k:new[1].get(k,0)-old[1].get(k,0) for k in ('create','math','audit','mentor','coordinate')}
            if turns<max(12,a.selection_min_turns):
                self.strikes[s.id]=0;continue
            from athena_synergy import REFERENCE
            exposures={k:max(0,new[2].get(k,0)-old[2].get(k,0)) for k in skills}
            rates=[weight*max(0,skills[k])/max(1.,exposures[k]*REFERENCE[k]) for k,weight in {'create':2.,'math':1.5,'audit':1.,'mentor':1.5,'coordinate':2.}.items()]
            score=max(rates)+.2*sum(rates)
            eligible.append((s,score,turns,skills))
        if not eligible:return
        rates=sorted(x[1] for x in eligible)
        # Higher percentile and quota as pressure increases; floor relative to demonstrated cohort.
        threshold=rates[int((len(rates)-1)*[.15,.25,.35,.45][era])]
        cap=math.floor(len(adults)*[0,.02,.04,.06][era]);removed=[]
        for s,score,turns,skills in sorted(eligible,key=lambda x:(x[1],x[0].id)):
            weak=score<threshold or (threshold==0 and score==0 and rates[-1]>0)
            self.strikes[s.id]=self.strikes.get(s.id,0)+1 if weak else 0
            if self.fraction()>=.92 or len(removed)>=cap or self.strikes[s.id]<2 or not weak or len(w.ants)<=max(20,a.population//2):continue
            if s.pending or w.r7.book.escrow(s.id) or groups[s.specialty]<=2 or s.fin_project.get('solution') or self.recovering(s):continue
            # Protect ongoing collaboration and avoid removing potential mentors mid-contract.
            if s.id in w.synergy.by_helper or w.synergy.by_owner.get(s.id):continue
            groups[s.specialty]-=1
            w.r104_retiring=True
            try:w.retire(s,'r104_scientific_selection')
            finally:w.r104_retiring=False
            removed.append(s.id);self.count['selection_deaths']+=1
        rec={'era':era+1,'window':window,'tick':w.tick,'threshold':threshold,'retirement_cap':cap,'removed':removed,
             'rates':[{'id':s.id,'score':v,'turns':t,'evidence_delta':k,'weak_windows':self.strikes.get(s.id,0)} for s,v,t,k in eligible]}
        self.records.append(rec);w.event('r104_selection',**{k:v for k,v in rec.items() if k!='tick'})
    def reproduction_score(self,s):
        from athena_genius import gene_score
        from athena_synergy import REFERENCE
        rates=[min(2.,s.skills.get(k,0)/max(1.,s.skill_exposure.get(k,0)*REFERENCE[k])) for k in REFERENCE]
        return .55*gene_score(self.w,s)+.3*max(rates)+.15*sum(rates)/len(rates)-.03*self.w.genius.parent_uses[s.id]
    def summary(self,full=False):
        r={'era':self.era+1,'fraction':self.fraction(),'closing':self.closing(),'prior_backlog_remaining':len(self.prior_queue),'transfers_pending':len(self.transfers),'counts':dict(self.count),'last_selection':self.records[-1] if self.records else None}
        if full:r['selection_records']=self.records
        return r


def audit_evolution(folder,report):
    """Bind dispositions to measured development records, not claims or holdout scores."""
    packet=json.loads((Path(folder)/'r104_research_continuity.json').read_text());body=packet['body']
    assert packet['sha256']==fin.digest(body),'continuity hash'
    assert body['scope']=='development only'
    projects={p['id']:p for p in report['finance']['projects']}
    nodes=report['finance']['nodes']
    banks={(r['scope'],r['node'],r['anchor'],r['goal']):r['tests'] for r in report['finance']['qualification_records']}
    dossiers=body['dossiers'];seen=set();counts=C.Counter()
    for d in dossiers:
        p=d['project'];i=p['id'];out=d['outcome']
        assert i in projects and i not in seen and out==projects[i]['outcome'],'project disposition'
        seen.add(i);counts[out]+=1
        assert d['anchor_policy']==nodes[p['anchor']]['policy'] and d['anchor_metrics']==nodes[p['anchor']]['train'],'anchor evidence'
        for r in d['measured_candidates']:
            n=nodes[r['id']]
            assert r['policy']==n['policy'] and r['metrics']==n['train'],'candidate evidence'
            bank=banks.get((d['scope'],r['id'],p['anchor'],p['goal']),[])
            assert r['qualification']==bank[:len(r['qualification'])],'qualification evidence'
        if out=='no_qualified_solution_among_tested':
            assert len({r['signature'] for r in d['measured_candidates']})>=8
            assert all(r['state'] in ('failed_stress','not_admissible_or_no_goal_gain') for r in d['measured_candidates'])
        if out=='validated_development':
            bank=banks.get((d['scope'],p['solution'],p['anchor'],p['goal']),[])
            assert len(bank)==len(report['finance']['qualification_specs']) and bank and all(x['passed'] for x in bank),'positive conclusion lacks qualification'
    assert seen==set(projects),'project coverage'
    removed=[]
    for r in report['r104']['selection_records']:
        assert 1<=r['era']<=4 and len(r['removed'])<=r['retirement_cap'],'era quota'
        assert r['era']!=1 or not r['removed'],'era 1 selection'
        for i in r['removed']:
            assert i not in removed,'duplicate death'
            assert any(q['id']==i and q['turns']>=12 and q['weak_windows']>=2 for q in r['rates']),'unsupported selection'
            removed.append(i)
    assert len(removed)==report['r104']['counts'].get('selection_deaths',0)
    assert not set(removed)&{x['id'] for x in report['genealogy']}
    return {'passed':True,'dossiers':len(dossiers),'dispositions':dict(counts),'selection_deaths':len(removed),'prior_remaining':len(body['unassigned_prior']),'continuity_sha256':packet['sha256']}
