"""HEPHAESTUS: bounded, composable scientific instruments and method evolution.
No eval/exec, no orders, no access to future market data. Observational development
scores never count as independent creativity scores. All random experiments seeded.
"""
from __future__ import annotations
import collections as C, copy, math, random, statistics as st, json
import numpy as np
import acre_st039_finance_r2 as fin
import acre_st039_native as native
import acre_st039_market_r2 as market
from athena_genius import canonical_program, compose_programs

VERSION='hephaestus/2'
# The primitives are provided. The ordered procedures, parameters, and compositions are searched.
from r931_instruments import TOOLS, transform
POLICY_OPS=('mutate','guard','blend','shrink','substitute','cross','recenter')+TOOLS
MATH_OPS=('square','cross','absolute','hinge','sin','tanh','scale','ridge','robust')
FIELDS=('short','sale','put','leverage','reserve','strike','defense','trade','memory')

def validate_program(program,domain):
    ops=POLICY_OPS if domain=='finance' else MATH_OPS if domain=='math' else ()
    if not isinstance(program,list) or not 1<=len(program)<=12:raise ValueError('method length')
    for op in program:
        if (not isinstance(op,list) or len(op)!=4 or op[0] not in ops or
            any(type(x) is not int for x in op[1:]) or not all(0<=x<=15 for x in op[1:])):raise ValueError('method instruction')
    return program

def new_program(r,domain,parent=None,other=None):
    ops=POLICY_OPS if domain=='finance' else MATH_OPS
    ins=lambda:[r.choice(ops),r.randrange(16),r.randrange(16),r.randrange(16)]
    if parent is None:return [ins() for _ in range(r.randint(1,4))]
    p=copy.deepcopy(parent)
    if other and r.random()<.4:p=(p[:r.randrange(1,len(p)+1)]+copy.deepcopy(other[r.randrange(len(other)):]))[:12]
    else:
        j=r.randrange(len(p));k=r.randrange(4)
        if r.random()<.2 and len(p)<12:p.insert(j,ins())
        elif r.random()<.2 and len(p)>1:p.pop(j)
        elif k==0:p[j][0]=r.choice(ops)
        else:p[j][k]=r.randrange(16)
    return validate_program(p,domain)

def policy_tool(program,anchor,other,r):
    validate_program(program,'finance');p=copy.deepcopy(anchor)
    for op,a,b,c in program:
        if op in TOOLS:
            try:p=transform(p,op,a,b,c)
            except ValueError:pass
            continue
        field=FIELDS[a%len(FIELDS)];f=fin.FEATURES[b%len(fin.FEATURES)];x=copy.deepcopy(p[field]);v=round(c/15,3)
        if op=='mutate':z=fin.mutate_expr(x,r)
        elif op=='guard':z=['if',['gt',f,round((c-7)/15,3)],x,fin.DEFAULT[field]]
        elif op=='blend':z=['add',['mul',v,x],['mul',round(1-v,3),copy.deepcopy(other[field])]]
        elif op=='shrink':z=['mul',v,x]
        elif op=='substitute':z=['if',['lt',f,0],x,copy.deepcopy(other[field])]
        elif op=='cross':z=['add',x,['mul',round((c-7)/15,3),['mul',f,fin.FEATURES[a%len(fin.FEATURES)]]]]
        elif op=='recenter':z=['add',x,round((c-7)/30,3)]
        try:p=fin.normalize(dict(p,**{field:z}))
        except ValueError:continue # bounded AST; reject individual unrepresentable operation
    return p

def task(seed,family,n=72):
    # Independent instrument benchmark. The agent receives only x and y on development.
    rng=np.random.default_rng(seed);x=rng.uniform(-2,2,(n,3));a=rng.uniform(.4,1.8,3);u,v,z=x.T
    y=a[0]*u+a[1]*v-a[2]*z
    if family=='interaction':y+=a[1]*u*v
    elif family=='threshold':y+=a[2]*np.maximum(u-v-.2,0)
    elif family=='curvature':y+=a[0]*u*u-a[1]*z*z
    elif family=='oscillation':y+=a[2]*np.sin(2*u)
    elif family=='mixed':y+=a[0]*np.abs(u+v)+a[1]*v*z+a[2]*np.sin(z)
    elif family!='linear':raise ValueError('task family')
    return x,y

DEV_FAMILIES=('interaction','threshold','curvature')
TRANSFER_FAMILIES=('oscillation','mixed')

def basis(program,x):
    validate_program(program,'math');cols=[np.ones(len(x)),*x.T];ridge=1e-5;robust=0
    for op,a,b,c in program:
        u=cols[a%len(cols)];v=cols[b%len(cols)];t=(c-7)/5
        if op=='ridge':ridge=10**(-5+c/3);continue
        if op=='robust':robust=1+c%3;continue
        if op=='square':z=u*u
        elif op=='cross':z=u*v
        elif op=='absolute':z=np.abs(u+t*v)
        elif op=='hinge':z=np.maximum(u-v-t,0)
        elif op=='sin':z=np.sin((1+c%4)*u+t)
        elif op=='tanh':z=np.tanh(u+t*v)
        else:z=u*(.25+c/5)
        cols.append(np.clip(z,-100,100))
    return np.stack(cols,axis=1),ridge,robust

