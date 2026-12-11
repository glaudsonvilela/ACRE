"""EPISTEME: mission, bounded mentoring, and auditable interpretation. Paper research only."""
import collections as C, copy, hashlib, json, math
import acre_st039_finance_r2 as fin
import athena_gateway as gateway
from athena_genius import gene_score

VERSION='episteme/1.1'
MISSION={'id':'BTC-HEDGE-ALTSIDE-01','objective':'Descobrir proteção BTC mais segura e eficiente que as referências, preservando o BTC inicial, evitando liquidações, reduzindo drawdown e ES, custos e sacrifício da alta.','pdf_sha256':'0ebd8dffc90113621b8ff002dcc0ad58528b4b95c58dc206390f482588b47898','development':'2021–2023 + regimes sintéticos de desenvolvimento','reserve':'2024–2025 histórica reutilizada + regimes sintéticos congelados antes da pesquisa; não é teste prospectivo','data_limits':'CSV diário spot, mark e funding; aproximações intradiárias e de puts, sem cotações históricas de opções ou de 2026.','constraint':'Preservar 100% do BTC inicial e nenhuma liquidação nos cenários avaliados; venda é comparador, não candidata elegível.','references_pdf':{'hold':{'return':.496,'dd':.766},'80_20':{'return':.396,'dd':.638},'puts':{'return':.645,'dd':.761},'trend_2x':{'return':.635,'dd':.454},'trend_3x':{'return':.653,'dd':.440},'sale_trend':{'return':.63014,'dd':.448}},'pdf_window':'2021-03-24 a 2026-09-03; resultados reportados, não reproduzidos pelo CSV local'}

