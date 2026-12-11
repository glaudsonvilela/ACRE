"""Native ATHENA bridge for private MEDUZA decoders and HERMES. No hidden outcomes.
Historical development policies are analogues, not a causal posterior. Their
public contingency tables teach an investigative proxy, not the actual solution.
"""
from __future__ import annotations
import collections as C, copy, hashlib, json, math, random, shutil, time
from pathlib import Path
import torch
from torch.nn import functional as F
import meduza as m
import hermes as h
import acre_st039_finance_r2 as fin
from metis_neural import sha,atomic_save,atomic_json

VERSION='meduza-plasticity-r9/1'
MAX_MESSAGES=4096

def risk_class(row,reference,minimum):
    if row['liquidations']>0 or row['spot_min']<minimum:return 0
    if fin.aggregate([row])['quality']<fin.aggregate([reference])['quality']-.02:return 1
    return 2

def build_snapshot(lab,s,choices):
    """Use only already computed development paths of policies known to s.
    Candidate query ids are slots, mapped to native stress operations.
    No simulations or hidden results are computed here.
    """
    baseline=lab.baselines['hold_80_20'];ids=[s.fin_active,baseline]+sorted(s.fin_known,key=str)
    ids=list(dict.fromkeys(i for i in ids if i in lab.nodes and i in s.fin_brain))
    def cache(i):return lab.row_cache.get((lab.scope_by_node[i],lab.nodes[i]['semantic_hash']),{})
    ref=cache(baseline)
    # One representative actual option per regime with an observed analogue.
    ops=[];seen=set()
    ordered=list(choices);s.r.shuffle(ordered)
    for spec in ordered:
        regime=spec[0]
        if regime in seen:continue
        j=next((j for j,x in enumerate(lab.dev_specs) if x.get('kind')==regime and j in ref),None)
        if j is None:continue
        seen.add(regime);ops.append((tuple(spec),j))
        if len(ops)>=6:break
    if len(ops)<2:return None
    paths=[j for _,j in ops];known=[i for i in ids if all(j in cache(i) for j in paths)]
    # Diversify the evidence subset using the individual's seeded RNG; do not expose unseen policies.
    if len(known)>2:
        anchors=known[:2];known=anchors+s.r.sample(known[2:],s.r.randint(1,min(4,len(known)-2)))
    s.r.shuffle(ops)
    paths=[j for _,j in ops]
    if len(known)<2:return None
    # Objective: distinguish the observed development viability classes.
    r=lab.nodes[baseline]['train'];classes=[]
    for i in known:
        a=lab.nodes[i]['train'];classes.append(0 if a['liquidations']>0 or a['spot_min']<lab.a.min_retained else 1 if a['quality']<r['quality']-.02 else 2)
    candidates=[]
    for k,(op,j) in enumerate(ops):
        groups=C.defaultdict(lambda:[0,0,0])
        for i,g in zip(known,classes):groups[risk_class(cache(i)[j],ref[j],lab.a.min_retained)][g]+=1
        candidates.append({'experiment':k,'cost':2,'rows':sorted(groups.values(),reverse=True)})
    snapshot={'domain':4,'budget':5,'candidates':candidates};m.validate(snapshot)
    return snapshot,[op for op,_ in ops],{'known_nodes':known,'classes':classes,'development_indices':paths,'scope':lab.scope_for(s),'context':lab.context}