def math_tool(program,x,y,probe):
    X,alpha,robust=basis(program,x);Z,_,_=basis(program,probe);weights=np.ones(len(y));reg=np.eye(X.shape[1])*alpha;reg[0,0]=0
    for _ in range(robust+1):
        A=X.T@(weights[:,None]*X)+reg;b=X.T@(weights*y)
        coef=np.linalg.lstsq(A,b,rcond=1e-10)[0];err=y-X@coef
        scale=max(.001,float(np.median(np.abs(err)))*1.4826);weights=np.minimum(1,1.5*scale/np.maximum(1e-9,np.abs(err)))
    return Z@coef

def math_baseline(x,y,probe):return np.column_stack([np.ones(len(probe)),probe])@np.linalg.lstsq(np.column_stack([np.ones(len(x)),x]),y,rcond=1e-10)[0]

def strong_math_baseline(x,y,probe):
    # Conventional quadratic ridge regression, fixed a priori; stronger than linear alone.
    def design(a):
        u,v,z=a.T
        return np.column_stack([np.ones(len(a)),a,u*u,v*v,z*z,u*v,u*z,v*z])
    X=design(x);Z=design(probe);reg=np.eye(X.shape[1])*.001;reg[0,0]=0
    return Z@np.linalg.lstsq(X.T@X+reg,X.T@y,rcond=1e-10)[0]

def math_score(program,seed,family):
    x,y=task(seed,family);train=x[:32];target=y[:32];probe=x[32:];actual=y[32:];pred=math_tool(program,train,target,probe);ref=math_baseline(train,target,probe)
    err=float(np.mean((pred-actual)**2));base=float(np.mean((ref-actual)**2));strong=float(np.mean((strong_math_baseline(train,target,probe)-actual)**2));gain=(base-err)/max(base,1e-8)
    floor=max(1e-8,1e-4*float(np.var(actual)));best=min(base,strong);return {'mse':err,'linear_mse':base,'quadratic_mse':strong,'numerical_floor':floor,'strong_gain':max(-10.,min(1.,(best-err)/max(best,floor))),'relative_gain':max(-10.,min(1.,gain)),'signature':fin.digest(np.round(pred,5).tolist())[:20]}

def aci(n,u,r,valid):
    if any(x is None for x in (n,u,r,valid)):return None
    if not all(math.isfinite(x) and 0<=x<=1 for x in (n,u,r)) or type(valid) is not bool:raise ValueError('ACI domain')
    return 0.0 if not valid or n==0 or u==0 or r==0 else 100*n*u*r

def functional_vector(policy):
    # Fixed 24 diverse feature probes, not the held-out price paths. Sampled equivalence only.
    r=random.Random(40041);extras=random.Random(40147);comp=fin.compile_policy(fin.canonical(policy));out=[]
    for _ in range(24):
        f={k:r.uniform(-1,1) for k in fin.FEATURES[:17]};f.update({k:extras.random() for k in fin.FEATURES[17:]});f.update(price_ratio=r.uniform(.3,2.5),vol=r.uniform(.05,1.2),funding=r.uniform(-.005,.005),drawdown=r.random(),spot_ratio=r.random(),cash_ratio=r.random(),margin_ratio=r.random(),monthly=r.choice((0,1)),day=r.random(),stress=r.random(),coverage=r.random(),sentiment=r.random())
        v=fin.eval_policy(comp,f);out.extend((v[k]-fin.BOUNDS[k][0])/(fin.BOUNDS[k][1]-fin.BOUNDS[k][0]) for k in fin.FIELDS)
    return np.array(out)