def decode(raw,anchor,ref,finish=None,expanded=False):
    """Strict parse, independent compilation, source preservation, no guessed repairs."""
    import re,random
    from athena_hephaestus import validate_program,policy_tool
    trace={'ref':ref,'raw':raw,'raw_sha256':hashlib.sha256(str(raw).encode()).hexdigest(),'components':[]}
    if finish=='length':trace['error']='truncated';return raw,trace
    try:
        if not isinstance(raw,str) or (not expanded and len(raw)>30000):raise ValueError('size')
        text=raw.strip()
        if text.startswith('```'):
            m=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',text,re.I)
            if not m:raise ValueError('incomplete fence')
            text=m[1]
        obj=json.loads(text,object_pairs_hook=gateway._unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite')))
        if not isinstance(obj,dict):raise ValueError('object')
    except (ValueError,TypeError,RecursionError):trace['error']='invalid JSON';return raw,trace
    def add(source,kind,compiled=None,error=None):
        c={'index':len(trace['components']),'kind':kind,'source':source,'parsed':None,'status':'pending_interpretation','primary':False}
        if compiled is not None:
            try:
                p,m=gateway.response(fin.canonical(compiled),anchor,ref,finish);c.update(parsed=p,gateway=m,compiled_input=compiled)
                if p:c['status']='compiled'
            except (TypeError,ValueError,OverflowError,RecursionError) as e:c['error']=type(e).__name__
        if error:c['error']=error
        trace['components'].append(c);return c
    title=obj.get('hypothesis',obj.get('principle',''))
    def split_policy(a,kind,source):
        # Keep policy and stress test separately, so one invalid item cannot discard the other.
        base={k:a[k] for k in ('patch','policy','claims') if k in a}
        if 'patch' in base or 'policy' in base:
            add(source,kind,dict(base,hypothesis=str(a.get('hypothesis',title))[:900]))
        elif 'claims' in base:add(source,'claims_without_policy',error='NO_POLICY')
        if 'challenge' in a:add(source,'challenge',{'hypothesis':str(a.get('hypothesis',title))[:900],'challenge':a['challenge']})
    split_policy(obj,'legacy', {k:v for k,v in obj.items() if k in ('hypothesis','principle','patch','policy','challenge','claims')})
    artifacts=obj.get('artifacts',[])
    if not isinstance(artifacts,list):add(artifacts,'invalid_artifacts',error='NOT_ARRAY');artifacts=[]
    for a in artifacts[:8]:
        if not isinstance(a,dict):add(a,'invalid_artifact',error='NOT_OBJECT');continue
        kind=a.get('kind');h=str(a.get('title',a.get('text',title)))[:900]
        if kind=='formula' and isinstance(a.get('field'),str) and 'expression' in a:
            add(a,kind,{'hypothesis':h,'patch':{a['field']:a['expression']},**({'claims':a['claims']} if 'claims' in a else {})})
        elif kind=='policy' and any(k in a for k in ('patch','policy','challenge')):split_policy(dict(a,hypothesis=h),kind,a)
        elif kind=='challenge' and 'challenge' in a:add(a,kind,{'hypothesis':h,'challenge':a['challenge']})
        elif kind=='instrument':
            try:
                from r10_instruments import compile_instrument
                compiled=compile_instrument(a,anchor)
                add(a,kind,{'hypothesis':h,'policy':compiled,**({'claims':a['claims']} if 'claims' in a else {})})
            except (KeyError,ValueError,TypeError,RecursionError) as e:add(a,kind,error=str(e)[:120])
        elif kind=='method':
            try:
                program=validate_program(a['program'],'finance');name=a.get('reference','anchor')
                if name!='anchor' and name not in fin.BASELINES:raise ValueError('unknown reference')
                other=anchor if name=='anchor' else fin.BASELINES[name]
                compiled=policy_tool(program,anchor,other,random.Random(int(fin.digest([anchor,a])[:12],16)))
                if compiled==fin.normalize(anchor):raise ValueError('method had no effect')
                add(a,kind,{'hypothesis':h,'policy':compiled,**({'claims':a['claims']} if 'claims' in a else {})})
            except (KeyError,ValueError,TypeError,RecursionError) as e:add(a,kind,error=str(e)[:120])
        else:add(a,kind or 'unknown',error='NO_EXECUTABLE_REPRESENTATION')
    if len(artifacts)>8:add({'count':len(artifacts)-8},'overflow',error='BOUND_8_ARTIFACTS; originals retained in raw')
    for k,v in obj.items():
        if expanded and k=='scientific_analysis':
            c=add(v,'scientific_analysis');c.update(status='unverified_analysis',evidence_status='not_verified')
        elif k not in ('hypothesis','principle','patch','policy','challenge','claims','artifacts'):add(v,'unknown:'+k,error='UNKNOWN_FIELD')
    for c in trace['components']:
        if c.get('parsed'):
            c['primary']=True
            # Legacy single artifact preserves old raw, including textual expression and fence.
            if not expanded and len(trace['components'])==1 and c['kind'] in ('legacy','challenge') and gateway.response(raw,anchor,ref,finish)[0]:return raw,trace
            return fin.canonical(c['compiled_input']),trace
    return raw,trace

class Episteme:
    def __init__(self,w):
        self.w=w;self.nurseries={};self.poverty={};self.traces=[];self.pending=C.defaultdict(C.deque);self.count=C.Counter();self.observations=C.defaultdict(list)
    def nursery(self,i):return i in self.nurseries and self.nurseries[i]['state']=='learning'
    def birth(self,s):
        w=self.w;w.finlab._fact(s,'mission_charter',MISSION)
        if getattr(w.a,'r106',False):
            from r106_telos import CONTRACT,DIGEST
            w.finlab._fact(s,'telos_contract',{'sha256':DIGEST,**CONTRACT})
        if not s.parents:return
        teachers=sorted((p for p in w.ants.values() if p.id!=s.id and not self.nursery(p.id)),key=lambda p:(-p.credits,p.id))[:5]
        assert len(s.parents)==2 and len(teachers)==5
        rec={'id':s.id,'parents':list(s.parents),'teachers':[{'id':p.id,'credits':p.credits} for p in teachers],'start':w.tick,'due':w.tick+w.a.nursery_turns,'state':'learning','gene_at_birth':list(s.gene),'observed_ticks':[],'rows':[],'message_cursor':len(w.meduza.bus.log) if w.meduza else 0}
        self.nurseries[s.id]=rec;w.event('nursery_enroll',id=s.id,parents=rec['parents'],teachers=rec['teachers'],due=rec['due']);w.r7.scene(s.id,'nursery');self.count['enrollments']+=1
    def observe(self,s,action,gain,x,reward):
        if gain<=0 or x is None:return
        for i,r in self.nurseries.items():
            if r['state']=='learning' and s.id in [t['id'] for t in r['teachers']] and len(r['rows'])<256:
                # Actual positive development feedback, not a hidden optimum or a wealth reward.
                r['rows'].append({'teacher':s.id,'tick':self.w.tick,'action':action,'x':x.tolist(),'target':2*float(reward),'gain':float(gain),'gene':list(s.gene)});self.count['observations']+=1
    def graduate(self,s,r):
        import numpy as np,torch
        from r9_plasticity import Replay
        w=self.w;rows=r['rows'];r['state']='graduated';r['graduation_tick']=w.tick;r['observed_teachers']=sorted({x['teacher'] for x in rows});r['metis_accepted']=False;r['meduza_accepted']=False;r['gene_adapted']=False
        # Split by chronological observation; no training on holdout financial paths.
        cut=max(1,int(len(rows)*.70));tr,va=rows[:cut],rows[cut:]
        if len(tr)>=4 and len(va)>=2:
            idx={a:j for j,a in enumerate(w.metis.actions)};old=np.array(s.gene);target=np.mean([v['gene'] for v in tr],axis=0);trial=np.clip(.8*old+.2*target,0,1);hold=np.array([v['gene'] for v in va]);before=float(np.mean((hold-old)**2));after=float(np.mean((hold-trial)**2));r['gene_validation']={'before':before,'after':after,'scope':'imitation of held-out observed mentors, not proof of superior genetic fitness'}
            if after<before:s.gene=trial.tolist();r['gene_adapted']=True
            def example(v):return ('action',np.array(v['x'],dtype=np.float32),v['target'],idx[v['action']])
            examples=[example(v) for v in tr[-24:]];validation=[example(v) for v in va[-12:]]
            def guard(old,new):
                from metis_neural import tensor
                with torch.no_grad():
                    xx=tensor(np.stack([v[1] for v in validation]));yy=tensor([v[2] for v in validation]);ii=[v[3] for v in validation];a=old(xx)[2][range(len(ii)),ii];b=new(xx)[2][range(len(ii)),ii];x=tensor(w.metis.ax[:32]);y=tensor(w.metis.ay[:32]);e0=float((a-yy).square().mean());e1=float((b-yy).square().mean());n0=float((old(x)[0]-y).square().mean());n1=float((new(x)[0]-y).square().mean())
                r['metis_guard']={'action_before':e0,'action_after':e1,'anchor_before':n0,'anchor_after':n1};return e1<e0-1e-8 and n1<=n0+.002
            if w.metis and w.metis.budget():
                r['metis_accepted']=bool(w.metis._step(s,examples,inherit=True,guard=guard));w.metis.replay[s.id].extend(examples)
        if w.meduza:
            z=w.meduza;original=z.replay[s.id];temp=Replay();mentors={p['id'] for p in r['teachers']}
            for entry in z.bus.log[r['message_cursor']:]:
                b=entry['body']
                if b['sender'] in mentors:temp.add(b['snapshot'],.10,'mentor:'+str(b['sender']))
            r['meduza_mentor_examples']=len(temp.rows);prev=z.individual[s.id]['accepted'];z.replay[s.id]=temp
            try:r['meduza_attempted']=z.train_one(s.id)
            finally:z.replay[s.id]=original
            r['meduza_accepted']=z.individual[s.id]['accepted']>prev
            for snap,priority,origin in temp.rows.values():original.add(snap,priority,origin)
        r['gene_after']=list(s.gene);self.count['graduations']+=1;self.count['gene_adapted']+=int(r['gene_adapted']);self.count['metis_accepted']+=int(r['metis_accepted']);self.count['meduza_accepted']+=int(r['meduza_accepted']);w.event('nursery_graduate',id=s.id,observations=len(rows),teachers=r['observed_teachers'],gene_adapted=r['gene_adapted'],metis_accepted=r['metis_accepted'],meduza_accepted=r['meduza_accepted'],gene=s.gene)
    def evolve(self):
        w=self.w;a=w.a
        for s in list(w.ants.values()):
            if s.credits<a.poverty_floor:
                t,m=self.poverty.setdefault(s.id,(w.tick,w.r7.book.minute))
                if w.tick-t>=a.poverty_grace and w.r7.book.minute>m and not s.pending and not w.r7.book.escrow(s.id):
                    if self.nursery(s.id):self.nurseries[s.id]['state']='retired'
                    w.retire(s,'insufficient_energy_persistent');self.count['poverty_deaths']+=1
            else:self.poverty.pop(s.id,None)
        for i,r in self.nurseries.items():
            if self.nursery(i):r['observed_ticks'].append(w.tick)
        for i,r in self.nurseries.items():
            if self.nursery(i) and w.tick>=r['due'] and i in w.ants:self.graduate(w.ants[i],r);break
        if len(w.ants)>=a.max_population or w.tick%a.birth_spacing:return
        if getattr(w,'r104',None):
            from r92_runtime import available_memory,GIB
            if w.r104.fraction()>=.92 or available_memory()<2*GIB:return
        adults=[s for s in w.ants.values() if not self.nursery(s.id)]
        eligible=[s for s in adults if not s.pending and not w.r7.book.escrow(s.id) and s.turns_offered>=a.selection_min_turns and (getattr(w,'logos',None) or s.merit>0) and s.credits>=a.parent_min_credits]
        if len(adults)<5 or len(eligible)<2 or w.r7.book.accounts['treasury']+w.r7.book.accounts.get('fund:birth',0)<2000:return
        score=w.r104.reproduction_score if getattr(w,'r104',None) else lambda s:gene_score(w,s)
        p=max(eligible,key=lambda s:(score(s),-w.genius.parent_uses[s.id],s.id));q=max((s for s in eligible if s.id!=p.id),key=lambda s:(score(s)+.15*sum(abs(x-y) for x,y in zip(s.gene,p.gene))/len(p.gene)-.1*bool(set(s.parents)&set(p.parents) or p.id in s.parents or s.id in p.parents),-w.genius.parent_uses[s.id],s.id))
        if w.neat:w.neat_conf.genome_config.innovation_tracker.reset_generation()
        w.birth(p,q)
    def interpret(self,req,raw,finish):
        anchor=self.w.finlab.nodes[req['question']['node']]['policy']
        if getattr(self.w,'r104',None):
            from r104_prometheus import decode_transport
            s=self.w.ants.get(req['id'])
            if getattr(self.w,'logos',None) and s is not None:converted,t=self.w.logos.decode(s,raw,anchor,req['ref'],finish,decode)
            else:converted,t=decode_transport(raw,anchor,req['ref'],finish,decode)
            t['project_id']=req['question'].get('project',{}).get('id')
            if getattr(self.w,'logos',None):self.w.logos.archive(s,t)
        else:converted,t=decode(raw,anchor,req['ref'],finish,expanded=bool(getattr(self.w.a,'olympus_arm',None)))
        t['recipient']=req['id'];t['anchor']=req['question']['node'];t['tick']=self.w.tick;self.traces.append(t);return converted,t
    def received(self,req,t,record,s):
        for c in t['components']:
            if c['primary']:
                c['status']='executed_or_reused' if record.get('node') or record.get('episteme_challenge_executed') else 'compiled_not_executed';c['node']=record.get('node');c['checks']=record.get('claim_checks',[]);c['scope']='development';c['evidence_status']='observed_development' if c['status']=='executed_or_reused' else 'not_verified';c['teacher_examples_added']=record.get('teacher_examples_added',0)
                if s:
                    self.register_method(s,t,c,record.get('new_full_evaluation',False))
                    if getattr(self.w,'logos',None):self.w.logos.instrument(s,t,c,record.get('new_full_evaluation',False))
            elif c.get('parsed') and s:
                if len(self.pending[s.id])<32:self.pending[s.id].append((t,c));c['status']='queued'
                else:c['status']='compiled_queue_full'
        self.count['responses']+=1
        if s:
            pending=[{'ref':t['ref'],'component':c['index'],'kind':c['kind'],'status':c['status'],'errors':c.get('gateway',{}).get('errors',[]),'error':c.get('error'),'source_excerpt':str(c.get('source',''))[:450]} for c in t['components'] if c['status'] in ('pending_interpretation','compiled_not_executed','compiled_queue_full') or c.get('gateway',{}).get('errors')]
            self.count['unresolved_components']+=len(pending)
            for v in pending[:8]:self.w.finlab.registry.event('prometheus_pending_component',scope=self.w.finlab.scope_for(s),author=s.id,tick=self.w.tick,component_record=v)
    def feedback(self,s):
        return [{'ref':t['ref'],'component':c['index'],'kind':c['kind'],'errors':c.get('gateway',{}).get('errors',[])[:3],'source_excerpt':str(c.get('source',''))[:350]} for t in self.traces[-8:] if t['recipient']==s.id for c in t['components'] if c['status'] in ('pending_interpretation','compiled_not_executed','compiled_queue_full') or c.get('gateway',{}).get('errors')][-2:]
    def register_method(self,s,t,c,new):
        # Only measured new nodes qualify as method evidence. No extra monetary reward.
        w=self.w;l=w.finlab;i=c.get('node')
        if c['kind']!='method' or not i or not new:return
        n=l.nodes[i]
        if n['origin']!='prometheus' or n['question_ref']!=t['ref'] or 'method_id' in n:return
        key=w.workshop.register(s,'finance',c['source']['program'],[])
        n['method_id']=key;c['method_id']=key
        gain=float(fin.clip(n['delta'],-.5,.5));success=bool(n['admissible'] and n['delta']>.002 and n['train']['quality']>l.nodes[l.reference]['train']['quality']+.002)
        w.workshop.observe(s,key,gain,{'node':i,'anchor':t['anchor'],'new_full_evaluation':True,'origin':'prometheus','question_ref':t['ref'],'reference':c['source'].get('reference','anchor')},success)
        w.workshop.count['finance_trials']+=1;self.count['prometheus_methods_tested']+=1
        c['method_verified_development']=success
    def consume(self,s,remaining):
        queue=self.pending[s.id];l=self.w.finlab;w=self.w
        if not queue or remaining<len(l.paths)+3:return None
        t,c=queue.popleft();s.r104_episteme_consumed=True;p=c['parsed'];anchor=t['anchor'];l.remember(s,anchor,l.nodes[anchor]['train']);gain=0.;before=l.count['simulations'];before_seq=l.seq;node=None
        if p['challenge']:gain+=l.challenge(w,s,anchor,p['challenge'],t['ref'])
        if p['policy']:
            g,node=l.add(w,s,p['policy'],[anchor],'prometheus',p['hypothesis'],t['ref']);gain+=g
        c.update(status='executed_or_reused' if node or l.count['simulations']>before else 'no_new_experiment',node=node,simulations=l.count['simulations']-before,scope='development')
        c['evidence_status']='observed_development' if node or c['simulations'] else 'not_verified'
        if node:
            self.register_method(s,t,c,l.seq>before_seq)
            if getattr(w,'logos',None):w.logos.instrument(s,t,c,l.seq>before_seq)
            if getattr(w,'r104',None) and s.fin_project and s.fin_project.get('id')==t.get('project_id'):l.record_candidate(w,s,node)
            c['checks']=[dict(k,actual=l.nodes[node]['train'][k['metric']],ok=gateway.compare(l.nodes[node]['train'][k['metric']],k['op'],k['value'])) for k in p['claims']]
            if c['checks'] and w.metis:
                k='mock_teacher_examples' if w.a.mock_api else 'verified_teacher_examples';b=w.metis.count[k];w.metis.teacher(s,node,c['checks'],w.a.mock_api);c['teacher_examples_added']=w.metis.count[k]-b
        w.event('episteme_artifact',id=s.id,question_ref=t['ref'],component=c['index'],status=c['status'],node=node);return gain
    def mission_result(self):
        # This selection was frozen on development, before looking at reserve outcomes.
        l=self.w.finlab;f=l.frozen
        if not f:return {'status':'not_evaluated'}
        i=f['dev_selected'];ref=f['reference'];keys=('return_mean','drawdown_worst','es95_daily_mean','costs_mean','spot_min','liquidations','upside_capture','put_proxy_days')
        rows=f['rows'];a,b=rows[i],rows[ref];eps=1e-8
        eligible=bool(l.nodes[i]['author'] and i in f['qualified_before_holdout'] and l.feasible(a))
        def dominates(x,y):return x['return_mean']>=y['return_mean']-eps and x['drawdown_worst']<=y['drawdown_worst']+eps and x['es95_daily_mean']<=y['es95_daily_mean']+eps and x['costs_mean']<=y['costs_mean']+eps and x['upside_capture']>=y['upside_capture']-eps and (x['return_mean']>y['return_mean']+eps or x['drawdown_worst']<y['drawdown_worst']-eps or x['es95_daily_mean']<y['es95_daily_mean']-eps or x['costs_mean']<y['costs_mean']-eps or x['upside_capture']>y['upside_capture']+eps)
        groups={k:{'candidate':{m:v[m] for m in keys},'reference':{m:f['by_source'][ref][k][m] for m in keys},'admissible':l.feasible(v),'dominates_reference':dominates(v,f['by_source'][ref][k])} for k,v in f['by_source'][i].items()}
        return {'status':'superior_in_evaluated_scope' if eligible and dominates(a,b) and all(v['admissible'] and v['dominates_reference'] for v in groups.values()) else 'superiority_not_demonstrated','candidate':i,'reference':ref,'candidate_is_qualified_new':eligible,'candidate_metrics':{k:a[k] for k in keys},'reference_metrics':{k:b[k] for k in keys},'by_source':groups,'options_are_proxies':bool(a['put_proxy_days'] or b['put_proxy_days']),'rule':'Preselected qualified candidate; each source group must also dominate; preserve upside capture; full spot, no liquidation, no worse return/drawdown/ES/cost and strictly better at least one, compared to development-selected reference; historical reserved windows reused; not prospective investment evidence.'}
    def summary(self,full=False):
        w=self.w;l=w.finlab;cs=[c for t in self.traces for c in t['components']];r={'mission':MISSION,'counts':dict(self.count),'nursery':[{'id':i,'state':x['state'],'teachers':x['teachers'],'due':x['due'],'observations':len(x['rows']),'observed_ticks':len(x['observed_ticks'])} for i,x in self.nurseries.items()],'response_components':dict(C.Counter(c['status'] for c in cs)),'teacher_examples_added':sum(c.get('teacher_examples_added',0) for c in cs),'claims_checked':sum(len(c.get('checks',[])) for c in cs),'claims_supported':sum(k['ok'] for c in cs for k in c.get('checks',[])),'frontier_count':len(l.pareto),'frontier':[{'id':i,'author':l.nodes[i]['author'],'metrics':{k:l.nodes[i]['train'][k] for k in ('return_mean','drawdown_worst','quality','spot_min','liquidations','costs_mean','es95_daily_mean','upside_capture','put_proxy_days')}} for i in l.pareto[:24] if i in l.nodes]}
        if full:r['nursery_records']=list(self.nurseries.values());r['responses']=self.traces;r['mission_result']=self.mission_result()
        return r
    def audit(self):
        for i,r in self.nurseries.items():
            assert len(r['parents'])==2 and len(r['teachers'])==5 and i not in {p['id'] for p in r['teachers']}
            assert all(x['teacher'] in {p['id'] for p in r['teachers']} and x['tick']>r['start'] and x['gain']>0 for x in r['rows'])
            if r['state']=='graduated':assert r['graduation_tick']>=r['due']
        assert all(t['raw_sha256']==hashlib.sha256(str(t['raw']).encode()).hexdigest() for t in self.traces)
        assert len(self.w.ants)<=self.w.a.max_population
        return {'passed':True,'scope':'nursery identities, observation provenance, raw response hashes; not scientific superiority'}
