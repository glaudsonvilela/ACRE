#!/usr/bin/env python3
"""ATHENA R2: isolated scientific runtime. No ecological world, orders or arbitrary code."""
from __future__ import annotations
import shutil
import argparse, collections as C, concurrent.futures as F, copy, getpass, hashlib, json, math, os, random, signal, subprocess, sys, threading, time, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlparse
import acre_st039_finance_r2 as fin
import acre_st039_native as native
import acre_st039_memory_r4 as mem
from athena_sophia import Lab, TIERS, library, need, atomic, PDF_HASH
from athena_core import Cost, Ledger, Journal
from athena_legacy_primitives import proof, verify_proof, CONFIG
from athena_prometheus import PrometheusMethods
from athena_review import audit_reviews
from athena_synergy import Synergy, audit_synergy
from athena_economy import Economy, audit_economy
from athena_hephaestus import Workshop, audit_workshop
from athena_forecast import ForecastBook
from athena_genius import Genius, select_partner, gene_score, audit_inheritance
ROOT=Path(__file__).resolve().parent
VERSION='ACRE-ST040-ATHENA-R10.0-DISCOVERY'
ACTIONS=('read','doc_check','doc_compare','source','risk','symbolic','invent','recombine','optimize','sensitivity','reformulate','review','challenge','qualify','replicate','question','teach','archive','finding','prior','delegate','assist','leave_team','instrument','math_bench','forecast')
GOALS=('drawdown','return','funding','spot','liquidations')
MODES=('full','solo','no_culture','no_learning','no_merit','no_prometheus','fixed','random','no_genetics','programmatic','no_synergy','asexual','no_heritage','asexual_no_heritage')
STOP=False

def finite(v):return math.isfinite(v)
def cfg(a):return {k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items() if k!='key'}

def provider_call(key, model, prompt, timeout, max_tokens):
    """Isolated wall-time bounded process; key via stdin, never command line or report."""
    d=dict(key=key,model=model,prompt=prompt,timeout=timeout,max_tokens=max_tokens)
    p=subprocess.run([sys.executable,str(ROOT/'athena_api_worker.py')],input=json.dumps(d),text=True,capture_output=True,timeout=timeout+1,check=False)
    if p.returncode:raise RuntimeError('API_CHILD_FAILED')
    r=json.loads(p.stdout)
    if not r.get('ok'):raise RuntimeError(str(r.get('error','API_ERROR'))[:70])
    return r['response']