class Replay:
    def __init__(self):self.rows=C.OrderedDict()
    def add(self,snapshot,priority,origin,key=None):
        if key is None:key=m.digest(snapshot)
        if key in self.rows:
            old=self.rows[key]
            if origin=='own':self.rows[key]=(old[0],max(old[1],float(priority)),origin)
            return False
        self.rows[key]=(copy.deepcopy(snapshot),float(priority),str(origin))
        if len(self.rows)>512:self.rows.popitem(last=False)
        return True
    def split(self):
        tr=[];va=[]
        for key,row in self.rows.items():(va if int(key[:8],16)%5==0 else tr).append(row)
        return tr,va
    def rows_for(self,seed,n=12):
        tr,_=self.split();rng=random.Random(seed);out=[]
        # Prioritize errors, but reserve opportunities for both private and peer evidence.
        for pool in ([x for x in tr if x[2]=='own'],[x for x in tr if x[2]!='own']):
            pool=sorted(pool,key=lambda x:-(x[1]+rng.random()*.025));out.extend(pool[:n//2])
        seen={m.digest(x[0]) for x in out};other=sorted(tr,key=lambda x:-(x[1]+rng.random()*.025));out.extend(x for x in other if m.digest(x[0]) not in seen)
        return [x[0] for x in out[:n]]

def scores(model,rows):return m.metrics(rows,m.choose_many(model,rows))
def acceptable(old,new,old_local,new_local):
    return (new['optimal_utility_rate']>=old['optimal_utility_rate']-.025 and new['mean_regret']<=old['mean_regret']+.003 and new_local['mean_regret']<old_local['mean_regret']-1e-6)

class Plasticity:
    def __init__(self,w):
        self.w=w;self.folder=w.folder/'meduza_private';self.folder.mkdir();self.count=C.Counter();self.models={};self.replay={};self.genomes={};self.individual=C.defaultdict(C.Counter);self.hashes={};self.seen=set();self.verified_messages={};self.pending={};self.recent=C.deque(maxlen=120);self.bus=m.OracleBus([]);self.cursor=0;self.eval=None;self.log=(w.folder/'meduza_decisions.jsonl').open('x',encoding='utf8');self.messages=(w.folder/'meduza_messages.jsonl').open('x',encoding='utf8')
        source=Path(w.a.meduza_model);dest=self.folder/'foundation_used.pt';shutil.copyfile(source,dest);self.foundation_hash=sha(dest)
        if self.foundation_hash!=sha(source):raise RuntimeError('MEDUZA source changed')
        self.base,bundle=m.load(dest);self.hashes[str(dest.relative_to(w.folder))]=self.foundation_hash;self.base.requires_grad_(False)
        self.bank=None;self.meta_hashes={}
        if getattr(w.a,'memory_efficient',False):
            from brain_bank import BrainBank
            def guard():
                if w.a.metis_storage_guard:
                    from metis_storage import confined
                    confined(self.folder,2)
            self.bank=BrainBank(w.folder,self.folder,dest,lambda cfg:m.Meduza(),m.config(),self.hashes,self.meta_hashes,guard,atomic_save,atomic_json,cache_limit=(w.cache_limits[1] if getattr(w.a,"async_engine",False) else 32),async_write=getattr(w.a,"async_engine",False));self.models=self.bank
        self.hermes=h.load(Path(w.a.hermes_model));self.hermes_hash=sha(w.a.hermes_model);self.anchor=m.data(945101,64,True);self.training_anchor=m.data(945102,128,False)
        self.w.event('meduza_foundation',sha256=self.foundation_hash,hermes_sha256=self.hermes_hash,parameters=self.base.count(),epoch=bundle.get('epoch'),protocol=VERSION)
    def save(self,i,kind):
        if self.w.a.metis_storage_guard:
            from metis_storage import confined
            confined(self.folder,2)
        if self.bank is not None:return self.bank.snapshot(i,kind,{'identity':i,'genome':self.genomes[i],'tick':self.w.tick})
        p=self.folder/f'ant_{i:05d}'/(kind+'.pt');atomic_save(p,dict(config=m.config(),state=self.models[i].state_dict(),epoch=0,identity=i,genome=self.genomes[i]));rel=str(p.relative_to(self.w.folder));self.hashes[rel]=sha(p);return rel
    def birth(self,s,parents):
        i=s.id
        if self.bank is not None:self.bank.register(i)
        else:self.models[i]=copy.deepcopy(self.base).requires_grad_(True).eval()
        self.replay[i]=Replay();self.bus.agents=(*self.bus.agents,i);self.bus.mail[i]=[]
        teachers=[p.id for p in parents if p.id in self.models];refs=[];rng=random.Random(self.w.seed+i*713)
        lr=3e-4 if not teachers else min(6e-4,max(3e-5,sum(self.genomes[p]['lr'] for p in teachers)/len(teachers)*rng.uniform(.9,1.1)))
        self.genomes[i]=dict(id=i,generation=s.gen,parents=list(s.parents),teachers=teachers,lr=lr,foundation=self.foundation_hash,architecture=m.config(),parent_snapshots=refs)
        self.count['brains_born']+=1
        for p in teachers:
            refs.append({'id':p,'snapshot':self.save(p,f'parent_of_{i:05d}')})
            for snapshot,priority,origin in self.replay[p].rows.values():self.replay[i].add(snapshot,priority,'parent:'+str(p))
        if teachers and self.count['gradient_steps']<self.w.a.meduza_steps:
            rows=self.replay[i].rows_for(i,12)
            if not rows:rows=rng.sample(self.training_anchor,12)
            # Distill both parental outputs, plus the verifiable public labels.
            # Acceptance uses separate development anchors, never reserved examples.
            old=scores(self.models[i],self.anchor);trial=copy.deepcopy(self.models[i]);opt=torch.optim.AdamW(trial.parameters(),lr=lr)
            x,y,pos=m.batch_tokens(rows,[m.label(z) for z in rows])
            with torch.no_grad():probs=torch.stack([F.softmax(m.action_logits(self.models[p](x),pos,rows),dim=1) for p in teachers]).mean(0)
            loss,_=m.step(trial,opt,rows,probs);trial.eval();self.count['gradient_steps']+=1;self.count['inheritance_attempts']+=1
            new=scores(trial,self.anchor);ok=new['optimal_utility_rate']>=old['optimal_utility_rate']-.025 and new['mean_regret']<=old['mean_regret']+.003
            if ok:self.models[i]=trial;self.count['inheritance_accepted']+=1
            self.genomes[i]['parental_attempt']={'accepted':ok,'loss':loss,'before':old,'after':new,'examples':len(rows),'actual_parent_replay':len(self.replay[i].rows)}
        self.genomes[i]['initial']=self.save(i,'initial');self.w.event('meduza_birth',id=i,parents=list(s.parents),teachers=teachers,lr=lr,initial_sha256=self.hashes[self.genomes[i]['initial']],parental_attempt=self.genomes[i].get('parental_attempt'))
    def retire(self,s):
        if s.id not in self.models:return
        self.save(s.id,'retired');del self.models[s.id];del self.replay[s.id];self.bus.mail[s.id].clear();self.pending.pop(s.id,None)
    def receive(self,i):
        for message in self.bus.receive(i):
            # The bus has already validated the public label. Recheck once per message, then deliver independent replay copies.
            mid=message['id']
            if mid not in self.verified_messages:
                assert message['verified_label']==m.label(message['snapshot']);self.verified_messages[mid]=m.digest(message['snapshot']);self.count['delivery_label_checks']+=1
            self.replay[i].add(message['snapshot'],0.03,'peer:'+str(message['sender']),key=self.verified_messages[mid]);self.count['deliveries']+=1;self.individual[i]['received']+=1;self.recent.append({'sender':message['sender'],'recipient':i,'tick':self.w.tick})
    def _choose(self,s,choices,channel):
        result=build_snapshot(self.w.finlab,s,choices)
        if result is None:self.count['insufficient_analogues']+=1;return None
        snap,ops,provenance=result;i=s.id;self.receive(i)
        original=m.choose(self.models[i],snap);hermes=m.hermes_choice(self.hermes,snap);metis=m.metis_choice(self.w.metis.models[i],snap) if self.w.metis else None
        final=m.assisted_choice(self.hermes,snap,original);u=m.utilities(snap);best=max(0.,max(u));actual=0. if original==m.STOP else u[original]
        key=m.digest(snap);self.replay[i].add(snap,max(0.,best-actual),'own');self.count['inferences']+=1;self.count['hermes_changes']+=int(original!=final);self.individual[i]['inferences']+=1
        advice=None
        if getattr(self.w.a,'r107',False) and metis is not None:
            from r107_metis import merge
            advice=merge(snap,metis,final)
            final=advice['final'];self.count['metis_verified_contributions']+=int(advice['applied'])
        g2_advice=None
        if getattr(self.w,'metis_g2',None):
            g2_advice=self.w.metis_g2.question(s,snap,final)
            if g2_advice is not None:final=g2_advice['final']
        packet,decoded=h.envelope('teach','r9.question.v1',{'sender':i,'channel':channel,'snapshot':snap,'operations':[list(z) for z in ops],'decision':final,'provenance':provenance})
        if decoded['snapshot']!=snap:raise RuntimeError('HERMES native roundtrip')
        row={'tick':self.w.tick,'id':i,'channel':channel,'snapshot':snap,'provenance':provenance,'operations':[list(z) for z in ops],'metis':metis,'meduza':original,'hermes':hermes,'final':final,'exact':m.label(snap),'proxy_regret':max(0.,best-actual),'wire_bytes':len(packet),'wire_sha256':hashlib.sha256(packet).hexdigest()}
        if advice is not None:row['metis_verified']=advice
        if g2_advice is not None:row['metis_g2_verified']=g2_advice
        self.log.write(m.canon(row)+'\n');self.w.event('meduza_selection',id=i,channel=channel,meduza=original,hermes=hermes,metis=metis,final=final,proxy_regret=row['proxy_regret'],snapshot=key);self.w.r7.scene(i,'meduza',channel=channel)
        recipients=sorted(j for j in self.w.ants if j!=i and j in self.models)
        if recipients and key not in self.seen and len(self.bus.log)<MAX_MESSAGES:
            self.seen.add(key);mid=self.bus.publish(i,recipients,snap,original,m.label(snap));self.messages.write(m.canon(self.bus.log[-1])+'\n');self.count['messages']+=1;self.count['wire_bytes']+=self.bus.log[-1]['wire_bytes'];self.w.finlab.registry.event('meduza_verified_proxy',scope=provenance['scope'],author=i,tick=self.w.tick,message=mid,context=provenance['context'],nodes=provenance['known_nodes'],development_indices=provenance['development_indices']);self.w.event('meduza_oracle_publish',id=i,message=mid,recipients=recipients)
        if final==m.STOP:self.count['proxy_abstentions']+=1;return None
        self.count['selected_'+channel]+=1;self.individual[i]['selected']+=1;return ops[final]
    def challenge(self,s,choices):
        selected=self._choose(s,choices,'challenge')
        if selected is not None:self.pending[s.id]=(self.w.tick,selected)
        return selected
    def question(self,s,q):
        # Keep the original research objective and gateway. Augment with one selected experiment.
        options=self.w.finlab._challenge_choices(s,q['node']);chosen=self._choose(s,options,'prometheus')
        if chosen is None:return
        kind,shock,cost,replica=chosen;q['question']+=f' Compare, se pertinente, um contrafactual de {kind} (choque={shock}, custo={cost}); indique hipótese discriminatória e teste verificável, sem assumir que o resultado é conhecido.';q['key']=fin.digest([q['key'],'r9-meduza',list(chosen)])[:24]
    def outcome(self,s,spec,r):
        old=self.pending.pop(s.id,None)
        if old and old[0]==self.w.tick:
            self.count['native_experiments_completed']+=1;self.w.event('meduza_native_outcome',id=s.id,choice=list(old[1]),node=r['node'],counterexample=r['counterexample'],deficit=r['deficit'],spec=spec)
        # Retrospective learning from actually executed challenges. No conjectured results.
        l=self.w.finlab;scope=l.scope_for(s);baseline=l.nodes[l.baselines['hold_80_20']]['train']['quality']
        ids=[r['node']]+[i for i in sorted(s.fin_known) if i!=r['node'] and i in s.fin_brain]
        ids=[i for i in ids if i in l.nodes and len(l.challenge_keys.get((scope,l.nodes[i]['semantic_hash']),()))>=2]
        if len(ids)<2:return
        first=ids[0];first_sem=l.nodes[first]['semantic_hash'];first_ops=l.challenge_keys[scope,first_sem]
        second=next((i for i in ids[1:12] if len(first_ops & l.challenge_keys[scope,l.nodes[i]['semantic_hash']])>=2),None)
        if second is None:return
        common=sorted(first_ops & l.challenge_keys[scope,l.nodes[second]['semantic_hash']])[:6];known=[first,second];classes=[]
        for i in known:
            a=l.nodes[i]['train'];classes.append(0 if a['liquidations'] or a['spot_min']<l.a.min_retained else 1 if a['quality']<baseline-.02 else 2)
        candidates=[]
        for j,op in enumerate(common):
            groups=C.defaultdict(lambda:[0,0,0])
            for i,g in zip(known,classes):
                x=l.challenges[(scope,l.nodes[i]['semantic_hash'],*op)];cl=0 if x['liquidations'] or x['metrics']['spot_min']<l.a.min_retained else 1 if x['quality']<x['reference']-.02 else 2;groups[cl][g]+=1
            candidates.append({'experiment':j,'cost':2,'rows':sorted(groups.values(),reverse=True)})
        snap={'domain':4,'budget':5,'candidates':candidates};m.validate(snap)
        if self.replay[s.id].add(snap,.10,'own'):
            self.count['observed_replay_examples']+=1;self.w.event('meduza_observed_replay',id=s.id,scope=scope,known_nodes=known,operations=[list(x) for x in common],snapshot=snap,exact=m.label(snap))
            key=m.digest(snap);recipients=sorted(i for i in self.w.ants if i!=s.id and i in self.models)
            if recipients and key not in self.seen and len(self.bus.log)<MAX_MESSAGES:
                self.seen.add(key);proposal=m.choose(self.models[s.id],snap);mid=self.bus.publish(s.id,recipients,snap,proposal,m.label(snap));self.messages.write(m.canon(self.bus.log[-1])+'\n');self.count['messages']+=1;self.count['wire_bytes']+=self.bus.log[-1]['wire_bytes'];l.registry.event('meduza_verified_observation',scope=scope,author=s.id,tick=self.w.tick,message=mid,nodes=known,operations=[list(x) for x in common]);self.w.event('meduza_oracle_publish',id=s.id,message=mid,recipients=recipients)
    def train_one(self,i):
        if self.bank is not None and self.bank.async_write and not self.bank.ready(i):self.count["writer_deferrals"]+=1;return False
        tr,va=self.replay[i].split()
        if len(tr)<8 or len(va)<2:return False
        if self.count['gradient_steps']+2>self.w.a.meduza_steps:return False
        rows=self.replay[i].rows_for(self.w.seed+self.w.tick+i,12);rng=random.Random(self.w.seed+self.w.tick*97+i);valid=[x[0] for x in va[-24:]];base=self.models[i];old=scores(base,self.anchor);old_local=scores(base,valid);trial=copy.deepcopy(base);lr=self.genomes[i]['lr'];opt=torch.optim.AdamW(trial.parameters(),lr=lr);trial.train();loss=[]
        for k in range(2):
            b=rows[k*6:k*6+6] or rows[:6];b=b+rng.sample(self.training_anchor,2);l,_=m.step(trial,opt,b);loss.append(l)
        trial.eval();new=scores(trial,self.anchor);new_local=scores(trial,valid);ok=acceptable(old,new,old_local,new_local);self.count['gradient_steps']+=2;self.count['plasticity_attempts']+=1;self.individual[i]['attempts']+=1
        if ok:self.models[i]=trial;self.count['plasticity_accepted']+=1;self.individual[i]['accepted']+=1
        else:self.count['plasticity_rejected']+=1
        self.genomes[i]['lr']=min(6e-4,max(3e-5,lr*(1.08 if ok else .5)));self.w.event('meduza_plasticity',id=i,accepted=ok,lr=lr,losses=loss,train_distinct=len(tr),validation_distinct=len(va),before=old,after=new,local_before=old_local,local_after=new_local);self.w.r7.scene(i,'meduza_train');return True
    def tick(self):
        ids=sorted(self.models)
        if not ids:return
        # Addressed delivery for all living agents; training is budgeted, not 100 simultaneous optimizers.
        for i in ids:self.receive(i)
        if self.w.tick%self.w.a.meduza_every or self.count['gradient_steps']>=self.w.a.meduza_steps:return
        for j in range(len(ids)):
            i=ids[(self.cursor+j)%len(ids)]
            if getattr(self.w,"episteme",None) and self.w.episteme.nursery(i):continue
            if self.train_one(i):self.cursor=(self.cursor+j+1)%len(ids);break
    def checkpoint(self):
        if self.bank is not None:self.bank.flush()
        for i in sorted(self.models):self.save(i,'latest')
        self.log.flush();self.messages.flush();atomic_json(self.w.folder/'meduza_manifest.json',{'version':VERSION,'foundation_sha256':self.foundation_hash,'hashes':self.hashes,'metadata_hashes':self.meta_hashes,'genomes':self.genomes,'summary':self.summary()})
    def freeze(self):
        rows=m.data(945901,128,True);rng=random.Random(self.w.seed+945901);samples=[]
        for i in rng.sample(sorted(self.models),min(8,len(self.models))):
            initial,_=m.load(self.w.folder/self.genomes[i]['initial']);a=scores(initial,rows);b=scores(self.models[i],rows);samples.append({'id':i,'initial':a,'final':b,'regret_gain':a['mean_regret']-b['mean_regret']})
        children=[i for i,g in self.genomes.items() if len(g['parent_snapshots'])==2];pairs=[]
        for i in rng.sample(children,min(12 if getattr(self.w.a,'r105',False) else 4,len(children))):
            g=self.genomes[i];child=scores(m.load(self.w.folder/g['initial'])[0],rows);p=[scores(m.load(self.w.folder/z['snapshot'])[0],rows) for z in g['parent_snapshots']];pairs.append({'id':i,'parents':g['parents'],'child':child,'parent_scores':p,'regret_gain_vs_best_parent':min(z['mean_regret'] for z in p)-child['mean_regret']})
        self.eval={'seed':945901,'foundation':scores(self.base,rows),'individual':samples,'pairs':pairs,'scope':'Reserved abstract partition tasks, not causal finance, not ANT002. No feedback.'};atomic_json(self.w.folder/'meduza_evaluation.json',self.eval)
    def summary(self):return {'version':VERSION,'living':len(self.models),'storage':self.bank.summary() if self.bank is not None else {'mode':'resident'},'parameters_per_brain':self.base.count(),'hermes_parameters':sum(x.numel() for x in self.hermes.parameters()),'foundation_sha256':self.foundation_hash,'hermes_sha256':self.hermes_hash,'counts':dict(self.count),'gradient_budget':self.w.a.meduza_steps,'individual':{str(i):dict(c) for i,c in self.individual.items()},'oracle_head':self.bus.head,'recent':list(self.recent),'evaluation':self.eval,'scope':'Native stress/question selection using observed development-policy analogues. Exact labels are a proxy, not knowledge of future outcomes. HERMES may change MEDUZA choice.'}
    def audit(self):
        assert self.bus.audit()
        resident=self.bank.resident if self.bank is not None else self.models
        assert len({next(x.parameters()).data_ptr() for x in resident.values()})==len(resident)
        actual={str(p.relative_to(self.w.folder)) for p in self.folder.rglob('*.pt')};assert actual==set(self.hashes)
        if self.bank is not None:
            from brain_bank import audit_files
            self.bank.close();audit_files(self.w.folder,self.folder,self.hashes,self.meta_hashes)
        else:
            for rel,x in self.hashes.items():assert sha(self.w.folder/rel)==x
        self.log.flush();self.messages.flush()
        with (self.w.folder/'meduza_messages.jsonl').open() as f:assert [json.loads(x) for x in f]==self.bus.log
        n=0
        with (self.w.folder/'meduza_decisions.jsonl').open() as f:
            for line in f:
                r=json.loads(line);m.validate(r['snapshot']);assert r['exact']==m.label(r['snapshot']);n+=1
        assert n==self.count['inferences'];self.log.close();self.messages.close();return {'passed':True,'files':len(actual),'decisions':n,'messages':len(self.bus.log),'scope':'Weight hashes, message replay, private objects and exact proxy labels; not independent scientific validity.'}