class Workshop:
    def __init__(self,w):
        self.w=w;self.methods={};self.local=C.defaultdict(dict);self.shared=C.defaultdict(list);self.count=C.Counter();self.genotypes={};self.method_events=[];self.used=set();self.math_seen=set();self.behavior_index={};self.method_context=C.defaultdict(dict);self.library_access=C.Counter();self.meta_ids=set();self.probe_x,self.probe_y=task(55103,'mixed',n=48);self.pending={};self.result=None;self.history=[];self.eval_plan={'version':VERSION,'seed':w.a.evaluation_seed,'math_families':list(DEV_FAMILIES+TRANSFER_FAMILIES),'method_finance_offsets':[500,501,502,503],'garden_seed_offset':900,'culture_seed_offset':1500,'novelty_probe_version':'fixed24/1','normalizations':{'financial_novelty':.12,'financial_utility':.15,'math_novelty':.25}};self.evaluation_commitment=fin.digest(self.eval_plan);self.event('evaluation_plan',commit=self.evaluation_commitment,plan=self.eval_plan)
    def birth(self,s):
        self.genotypes[s.id]={'parent':s.parent,'parents':list(s.parents),'generation':s.gen,'genes':list(s.gene),'network':copy.deepcopy(s.network)}
    def event(self,kind,**p):
        payload={k:v for k,v in p.items() if k!='tick'};self.w.event('hephaestus_'+kind,**payload);self.w.finlab.registry.event('hephaestus_'+kind,tick=self.w.tick,**payload)
    def library_candidates(self,s,domain,limit=8,context=None):
        w=self.w;scope=w.finlab.scope_for(s);known=self.local[s.id]
        source=self.shared[domain] if w.finlab.shared else [k for k in known if self.methods[k]['domain']==domain and self.methods[k]['successes']]
        # Bounded search, context-conditioned evidence plus a random exploration subset; no global role assignments.
        if not source:return []
        rng=s.r;sample=rng.sample(source,min(48,len(source)));context=context or s.fin_focus
        def rank(k):
            m=self.methods[k];hist=self.method_context[k].get(context,(0,0,0.))
            return ((hist[1]+1)/(hist[0]+4),hist[2],(m['successes']+1)/(m['attempts']+4),m['best_gain'] if m['best_gain'] is not None else -10.)
        return sorted(sample,key=lambda k:(rank(k),k),reverse=True)[:limit]
    def acquire_method(self,s,k):
        w=self.w;m=self.methods[k];known=self.local[s.id];scope=w.finlab.scope_for(s)
        if k in known:return True
        if not w.finlab.shared or m['scope']!='global' or not m['successes'] or s.credits<.05:return False
        packet=native.wire([native.VERSION,native.ACTS['teach'],'hephaestus-method/1',k,m['program']]);dec=native.unbind(packet)
        if dec[2]!='hephaestus-method/1' or dec[3]!=k or dec[4]!=m['program']:raise ValueError('method transport')
        s.credits-=.03;known[k]=0.;self.count['method_acquisitions']+=1;self.event('acquisition',author=s.id,method=k,source=m['author'],wire=packet.hex(),scope=scope);w.finlab._fact(s,'method_received',{'id':k,'author':m['author'],'scope':scope});return True
    def choose_program(self,s,domain,context=None,neural_scores=None):
        w=self.w;scope=w.finlab.scope_for(s);known=self.local[s.id];pool=[k for k in known if self.methods[k]['domain']==domain];catalog=[]
        # Check the library before inventing. A contextual suggestion is not a mandatory answer.
        options=self.library_candidates(s,domain,context=context);self.library_access[domain]+=1
        if options and s.r.random()<.55:
            k=s.r.choice(options) if s.r.random()<.25 else options[0]
            if self.acquire_method(s,k) and k not in pool:pool.append(k)
        if w.a.congenital:
            cards=w.genius.cards(s,domain,s.fin_focus if domain=='finance' else None,3);catalog=list(dict.fromkeys(op for c in cards for op in c['affordances']));self.count['congenital_retrievals']+=1
        p=None;parents=[]
        if pool and s.r.random()<.80:
            k=s.r.choice(pool) if w.mode in ('random','no_learning','programmatic') or s.r.random()<.25 else max(s.r.sample(pool,min(8,len(pool))),key=lambda j:known[j]);p=self.methods[k]['program'];parents=[k]
        if p is not None and s.r.random()<.40:return p,parents
        # Second-order instrument: combine previously tested subtools into a bounded new pipeline.
        if p is not None and len(pool)>1 and s.r.random()<.22:
            eligible=[k for k in pool if k not in parents and self.methods[k]['successes'] and len(p)+len(self.methods[k]['program'])<=12]
            if self.methods[parents[0]]['successes'] and eligible:
                k=s.r.choice(eligible);parents.append(k);out=compose_programs([p,self.methods[k]['program']],domain);self.count['meta_compositions']+=1;return out,parents
        other=None
        if len(pool)>1 and s.r.random()<.25:
            k=s.r.choice([j for j in pool if j not in parents]);parents.append(k);other=self.methods[k]['program']
        out=new_program(s.r,domain,p,other)
        # The congenital catalogue provides affordances, not answers to benchmark tasks.
        if p is None and catalog and s.r.random()<.65:
            out[0][0]=s.r.choice(catalog);self.count['congenital_guided_proposals']+=1
        if domain=='math' and neural_scores is not None and s.r.random()<.65:
            candidates=sorted(range(len(MATH_OPS)),key=lambda j:float(neural_scores[j]),reverse=True)[:3]
            if getattr(w.a,'r107',False):
                if len(neural_scores)!=len(MATH_OPS) or not np.isfinite(neural_scores).all():raise ValueError('METIS instrument scores invalid')
                candidates=[j for j in candidates if float(neural_scores[j])>0.]
                if not candidates:w.metis.count['tool_advisory_abstentions']+=1
            if candidates:
                out[0][0]=MATH_OPS[s.r.choice(candidates)];w.metis.count['neural_guided_methods']+=1
        return out,parents
    def behavior_signature(self,program,domain):
        # Diagnostic only; sampled equivalence never deletes a tool.
        if domain=='math':
            pred=math_tool(program,self.probe_x[:28],self.probe_y[:28],self.probe_x[28:]);values=np.round(pred,5).tolist()
        else:
            values=[]
            for j in range(2):
                pol=policy_tool(program,fin.BASELINES['hold_80_20'],fin.DEFAULT,random.Random(5111+j));values.append(np.round(functional_vector(pol),4).tolist())
        self.count['library_probe_evaluations']+=1;return fin.digest(values)
    def library_summary(self):
        return {'catalogued':len(self.methods),'verified':sum(len(v) for v in self.shared.values()),'lookups':dict(self.library_access),'exact_aliases':self.count['library_exact_aliases'],'sampled_similar':self.count['library_sampled_similar'],'meta_compositions':self.count['meta_compositions'],'meta_tools':len(self.meta_ids),'probe_evaluations':self.count['library_probe_evaluations']}
    def register(self,s,domain,program,parents):
        scope=self.w.finlab.scope_for(s);validate_program(program,domain);raw=program;program=canonical_program(program,domain);key=fin.digest([scope,domain,program]);new=key not in self.methods
        if not new:self.count['library_exact_aliases']+=1
        if new:
            sig=self.behavior_signature(program,domain);near=self.behavior_index.get((scope,domain,sig));self.behavior_index.setdefault((scope,domain,sig),key);self.count['library_sampled_similar']+=int(near is not None);self.methods[key]={'id':key,'scope':scope,'domain':domain,'program':copy.deepcopy(program),'parents':list(parents),'author':s.id,'generation':s.gen,'tick':self.w.tick,'attempts':0,'successes':0,'best_gain':None,'evidence':[],'behavior_signature':sig,'sampled_similar_to':near,'meta':len(parents)>=2 and all(self.methods[k]['successes'] for k in parents) and program==compose_programs([self.methods[k]['program'] for k in parents],domain) if len(parents)>=2 and sum(len(self.methods[k]['program']) for k in parents)<=12 else False};self.count['methods_created']+=1;self.event('created',**self.methods[key]);
            if self.methods[key]['meta']:self.meta_ids.add(key)
        if key not in self.local[s.id]:
            self.w.finlab._fact(s,'method_known',{'id':key,'domain':domain,'scope':scope})
            if not new:self.event('rediscovery',author=s.id,method=key,scope=scope)
        self.local[s.id].setdefault(key,0.);return key
    def observe(self,s,key,gain,evidence,success):
        m=self.methods[key];m['attempts']+=1;m['best_gain']=gain if m['best_gain'] is None else max(m['best_gain'],gain);m['successes']+=int(success);self.count['attempts']+=1
        ctx=evidence.get('family',s.fin_focus);n,ok,best=self.method_context[key].get(ctx,(0,0,-10.));self.method_context[key][ctx]=(n+1,ok+int(success),max(best,gain))
        if self.w.mode not in ('no_learning','programmatic'):self.local[s.id][key]=.8*self.local[s.id][key]+.2*max(-1.,min(1.,gain))
        self.event('trial',method=key,author=s.id,generation=s.gen,gain=gain,success=success,evidence=evidence)
        if success:
            self.count['verified_method_uses']+=1
            if len(m['evidence'])<32:m['evidence'].append(evidence)
            if key not in self.shared[m['domain']]:
                self.shared[m['domain']].append(key);self.count['methods_verified_development']+=1
            if s.id!=m['author']:self.count['reused_method_success']+=1
            self.w.finlab._fact(s,'method_applied',{'id':key,'evidence':evidence})
    def finance(self,s):
        w=self.w
        if getattr(w,'universal',None) and s.r.random()<.35:
            from r108_logistikos import finance_bridge
            gain=finance_bridge(w,s)
            if gain is not None:return gain
        if getattr(w,'daedalus',None):
            gain=w.daedalus.propose(s,s.fin_project['anchor'],action='instrument')
            if gain is not None:return gain
        l=w.finlab;anchor=s.fin_project['anchor'];p,parents=self.choose_program(s,'finance');key=self.register(s,'finance',p,parents);p=self.methods[key]['program'];other=s.r.choice(sorted(s.fin_known));candidate=policy_tool(p,l.nodes[anchor]['policy'],l.nodes[other]['policy'],s.r);before=l.seq
        gain,node=l.add(w,s,candidate,[anchor,other],'hephaestus','Procedure '+key[:16]+' — validated finite pipeline.');success=bool(l.seq>before and node and l.nodes[node]['admissible'] and l.nodes[node]['delta']>.002 and l.nodes[node]['train']['quality']>l.nodes[l.reference]['train']['quality']+.002)
        if l.seq>before and node:l.nodes[node]['method_id']=key
        self.observe(s,key,float(gain),{'node':node if l.seq>before else None,'anchor':anchor,'new_full_evaluation':l.seq>before},success);self.count['finance_trials']+=1
        return gain
    def mathematics(self,s):
        w=self.w
        if getattr(w,'universal',None) and w.universal.eligible(s):return w.universal.act(s)
        scope=w.finlab.scope_for(s);family=s.r.choice(DEV_FAMILIES);mx=None
        if w.metis and s.id in w.metis.models:
            from metis_science import tool_features
            index=s.r.randrange(16);seed=w.seed*1009+index*31+DEV_FAMILIES.index(family);x,y=task(seed,family);mx=tool_features(x[:32],y[:32]);p,parents=self.choose_program(s,'math',family,w.metis.tool_scores(s,mx))
        else:
            p,parents=self.choose_program(s,'math',family);index=s.r.randrange(16);seed=w.seed*1009+index*31+DEV_FAMILIES.index(family)
        if getattr(w,'metis_g2',None) and mx is not None:p,parents=w.metis_g2.recommend(s,x[:32],y[:32],p,parents)
        key=self.register(s,'math',p,parents);p=self.methods[key]['program'];trial=(scope,key,family,index)
        if trial in self.math_seen:
            self.count['math_duplicates']+=1
            if getattr(w,'metis_g2',None):w.metis_g2.pending.pop(s.id,None);w.metis_g2.count['duplicate_deferred']+=1
            return -.01
        self.math_seen.add(trial);m=math_score(p,seed,family);self.count['math_trials']+=1;self.count['math_observations']+=72
        # Verify independently on a second development sample; keep failures and charge both bounded fits.
        confirm=math_score(p,seed+400000,family);self.count['math_observations']+=72
        useful=min(m['strong_gain'],confirm['strong_gain'])>.05;gain=min(m['strong_gain'],confirm['strong_gain']);ev={'domain':'math','family':family,'seed':seed,'primary':m,'confirm':confirm}
        self.observe(s,key,gain,ev,useful)
        if mx is not None:w.metis.observe_tool(s,mx,p,gain)
        if getattr(w,'metis_g2',None):w.metis_g2.observe(s,p,m,confirm)
        s.fin_last={'kind':'math_method','method':key,'gain':gain,'family':family}
        # One award per functional behavior in the same scope, no reward merely for generating code.
        signature=(scope,family,m['signature'],confirm['signature'])
        if useful and signature not in self.used:
            self.used.add(signature);w.reward(s,min(.12,.12*gain),'hephaestus_math_verified','method:'+fin.digest(signature));w.synergy.evidence(s,'math','method:'+fin.digest(signature));self.count['math_useful']+=1
        return max(-.2,min(.18,gain*.18))
    def summary(self):
        return {'version':VERSION,'counts':dict(self.count),'method_count':len(self.methods),'verified':sum(len(v) for v in self.shared.values()),'evaluation_commitment':self.evaluation_commitment,'result':None if self.result is None else {**self.result['summary'],'by_generation':self.result['creativity']['by_generation'],'qd_niches':self.result['creativity']['qd_final_niches'],'garden_mean_delta':self.result['common_garden']['mean_delta'],'cultural_mean_delta':self.result['cultural_transfer']['mean_delta']}}
    def freeze(self):
        w=self.w;l=w.finlab
        # Predeclare selection before revealing synthetic transfer tasks; no learning after freeze.
        chosen={d:sorted((m for m in self.methods.values() if m['domain']==d and m['successes']),key=lambda m:(m['successes']/(m['attempts']+3),m['best_gain'],m['id']),reverse=True)[:w.a.method_finalists] for d in ('math','finance')}
        manifest={d:[{'id':m['id'],'program':m['program']} for m in ms] for d,ms in chosen.items()}
        culture_pairs=[(m['id'],p) for m in self.methods.values() for p in m['parents'] if p in self.methods and m['generation']>self.methods[p]['generation'] and m['domain']=='math'];rng=random.Random(w.a.evaluation_seed+81);culture_pairs=rng.sample(culture_pairs,min(12,len(culture_pairs)));manifest['cultural_pairs']=[{'child':c,'parent':p} for c,p in culture_pairs]
        commit=fin.digest(manifest);self.event('method_freeze',commit=commit,selected=manifest)
        results=[];math_evals=0;math_aci=[];math_prev=[m for m in self.methods.values() if m['domain']=='math']
        math_probe_x,math_probe_y=task(w.seed+12345,'mixed');probe_vector=lambda p:math_tool(p,math_probe_x[:32],math_probe_y[:32],math_probe_x[32:])
        linear_probe=math_baseline(math_probe_x[:32],math_probe_y[:32],math_probe_x[32:]);quadratic_probe=strong_math_baseline(math_probe_x[:32],math_probe_y[:32],math_probe_x[32:]);probe_cache={}
        for m in chosen['math']:
            rows=[dict(family=f,seed=w.a.evaluation_seed+j,**math_score(m['program'],w.a.evaluation_seed+j,f)) for f in (*DEV_FAMILIES,*TRANSFER_FAMILIES) for j in range(2)];math_evals+=len(rows)
            transfer=[r for r in rows if r['family'] in TRANSFER_FAMILIES];p=probe_vector(m['program']);prev=[v for v in math_prev if v['tick']<m['tick']];sample=random.Random(w.a.evaluation_seed).sample(prev,min(64,len(prev)));vectors=[linear_probe,quadratic_probe]
            for v in sample:
                if v['id'] not in probe_cache:probe_cache[v['id']]=probe_vector(v['program'])
                vectors.append(probe_cache[v['id']])
            dist=min(float(np.mean(np.abs(p-q))) for q in vectors)/max(.001,float(np.std(math_probe_y[32:])));nov=min(1.,dist/.25);utility=max(0.,min(1.,st.mean(r['strong_gain'] for r in transfer)));rob=sum(r['strong_gain']>.05 for r in transfer)/len(transfer);valid=all(math.isfinite(r['mse']) for r in rows);score=aci(nov,utility,rob,valid);math_aci.append(score)
            results.append({'id':m['id'],'domain':'math','generation':m['generation'],'rows':rows,'transfer_mean_gain':st.mean(r['relative_gain'] for r in transfer),'transfer_mean_strong_gain':st.mean(r['strong_gain'] for r in transfer),'positive_fraction':sum(r['relative_gain']>.05 for r in rows)/len(rows),'aci':score,'N':nov,'U':utility,'R':rob,'V':valid})
        # Reusable finance method on a fixed baseline anchor and two unseen synthetic regimes, not trained policy.
        specs=[{'source':'synthetic','seed':w.a.evaluation_seed+500+j,'kind':f,'days':w.a.market_days,'shock':1.67,'cost':2.3,'execution':'mark_high'} for j,f in enumerate(('gap','funding_squeeze','whipsaw','crash_rebound'))];paths=[market.resolve(s,l.market) for s in specs];anchor=l.nodes[l.reference]['policy'];base=[fin.simulate(anchor,path) for path in paths];finance_evals=len(base)
        for m in chosen['finance']:
            p=policy_tool(m['program'],anchor,fin.DEFAULT,random.Random(w.a.evaluation_seed));rows=[fin.simulate(p,path) for path in paths];finance_evals+=len(rows);metrics=fin.aggregate(rows);results.append({'id':m['id'],'domain':'finance','generation':m['generation'],'policy':p,'quality':metrics['quality'],'baseline_quality':fin.aggregate(base)['quality'],'admissible':l.feasible(metrics),'delta':metrics['quality']-fin.aggregate(base)['quality']})
        culture=[]
        for c,p in culture_pairs:
            rows=[]
            for j,f in enumerate(TRANSFER_FAMILIES):
                sd=w.a.evaluation_seed+1500+j;cg=math_score(self.methods[c]['program'],sd,f)['strong_gain'];pg=math_score(self.methods[p]['program'],sd,f)['strong_gain'];rows.append({'family':f,'seed':sd,'child_score':cg,'parent_score':pg,'delta':cg-pg});math_evals+=2
            culture.append({'child':c,'parent':p,'child_generation':self.methods[c]['generation'],'parent_generation':self.methods[p]['generation'],'rows':rows,'delta':st.mean(r['delta'] for r in rows)})
        garden=self.common_garden();creativity=self.creativity();self.result={'summary':{'frozen':True,'math_finalists':len(chosen['math']),'finance_method_finalists':len(chosen['finance']),'transfer_positive_linear':sum(r['domain']=='math' and r['transfer_mean_gain']>.05 for r in results),'transfer_positive_strong':sum(r['domain']=='math' and r['transfer_mean_strong_gain']>.05 for r in results),'aci_mean_finalists':creativity['mean_aci'],'math_aci_mean_finalists':st.mean(math_aci) if math_aci else None,'common_garden_pairs':len(garden['pairs']),'cultural_pairs':len(culture)},'selection':manifest,'commitment':commit,'evaluation_plan':self.eval_plan,'evaluation_plan_commitment':self.evaluation_commitment,'method_results':results,'finance_transfer_specs':specs,'method_finance_evaluations':finance_evals,'method_math_evaluations':math_evals,'creativity':creativity,'common_garden':garden,'cultural_transfer':{'pairs':culture,'mean_delta':st.mean(v['delta'] for v in culture) if culture else None},'limitations':['Bounded DSL and numeric instruments, not open-ended AGI.','Synthetic unseen task instances and families, not evidence of arbitrary real-world domain transfer.','Transfer results held out from all rewards and learning.','Common garden measures inherited instrument selection only, not complete agent intelligence.']}
        self.event('evaluation',commit=commit,summary=self.result['summary']);return self.result
    def common_garden(self):
        w=self.w;from acre_st040_athena import ACTIONS
        pairs=[(i,g['parent']) for i,g in self.genotypes.items() if g['parent'] in self.genotypes];r=random.Random(w.a.evaluation_seed+800);pairs=r.sample(pairs,min(w.a.garden_pairs,len(pairs)));out=[]
        # Same random initial candidate/seed/opportunities. Fresh agent Q/memory = absent;
        # neural/gene preferences choose a tool from a fixed shared menu.
        def run(g,seed):
            scores=g['network'].activate([.25,.25,0,0,0,0,1,0,.5,0]) if g['network'] else [0.]*len(ACTIONS)
            names=('invent','recombine','optimize','reformulate','instrument','math_bench');order=sorted(names,key=lambda k:g['genes'][ACTIONS.index(k)]*.1+scores[ACTIONS.index(k)]*.13,reverse=True);best={f:-10. for f in TRANSFER_FAMILIES}
            # Equal number of trials for every subject; policy choice affects tool use.
            for j in range(4):
                rng=random.Random(seed+j*65537);op=order[j//2];p=new_program(rng,'math') if op in ('instrument','math_bench','invent') else [[{'recombine':'cross','optimize':'ridge','reformulate':'hinge'}[op],rng.randrange(16),rng.randrange(16),rng.randrange(16)]]
                family=TRANSFER_FAMILIES[j%2];score=math_score(p,seed+1000,family)['strong_gain'];best[family]=max(best[family],score)
            return st.mean(best.values())
        for i,p in pairs:
            a=[];b=[]
            for j in range(3):
                seed=w.a.evaluation_seed+900+j;a.append(run(self.genotypes[p],seed));b.append(run(self.genotypes[i],seed))
            ps=self.genotypes[i]['parents'];other=[st.mean(run(self.genotypes[q],w.a.evaluation_seed+900+j) for j in range(3)) for q in ps if q!=p];all_scores=[st.mean(a),*other];out.append({'child':i,'parent':p,'parents':ps,'parent_scores':all_scores,'generation':self.genotypes[i]['generation'],'parent_score':st.mean(all_scores),'child_score':st.mean(b),'delta':st.mean(b)-st.mean(all_scores),'delta_best_parent':st.mean(b)-max(all_scores)})
        ds=[p['delta'] for p in out];return {'pairs':out,'mean_delta':st.mean(ds) if ds else None,'child_better':sum(x>1e-9 for x in ds),'tied':sum(abs(x)<=1e-9 for x in ds),'trials_per_subject':12,'mean_delta_best_parent':st.mean(p['delta_best_parent'] for p in out) if out else None,'note':'Paired memory-free inherited tool preference probe; not the whole scientific runtime, no inference of general intelligence.'}
    def creativity(self):
        l=self.w.finlab;b=l.frozen
        if not b:return {'mean_aci':None,'scores':[],'reason':'no independent reserve'}
        ids=list(l.nodes);positions={k:i for i,k in enumerate(ids)};vectors={};out=[];baseline=list(l.baselines.values());suite='hephaestus_fresh';fresh=b['by_suite'];base=max(fresh[k][suite]['quality'] for k in baseline);vec=lambda k:vectors.setdefault(k,functional_vector(l.nodes[k]['policy'])) if k not in vectors else vectors[k]
        for k in b['finalists']:
            if k in baseline:continue
            node=l.nodes[k];prev=ids[:positions[k]];same=any(l.nodes[j]['train']['signature']==node['train']['signature'] for j in prev);sample=random.Random(self.w.a.evaluation_seed).sample(prev,min(64,len(prev)));sample=list(dict.fromkeys([*baseline,*node['parents'],*sample]));distance=min((float(np.mean(np.abs(vec(k)-vec(j)))) for j in sample if j!=k),default=0.);novel=0. if same else min(1.,distance/.12);m=fresh[k][suite];utility=max(0.,min(1.,(m['quality']-base)/.15));rows=b.get('fresh_rows',{}).get(k,[]);refs=b.get('fresh_reference_rows',[]);rob=sum(l.feasible(fin.aggregate([r])) and fin.aggregate([r])['quality']>ref+0.002 for r,ref in zip(rows,refs))/len(rows) if rows else None;valid=l.feasible(m) and m['liquidations']==0;score=aci(novel,utility,rob,valid);out.append({'node':k,'generation':node['generation'],'author':node['author'],'N':novel,'U':utility,'R':rob,'V':valid,'aci':score,'same_sampled_signature':same,'probe_distance':distance})
        dev_ids=set(b.get('development_finalists',b['finalists']));sample_ids=set(b.get('aci_generation_sample',[]));scores=[v['aci'] for v in out if v['aci'] is not None and v['node'] in dev_ids];by=C.defaultdict(list)
        for v in out:
            v['development_finalist']=v['node'] in dev_ids;v['generation_sample']=v['node'] in sample_ids
            if v['aci'] is not None and v['generation_sample']:by[v['generation']].append(v['aci'])
        qd={}
        for v in out:
            if v['aci'] is None or not v['V']:continue
            m=l.nodes[v['node']]['train'];key=(round(m['coverage_mean']*4),round(m['put_mean']*4),round(m['spot_final_mean']*4),round(m['drawdown_worst']*5));qd[key]=max(qd.get(key,0.),v['aci'])
        return {'qd_final_niches':len(qd),'qd_sum':sum(qd.values()),'mean_aci':st.mean(scores) if scores else None,'scores':out,'by_generation':{g:{'n':len(v),'mean':st.mean(v),'median':st.median(v)} for g,v in by.items()},'evaluated':sum(v['aci'] is not None for v in out),'finalists_evaluated':len(scores),'population_coverage':'development finalists and precommitted random author-stratified sample per generation; not a population mean','normalization':{'novelty_distance':.12,'utility_Q_gain':.15,'robustness':'fraction of fresh families individually feasible and > best baseline Q + .002'},'archive_niches':len(l.archive),'note':'Approximate behavioral probe distance to prior baseline/parents/sample of 64; no universal creativity scale.'}
    def genotype_export(self):
        out={}
        for i,g in self.genotypes.items():
            network=g['network'];n=None
            if network is not None:
                n={'inputs':list(network.input_nodes),'outputs':list(network.output_nodes),'evaluations':[{'node':node,'activation':act.__name__,'aggregation':agg.__name__,'bias':bias,'response':response,'links':links} for node,act,agg,bias,response,links in network.node_evals]}
            out[i]={'parent':g['parent'],'parents':g['parents'],'generation':g['generation'],'genes':g['genes'],'network':n}
        return out
    def report(self):return {'genotypes':self.genotype_export(),'summary':self.summary(),'methods':list(self.methods.values()),'evaluation':self.result,'memory_counts':{i:len(v) for i,v in self.local.items()},'library':self.library_summary(),'context_evidence':dict(self.method_context)}

def audit_workshop(folder,report):
    """Reconstruct method authorship, scope, trial evidence and freeze from the runtime journal.
    Hash/lineage audit only; not an independent replay of every numerical experiment.
    """
    data=report['hephaestus'];methods={};known=C.defaultdict(set);counts=C.Counter();freeze=None;eval_summary=None;forecast=[];plan_commit=None
    with (folder/'runtime_events.jsonl').open() as stream:
        for line in stream:
            row=json.loads(line);k=row['event'];e=row['payload']
            if k=='hephaestus_evaluation_plan':assert plan_commit is None and e['commit']==fin.digest(e['plan']);plan_commit=e['commit']
            elif k=='hephaestus_created':
                i=e['id'];assert i not in methods and i==fin.digest([e['scope'],e['domain'],e['program']]);validate_program(e['program'],e['domain']);assert all(p in known[e['author']] and p in methods for p in e['parents']);methods[i]={'record':e,'attempts':0,'successes':0};known[e['author']].add(i);counts['created']+=1
            elif k=='hephaestus_acquisition':
                i=e['method'];m=methods[i];packet=native.unbind(bytes.fromhex(e['wire']));assert packet==[native.VERSION,native.ACTS['teach'],'hephaestus-method/1',i,m['record']['program']] and m['record']['scope']==e['scope']=='global' and m['successes']>0 and e['source']==m['record']['author'] and i not in known[e['author']];known[e['author']].add(i);counts['acquisitions']+=1
            elif k=='hephaestus_rediscovery':
                i=e['method'];assert methods[i]['record']['scope']==e['scope'];known[e['author']].add(i)
            elif k=='genius_inheritance':
                known[e['id']].update(e['refs']['methods'])
            elif k=='hephaestus_trial':
                i=e['method'];assert i in known[e['author']] and math.isfinite(e['gain']);m=methods[i];m['attempts']+=1;m['successes']+=int(e['success']);counts['trials']+=1;ev=e['evidence']
                if m['record']['domain']=='math':assert e['success']==(min(ev['primary']['strong_gain'],ev['confirm']['strong_gain'])>.05)
                elif e['success']:
                    node=report['finance']['nodes'][ev['node']];assert ev['new_full_evaluation'] and node['method_id']==i and node['admissible'] and node['delta']>.002
            elif k=='hephaestus_method_freeze':
                assert freeze is None and fin.digest(e['selected'])==e['commit'];freeze=e['commit']
            elif k=='hephaestus_evaluation':assert freeze==e['commit'];eval_summary=e['summary']
            elif k=='forecast_committed':forecast.append(e['contract'])
    assert set(methods)=={m['id'] for m in data['methods']}
    for m in data['methods']:
        r=methods[m['id']];assert m['attempts']==r['attempts'] and m['successes']==r['successes']
    assert plan_commit==data['summary']['evaluation_commitment']
    if data['evaluation'] is not None:assert freeze==data['evaluation']['commitment'] and eval_summary==data['evaluation']['summary'] and plan_commit==data['evaluation']['evaluation_plan_commitment']==fin.digest(data['evaluation']['evaluation_plan'])
    if forecast:
        from athena_forecast import verify
        book=json.loads((folder/'forecast_contracts.json').read_text());assert verify(book) and forecast==book['contracts']
    assert len(forecast)==report['forecast']['registered'];return {'valid':True,'methods':len(methods),'trials':counts['trials'],'acquisitions':counts['acquisitions'],'forecast_contracts':len(forecast),'freeze_bound':freeze is not None,'note':'Provenance, packet and counts replay; not full independent numerical replay.'}
