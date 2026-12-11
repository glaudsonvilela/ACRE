"""Real parameter learning: a scientific task network, not an LLM.
Each individual owns all tensors; action values and tool utility are learned from
executed development evidence. No holdout is fed back into the runtime.
"""
from __future__ import annotations
from pathlib import Path
import collections as C, copy, hashlib, json, math, os, random, time
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
import metis_science as sci

VERSION='metis-neural/1'

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def atomic_save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('wb') as f:torch.save(obj,f);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def atomic_json(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False));os.replace(tmp,path)

class Brain(nn.Module):
    def __init__(self,width=448,depth=6,actions=26):
        super().__init__();self.width=width;self.depth=depth;self.actions=actions
        self.entry=nn.Linear(sci.DIM,width);self.blocks=nn.ModuleList(nn.Linear(width,width) for _ in range(depth-1))
        self.numeric=nn.Linear(width,1);self.tool=nn.Linear(width,len(sci.OPS));self.action=nn.Linear(width,actions);self.claim=nn.Linear(width,1)
        # Untrained action/claim heads must not give arbitrary initial preferences.
        for head in (self.action,self.claim):nn.init.zeros_(head.weight);nn.init.zeros_(head.bias)
    def forward(self,x):
        h=F.silu(self.entry(x))
        for layer in self.blocks:h=h+.5*F.silu(layer(h))
        return self.numeric(h).squeeze(-1),self.tool(h),self.action(h),self.claim(h).squeeze(-1)
    @property
    def parameters_count(self):return sum(x.numel() for x in self.parameters())
    def config(self):return dict(width=self.width,depth=self.depth,actions=self.actions)

def load_foundation(path):
    d=torch.load(path,map_location='cpu',weights_only=True)
    if d.get('version')=='metis-v2-r8/1':
        from r9_metis import load_r9_foundation
        return load_r9_foundation(d)
    if d.get('version')!=VERSION or d.get('tasks')!=[t[0] for t in sci.TASKS] or d.get('ops')!=list(sci.OPS) or d.get('curriculum_sha256')!=sha(Path(sci.__file__)) or d.get('epochs',0)<1:raise ValueError('Fundação incompatível com currículo METIS.')
    m=Brain(**d['config']);m.load_state_dict(d['state']);m.eval();return m,d

def tensor(a):return torch.as_tensor(a,dtype=torch.float32)

def evaluate(model,arrays):
    x,y,ids,tx,ty=arrays;dev=next(model.parameters()).device
    with torch.no_grad():
        p=model(tensor(x).to(dev))[0].cpu().numpy();t=model(tensor(tx).to(dev))[1].cpu().numpy()
    error=np.abs(p-y);indices=t.argmax(1);chosen=ty[np.arange(len(ty)),indices];best=ty.max(1)
    # Evaluate the option of not accepting a predicted nonpositive instrument.
    # Keep the historical forced-choice metric intact for comparison.
    adopt=t[np.arange(len(t)),indices]>0.
    safe=np.where(adopt,chosen,0.);oracle=np.maximum(best,0.)
    return {'numeric_mae':float(error.mean()),'numeric_within_005':float(np.mean(error<=.05)),
        'tool_mae':float(np.abs(t-ty).mean()),'tool_regret':float(np.mean(best-chosen)),
        'tool_choice_gain':float(chosen.mean()),'tool_oracle_gain':float(best.mean()),
        'tool_abstention_rate':float(np.mean(~adopt)),'tool_advisory_gain':float(safe.mean()),
        'tool_advisory_regret':float((oracle-safe).mean()),'tool_advisory_oracle_gain':float(oracle.mean()),
        'per_task':{sci.TASKS[i][0]:{'n':int(np.sum(ids==i)),'mae':float(error[ids==i].mean()),'within_005':float(np.mean(error[ids==i]<=.05))} for i in np.unique(ids)}}