def mock_call(key,model,prompt,timeout,max_tokens):
    return {'raw':json.dumps({'hypothesis':'FIXTURE: stress of margin; test explicitly','challenge':{'kind':'gap','shock':1.8,'cost':2.0},'patch':{'short':.17},'claims':[{'metric':'spot_min','op':'ge','value':.8}]}),'tokens':min(len(prompt.encode())//4+32,4096),'prompt_tokens':len(prompt.encode())//4,'completion_tokens':32,'reasoning_tokens':0,'thinking_requested':False,'finish_reason':'stop','returned_model':'MOCK_ONLY'}

class Scientist:
    def __init__(self,w,i,parent=None,partner=None):
        self.id=i;self.parents=[v.id for v in (parent,partner) if v is not None];self.parent=parent.id if parent else None;self.gen=max(v.gen for v in (parent,partner) if v is not None)+1 if parent else 0;self.born=w.tick
        self.r=random.Random(w.seed*100003+i*37);self.gene=[self.r.random() for _ in ACTIONS] if parent is None or w.mode=='no_genetics' else [fin.clip((self.r.choice((v,partner.gene[j])) if partner else v)+self.r.gauss(0,.12),0,1) for j,v in enumerate(parent.gene)]
        self._world=w;self._credits=float(w.a.initial_credits);self.merit=0.;self.life_spent=0;self.turns_offered=0;self.last_offered=-1;self.ask_after=0;self.questions=0;self.question=None;self.last_consult=None
        self.fin_project={};self.fin_findings_seen=set();self.fin_pages=set();self.fin_checked=set();self.fin_known={w.finlab.baselines['hold_80_20']};self.fin_active=w.finlab.baselines['hold_80_20'];self.fin_scores={self.fin_active:w.finlab.nodes[self.fin_active]['train']['quality']};self.fin_inbox=C.deque(maxlen=12);self.fin_q={};self.fin_last={};self.fin_stagnation=0;self.fin_question=None;self.fin_mentored=set();self.fin_dialog_recent={};self.fin_doc_pairs=set();self.fin_cases=C.deque(maxlen=12);self.fin_evidence=C.deque(maxlen=8);self.fin_math={};self.fin_focus='drawdown';self.fin_lab_turns=0;self.fin_action_tick=-1;self.fin_activity='';self.hire_tick=-1;self.hire_event='';self.native_dna={'ontology_version':native.VERSION,'concepts':native.CONCEPTS,'capabilities':native.CAPABILITIES};self.fin_answers_seen=set();self.fin_query_attempts=C.Counter()
        self.replay=C.deque(maxlen=96);self.residual=[0.]*len(ACTIONS);self.pending=None;self.last_q=None;self.genome=None;self.network=None
        if w.neat:
            # NEAT-Python creates and mutates a real topology. No LLM-weight training.
            g=w.neat.DefaultGenome(i)
            if parent and parent.genome is not None and w.mode!='no_genetics':
                if partner is not None and partner.genome is not None:
                    # Actual NEAT crossover aligns homologous genes by innovation; fitness is a development proxy.
                    a,b=copy.deepcopy(parent.genome),copy.deepcopy(partner.genome);a.fitness=gene_score(w,parent);b.fitness=gene_score(w,partner)
                    g.configure_crossover(a,b,w.neat_conf.genome_config);w.stats['neat_crossovers']+=1
                else:g=copy.deepcopy(parent.genome);g.key=i
                g.mutate(w.neat_conf.genome_config)
            else:g.configure_new(w.neat_conf.genome_config)
            self.genome=g;self.network=w.neat.nn.FeedForwardNetwork.create(g,w.neat_conf);w.stats['neat_genomes']+=1;w.stats['neat_mutations']+=int(parent is not None and w.mode!='no_genetics')
        w.finlab.init_brain(self,w.tick)

    @property
    def credits(self):return self._credits
    @credits.setter
    def credits(self,value):
        value=float(value)
        need(finite(value) and value>=-1e-9,'invalid digital credit')
        if getattr(self._world,'r7',None) and self.id in self._world.r7.book.live:
            self._world.r7.debit(self,value);return
        delta=value-self._credits
        if delta:
            self._world.event('credit_change',id=self.id,before=self._credits,after=value,delta=delta)
            self._world.debits-=delta
            self._credits=value

class Athena(PrometheusMethods):
    def __init__(self,a,seed,mode,folder,doc,provider=None,progress=None,phase=None):
        self.a=a;self.seed=seed;self.mode=mode;self.folder=folder;self.tick=0;self.r=random.Random(seed);self.stats=C.Counter();self.ants={};self.next_id=0;self.api_records=[];self.api_attempts=self.api_valid=self.api_tokens=0;self.api_key=(a.key or 'MOCK') if a.mock_api else a.key;self.api_real=bool(a.api_calls and not a.mock_api and a.key);self.oracle_active=mode not in ('no_prometheus','programmatic') and bool(a.api_calls);self.api_queue=C.deque();self.pending_jobs={};self.ready=C.deque();self.api_times=C.deque();self.executor=None;self.provider=provider or (mock_call if a.mock_api else provider_call);self.messages=[];self.history=[];self.pow_prev='GENESIS';self.seals=[];self.last_api_result=None;self.merit_awards=C.Counter();self.neat=None;self.neat_conf=None;self.finished=False;self.last_fin_snapshot={};self._closed=False;self._api_finished=False;self._cleanup_done=False;self._last_recovery=0.;self._last_resources=None
        if getattr(a,'olympus_arm',None) and a.mock_api and provider is None:
            if getattr(a,'r104',False):from r104_prometheus import mock_r104 as mock_wide
            else:from olympus_runtime import mock_wide
            self.provider=mock_wide
        self.async_engine=getattr(a,'async_engine',False);self.phase_callback=phase;self.profile=C.Counter();self.cycle_profile=[];self.cache_limits=(16,32);self.last_console=time.monotonic()
        if self.async_engine:
            from r92_runtime import cache_plan
            self.cache_limits=cache_plan(a.max_population)
            if getattr(a,'metis_g2_run',None):
                from cerberos_ops import cache_bounds
                self.cache_limits=cache_bounds(self.cache_limits)
            self.profile['initial_metis_cache'],self.profile['initial_meduza_cache']=self.cache_limits
        self.journal=Journal(folder/'runtime_events.jsonl',buffered=self.async_engine);self.budget=Ledger(Cost(min(a.ticks*a.lab_slots,a.work_budget or a.ticks*a.lab_slots),min(a.ticks*a.backtests_per_tick,a.simulation_budget or a.ticks*a.backtests_per_tick),a.api_calls,a.token_budget if a.api_calls else 0))
        if progress:progress("Preparando laboratório financeiro",0,a.population)
        self.finlab=Lab(a,seed,folder,doc,mode);self.baseline_simulations=self.finlab.count['simulations'];self.initial_credit_supply=0.;self.grants=0.;self.retired_credits=0.;self.debits=0.;self.last_credit_total=0.;self.merit_pool=float(a.merit_pool);self.review_credit_pool=float(a.review_credit_pool);self.review_awards=set()
        self.market_lab=None
        if getattr(a,"market_lab",False):
            from market_runtime import MarketRuntime
            self.market_lab=MarketRuntime(self)
        if self.async_engine:self.finlab.registry.enable_batching(64)
        self.r7=None
        if a.agora_full:
            from athena_agora_r7 import AgoraFull
            self.r7=AgoraFull(self)
        self.economy=Economy(self);self.synergy=Synergy(self);self.workshop=Workshop(self);self.forecasts=ForecastBook(self);self.api_failure_streak=0;self.api_error_counts=C.Counter();self.genius=Genius(self);self.api_started_at=time.monotonic();self.api_retry_at=0.;self.api_permanent_failure=False;self.api_half_open=False;self.api_backoffs=0
        if a.neat and mode!='programmatic':
            import importlib.metadata
            import neat
            if importlib.metadata.version('neat-python')!='1.1.0':raise RuntimeError('NEAT-Python 1.1.0 requerido')
            self.neat=neat;random.seed(seed)
            text=CONFIG.format(population=max(2,a.population),seed=seed).replace('num_inputs = 3','num_inputs = 10').replace('num_outputs = 1',f'num_outputs = {len(ACTIONS)}')
            p=folder/'neat_config.ini';p.write_text(text);self.neat_conf=neat.Config(neat.DefaultGenome,neat.DefaultReproduction,neat.DefaultSpeciesSet,neat.DefaultStagnation,str(p))
            # neat-python 1.1.0 requires an innovation tracker for structural mutation.
            from neat.innovation import InnovationTracker
            self.neat_conf.genome_config.innovation_tracker=InnovationTracker()
        if progress:progress("Carregando fundações neurais",0,a.population)
        self.metis=None
        if a.metis_model:
            from metis_neural import Metis
            import torch
            torch.set_num_threads(a.metis_threads)
            self.metis=Metis(self,ACTIONS)
        self.metis_g2=None
        if getattr(a,'metis_g2_run',None):
            from r109_metis_g3_runtime import load_verified
            from r109_cerberos import Cerberos as Generalist
            model,identity=load_verified(a.metis_g2_run)
            if self.metis is None or self.metis.base_hash!=__import__('r109_metis_curriculum').FOUNDATION_SHA256:raise ValueError('G2 requires real METIS R8')
            self.metis_g2=Generalist(self,model,identity)
        self.meduza=None
        if a.meduza_model:
            from r9_plasticity import Plasticity
            self.meduza=Plasticity(self)
        self.episteme=None
        if a.episteme:
            from r93_episteme import Episteme
            self.episteme=Episteme(self)
        self.discovery=None
        if getattr(a,"discovery",False):
            from r10_discovery import Discovery
            self.discovery=Discovery(self)
        self.daedalus=None
        if getattr(a,'olympus_arm',None):
            from olympus_runtime import Creative
            self.daedalus=Creative(self)
        self.r104=None;self.logos=None
        if getattr(a,'r104',False):
            if getattr(a,'r105',False):
                from r105_logos_chaos import Evolution105,LogosChaos
                self.r104=Evolution105(self);self.logos=LogosChaos(self)
                if getattr(a,"r106",False):
                    from r106_chaos import Catalog
                    self.logos.neural_catalog=Catalog()
            else:
                from r104_evolution import Evolution
                self.r104=Evolution(self)
        self.universal=None
        if getattr(a,'r107',False):
            from r107_universal import Universal
            self.universal=Universal(self)
        for j in range(a.population):
            if STOP:raise InterruptedError('Inicialização interrompida')
            self.birth()
            if progress and ((j+1)%10==0 or j+1==a.population):
                progress("Registrando cérebros privados",j+1,a.population)
                if a.metis_storage_guard:
                    from verify_r9_preflight import mem_available
                    if mem_available()<1536*1024**2:raise RuntimeError('RAM disponível abaixo de 1,5 GiB durante inicialização; campanha não iniciada')
        self.world_static={'version':VERSION,'schema':'acre.athena.cinematic.v1','seed':seed,'mode':mode,'total_ticks':a.ticks,'finance':self.finlab.scope,'pdf_sha256':PDF_HASH,'scientific_only':True,'protocol':'ACRE-Lang Native MessagePack/1','api_mode':'mock' if a.mock_api and self.oracle_active else 'real' if self.api_real and self.oracle_active else 'off','neat':bool(self.neat)}
        atomic(folder/'world.json',self.world_static)
    def event(self,kind,/,**kw):
        self.journal.append(self.tick,kind,**kw)
        seq=self.journal.seq
        if getattr(self,'r7',None):self.r7.event(kind,kw)
        return seq
    def birth(self,parent=None,partner=None):
        if parent is not None and partner is None:partner=select_partner(self,parent)
        need(partner is None or (parent is not None and partner.id!=parent.id and partner.id in self.ants and self.a.biparental and self.mode not in ('asexual','asexual_no_heritage')),'invalid partner')
        self.next_id+=1;s=Scientist(self,self.next_id,parent,partner)
        if self.r7:self.r7.birth(s)
        self.ants[s.id]=s;self.synergy.register(s);self.workshop.birth(s);s.career_limit=max(1,round(self.a.career_turns*(1+s.r.uniform(-self.a.career_jitter,self.a.career_jitter)))) if self.a.career_jitter else self.a.career_turns;self.initial_credit_supply+=s.credits;self.stats['births']+=1;self.event('birth',id=s.id,parent=s.parent,parents=s.parents,generation=s.gen,credits=s.credits,genes=s.gene);self.event('native_birth',id=s.id,ontology_version=native.VERSION,capabilities=list(native.CAPABILITIES));self.genius.birth(s,[v for v in (parent,partner) if v is not None])
        if self.metis:self.metis.birth(s,[v for v in (parent,partner) if v is not None])
        if self.metis_g2:self.metis_g2.birth(s,[v for v in (parent,partner) if v is not None])
        if self.meduza:self.meduza.birth(s,[v for v in (parent,partner) if v is not None])
        if self.episteme:self.episteme.birth(s)
        if getattr(self,'logos',None):self.logos.birth(s,[p for p in (parent,partner) if p is not None])
        return s
    def retire(self,s,reason):
        if self.meduza:self.meduza.retire(s)
        if self.metis_g2:self.metis_g2.retire(s)
        if self.metis:self.metis.retire(s)
        need(not s.pending,'retirement while pending');self.synergy.remove(s);self.finlab.brain_tick=self.tick;self.finlab.close_project(self,s,'interrupted_retirement');self.retired_credits+=s.credits;self.stats['deaths']+=1;self.event('retire',id=s.id,reason=reason,generation=s.gen,merit=s.merit,turns=s.fin_lab_turns,credits=s.credits);del self.ants[s.id]
        if self.r7:self.r7.retire(s)
    def reward(self,s,amount,kind,ref,category=None):
        return self.economy.award(s,amount,kind,ref,category)
    def reward_review(self,s,case,item):
        if self.mode=='no_merit':return 0.
        key=(case['id'],s.id);need(key not in self.review_awards,'duplicate review reward')
        verdict=item['verdict'];need(len(case['reviews'])==2 and all(r['verdict']==verdict for r in case['reviews']) and verdict in ('support','counterexample') and item['reviewer']==s.id and s.id not in case['excluded_reviewers'],'review reward without evidence')
        self.review_awards.add(key);before=self.review_credit_pool
        amount=self.reward(s,.03,'finance_peer_review_verified',case['id']+':'+item['evidence_hash'])
        self.stats['review_rewards']+=1;self.stats['review_credit_awarded']+=amount;self.event('peer_review_reward',id=s.id,case_id=case['id'],evidence_hash=item['evidence_hash'],verdict=verdict,amount=amount,pool_before=before,pool_after=self.review_credit_pool);self.finlab.registry.event('peer_review_reward',scope=case['scope'],tick=self.tick,case_id=case['id'],reviewer=s.id,evidence_hash=item['evidence_hash'],verdict=verdict,credits=amount);return amount
    def emit_message(self,s,b,word,decoded,accepted,correct,remote,channel,conf,**extra):
        m=dict(tick=self.tick,sender=s.id,receiver=b.id,word=word,decoded=decoded,accepted=bool(accepted),correct=bool(correct),channel=channel,**extra);self.messages.append(m);self.messages=self.messages[-180:];self.event('message',**{k:v for k,v in m.items() if k!='tick'});self.stats['messages']+=1
    def choose(self,s,choices,pri,context,project):
        neural=self.metis.action_scores(s,project,context) if self.metis else None
        if getattr(self,'r104',None):
            if self.r104.recovering(s) and 'prior' in choices:return 'prior'
            if project.get('resolution_started') and 'qualify' in choices:return 'qualify'
            if pri.get('instrument',0)>=3 and 'instrument' in choices:return 'instrument'
            if getattr(self,'logos',None) and 'assist' in choices and project.get('turns',0)==0:return 'assist'
        if self.mode=='programmatic':
            # Bounded conventional policy search with the same evaluator, no social or TD preference.
            if 'qualify' in choices:return 'qualify'
            pool=[k for k in ('invent','recombine','optimize','reformulate','instrument','math_bench') if k in choices]
            return s.r.choice(pool or choices)
        if self.mode=='random' or s.r.random()<self.a.exploration_prob:return s.r.choice(choices)
        scores=[0.]*len(ACTIONS)
        if s.network:
            g=GOALS.index(project['goal'])/4.;f=[g, min(1.,project['turns']/self.a.project_turns),min(1.,project['evidence']/8),min(1.,project['proposals']/5),min(1.,len(s.fin_pages)/13),float(bool(s.fin_inbox)),float(context[3]),min(1.,s.fin_stagnation/5),min(1.,s.credits/self.a.credit_cap),float(bool(project['solution']))]
            scores=s.network.activate(f);self.stats['neat_activations']+=1
            if len(scores)!=len(ACTIONS) or not all(math.isfinite(float(x)) for x in scores):raise ValueError('NEAT nonfinite or incompatible action scores')
        # NEAT/gene biases affect the choice, not research validity. No fixed professions.
        return max(choices,key=lambda k:pri[k]+.10*(s.gene[ACTIONS.index(k)]-.5)+.13*scores[ACTIONS.index(k)]+(0 if self.mode=='no_learning' else s.fin_q.get((context,k),0.)+.10*s.fin_skill_q[(project['goal'],k)]+s.residual[ACTIONS.index(k)])+(0.10*fin.clip(float(neural[ACTIONS.index(k)]),-1,1) if neural is not None else 0.)+s.r.random()*.05)
    def learn(self,s,context,a,project,choices,gain,spent):
        # TD across consecutive actual decisions; terminal states do not bootstrap.
        # Immediate evidence reward bounded; cost penalizes computation. Replay stores prior transitions.
        reward=fin.clip(gain,-.5,.5) if getattr(self.a,'r107',False) else fin.clip(gain-.005-spent*self.a.sim_energy,-.5,.5)
        key=(context,a)
        if getattr(self.a,'r107',False):self.stats['r108_learning_cost_separated']+=1
        if getattr(self,"episteme",None):self.episteme.observe(s,a,gain,getattr(s,"metis_action_x",None),reward)
        if self.metis:self.metis.learn_action(s,project,context,a,reward)
        if s.last_q:
            prev,prev_reward,prev_goal=s.last_q
            boot=max((s.fin_q.get((context,k),0.) for k in choices),default=0.) if prev_goal==project['id'] else 0.
            old=s.fin_q.get(prev,0.);s.fin_q[prev]=fin.clip(old+.15*(prev_reward+.85*boot-old),-2,2);s.replay.append((prev,prev_reward,boot));self.stats['td_updates']+=1
        old=s.fin_q.get(key,0.);s.fin_q[key]=fin.clip(old+.08*(reward-old),-2,2);s.last_q=(key,reward,project['id']);skill=(project['goal'],a);s.fin_skill_q[skill]+=.08*(reward-s.fin_skill_q[skill]);i=ACTIONS.index(a);s.residual[i]=fin.clip(s.residual[i]+.015*(reward-s.residual[i]),-.3,.3);self.stats['online_updates']+=1
        if len(s.replay)>8 and s.r.random()<.25:
            k,r,b=s.r.choice(s.replay);v=s.fin_q.get(k,0.);s.fin_q[k]=fin.clip(v+.075*(r+.85*b-v),-2,2);self.stats['replay_updates']+=1
        if len(s.fin_q)>768:s.fin_q.pop(next(iter(s.fin_q)))
    def api_quota(self):
        elapsed=max(0.,time.monotonic()-self.api_started_at);research=max(1.,self.a.minutes*60*(1-self.a.evaluation_reserve))
        fraction=min(1.,max(self.tick/max(1,self.a.ticks),elapsed/research));phase=min(5,1+int(fraction*5))
        if not self.a.api_pacing:phase=5
        return math.ceil(self.a.api_calls*phase/5),math.ceil(self.a.token_budget*phase/5),phase
    def api_can_request(self):
        calls,tokens,_=self.api_quota()
        return self.oracle_active and self.api_attempts+len(self.api_queue)<calls and self.budget.spent.tokens+self.budget.reserved.tokens<tokens
    def request_oracle(self,s):
        if not self.oracle_active or not self.api_key or not s.fin_question or s.pending:return False
        q=s.fin_question;key=q['key'];lab=self.finlab
        if self.r7 and key not in lab.question_cache:return self.r7.offer(s)
        if key in lab.question_cache:
            c=lab.question_cache[key];i=c['node']
            if i:lab._acquire(self,s,i,'prometheus_cache')
            if key not in s.fin_answers_seen:s.fin_answers_seen.add(key);lab._fact(s,'prometheus_answer',{'question_key':key,'node':i,'challenge':c.get('challenge'),'evidence':c.get('evidence')});lab.count['memory_cached_answers']+=1
            else:lab.count['memory_cached_answer_repeats_avoided']+=1
            s.fin_question=None;s.ask_after=self.tick+20;lab.count['cached_answers']+=1;self.event('fin_cached_answer',id=s.id,node=i,key=key);return True
        if key in lab.pending_keys or not self.api_can_request() or len(self.api_queue)>=self.a.api_workers*4:return False
        available=[(j,t) for j,t in enumerate(TIERS) if s.credits>=t[0]+1 and (getattr(self,"episteme",None) or s.turns_offered+s.life_spent+t[1]+1<s.career_limit)]
        if not available:return False
        tier,(credits,life,tokens)=max(available,key=lambda z:q['expected_value']*math.log2(1+z[1][2]/128)-z[1][0]-.025*z[1][1]+.08*s.r.random())
        s.credits-=credits;s.life_spent+=life;s.questions+=1;s.ask_after=self.tick+max(20,life+10);s.question=copy.deepcopy(q);s.fin_question=None;s.fin_query_attempts[key]+=1
        ref=self.event('oracle_question',id=s.id,question=q,generation=s.gen);self.event('sophia_payment',id=s.id,question_ref=ref,credits=credits,life=life,level=tier+1,max_tokens=tokens,key=key);self.stats['sophia_paid']+=1;self.stats['sophia_energy_paid']+=credits;self.stats['sophia_life_paid']+=life
        req={'id':s.id,'ref':ref,'question':q,'tick':self.tick,'credits':credits,'life':life,'max_tokens':tokens,'key':key,'level':tier+1,'paid':True,'queued_at':time.monotonic()};lab.pending_keys.add(key);s.pending=ref;self.api_queue.append(req);self.stats['oracle_enqueued']+=1;lab.note(self,s,'bargain',question_ref=ref,level=tier+1,credits=credits);return True
    def refund(self,req,reason):
        if not req.get('paid'):return
        s=self.ants.get(req['id']);self.finlab.pending_keys.discard(req['key']);credits=life=0
        if self.r7 and req.get('r7'):
            self.r7.settlement(req,True);credits=req['credits'];life=req['life']
            if s:
                s.life_spent-=life;need(s.life_spent>=0,'life refund');s.pending=None
                if s.fin_query_attempts.get(req['key'],0)<2:s.fin_questions_seen.discard(req['key'])
            self.stats['sophia_energy_refunded']+=credits;self.stats['sophia_life_refunded']+=life
            self.event('sophia_refund',id=req['id'],question_ref=req['ref'],credits=credits,life=life,reason=reason);return
        req['paid']=False
        if s:
            credits=req['credits'];life=req['life'];s.credits+=credits;s.life_spent-=life;need(s.life_spent>=0,'life refund');self.stats['sophia_energy_refunded']+=credits;self.stats['sophia_life_refunded']+=life
            if s.fin_query_attempts.get(req['key'],0)<2:s.fin_questions_seen.discard(req['key'])
            s.pending=None
        self.event('sophia_refund',id=req['id'],question_ref=req['ref'],credits=credits,life=life,reason=reason)
    def _settle_api(self,req,res):
        job=req['budget_job'];ceiling=self.budget.reservations[job];n=res.get('tokens') if res else None
        if type(n) is not int or n<0:
            self.budget.charge_ceiling(job);self.stats['api_unknown_usage']+=1;self.stats['api_unknown_reserved_tokens']+=ceiling.tokens;return False
        self.api_tokens+=n
        if n>ceiling.tokens:
            self.budget.charge_ceiling(job);self.stats['provider_over_reservation']+=1;self.oracle_active=False;self.event('provider_usage_exceeded',id=req['id'],actual=n,ceiling=ceiling.tokens);return False
        self.budget.settle(job,Cost(api_calls=1,tokens=n));return True
    def api_failure(self,req,reason):
        # Never record provider body, prompt or credential; allowlisted reason codes only.
        import re
        code=str(reason)
        if not re.fullmatch(r'(HTTP_[1-5][0-9]{2}|API_[A-Z_]{1,48}|TimeoutExpired|TimeoutError|URLError|JSONDecodeError)',code):code='API_OTHER_ERROR'
        if getattr(self,'discovery',None):self.discovery.on_failure(req,code)
        self.api_error_counts[code]+=1;self.api_failure_streak+=1;self.stats['oracle_errors']+=1;self.event('api_failure',id=req['id'],question_ref=req['ref'],code=code,consecutive=self.api_failure_streak)
        permanent=code in ('HTTP_401','HTTP_403','HTTP_404','API_USAGE_UNKNOWN_OR_EXCEEDED')
        if permanent or code=='HTTP_429' or self.api_failure_streak>=self.a.api_error_limit or self.api_half_open:
            if self.oracle_active:self.event('api_circuit_open',code=code,consecutive=self.api_failure_streak);self.stats['api_circuit_open']+=1
            self.oracle_active=False;self.api_permanent_failure|=permanent;self.api_half_open=False
            if not permanent:
                self.api_backoffs+=1;self.api_retry_at=max(self.api_retry_at,time.monotonic()+min(600.,self.a.api_recovery_base*2**min(4,self.api_backoffs-1)));self.stats['api_cooldowns']+=1
            while self.api_queue:self.refund(self.api_queue.popleft(),'api_circuit_open')
        self.refund(req,code)
    def api_step(self):
        lab=self.finlab
        if (not self.oracle_active and not self.api_permanent_failure and self.api_retry_at and time.monotonic()>=self.api_retry_at and self.api_attempts<self.a.api_calls and not self.pending_jobs and self.budget.available.api_calls>0 and self.budget.available.tokens>0):
            self.oracle_active=True;self.api_half_open=True;self.api_retry_at=0.;self.stats['api_recovery_probes']+=1;self.event('api_circuit_half_open',backoffs=self.api_backoffs)
        for f,req in list(self.pending_jobs.items()):
            if not f.done():continue
            del self.pending_jobs[f]
            try:res=f.result()
            except Exception as e:
                self._settle_api(req,None);self.api_failure(req,str(e) if isinstance(e,RuntimeError) else type(e).__name__);continue
            if not self._settle_api(req,res):self.api_failure(req,'API_USAGE_UNKNOWN_OR_EXCEEDED');continue
            self.api_failure_streak=0
            if self.api_half_open:self.api_half_open=False;self.api_backoffs=0;self.stats['api_recoveries']+=1;self.event('api_circuit_recovered',question_ref=req['ref'])
            self.ready.append((req,res))
        while self.ready:
            # An answer may contain both a patch and a challenge. Reserve all possible paths.
            req,res=self.ready[0];s=self.ants.get(req['id']);maxsim=len(lab.paths)+3
            if s is None:self.ready.popleft();self.refund(req,'retired');continue
            if self.r7 and req.get('r7') and req.get('reserve_job') in self.budget.reservations:
                self.r7.release_response(req);lab.local_remaining=min(self.a.backtests_per_tick,self.budget.available.simulations)
            if lab.local_remaining<maxsim or self.budget.available.simulations<maxsim:break
            self.ready.popleft();j='answer:'+str(req['ref']);need(self.budget.reserve(j,Cost(simulations=maxsim)),'answer reservation');before=lab.count['simulations'];lab.action_start=before;lab.action_limit=maxsim
            try:
                prior=(lab.count['unique_counterexamples'],lab.count['positive'],lab.count['qualification_passed'])
                self.apply_answer(req,res.get('raw',''),res['tokens'],fixture=self.a.mock_api,finish_reason=res.get('finish_reason'))
                if self.r7 and req.get('r7'):
                    rec=self.api_records[-1];utility=bool(rec.get('valid') and (lab.count['unique_counterexamples']>prior[0] or (rec.get('node') and lab.nodes[rec['node']]['admissible'] and lab.nodes[rec['node']]['delta']>.002)))
                    self.r7.settlement(req,False,utility)
                self.api_records[-1]['usage']={k:v for k,v in res.items() if k!='raw'};self.api_records[-1]['fixture']=self.a.mock_api;s.pending=None;s.fin_action_tick=self.tick;s.fin_activity='api_answer';lab.note(self,s,'api_answer',question_ref=req['ref'],valid=self.api_records[-1]['valid'],fixture=self.a.mock_api)
            finally:lab.action_start=None
            spent=lab.count['simulations']-before;self.budget.settle(j,Cost(simulations=spent));lab.local_remaining-=spent;lab.count['api_simulations']+=spent
        now=time.monotonic()
        while self.api_times and now-self.api_times[0]>=60:self.api_times.popleft()
        allowed_calls,allowed_tokens,phase=self.api_quota()
        if self.r7:self.r7.dispatch(now,allowed_calls)
        while self.api_queue and self.oracle_active and len(self.pending_jobs)<(1 if self.api_half_open or not self.api_tokens else self.a.api_workers) and self.api_attempts<allowed_calls and len(self.api_times)<self.a.rpm:
            req=self.api_queue.popleft();s=self.ants.get(req['id'])
            if s is None or now-req['queued_at']>self.a.queue_timeout:self.refund(req,'expired_or_retired');continue
            try:prompt=self.oracle_prompt(req)
            except (ValueError,TypeError,OverflowError) as e:
                self.refund(req,'gateway_request_invalid');self.stats['gateway_request_errors']+=1;self.event('gateway_request_error',id=req['id'],question_ref=req['ref'],error=type(e).__name__);continue
            # UTF-8 bytes plus framing margin is conservative, not guaranteed provider tokenizer bound.
            if getattr(self.a,'olympus_arm',None):
                from olympus_runtime import output_budget
                remaining=min(self.budget.available.tokens,allowed_tokens-self.budget.spent.tokens-self.budget.reserved.tokens)
                req['max_tokens']=output_budget(prompt,remaining,self.a.prometheus_max_output,self.a.prometheus_context_window)
                if req['max_tokens']<=0:
                    self.refund(req,'paced_token_budget');self.stats['api_paced_denials']+=1;continue
            cap=len(prompt.encode('utf-8'))+req['max_tokens']+1024;j='api:'+str(req['ref'])
            if self.budget.spent.tokens+self.budget.reserved.tokens+cap>allowed_tokens:
                self.refund(req,'paced_token_budget');self.stats['api_paced_denials']+=1;continue
            if not self.budget.reserve(j,Cost(api_calls=1,tokens=cap)):self.refund(req,'token_budget');self.stats['api_budget_denials']+=1;continue
            req['budget_job']=j;self.api_attempts+=1;self.api_times.append(now);
            if self.r7:self.r7.sent(req,now)
            if getattr(self,'discovery',None):self.discovery.on_sent(req)
            self.stats['oracle_requests_sent']+=1;self.event('oracle_api_call',id=req['id'],question_ref=req['ref'],call=self.api_attempts,fixture=self.a.mock_api,reserved_tokens=cap,max_tokens=req['max_tokens'],phase=phase)
            if self.executor is None:self.executor=F.ThreadPoolExecutor(max_workers=self.a.api_workers)
            self.pending_jobs[self.executor.submit(self.provider,self.api_key,self.a.model,prompt,self.a.api_timeout,req['max_tokens'])]=req
    def finish_api(self,drain=False):
        if self._api_finished:return
        if self.r7:self.r7.closing=True
        if self.r7 and drain:
            # Transport is bounded by provider timeout; no new auction while closing.
            for f in list(self.pending_jobs):
                try:f.result(timeout=self.a.api_timeout+3)
                except Exception:pass
            self.finlab.local_remaining=min(self.a.backtests_per_tick,self.budget.available.simulations);self.api_step()
        self.oracle_active=False
        for req in self.api_queue:self.refund(req,'campaign_end_queued')
        self.api_queue.clear()
        for f,req in list(self.pending_jobs.items()):
            if f.cancel():self.budget.settle(req['budget_job'],Cost())
            elif f.done():
                try:self._settle_api(req,f.result())
                except Exception:
                    if req['budget_job'] in self.budget.reservations:self._settle_api(req,None)
            else:
                self.stats['api_unknown_reserved_tokens']+=self.budget.reservations[req['budget_job']].tokens;self.budget.charge_ceiling(req['budget_job']);self.stats['api_unconfirmed_inflight']+=1
            self.refund(req,'campaign_end_inflight')
        self.pending_jobs.clear()
        for req,_ in self.ready:self.refund(req,'campaign_end_unapplied')
        self.ready.clear()
        if self.executor:self.executor.shutdown(wait=True,cancel_futures=True)
        self._api_finished=True
    def evolve(self):
        if getattr(self,'episteme',None):
            if getattr(self,'r104',None):self.r104.select()
            return self.episteme.evolve()
        if self.mode in ('fixed','programmatic'):return
        for s in list(self.ants.values()):
            if s.pending or (self.r7 and self.r7.book.escrow(s.id)) or s.turns_offered+s.life_spent<s.career_limit:continue
            if s.merit>0 and s.credits>=self.a.parent_min_credits and s.turns_offered>=self.a.selection_min_turns and self.mode!='no_merit' and len(self.ants)<self.a.max_population:
                # Parent still alive when child is recorded. No guaranteed succession for low merit.
                if self.neat:self.neat_conf.genome_config.innovation_tracker.reset_generation()
                self.birth(s);self.stats['career_successions']+=1
            self.retire(s,'computational_career_limit')
        if not self.ants or self.tick%self.a.selection_every:return
        # Niches defined by the last self-selected goal; don't assign a profession.
        eligible=[s for s in self.ants.values() if s.turns_offered>=self.a.selection_min_turns and not s.pending and not (self.r7 and self.r7.book.escrow(s.id))]
        if not eligible:return
        groups=C.Counter(s.fin_focus for s in self.ants.values());score=lambda s:gene_score(self,s)+.002/max(1,groups[s.fin_focus]);ranked=sorted(eligible,key=lambda s:(score(s),s.id),reverse=True)
        # Retire only weak, sufficiently exposed candidates; protect ongoing evidence-rich investigations and rare niches.
        n=int(len(eligible)*self.a.turnover)
        retired=0
        for s in reversed(ranked):
            if retired>=n:break
            if s.merit>0 or groups[s.fin_focus]<=1 or s.fin_project.get('evidence',0)>=3:continue
            groups[s.fin_focus]-=1;self.retire(s,'scientific_selection_low_verified_contribution');retired+=1
        # Parents must have actual verified contributions; no guaranteed replacement.
        parents=[s for s in ranked if s.id in self.ants and s.merit>0 and self.mode!='no_merit' and s.credits>=self.a.parent_min_credits];births=min(self.a.max_population-len(self.ants),max(0,retired+max(1,len(eligible)//20)),len(parents))
        if births and self.neat:self.neat_conf.genome_config.innovation_tracker.reset_generation()
        for p in parents[:births]:self.birth(p)
    def phase(self,stage,ready=0,total=0):
        if self.phase_callback:self.phase_callback(stage,self.tick,ready,total)
    def flush_runtime(self):
        self.journal.flush();self.finlab.registry.flush()
        if self.r7:self.r7.book.flush();self.r7.stream.flush()
        if self.meduza:self.meduza.log.flush();self.meduza.messages.flush()
    def recovery_snapshot(self,stage,force=False):
        from cerberos_ops import recovery_snapshot
        recovery_snapshot(self,stage,force)
    def cleanup_error(self):
        from cerberos_ops import cleanup_error
        cleanup_error(self)
    def close_banks(self):
        for m in (self.metis,self.meduza):
            if m is not None and m.bank is not None:m.bank.close()
    def performance(self):
        return {'version':'r92-performance/1','cycles':len(self.cycle_profile),'timings':dict(self.profile),'journal_flushes':self.journal.flushes,'registry_transactions':self.finlab.registry.transactions,'ledger_events':self.r7.book.seq if self.r7 else 0,'ledger_log_seconds':self.r7.book.log_seconds if self.r7 else 0,'ledger_state_hash_seconds':self.r7.book.state_hash_seconds if self.r7 else 0,'metis':self.metis.bank.summary() if self.metis and self.metis.bank is not None else {},'meduza':self.meduza.bank.summary() if self.meduza and self.meduza.bank is not None else {},'per_cycle':self.cycle_profile}
    def adjust_cache(self):
        if not self.async_engine or self.tick%5:return
        from r92_runtime import available_memory,GIB
        avail=available_memory()
        from cerberos_ops import resources
        res=resources(self.folder);old=self._last_resources;self._last_resources=res
        swap_pressure=old is not None and res['swap_out_pages']>old['swap_out_pages']+4096
        for index,mod in enumerate((self.metis,self.meduza)):
            if mod is None or mod.bank is None:continue
            b=mod.bank;n=b.cache_limit
            if avail<3*GIB or swap_pressure:n=max(4,n*3//4)
            elif avail>5*GIB:n=min(self.cache_limits[index],n+2)
            if n!=b.cache_limit:b.resize(n);self.profile['cache_resizes']+=1
    def step(self):
        start=time.monotonic();st=start;self.tick+=1;self.phase('Organizando ciclo');self.synergy.sweep()
        if self.r7:self.r7.tick()
        lab=self.finlab;lab.brain_tick=self.tick;before_credits=sum(s.credits for s in self.ants.values());before_grants=self.grants;before_supply=self.initial_credit_supply;before_retired=self.retired_credits;lab.local_remaining=min(self.a.backtests_per_tick,self.budget.available.simulations)
        for s in self.ants.values():
            g=min(self.a.credit_grant,max(0.,self.a.credit_cap-s.credits));s.credits+=g;self.grants+=g;self.debits+=g
        self.api_step()
        if getattr(self,'logos',None):self.logos.tick()
        ids=list(self.ants);self.r.shuffle(ids);ids.sort(key=lambda i:(self.ants[i].last_offered,self.ants[i].turns_offered));offered=0
        prep=time.monotonic()-st;st=time.monotonic();self.phase('Investigação científica',0,len(ids))
        for pos,i in enumerate(ids):
            if self.async_engine and pos%10==0:self.phase('Investigação científica',pos,len(ids))
            if offered>=self.a.lab_slots or self.budget.available.work<=0:break
            s=self.ants[i]
            if s.pending or s.fin_action_tick==self.tick or (self.episteme and self.episteme.nursery(i)):continue
            if s.credits<.10:self.stats['credit_wait']+=1;continue
            cap=min(lab.local_remaining,self.budget.available.simulations);j=f'turn:{self.tick}:{i}';need(self.budget.reserve(j,Cost(work=1,simulations=cap)),'turn reservation');offered+=1;s.turns_offered+=1;s.last_offered=self.tick;self.stats['offered_turns']+=1;prev=lab.count['simulations']
            done=False
            if s.fin_question:done=self.request_oracle(s)
            if not done and s.fin_question and (not self.oracle_active or self.api_attempts>=self.a.api_calls):s.fin_question=None
            if done:s.fin_action_tick=self.tick;s.fin_activity='question';self.stats['consult_dispatches']+=1
            else:done=lab.step(self,s)
            if not done:self.stats['unproductive_turns']+=1
            else:self.stats['productive_turns']+=1
            spent=lab.count['simulations']-prev;self.budget.settle(j,Cost(work=1,simulations=spent));need(lab.local_remaining>=0,'per-tick path cap');self.event('turn',id=s.id,completed=bool(done),action=s.fin_activity if done else None,simulations=spent)
        investigation=time.monotonic()-st;st=time.monotonic();self.phase('Aprendizagem METIS',0,len(self.metis.train_queue) if self.metis else 0)
        if self.metis and self.async_engine:self.metis.train_tick()
        metis_time=time.monotonic()-st;st=time.monotonic();self.phase('MEDUZA e Oracle')
        if self.meduza:self.meduza.tick()
        meduza_time=time.monotonic()-st;st=time.monotonic();self.phase('Seleção e reprodução')
        self.evolve();self.synergy.sweep();after=sum(s.credits for s in self.ants.values())
        if self.r7:self.r7.check_projection()
        need(all(finite(s.credits) and s.credits>=-1e-9 for s in self.ants.values()),'negative credit');need(abs(self.initial_credit_supply+self.grants-self.retired_credits-self.debits-after)<1e-6,'credits conservation');need(lab.count['simulations']-self.baseline_simulations==self.budget.spent.simulations,'simulation accounting');self.budget.audit()
        if self.async_engine:
            evolution=time.monotonic()-st;st=time.monotonic();self.phase('Persistência e verificação');self.flush_runtime();self.adjust_cache();flush=time.monotonic()-st
            row={'tick':self.tick,'population':len(self.ants),'preparation':prep,'investigation':investigation,'metis_scheduler':metis_time,'meduza_oracle':meduza_time,'evolution':evolution,'flush_cache':flush,'cycle_seconds':time.monotonic()-start,'metis_queue':len(self.metis.train_queue) if self.metis else 0,'metis_steps':self.metis.count['online_steps'] if self.metis else 0,'metis_pending':len(self.metis.bank.pending) if self.metis and self.metis.bank is not None else 0,'meduza_steps':self.meduza.count['gradient_steps'] if self.meduza else 0}
            self.cycle_profile.append(row)
            for k in ('preparation','investigation','metis_scheduler','meduza_oracle','evolution','flush_cache','cycle_seconds'):self.profile[k]+=row[k];self.profile['max_'+k]=max(self.profile['max_'+k],row[k])
            if self.tick%5==0 or time.monotonic()-self.last_console>=5:
                print(f"CICLO {self.tick} | vivos {len(self.ants)} | {row['cycle_seconds']:.2f}s | fila METIS {row['metis_queue']} | gradientes online {row['metis_steps']} | gravações pendentes {row['metis_pending']}",flush=True);self.last_console=time.monotonic()
    def checkpoint(self):
        started=time.monotonic();self.phase('Checkpoint: pesos e auditoria');self.flush_runtime()
        if self.metis:self.metis.checkpoint()
        if self.metis_g2:self.metis_g2.checkpoint()
        if self.meduza:self.meduza.checkpoint()
        if self.r7:self.r7.book.flush();self.r7.stream.flush();self.event('r7_checkpoint',head=self.r7.book.head,events=self.r7.book.seq)
        p=self.finlab.snapshot(self);p.update(population=len(self.ants),births=self.stats['births'],deaths=self.stats['deaths'],fin_research_share=self.research_share(),research_offered=self.stats['offered_turns'],specialties=self.synergy.summary()['specialties'],synergy_tasks=self.synergy.count['tasks'],synergy_active=len(self.synergy.summary()['active']),heph_methods=len(self.workshop.methods),heph_verified=self.workshop.count['methods_verified_development']);self.history.append(p);self.last_fin_snapshot=p
        head=self.finlab.registry.head();rec={'tick':self.tick,'oracle_head':head,'runtime_head':self.journal.tail,'state':fin.digest(p)};seal=proof(rec,self.pow_prev);need(verify_proof(seal),'PoW');self.pow_prev=seal['hash'];self.seals.append(seal);self.event('pow',proof=seal);atomic(self.folder/'last_frame.json',self.frame());atomic(self.folder/'progress.json',{'version':VERSION,'tick':self.tick,'population':len(self.ants),'budget':self.budget.json(),'stats':dict(self.stats),'finance':dict(self.finlab.count),'oracle':head,'checkpoint':seal});print(f'{self.mode} ciclo {self.tick}/{self.a.ticks} | vivos {len(self.ants)} | decisões {self.finlab.count["deliberations"]} | propostas {self.finlab.count["proposals"]} | sim {self.finlab.count["simulations"]}',flush=True)
        if self.async_engine:
            self.flush_runtime();elapsed=time.monotonic()-started;self.profile['checkpoint_seconds']+=elapsed;self.profile['max_checkpoint_seconds']=max(self.profile['max_checkpoint_seconds'],elapsed);self.profile['checkpoints']+=1;atomic(self.folder/'runtime_profile.json',self.performance())
    def research_share(self):return self.stats['productive_turns']/max(1,self.stats['offered_turns'])
    def frame(self,status='running'):
        l=self.finlab;ants=[]
        for s in self.ants.values():ants.append(dict(id=s.id,parent=s.parent,parents=s.parents,gen=s.gen,congenital_cards=len(self.genius.catalog) if self.a.congenital else 0,inherited_facts=len(s.genetic_fact_refs),inherited_methods=len(s.genetic_method_refs),merit=s.merit,credits=s.credits,fin_project=copy.deepcopy(s.fin_project),fin_active=s.fin_active,fin_pages=len(s.fin_pages),fin_known=len(s.fin_known),fin_brain=dict(s.fin_brain_counts),fin_permanent_known=len(s.fin_brain),metis_steps=self.metis.individual[s.id]['steps'] if self.metis and s.id in self.metis.individual else 0,metis_accuracy=self.metis.individual[s.id].get('development_accuracy') if self.metis and s.id in self.metis.individual else None,fin_memory_facts=len(s.fin_fact_refs),fin_last=copy.deepcopy(s.fin_last),fin_activity=s.fin_activity,fin_action_tick=s.fin_action_tick,fin_lab_turns=s.fin_lab_turns,fin_focus=s.fin_focus,life_spent=s.life_spent,fin_question=s.fin_question['question'] if s.fin_question else s.question['question'] if s.pending and s.question else '',pending=s.pending is not None,specialty=self.synergy.profile(s),career_limit=s.career_limit,hire_tick=s.hire_tick,hire_event=s.hire_event))
        f={'version':VERSION,'schema':'acre.athena.cinematic.v1','status':status,'tick':self.tick,'seed':self.seed,'mode':self.mode,'ants':ants,'population':len(ants),'stats':dict(self.stats),'api':{'calls':self.api_attempts,'valid':self.api_valid,'tokens':self.api_tokens,'mode':self.world_static['api_mode'],'active':self.oracle_active,'phase':self.api_quota()[2],'quota_calls':self.api_quota()[0],'cooldown_seconds':max(0.,self.api_retry_at-time.monotonic())},'budget':self.budget.json(),'neat_active':bool(self.neat),'synergy':self.synergy.summary(),'economy':self.economy.summary(),'hephaestus':self.workshop.summary(),'genius':self.genius.summary(),'metis':self.metis.summary() if self.metis else {'enabled':False},'forecast':self.forecasts.summary(),'finance':{'stats':dict(l.count),'history':self.history[-240:],'best':l.nodes[l.best],'reference':l.nodes[l.reference],'recent':list(l.research_log)[-80:],'nodes':{k:l.nodes[k] for k in list(dict.fromkeys([l.best,l.reference,*list(l.nodes)[-12:]]))},'blind':l.frozen,'scope':l.scope,'native':dict(l.native_count),'research_share':self.research_share(),'research_share_definition':'completed_lab_actions_or_consult_dispatches / offered_scientific_turns; not scientific value', 'oracle':l.registry.summary(),'pareto':len(l.pareto),'peer_review':{**l.review_summary(),'credit_pool_remaining':self.review_credit_pool,'credits_awarded':self.stats['review_credit_awarded']}}}
        if self.meduza:
            f['meduza']=self.meduza.summary()
            for a in ants:a['meduza_stats']=dict(self.meduza.individual[a['id']])
        if self.episteme:
            f["episteme"]=self.episteme.summary()
            for a in ants:a["nursery"]=self.episteme.nursery(a["id"])
        if getattr(self,'daedalus',None):f['daedalus']=self.daedalus.summary()
        if getattr(self,'r104',None):f['r104']=self.r104.summary()
        return self.r7.frame(f) if self.r7 else f
    def close(self,status):
        if self._closed:return
        self.recovery_snapshot('closing_started',True)
        self.finish_api(drain=status in ('complete','extinct','time_limit','work_limit'));self.finlab.brain_tick=self.tick
        for c in list(self.synergy.contracts.values()):self.synergy.close(c,'campaign_end')
        for s in self.ants.values():
            if getattr(self,'r104',None):self.r104.resolve(s,force=True)
            self.finlab.close_project(self,s,'inconclusive_campaign_end')
        if getattr(self,'r104',None):self.r104.export()
        if self.r7:self.r7.push();self.r7.finalize()
        self.finlab.export_knowledge_seed()
        if self.metis and self.async_engine:self.metis.finalize_queue()
        if self.async_engine:self.phase('Avaliação reservada e fechamento')
        if status in ('complete','extinct','time_limit','work_limit'):
            self.finlab.freeze(self);self.recovery_snapshot('finance_reserve_done',True)
            if self.a.hephaestus:self.workshop.freeze();self.genius.freeze()
            self.recovery_snapshot('hephaestus_genius_done',True)
            if getattr(self,'universal',None):self.universal.freeze()
            self.recovery_snapshot('universal_done',True)
            if self.metis and self.metis.active:self.metis.freeze()
            if self.meduza:self.meduza.freeze()
            self.recovery_snapshot('legacy_neural_done',True)
            if self.metis_g2:self.metis_g2.freeze();self.metis_g2.checkpoint()
            self.recovery_snapshot('cerberos_garden_done',True)
        self.genius.export_library();self.checkpoint();f=self.frame(status);atomic(self.folder/'last_frame.json',f);report={'version':VERSION,'status':status,'tick':self.tick,'seed':self.seed,'mode':self.mode,'population':len(self.ants),'stats':dict(self.stats),'finance':self.finlab.report(),'api':{'calls':self.api_attempts,'valid':self.api_valid,'tokens':self.api_tokens,'mode':self.world_static['api_mode'],'records':self.api_records},'neat_active':bool(self.neat),'budget':self.budget.json(),'baseline_simulations':self.baseline_simulations,'research_share':self.research_share(),'research_share_definition':'completed laboratory actions or consultation dispatches divided by offered scientific turns; no ecology; not usefulness', 'credits':{'initial':self.initial_credit_supply,'grants':self.grants,'retired':self.retired_credits,'net_debits':self.debits,'living':sum(s.credits for s in self.ants.values())},'review_credits':{'pool_initial':self.a.review_credit_pool,'pool_remaining':self.review_credit_pool,'credit_reward':self.a.review_credit_reward,'min_retained':self.a.min_retained},'merit':{'pool_initial':self.a.merit_pool,'pool_remaining':self.merit_pool,'awards':dict(self.merit_awards)},'genealogy':[{ 'id':s.id,'parent':s.parent,'parents':s.parents,'generation':s.gen,'gene':s.gene,'merit':s.merit,'turns':s.turns_offered} for s in self.ants.values()],'seals':self.seals}
        report['metis']=self.metis.summary() if self.metis else {'enabled':False};report['genius']=self.genius.report();report['hephaestus']=self.workshop.report();report['forecast']=self.forecasts.summary();report['economy']=self.economy.summary();report['synergy']=self.synergy.summary(full=True);report['synergy_settings']={'max_helpers':self.a.max_helpers,'pay':self.a.synergy_pay,'lease':self.a.synergy_lease,'tasks':self.a.synergy_tasks};report['api']['errors']=dict(self.api_error_counts);report['api']['unknown_reserved_tokens']=self.stats['api_unknown_reserved_tokens'];report['finance']['living_brain']={k:sum(s.fin_brain_counts[k] for s in self.ants.values()) for k in mem.NAMES};
        if self.metis_g2:report['metis_g2']=self.metis_g2.summary()
        if self.meduza:report['meduza']=self.meduza.summary()
        if self.episteme:report['episteme']=self.episteme.summary(full=True)
        if getattr(self,'discovery',None):report['discovery']=self.discovery.close()
        if getattr(self,'daedalus',None):
            report['daedalus']=self.daedalus.summary();report['olympus_arm']=self.a.olympus_arm
        if getattr(self,'r104',None):report['r104']=self.r104.summary(full=True)
        if getattr(self,'logos',None):
            report['r105']=self.logos.close()
            if getattr(self.a,'r106',False):
                from r106_telos import CONTRACT,DIGEST
                report['r106']={'chaos':self.logos.neural_catalog.summary(),'telos':CONTRACT,'telos_sha256':DIGEST,'scientific_scope':'exploratory; reused reserved scenarios are diagnostic only'}
        if getattr(self,'universal',None):
            from r107_policy_audit import diagnostics
            ids=[report['finance'].get('best_development')]
            blind=report['finance'].get('blind') or {}
            ids += [blind.get('selected'),blind.get('winner')]
            if isinstance(blind.get('approved_reserved'),list):ids+=blind['approved_reserved'][:8]
            report['r107']={'universal':self.universal.summary(),'policy_diagnostics':{i:diagnostics(report['finance']['nodes'][i]['policy']) for i in dict.fromkeys(x for x in ids if isinstance(x,str)) if i in report['finance']['nodes']}}
        if self.r7:report['agora_r7']=self.r7.report()
        if self.async_engine:report['runtime_profile']=self.performance()['timings'];atomic(self.folder/'runtime_profile.json',self.performance())
        if self.market_lab is not None:report['market_lab']=self.market_lab.close()
        atomic(self.folder/'report_pre_audit.json',report)
        self.recovery_snapshot('pre_audit_saved',True)
        if self.r7:self.r7.close()
        self.journal.close();self.finlab.registry.close();self._closed=True
        try:
            report['audit']=audit(self.folder,report,self.journal.tail);report['audit']['hephaestus']=audit_workshop(self.folder,report);report['audit']['genius']=audit_inheritance(self.folder,report)
            if self.market_lab is not None:
                from market_runtime import verify as verify_market
                report['audit']['market_lab']=verify_market(self.folder,report['market_lab'])
            if self.metis:report['audit']['metis']=self.metis.audit()
            if self.metis_g2:
                from r109_cerberos import audit_runtime
                report['audit']['metis_g2']=audit_runtime(self.folder,report['metis_g2'])
            if self.meduza:report['audit']['meduza']=self.meduza.audit()
            if self.episteme:report['audit']['episteme']=self.episteme.audit()
            if getattr(self,'r104',None):
                from r104_evolution import audit_evolution
                report['audit']['r104']=audit_evolution(self.folder,report)
            if getattr(self,'logos',None):
                from r105_logos_chaos import audit as audit_logos
                report['audit']['r105']=audit_logos(self.folder,report)
                if getattr(self.a,'r106',False):
                    from r106_chaos import audit106
                    report['audit']['r106']=audit106(self.folder,report)
            if getattr(self,'universal',None):
                from r107_universal import audit as audit_universal
                report['audit']['r107']=audit_universal(self.folder,report)
            if getattr(self,'discovery',None):
                from r10_discovery import audit_ideas
                report['audit']['discovery']=audit_ideas(self.folder/'r10_ideas.jsonl')
                assert report['audit']['discovery']['head']==report['discovery']['archive_head']
            if self.r7:
                from athena_agora_r7 import audit_campaign
                report['audit']['agora_r7']=audit_campaign(self.folder,report)
        except Exception:
            import traceback
            (self.folder/'audit_error.txt').write_text(traceback.format_exc());report['audit_status']='failed';atomic(self.folder/'report.json',report);raise
        report['audit_status']='passed';atomic(self.folder/'report.json',report);(self.folder/'report_pre_audit.json').unlink();return report,f

def audit(folder,r,tail):
    audit_j=Journal.audit(folder/'runtime_events.jsonl',tail);chain=mem.audit(folder/'acre_chain.sqlite',r['finance']['nodes'],r['finance']['oracle']);heads=chain.pop('heads');prev='GENESIS';runtime_heads={'0'*64};natives=set();births=set();paid={};answers=set();refunded=set();frozen=None;credits={};dead=set();merit_total=0.;sim_total=0;offered=0;node_ids=set(r['finance']['baselines'].values());native_bytes=0;native_dialogs=0
    with (folder/'runtime_events.jsonl').open() as stream:
        for line in stream:
            row=json.loads(line);e=row['payload'];k=row['event']
            if k=='birth':need(e['id'] not in births and (e['parent'] is None or e['parent'] in births-dead),'genealogy');births.add(e['id']);credits[e['id']]=e['credits']
            if k=='credit_change':
                i=e['id'];need(i in credits and abs(credits[i]-e['before'])<1e-8 and abs(e['after']-e['before']-e['delta'])<1e-8 and e['after']>=-1e-9,'credit transaction');credits[i]=e['after']
            if k=='retire':
                i=e['id'];need(i in credits and abs(credits[i]-e['credits'])<1e-8,'retirement balance');del credits[i];dead.add(i)
            if k=='merit':merit_total+=e['amount']
            if k=='turn':sim_total+=e['simulations'];offered+=1
            if k=='native_packet':
                original=bytes.fromhex(e['original']);first=bytes.fromhex(e['first_wire']);delivered=bytes.fromhex(e['delivered']);ack=bytes.fromhex(e['ack']);base=native.unpack_policy(original)
                try:native.unpack_policy(first);first_ok=True
                except (ValueError,TypeError,OverflowError):first_ok=False
                try:got=native.unpack_policy(delivered)
                except (ValueError,TypeError,OverflowError):got=None
                a=native.unbind(ack);need(first_ok==e['first'] and (not e['accepted'] or got==base) and a[1]==native.ACTS['ack' if e['accepted'] else 'reject'] and a[2]==hashlib.sha256(original).digest(),'native packet integrity');need(e['bytes']==len(first)+len(ack)+(len(delivered) if e['attempts']==2 else 0),'native packet bytes');need(base[1] in r['finance']['nodes'] and fin.digest(r['finance']['nodes'][base[1]]['policy'])==base[2],'native artifact provenance');native_bytes+=e['bytes'];native_dialogs+=1
            if k=='native_birth':need(e['ontology_version']==native.VERSION and tuple(e['capabilities'])==native.CAPABILITIES,'native ontology');natives.add(e['id'])
            if k=='sophia_payment':need(e['question_ref'] not in paid,'duplicate payment');paid[e['question_ref']]=e
            if k=='oracle_answer':need(e['question_ref'] in paid,'answer without bargain');answers.add(e['question_ref'])
            if k=='sophia_refund':need(e['question_ref'] in paid and e['question_ref'] not in refunded,'refund');refunded.add(e['question_ref'])
            if k=='fin_proposal':need(e['node'] not in node_ids and all(x in node_ids for x in e['parents']) and fin.digest(r['finance']['nodes'][e['node']]['policy'])==e['program_hash'],'proposal DAG');node_ids.add(e['node']);need(e['origin']!='prometheus' or e['question_ref'] in answers,'AI provenance')
            if k=='fin_freeze':need(frozen is None,'single freeze');frozen=e['commit']
            if k=='pow':
                p=e['proof'];rec=p['record'];need(verify_proof(p) and p['prev']==prev and rec['runtime_head']==row['previous'] and heads[rec['oracle_head']['seq']]==rec['oracle_head']['hash'],'checkpoint binding');prev=p['hash']
            runtime_heads.add(row['hash'])
    need(natives==births,'native all births');need(len(paid)==r['stats'].get('sophia_paid',0),'payments sum');need(r['seals'][-1]['record']['oracle_head']=={'seq':r['finance']['oracle']['seq'],'hash':r['finance']['oracle']['hash']},'final seal')
    blind=r['finance']['blind']
    if blind:need(fin.digest([(k,r['finance']['nodes'][k]['policy']) for k in blind['finalists']])==frozen==blind['commitment'] and fin.digest(blind['revealed_specs'])==blind['scenario_commitment'],'frozen reserve')
    need(node_ids==set(r['finance']['nodes']),'DAG inventory');need(len(credits)==r['population'] and abs(sum(credits.values())-r['credits']['living'])<1e-6,'credit projection');need(abs(merit_total-(r['merit']['pool_initial']-r['merit']['pool_remaining']))<1e-6,'merit projection');need(offered==r['budget']['spent']['work'] and sim_total+r['finance']['stats'].get('api_simulations',0)==r['budget']['spent']['simulations'],'work projection');need(native_bytes==r['finance']['native_protocol']['counts'].get('finance_bytes',0) and native_dialogs==r['finance']['native_protocol']['counts'].get('finance_dialogs',0),'native projection');c=r['credits'];need(abs(c['initial']+c['grants']-c['retired']-c['net_debits']-c['living'])<1e-6,'credit sum');need(r['budget']['reserved']==Cost().json(),'pending reservations');need(r['budget']['spent']['simulations']==r['finance']['stats']['simulations']-r['baseline_simulations'],'simulation count');return {'journal':audit_j,'oracle_chain':chain,'pow_checkpoints':len(r['seals']),'budget_conservation':True,'genealogy':True,'holdout_binding':bool(blind),'native_births':len(natives),'native_packet_bytes':native_bytes,'credit_projection':True,'merit_projection':True,'bargains':len(paid),'refunds':len(refunded),'peer_review':audit_reviews(folder,r),'synergy':audit_synergy(folder,r),'economy':audit_economy(folder,r)}

def parser():
    p=argparse.ArgumentParser(description=VERSION)
    p.add_argument('--market-lab',action='store_true');p.add_argument('--market-data',type=Path)
    p.add_argument("--discovery",action="store_true");p.add_argument("--episteme",action="store_true");p.add_argument("--nursery-turns",type=int,default=12);p.add_argument("--birth-spacing",type=int,default=8);p.add_argument("--poverty-floor",type=float,default=.10);p.add_argument("--poverty-grace",type=int,default=12)
    p.add_argument('--population',type=int,default=40);p.add_argument('--max-population',type=int,default=80);p.add_argument('--ticks',type=int,default=80);p.add_argument('--lab-slots',type=int,default=40);p.add_argument('--backtests-per-tick',type=int,default=128);p.add_argument('--market-days',type=int,default=180);p.add_argument('--market-csv',type=Path,default=ROOT/'data/btcusdt.csv');p.add_argument('--synthetic',action='store_true');p.add_argument('--library',type=Path,default=ROOT/'acre_st039_biblioteca.json');p.add_argument('--dev-until',default='2023-12-31');p.add_argument('--test-from',default='2024-01-01');p.add_argument('--min-retained',type=float,default=.8);p.add_argument('--no-liquidations',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--screen-paths',type=int,default=3);p.add_argument('--project-turns',type=int,default=24);p.add_argument('--working-memory',type=int,default=96);p.add_argument('--recall-share',type=float,default=.15);p.add_argument('--exploration-prob',type=float,default=.20);p.add_argument('--sim-energy',type=float,default=.002,help='Compatibility flag: digital credits per simulated trajectory, not metabolism');p.add_argument('--oracle-private',action='store_true');p.add_argument('--knowledge-in',type=Path);p.add_argument('--finalists',type=int,default=12);p.add_argument('--test-sets',type=int,default=2)
    p.add_argument('--initial-credits',type=float,default=25);p.add_argument('--credit-cap',type=float,default=40);p.add_argument('--credit-grant',type=float,default=.15);p.add_argument('--career-turns',type=int,default=1000);p.add_argument('--selection-every',type=int,default=20);p.add_argument('--selection-min-turns',type=int,default=16);p.add_argument('--turnover',type=float,default=.10);p.add_argument('--merit-pool',type=float,default=10000);p.add_argument('--merit-cap',type=float,default=10);p.add_argument('--neat',action='store_true')
    p.add_argument('--max-helpers',type=int,default=2);p.add_argument('--synergy-pay',type=float,default=.25);p.add_argument('--synergy-lease',type=int,default=16);p.add_argument('--synergy-stall',type=int,default=12);p.add_argument('--synergy-tasks',type=int,default=3);p.add_argument('--synergy-min-credits',type=float,default=12.);p.add_argument('--career-jitter',type=float,default=.2);p.add_argument('--api-error-limit',type=int,default=3)
    p.add_argument('--review-share',type=float,default=.30);p.add_argument('--review-credit-pool','--scientific-credit-pool',dest='review_credit_pool',type=float,default=100.,help='Shared finite scientific treasury (legacy flag accepted)');p.add_argument('--review-credit-reward',type=float,default=.02,help='Cap for immediate consensus award; actual impact rule may pay less')
    p.add_argument('--api-calls',type=int,default=0);p.add_argument('--api-workers',type=int,default=3);p.add_argument('--rpm',type=int,default=12);p.add_argument('--api-timeout',type=float,default=35);p.add_argument('--queue-timeout',type=float,default=240);p.add_argument('--token-budget',type=int,default=5000000);p.add_argument('--mock-api',action='store_true');p.add_argument('--model',default='nvidia/nemotron-3.5-super-vl-120b-a12b')
    p.add_argument('--biparental',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--inherit-knowledge',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--congenital',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--parent-min-credits',type=float,default=0.);p.add_argument('--api-pacing',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--api-recovery-base',type=float,default=60.);p.add_argument('--forecast-live',action='store_true');p.add_argument('--work-budget',type=int,default=0);p.add_argument('--simulation-budget',type=int,default=0);p.add_argument('--hephaestus',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--evaluation-seed',type=int,default=604041);p.add_argument('--method-finalists',type=int,default=6);p.add_argument('--garden-pairs',type=int,default=12);p.add_argument('--aci-per-generation',type=int,default=3);p.add_argument('--evaluation-reserve',type=float,default=.20);p.add_argument('--conditions',default='full');p.add_argument('--replicas',type=int,default=1);p.add_argument('--seed',type=int,default=42);p.add_argument('--minutes',type=float,default=240);p.add_argument('--checkpoint',type=int,default=20);p.add_argument('--publish-every',type=int,default=1);p.add_argument('--visual-delay',type=float,default=.04);p.add_argument('--port',type=int,default=8050);p.add_argument('--no-panel',action='store_true');p.add_argument('--keep-open',action='store_true');p.add_argument('--output',type=Path);p.add_argument('--check',action='store_true')
    p.add_argument('--metis-model',type=Path);p.add_argument('--metis-online',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--metis-transfer',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--metis-guide',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--metis-selection',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--metis-every',type=int,default=32);p.add_argument('--metis-steps',type=int,default=6000);p.add_argument('--metis-questions',type=int,default=20000);p.add_argument('--metis-birth-steps',type=int,default=4);p.add_argument('--metis-lr',type=float,default=.003);p.add_argument('--metis-threads',type=int,default=1);p.add_argument('--metis-eval-seed',type=int,default=9610041);p.set_defaults(metis_storage_guard=False);p.add_argument('--agora-full',action='store_true');p.add_argument('--agora-arm',choices=['A','B','C','D','E'],default='D')
    p.add_argument('--async-engine',action='store_true');p.add_argument('--metis-per-tick',type=int,default=2);p.add_argument('--metis-tick-seconds',type=float,default=.75);p.add_argument('--memory-efficient',action='store_true');p.add_argument('--meduza-model',type=Path);p.add_argument('--hermes-model',type=Path,default=ROOT/'weights/hermes.pt');p.add_argument('--meduza-steps',type=int,default=400);p.add_argument('--meduza-every',type=int,default=2)
    p.add_argument('--metis-g3-experimental',dest='metis_g2_run',type=Path,help='verified G3 experiment bundle in installed engine; explicit experimental opt-in')
    p.add_argument('--olympus-arm',choices=['candidate','baseline'])
    p.add_argument('--r107',action='store_true');p.add_argument('--r106',action='store_true');p.add_argument('--r105',action='store_true');p.add_argument('--r105-literature',action='store_true');p.add_argument('--r104',action='store_true');p.add_argument('--r104-prior',type=Path);p.add_argument('--r104-prior-limit',type=int,default=12)
    p.add_argument('--daedalus-per-tick',type=int,default=2,help='maximum neural creative actions per colony tick; not a quota')
    p.add_argument('--prometheus-max-output',type=int,default=131072)
    p.add_argument('--prometheus-context-window',type=int,default=262144)
    return p

def validate(a):
    modes=a.conditions.split(',');need(all(x in MODES for x in modes) and len(set(modes))==len(modes),'conditions');need(1<=a.population<=a.max_population<=1500 and 1<=a.lab_slots<=1500 and a.ticks>=1 and 1<=a.backtests_per_tick<=2048,'population or work limits');need(30<=a.market_days<=800 and 1<=a.test_sets<=2 and 1<=a.finalists<=40 and 1<=a.screen_paths<=min(8,a.backtests_per_tick),'simulation settings');need(8<=a.working_memory<=512 and 3<=a.project_turns<=120 and 0<=a.recall_share<=.4 and 0<=a.exploration_prob<=1 and 0<=a.min_retained<=1 and 0<=a.sim_energy<=.1,'lab settings');need(0<=a.initial_credits<=a.credit_cap and a.credit_cap>0 and 0<=a.credit_grant<=a.credit_cap and 0<=a.turnover<=.5 and a.career_turns>0 and a.selection_every>0 and a.selection_min_turns>0 and a.merit_pool>=0 and a.merit_cap>0,'digital selection settings');need(a.api_calls>=0 and 1<=a.api_workers<=4 and a.rpm>0 and a.api_timeout>0 and a.queue_timeout>0 and a.token_budget>=0 and (not a.mock_api or a.api_calls>0),'API limits');need(a.minutes>0 and a.checkpoint>0 and a.publish_every>0 and 0<=a.visual_delay<=2 and 0<a.replicas<=20 and 0<=a.port<=65535,'execution settings');need(not a.knowledge_in or (modes==['full'] and a.replicas==1 and not a.oracle_private),'knowledge transfer scope');need(a.dev_until<a.test_from,'chronological reserve');
    if getattr(a,'market_data',None) is not None:
        need(a.market_lab and not a.synthetic,'market data requires historical market lab')
        from metis_storage import confined
        from atlas_market import verify_seal
        from market_runtime import cutoff_ms
        verify_seal(confined(a.market_data),cutoff_ms(a.dev_until))
    need(0<=a.review_share<=.75 and finite(a.review_credit_pool) and a.review_credit_pool>=0 and finite(a.review_credit_reward) and 0<=a.review_credit_reward<=a.credit_cap,'review settings')
    need(0<=a.max_helpers<=2 and finite(a.synergy_pay) and 0<a.synergy_pay<=a.credit_cap and 1<=a.synergy_lease<=120 and 1<=a.synergy_stall<=120 and 1<=a.synergy_tasks<=8 and finite(a.synergy_min_credits) and 0<=a.synergy_min_credits<=a.credit_cap and 0<=a.career_jitter<=.45 and 1<=a.api_error_limit<=5,'synergy/selection settings')
    need(a.work_budget>=0 and a.simulation_budget>=0,'absolute budget');need(0<=a.parent_min_credits<=a.credit_cap and 1<=a.api_recovery_base<=600,'genius settings')
    need(0<=a.evaluation_seed<=10**8 and 1<=a.method_finalists<=12 and 0<=a.garden_pairs<=32 and 0<=a.aci_per_generation<=6 and .05<=a.evaluation_reserve<=.5,'hephaestus settings')
    need(1<=a.metis_every<=1000 and 0<=a.metis_steps<=100000 and 0<=a.metis_questions<=1000000 and 0<=a.metis_birth_steps<=32 and 0<a.metis_lr<=.05 and 1<=a.metis_threads<=32 and 0<=a.metis_eval_seed<10**8,'METIS settings')
    if a.agora_full:need(a.credit_grant==0 and a.initial_credits==100 and a.credit_cap>=100 and a.rpm==4 and a.api_workers==1,'R7 requires closed ledger, 100 founder credits, 4 RPM, one worker')
    if a.metis_model:need(a.metis_model.is_file(),'Fundação METIS ausente; execute o pré-treinamento')
    if getattr(a,'metis_g2_run',None):need(a.r107 and a.metis_model and a.conditions=='full' and a.olympus_arm=='candidate' and a.metis_g2_run.is_dir(),'G2 requires full R10.9 candidate')
    if a.meduza_model:need(a.agora_full and a.metis_model and a.meduza_model.is_file() and a.hermes_model.is_file() and a.conditions=='full' and 0<=a.meduza_steps<=5000 and 1<=a.meduza_every<=100 and a.max_population<=120,'R9 configuration')
    need(1<=a.metis_per_tick<=8 and .05<=a.metis_tick_seconds<=5 and (not a.async_engine or a.memory_efficient),'R9.2 scheduler settings')
    if a.episteme:need(a.agora_full and a.agora_arm=="E" and a.meduza_model and a.metis_model and a.biparental and 6<=a.population<=a.max_population<=(100 if getattr(a,'r104',False) else 50) and a.min_retained==1 and a.no_liquidations and 4<=a.nursery_turns<=120 and a.birth_spacing>=1 and a.poverty_grace>=1 and 0<a.poverty_floor<=5,"EPISTEME settings")
    if a.discovery:need(a.episteme and a.agora_full and a.conditions=='full' and (a.mock_api or not a.api_calls or getattr(a,'olympus_arm',None)),'R10 discovery requires full EPISTEME; real API only in OLYMPUS arm')
    if getattr(a,'olympus_arm',None):
        from olympus_runtime import verify_weights,MODEL,PROVIDER_OUTPUT,HOSTED_CONTEXT
        weights=verify_weights(a.olympus_arm)
        need(a.discovery and a.episteme and a.neat and a.hephaestus and a.memory_efficient and a.async_engine,'OLYMPUS requires full engine')
        need(a.meduza_model.resolve()==weights['meduza'] and a.hermes_model.resolve()==weights['hermes'],'OLYMPUS arm weights mismatch')
        need(1<=a.daedalus_per_tick<=a.max_population and 1<=a.prometheus_max_output<=PROVIDER_OUTPUT and a.prometheus_max_output<a.prometheus_context_window<=HOSTED_CONTEXT,'OLYMPUS provider/scheduler limits')
        need(a.model==MODEL and a.rpm==4 and a.api_workers==1 and 0<a.api_calls<=96 and a.token_budget>0,'OLYMPUS API contract')
        need(not a.oracle_private,'OLYMPUS requires collective scope')
    if getattr(a,'r104',False):need(a.olympus_arm and a.episteme and 0<=a.r104_prior_limit<=100 and (not a.r104_prior or (not a.mock_api and a.r104_prior.is_file())), 'R10.4 settings')
    if getattr(a,'r107',False):need(a.r106 and a.hephaestus,'R10.7 requires R10.6 and HEPHAESTUS')
    if getattr(a,'r106',False):need(a.r105,'R10.6 requires R10.5 full engine')
    if getattr(a,'r105',False):need(a.r104 and a.olympus_arm and (not a.mock_api or not a.r105_literature),'R10.5 requires R10.4 full engine; MOCK never accesses external sources')
    if a.synthetic:a.market_csv=None
    if a.api_calls:need(a.backtests_per_tick>=25,'API response path reserve: use >=25')
    return modes

class View:
    def __init__(self):self.lock=threading.Lock();self.world={};self.frame=None;self.frame_bytes=b'null';self.world_bytes=b'{}';self.frame_at=None;self.stage_at=time.monotonic();self.startup={'stage':'Preparando execução','ready':0,'total':0,'tick':0}
    def progress(self,stage,ready,total):
        self.phase(stage,0,ready,total)
        print(f'INICIALIZAÇÃO | {stage} | {ready}/{total}',flush=True)
    def phase(self,stage,tick,ready=0,total=0):
        with self.lock:
            if self.startup.get('stage')!=stage or self.startup.get('tick')!=tick:self.stage_at=time.monotonic()
            self.startup={'stage':stage,'ready':ready,'total':total,'tick':tick}
    def publish(self,w,f=None):
        frame=f if f is not None else w.frame();data=fin.canonical(frame).encode();world=fin.canonical(w.world_static).encode()
        with self.lock:self.world=w.world_static;self.frame=frame;self.frame_bytes=data;self.world_bytes=world;self.frame_at=time.monotonic()
        if f is not None:self.phase('Quadro final',w.tick,len(w.ants),len(w.ants))
    def status_bytes(self):
        with self.lock:
            now=time.monotonic();v={**self.startup,'stage_seconds':round(now-self.stage_at,1),'frame_age_seconds':None if self.frame_at is None else round(now-self.frame_at,1)}
        return fin.canonical(v).encode()

def serve(port,view):
    class H(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            route=urlparse(self.path).path
            if route=='/':data=(ROOT/'acre_st040_athena_cinematic.html').read_bytes();typ='text/html; charset=utf-8'
            elif route in ('/state','/world','/startup'):
                if route=='/startup':data=view.status_bytes()
                else:
                    with view.lock:data=view.frame_bytes if route=='/state' else view.world_bytes
                typ='application/json; charset=utf-8'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):pass
    s=ThreadingHTTPServer(('127.0.0.1',port),H);s.daemon_threads=True;threading.Thread(target=s.serve_forever,daemon=True).start();return s

def zip_result(folder):
    z=folder/'acre_st040_r9_resumo.zip';temp=z.with_suffix('.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as out:
        for p in sorted(folder.rglob('*')):
            if p.is_file() and not {'neural','meduza_private'}.intersection(p.relative_to(folder).parts) and (p.suffix not in ('.zip','.tmp','.pyc','.jsonl','.pt') or p.name in ('r7_ledger.jsonl','r7_activity.jsonl','runtime_events.jsonl','meduza_decisions.jsonl','meduza_messages.jsonl','r10_ideas.jsonl','r105_logos_chaos.jsonl','cerberos_resources.jsonl')) and not p.name.endswith(('-wal','-shm')):out.write(p,p.relative_to(folder))
    with zipfile.ZipFile(temp) as out:need(out.testzip() is None,'ZIP CRC')
    temp.replace(z);return z

def main():
    global STOP
    a=parser().parse_args();modes=validate(a)
    if a.olympus_arm:
        global VERSION
        VERSION='ACRE-ST040-ATHENA-R10.9-LOGISTIKOS-MODULAR' if a.r107 else 'ACRE-ST040-ATHENA-R10.6-PRAXIS-TELOS' if a.r106 else 'ACRE-ST040-ATHENA-R10.5-LOGOS-CHAOS' if a.r105 else 'ACRE-ST040-ATHENA-R10.4-EVOLUTION' if a.r104 else 'ACRE-ST040-ATHENA-R10.3-OLYMPUS'
    if a.check:
        import unittest
        suite=unittest.defaultTestLoader.loadTestsFromNames(['test_athena_core','test_athena_r1','test_athena_r2','test_athena_r3','test_athena_r31','test_athena_r4','test_athena_r5','test_metis']);result=unittest.TextTestRunner(verbosity=2).run(suite);return 0 if result.wasSuccessful() else 1
    if a.metis_model:
        from metis_storage import confined
        a.metis_storage_guard=True;a.metis_model=confined(a.metis_model,10);confined(ROOT,10)
        if a.meduza_model:a.meduza_model=confined(a.meduza_model,10);a.hermes_model=confined(a.hermes_model,10)
        if a.olympus_arm:
            from olympus_runtime import verify_weights
            for v in verify_weights(a.olympus_arm).values():confined(v,10)
        if a.output:a.output=confined(a.output,10)
        if a.r104_prior:a.r104_prior=confined(a.r104_prior,10)
        if a.metis_g2_run:
            from metis_storage import require_mount,PROJECT
            dev=require_mount(10);run=a.metis_g2_run;allowed=PROJECT
            need(run.is_absolute() and run.resolve()==run and run==allowed and run.is_dir() and run.stat().st_dev==dev,'G3 experiment path outside Sherlock')
    if a.olympus_arm:
        from verify_olympus import METIS,gate
        need(a.metis_model.resolve()==METIS,'OLYMPUS requires original local METIS foundation')
        if not a.mock_api:
            need(a.metis_g2_run is not None,'R10.9 G3 patch requires explicit experimental launcher for real API')
            gate(a.olympus_arm,r104=a.r104,r105=a.r105,r106=a.r106,r107=a.r107)
            if a.metis_g2_run:
                from r109_metis_g3_runtime import live_gate
                live_gate(a.metis_g2_run,ROOT,a)
    a.key=os.environ.get('NVIDIA_API_KEY','') if a.api_calls and not a.mock_api else ''
    if a.api_calls and not a.mock_api and not a.key:a.key=getpass.getpass('NVIDIA_API_KEY: ');need(a.key,'API solicitada sem chave')
    folder=(a.output or ROOT/'runs'/('athena-r7-'+time.strftime('%Y%m%d-%H%M%S'))).resolve()
    if a.metis_model:
        from metis_storage import confined
        confined(folder,10)
    folder.mkdir(parents=True,exist_ok=False);doc=library(a.library);view=View();srv=None;reason='complete';reports=[];deadline=None
    atomic(folder/'manifest.json',{'version':VERSION,'settings':cfg(a),'planned':len(modes)*a.replicas,'source_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')},'pdf_sha256':PDF_HASH,'market_sha256':hashlib.sha256(a.market_csv.read_bytes()).hexdigest() if a.market_csv else None,'note':'historical and synthetic paper simulation; optional prospective observations; no real orders; minutes per cell including intended finalization reserve, not a hard cap'})
    if not a.no_panel:srv=serve(a.port,view);print(f'PAINEL: http://127.0.0.1:{srv.server_port}',flush=True)
    try:
        for rep in range(a.replicas):
            for mode in modes:
                if STOP:reason='interrupted';break
                started=time.monotonic();deadline=started+a.minutes*60*(1-a.evaluation_reserve)
                d=folder/f'seed{a.seed+rep}_{mode}';d.mkdir();w=Athena(a,a.seed+rep,mode,d,doc,progress=view.progress,phase=view.phase)
                view.progress('Checkpoint inicial',len(w.ants),a.population);w.checkpoint()
                startup_seconds=time.monotonic()-started
                if a.memory_efficient:
                    started=time.monotonic();deadline=started+a.minutes*60*(1-a.evaluation_reserve);w.api_started_at=started
                    if w.metis:w.metis.started=started
                    if w.r7:w.r7.start=started
                view.publish(w);view.progress('Investigação iniciada',len(w.ants),a.population);status='complete'
                try:
                    for _ in range(a.ticks):
                        if STOP or time.monotonic()>=deadline:status='interrupted' if STOP else 'time_limit';break
                        if not w.ants:status='extinct';break
                        if w.budget.available.work<=0:status='work_limit';break
                        if a.metis_model:confined(d,0)
                        if a.meduza_model and w.tick%5==0:
                            from verify_r9_preflight import mem_available
                            if mem_available()<1024**3 or shutil.disk_usage(d).free<4*1024**3:
                                w.stats['resource_stop']+=1;w.event('resource_stop',ram_available=mem_available(),disk_available=shutil.disk_usage(d).free);status='work_limit';break
                        w.step()
                        if w.tick%a.checkpoint==0:w.checkpoint()
                        w.recovery_snapshot('research')
                        if w.tick%a.publish_every==0:
                            t=time.monotonic();w.phase('Publicando quadro');view.publish(w);w.profile['telemetry_seconds']+=time.monotonic()-t;w.phase('Ciclo concluído',len(w.ants),len(w.ants))
                        if srv and a.visual_delay:time.sleep(a.visual_delay)
                        elif a.mock_api and w.pending_jobs:time.sleep(.001)
                except BaseException as e:status='error';w.event('error',type=type(e).__name__);raise
                finally:
                    if status!='error':
                        if not w.ants and status=='complete':status='extinct'
                        research_seconds=time.monotonic()-started;r,f=w.close(status);r['elapsed']={'research_seconds':research_seconds,'including_close_seconds':time.monotonic()-started,'requested_minutes':a.minutes,'startup_seconds':startup_seconds};atomic(d/'report.json',r);view.publish(w,f);reports.append(r);atomic(folder/'report_all.json',reports);atomic(folder/'run_status.json',{'status':status,'written':len(reports),'planned':len(modes)*a.replicas})
                    else:w.cleanup_error()
                if status not in ('complete','extinct','time_limit','work_limit'):reason=status;break
            if reason!='complete':break
    except BaseException:
        import traceback
        reason='error';original=traceback.format_exc()
        if a.metis_model:confined(folder,0)
        (folder/'error_traceback.txt').write_text(original)
        # Make a consistent SQLite export and preserve the original traceback.
        if 'w' in locals() and not w._closed:w.cleanup_error()
        raise
    finally:
        if a.metis_model:
            from metis_storage import confined
            confined(folder,0)
        atomic(folder/'run_status.json',{'status':reason,'written':len(reports),'cells_with_budget_or_time_limit':sum(r['status'] in ('time_limit','work_limit') for r in reports),'completed':sum(r['status'] in ('complete','extinct','time_limit','work_limit') and bool(r['finance']['blind']) for r in reports),'planned':len(modes)*a.replicas});print('RESULTADO:',zip_result(folder),flush=True)
        if srv:
            if a.keep_open and reason=='complete' and not STOP:
                print('Painel final aberto; Ctrl+C para sair.',flush=True)
                while not STOP:time.sleep(.2)
            srv.shutdown();srv.server_close()
    return 0 if reason=='complete' else 2

def stop(*_):
    global STOP;STOP=True
if __name__=='__main__':signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop);sys.exit(main())