class Metis:
    """Private CPU models; fixed per-cell online budget; no implicit reward."""
    def __init__(self,w,actions):
        self.w=w;self.actions=tuple(actions);self.a=w.a;self.models={};self.replay={};self.count=C.Counter();self.individual={};self.births={};self.hashes={};self.evaluation=None;self.training_seconds=0.;self.checkpoint_seconds=0.;self.folder=w.folder/'neural';self.folder.mkdir();self.check_disk()
        # Preserve exactly the foundation used, even if the user continues pretraining later.
        import shutil
        source=Path(self.a.metis_model);self.base_hash=sha(source);dest=self.folder/'foundation_used.pt';shutil.copyfile(source,dest)
        if sha(dest)!=self.base_hash:raise RuntimeError('Foundation changed during copy')
        self.base,self.bundle=load_foundation(dest)
        self.bundle.pop("state",None) # Do not retain a second foundation tensor set.
        self.bank=None;self.meta_hashes={};self.exam_cache={};self.train_queue=C.OrderedDict();self.async_engine=getattr(self.a,"async_engine",False);self.train_tick_seconds=0.;self.max_train_tick_seconds=0.;self.max_online_per_tick=0
        if getattr(self.a,"memory_efficient",False):
            from brain_bank import BrainBank
            factory=type(self.base);self.bank=BrainBank(w.folder,self.folder,dest,lambda cfg:factory(**cfg),self.base.config(),self.hashes,self.meta_hashes,self.check_disk,atomic_save,atomic_json,cache_limit=(w.cache_limits[0] if self.async_engine else 16),async_write=self.async_engine);self.models=self.bank
        self.hashes[str(dest.relative_to(w.folder))]=self.base_hash
        rp=source.parent/'training_report.json'
        if rp.is_file():
            tr=json.loads(rp.read_text())
            if tr.get('foundation_sha256',tr.get('foundation_sha'))==self.base_hash:atomic_json(w.folder/'metis_pretraining_report.json',tr)
        if self.base.actions!=len(actions):raise ValueError('Dimensão de ações incompatível')
        self.base.requires_grad_(False);self.started=time.monotonic()
        self.dx,self.dy,_=sci.numeric(92,int(self.bundle['seed'])+430)
        # The saved foundation's training anchors, distinct from all final tests.
        self.ax,self.ay,_=sci.numeric(512,int(self.bundle['seed'])+321)
        self.atx,self.aty=sci.tools(72,int(self.bundle['seed'])+322)
        self.expanded=self.base.parameters_count==9307239
        if self.expanded:
            import cognition_curriculum as cc
            self.r8ax,self.r8ay,_=cc.advanced(256,int(self.bundle['seed'])+323);self.r8qx,self.r8qy=cc.questions(128,int(self.bundle['seed'])+324)
        self.r=np.random.default_rng(w.seed+73101);self.active=w.mode!='programmatic';self.online=self.active and self.a.metis_online and w.mode not in ('no_learning','random');self.guiding=self.active and self.a.metis_guide and w.mode not in ('random','no_learning');self.transfer=self.online and self.a.metis_transfer and self.a.inherit_knowledge and w.finlab.shared and w.mode not in ('no_heritage','asexual_no_heritage')
        self.w.event('metis_foundation',sha256=self.base_hash,parameters=self.base.parameters_count,mode=w.mode,online=self.online,guiding=self.guiding,transfer=self.transfer)
    def check_disk(self):
        if self.a.metis_storage_guard:
            from metis_storage import confined
            confined(self.folder,2)
    def budget(self):
        elapsed=max(0.,time.monotonic()-self.started);duration=max(1.,self.a.minutes*60*(1-self.a.evaluation_reserve));phase=min(5,1+int(5*min(1.,max(self.w.tick/max(1,self.a.ticks),elapsed/duration))))
        return self.count['gradient_steps']<math.ceil(self.a.metis_steps*phase/5)
    def record(self,s,kind,x,target,index=-1):
        if not self.online or s.id not in self.replay:return
        x=np.asarray(x,np.float32);target=float(target)
        if x.shape!=(sci.DIM,) or not np.isfinite(x).all() or not math.isfinite(target):return
        self.replay[s.id].append((kind,x.copy(),target,int(index)));self.count[kind+'_examples']+=1;self.individual[s.id][kind+'_examples']+=1
    def _step(self,s,examples,teachers=(),inherit=False,guard=None):
        if not self.online or not self.budget():
            self.count['deferred_gradient_steps']+=1;return False
        start=time.monotonic();original=self.models[s.id];m=copy.deepcopy(original) if guard else original;m.train();opt=torch.optim.SGD(m.parameters(),lr=self.a.metis_lr)
        # Replay against exact scientific labels protects previously acquired competence.
        n=self.r.integers(0,len(self.ax),12);t=self.r.integers(0,len(self.atx),8);nx,ny=tensor(self.ax[n]),tensor(self.ay[n]);tx,ty=tensor(self.atx[t]),tensor(self.aty[t]);loss=F.mse_loss(m(nx)[0],ny)+.35*F.mse_loss(m(tx)[1],ty)
        if self.expanded:
            j=self.r.integers(0,len(self.r8ax),8);k=self.r.integers(0,len(self.r8qx),8)
            loss=loss+.35*F.smooth_l1_loss(m(tensor(self.r8ax[j]))[0],tensor(self.r8ay[j]))+.25*F.smooth_l1_loss(m(tensor(self.r8qx[k]))[4],tensor(self.r8qy[k]))
        if examples:
            x=tensor(np.stack([e[1] for e in examples]));out=m(x);terms=[]
            for k,head in [('numeric',0),('tool',1),('action',2),('claim',3)]:
                ix=[j for j,e in enumerate(examples) if e[0]==k]
                if not ix:continue
                target=tensor([examples[j][2] for j in ix]);pred=out[head][ix] if head in (0,3) else out[head][ix,[examples[j][3] for j in ix]]
                terms.append(F.smooth_l1_loss(pred,target))
            if terms:loss=loss+sum(terms)/len(terms)
        if teachers:
            # Output distillation from BOTH parents, not averaging incompatible weights.
            # Only on training anchors and observed experience contexts, never test seeds.
            with torch.no_grad():
                nt=torch.stack([p(nx)[0] for p in teachers]).mean(0);tt=torch.stack([p(tx)[1] for p in teachers]).mean(0)
            loss=loss+.25*(F.mse_loss(m(nx)[0],nt)+F.mse_loss(m(tx)[1],tt))
            if examples:
                # Distill predictions only where a relevant real example exists.
                with torch.no_grad():
                    parent_out=[p(x) for p in teachers]
                td=[]
                for k,head in [('tool',1),('action',2),('claim',3)]:
                    ix=[j for j,e in enumerate(examples) if e[0]==k]
                    if ix:
                        p=torch.stack([a[head][ix] for a in parent_out]).mean(0)
                        td.append(F.mse_loss(out[head][ix],p))
                if td:loss=loss+.10*sum(td)/len(td)
        if not torch.isfinite(loss):raise RuntimeError('METIS non-finite neural loss')
        opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.0);opt.step();opt.zero_grad(set_to_none=True);m.eval();self.count['gradient_steps']+=1;self.count['inheritance_steps' if inherit else 'online_steps']+=1;self.individual[s.id]['steps']+=1;self.individual[s.id]['last_loss']=float(loss.detach());self.training_seconds+=time.monotonic()-start
        if guard is not None and not guard(original,m):self.count["nursery_guard_rejections"]+=1;return False
        if self.bank is not None:
            t=time.monotonic();self.bank.commit(s.id,m);self.checkpoint_seconds+=time.monotonic()-t
        elif guard:self.models[s.id]=m
        return True
    def save(self,s,kind='latest'):
        start=time.monotonic();self.check_disk();examples=list(self.replay[s.id])
        if self.bank is not None:
            rel=self.bank.snapshot(s.id,kind,{'version':VERSION,'id':s.id,'generation':s.gen,'parents':list(s.parents),'tick':self.w.tick,'stats':dict(self.individual[s.id]),'replay':[{'kind':k,'x':x.tolist(),'target':y,'index':i} for k,x,y,i in examples]});self.checkpoint_seconds+=time.monotonic()-start;return rel
        p=self.folder/f'ant_{s.id:05d}'/f'{kind}.pt';obj={'version':VERSION,'config':self.models[s.id].config(),'state':self.models[s.id].state_dict(),'id':s.id,'generation':s.gen,'parents':list(s.parents),'tick':self.w.tick,'stats':dict(self.individual[s.id]),'replay':[{'kind':k,'x':tensor(x),'target':y,'index':i} for k,x,y,i in examples]};atomic_save(p,obj);rel=str(p.relative_to(self.w.folder));self.hashes[rel]=sha(p);self.checkpoint_seconds+=time.monotonic()-start;return rel
    def birth(self,s,parents):
        if not self.active:return
        if self.bank is not None:self.bank.register(s.id)
        else:self.models[s.id]=copy.deepcopy(self.base).requires_grad_(True).eval()
        self.replay[s.id]=C.deque(maxlen=128);self.individual[s.id]=C.Counter();self.count['brains_born']+=1
        teachers=[p for p in parents if p.id in self.models] if self.transfer else [];ps=[]
        # Snapshot actual parental states at conception for paired independent testing.
        for p in parents:
            if p.id in self.models:ps.append(self.save(p,f'parent_of_{s.id:05d}'))
        if teachers:
            examples=[]
            for p in teachers:
                vals=list(self.replay[p.id]);rng=random.Random(self.w.seed+s.id*97+p.id);examples.extend(rng.sample(vals,min(24,len(vals))))
            self.replay[s.id].extend(examples)
            steps=0
            for _ in range(self.a.metis_birth_steps):
                if self._step(s,examples,[self.models[p.id] for p in teachers],inherit=True):steps+=1
            self.count['neural_transfer_births']+=int(steps>0);self.count['two_teacher_births']+=int(steps>0 and len(teachers)==2);self.count['parent_replay_examples']+=len(examples)
        else:steps=0
        self.development_exam(s);initial=self.save(s,'initial');rec={'id':s.id,'generation':s.gen,'parents':list(s.parents),'teachers':[p.id for p in teachers],'steps':steps,'initial':initial,'parent_snapshots':ps};self.births[s.id]=rec;self.w.event('metis_birth',**rec,sha256=self.hashes[initial]);
    def retire(self,s):
        if s.id not in self.models:return
        if self.train_queue.pop(s.id,None) is not None:self.count['queued_retired']+=1
        self.save(s,'retired');del self.models[s.id];del self.replay[s.id]
    def action_scores(self,s,project,context):
        if s.id not in self.models:return None
        x=sci.action_features(s,project,context);s.metis_action_x=x
        s.metis_action_x_v108=None
        if getattr(self.a,'r107',False):
            from r108_logistikos import credit_features
            s.metis_action_x_v108=credit_features(x,s.credits,self.a.credit_cap)
            self.count['r108_credit_scale_changed']+=int(s.metis_action_x_v108[69]!=x[69])
        if not self.guiding:return None
        with torch.no_grad():v=self.models[s.id](tensor(x)[None])[2][0].numpy()
        self.count['action_inferences']+=1
        # Keep guidance on the trained interface until independent calibration.
        # Paired replay below begins calibration without changing the foundation schema.
        if getattr(s,'metis_action_x_v108',None) is not None:
            with torch.no_grad():v2=self.models[s.id](tensor(s.metis_action_x_v108)[None])[2][0].numpy()
            self.count['r108_credit_shadow_inferences']+=1
            self.count['r108_credit_shadow_argmax_changed']+=int(v.argmax()!=v2.argmax())
        return v
    def learn_action(self,s,project,context,action,reward):
        if not self.online or s.id not in self.models:return
        x=getattr(s,'metis_action_x',None)
        if x is None:return
        self.record(s,'action',x,2*float(reward),self.actions.index(action));s.metis_action_x=None
        # One paired corrected-scale replay for every four decisions, bounded.
        x2=getattr(s,'metis_action_x_v108',None)
        if x2 is not None and self.individual[s.id]['decisions']%4==0:
            self.record(s,'action',x2,2*float(reward),self.actions.index(action))
            self.count['r108_credit_calibration_examples']+=1
        s.metis_action_x_v108=None
        i=self.individual[s.id];i['decisions']+=1
        if action in ('risk','symbolic','math_bench','source','forecast') and i['decisions']%4==0 and self.count['quantitative_queries']<self.a.metis_questions:
            self.quantitative(s,action)
        if i['decisions']%self.a.metis_every==0:
            if self.async_engine:
                self.count['training_due']+=1
                if s.id in self.train_queue:self.count['training_coalesced']+=1
                else:self.train_queue[s.id]=self.w.tick;self.count['training_enqueued']+=1
                self.count['training_queue_peak']=max(self.count['training_queue_peak'],len(self.train_queue))
            elif self.budget():
                pool=list(self.replay[s.id]);idx=self.r.choice(len(pool),min(16,len(pool)),replace=False);self._step(s,[pool[j] for j in idx])
    def train_tick(self):
        if not self.async_engine:return
        t=time.monotonic();n=0
        if self.bank:self.bank.poll()
        for i in list(self.train_queue):
            if n>=self.a.metis_per_tick or (n and time.monotonic()-t>=self.a.metis_tick_seconds):break
            if not self.budget():break
            if self.bank is not None and not self.bank.ready(i):continue
            s=self.w.ants.get(i)
            if s is None:self.train_queue.pop(i);self.count['queued_retired']+=1;continue
            pool=list(self.replay[i]);ix=self.r.choice(len(pool),min(16,len(pool)),replace=False)
            if self._step(s,[pool[j] for j in ix]):
                due=self.train_queue.pop(i);n+=1;self.count['training_served']+=1;self.count['training_queue_wait_ticks']+=self.w.tick-due
                self.w.event('metis_scheduled_update',id=i,due_tick=due,wait_ticks=self.w.tick-due)
        if self.bank:self.bank.poll()
        elapsed=time.monotonic()-t;self.train_tick_seconds+=elapsed;self.max_train_tick_seconds=max(self.max_train_tick_seconds,elapsed);self.max_online_per_tick=max(self.max_online_per_tick,n)
    def finalize_queue(self):
        # Do not train on reserved evaluation data or overrun the research window.
        self.count['training_unserved_at_close']+=len(self.train_queue);self.train_queue.clear()
        if self.bank:self.bank.flush()

    def quantitative(self,s,action):
        # Each question is a fresh development task, not an item from the final exam.
        domains={'risk':('finance','stats','blockchain'),'symbolic':('math','logic'),'math_bench':('math','stats','science'),'source':('computing','logic'),'forecast':('stats','finance')}[action]
        ids=[j for j,t in enumerate(sci.TASKS) if t[1] in domains];j=int(self.r.choice(ids));seed=int(self.r.integers(10**9,2*10**9));x,y,_=sci.numeric(1,seed,task_ids=[j]);
        with torch.no_grad():pred=float(self.models[s.id](tensor(x))[0][0]);err=abs(pred-float(y[0]))
        self.count['quantitative_queries']+=1;self.count['quantitative_within_005']+=int(err<=.05);self.individual[s.id]['quantitative_queries']+=1;self.individual[s.id]['quantitative_within_005']+=int(err<=.05)
        self.record(s,'numeric',x[0],y[0]);self.w.event('metis_quantitative',id=s.id,task=sci.TASKS[j][0],seed=seed,prediction=pred,verified=float(y[0]),normalized_error=err)
    def tool_scores(self,s,x):
        if not self.guiding or s.id not in self.models:return None
        with torch.no_grad():v=self.models[s.id](tensor(x)[None])[1][0].numpy()
        self.count['tool_inferences']+=1;return v
    def observe_tool(self,s,x,program,gain):
        # No attribution to an individual primitive in a multi-step procedure.
        if len(program)==1 and program[0][0] in sci.OPS:self.record(s,'tool',x,np.clip(gain,-1,1),sci.OPS.index(program[0][0]))
    def teacher(self,s,node,checks,fixture):
        if not self.online or s.id not in self.models:return
        policy=self.w.finlab.nodes[node]['policy'];n=0
        for c in checks:
            if not c['ok']:continue
            x=sci.claim_features(policy,c['metric'])
            if x is not None:self.record(s,'claim',x,np.tanh(float(c['actual'])));n+=1
        if n:
            self.count['mock_teacher_examples' if fixture else 'verified_teacher_examples']+=n
            # Claim-only examples train a development surrogate; not exact LLM distillation.
            if self.async_engine and getattr(self.w,'episteme',None):
                self.train_queue.setdefault(s.id,self.w.tick);self.count['episteme_teacher_enqueued']+=1
            else:
                pool=list(self.replay[s.id]);idx=self.r.choice(len(pool),min(16,len(pool)),replace=False);self._step(s,[pool[j] for j in idx])
    def development_exam(self,s):
        if s.id not in self.models:return
        key=self.bank.digest(s.id) if self.bank is not None else None
        if key is not None and key in self.exam_cache:
            mae,acc=self.exam_cache[key];self.count['development_exam_reused']+=1
        else:
            with torch.no_grad():pred=self.models[s.id](tensor(self.dx))[0].numpy()
            err=np.abs(pred-self.dy);mae,acc=float(err.mean()),float((err<=.05).mean());self.count['development_exam_runs']+=1
            if key is not None:
                if len(self.exam_cache)>=512:self.exam_cache.pop(next(iter(self.exam_cache)))
                self.exam_cache[key]=(mae,acc)
        self.individual[s.id]['development_mae']=mae;self.individual[s.id]['development_accuracy']=acc
    def competence(self,s):
        return self.individual.get(s.id,{}).get('development_accuracy',0.) if self.a.metis_selection and self.active else 0.
    def checkpoint(self):
        self.check_disk()
        if self.bank is not None:self.bank.flush()
        for s in self.w.ants.values():
            if s.id in self.models:self.development_exam(s);self.save(s)
        self.export()
    def export(self):
        atomic_json(self.folder.parent/'metis_manifest.json',{'version':VERSION,'foundation_sha256':self.base_hash,'hashes':self.hashes,'metadata_hashes':self.meta_hashes,'births':list(self.births.values()),'individual':{str(i):dict(c) for i,c in self.individual.items()},'summary':self.summary()})
    def summary(self):
        return {'version':VERSION,'enabled':self.active,'parameters_per_brain':self.base.parameters_count,'living_brains':len(self.models),'storage':self.bank.summary() if self.bank is not None else {'mode':'resident'},'counts':dict(self.count),'gradient_budget':self.a.metis_steps,'training_seconds':self.training_seconds,'checkpoint_seconds':self.checkpoint_seconds,'scheduler':{'queued':len(self.train_queue),'max_online_per_tick':self.max_online_per_tick,'scheduler_seconds':self.train_tick_seconds,'max_scheduler_seconds':self.max_train_tick_seconds},'online':self.online,'transfer':self.transfer,'guiding':self.guiding,'selection':self.a.metis_selection,'foundation_sha256':self.base_hash,'evaluation':None if self.evaluation is None else {k:v for k,v in self.evaluation.items() if k not in ('pairs','individual')}}
    def audit(self):
        self.check_disk()
        if self.bank is not None:
            from brain_bank import audit_files
            self.bank.close();n,unique=audit_files(self.w.folder,self.folder,self.hashes,self.meta_hashes)
            return {'verified':True,'files':n,'unique_files_hashed':unique,'births':len(self.births),'gradient_steps':self.count['gradient_steps'],'note':'Mapped weight and per-identity metadata integrity; not competence.'}
        actual={str(p.relative_to(self.w.folder)) for p in self.folder.rglob('*.pt')}
        if actual!=set(self.hashes):raise RuntimeError('METIS checkpoint inventory mismatch')
        for rel,digest in self.hashes.items():
            if sha(self.w.folder/rel)!=digest:raise RuntimeError('METIS checkpoint integrity: '+rel)
        return {'verified':True,'files':len(actual),'births':len(self.births),'gradient_steps':self.count['gradient_steps'],'note':'File hash audit; not proof of cognitive superiority.'}
    def freeze(self):
        # Final-only synthetic test seeds, never used for weights or selection.
        seed=self.a.metis_eval_seed
        if set((seed,seed+1)) & {self.bundle['seed']+i for i in (0,1,2,3,321,322,430)}:raise ValueError('METIS evaluation seed overlaps training')
        arrays=(*sci.numeric(512,seed,True),*sci.tools(96,seed+1,True));base=evaluate(self.base,arrays)
        def brief(v):return {k:x for k,x in v.items() if k!='per_task'}
        def loaded(rel):
            p=self.w.folder/rel
            if sha(p)!=self.hashes[rel]:raise RuntimeError('METIS snapshot hash mismatch')
            d=torch.load(p,map_location='cpu',weights_only=True)
            if d['state']['entry.weight'].shape[1]==160:
                from r9_metis import R8Brain
                m=R8Brain(**d['config'])
            else:m=Brain(**d['config'])
            m.load_state_dict(d['state']);m.eval();return m
        rng=random.Random(seed);eligible=[b for b in self.births.values() if b['parent_snapshots']];pairs=[]
        for b in rng.sample(eligible,min(self.w.a.garden_pairs,len(eligible))):
            child=brief(evaluate(loaded(b['initial']),arrays));ps=[brief(evaluate(loaded(p),arrays)) for p in b['parent_snapshots']];pairs.append({'id':b['id'],'parents':b['parents'],'teachers':b['teachers'],'child':child,'parent_at_birth':ps,'numeric_gain_vs_best_parent':min(p['numeric_mae'] for p in ps)-child['numeric_mae'],'tool_regret_gain_vs_best_parent':min(p['tool_regret'] for p in ps)-child['tool_regret']})
        living=list(self.models);group=C.defaultdict(list)
        for i in living:group[self.births[i]['generation']].append(i)
        per=[]
        for gen,ids in sorted(group.items()):
            for i in rng.sample(ids,min(8,len(ids))):
                initial=brief(evaluate(loaded(self.births[i]['initial']),arrays));final=brief(evaluate(self.models[i],arrays));per.append({'id':i,'generation':gen,'initial':initial,'final':final,'numeric_gain':initial['numeric_mae']-final['numeric_mae'],'tool_regret_gain':initial['tool_regret']-final['tool_regret']})
        self.evaluation={'seed':seed,'numeric_examples':512,'tool_tasks':96,'foundation':base,'pairs':pairs,'individual':per,'numeric_pair_gain_mean':float(np.mean([p['numeric_gain_vs_best_parent'] for p in pairs])) if pairs else None,'tool_pair_gain_mean':float(np.mean([p['tool_regret_gain_vs_best_parent'] for p in pairs])) if pairs else None,'numeric_individual_gain_mean':float(np.mean([p['numeric_gain'] for p in per])) if per else None,'note':'Closed-book numerical and instrument selection transfer; not IQ, not language-model competence, no causal claim.'}
        atomic_json(self.w.folder/'metis_evaluation.json',self.evaluation);self.w.event('metis_freeze',seed=seed,pairs=len(pairs),individual=len(per))
        return self.evaluation
