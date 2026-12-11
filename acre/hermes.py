"""HERMES: bounded compositional questions, goal-directed ranking, native ACRE codec.
Synthetic laboratory only. No access to ANT002 reserve, no local LLM required.
"""
import argparse, collections, hashlib, json, math, os, random, statistics, time, zipfile, getpass, urllib.request, urllib.error
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import torch
from torch import nn
import acre_st039_native as native
VERSION='hermes/1'; TRAIN=831330; TEST=831382; DEV=831350; LIVE=831390
SENSORS=('resultado','diagnostico','referencia'); POINTS=[(x,y) for x in (-1,0,1) for y in (-1,0,1)]; COST=dict(zip(SENSORS,(1,2,1))); BUDGET=5; STEPS=4
GOALS=(('custos','mercado','execucao'),('faixa','selecao_adversa','taxas'),('cpu','io','cache'),('deslocamento','escala','saturacao'),('exposicao','funding','liquidacao'),('confundimento','interacao','ruido_sistematico'))
DOMAINS=('diagnostico financeiro','AMM simulado','algoritmos','calibracao estatistica','risco DeFi simulado','inferencia causal simulada')
RULES=(('a*n + g*x + (g==1)*y','b*g*(x+y) + n*y','a*n + x-y'),('a*n + (g==0)*x + (g==2)*y','b*g*(x-y) + n*x','a*n + y'),('a*n + (g+1)*x*y','b*g*y + n*x','a*n - x'),('a*n + g*x*x + (g==2)*y','b*g*(x+y) + n*(x-y)','a*n + x+y'),('a*n + x*y','b*g*(x*x-y*y)','a*n + x*y'),('a*n + abs(x-y)','b*g*(x-y)*y','a*n + abs(x-y)'))
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def filehash(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def parse(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate key')
            d[k]=v
        return d
    if not isinstance(raw,str) or len(raw)>24000:raise ValueError('size')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite')))
def query(m,s,x,y):return dict(mode=m,sensor=s,x=x,y=y)
def validate(q):
    if not isinstance(q,dict) or set(q)!={'mode','sensor','x','y'} or q['mode'] not in ('measure','contrast') or q['sensor'] not in SENSORS or any(type(q[k]) is not int or q[k] not in (-1,0,1) for k in ('x','y')) or (q['mode']=='contrast' and q['x']==q['y']==0):raise ValueError('query')
    return q
def cost(q):return COST[q['sensor']]+(q['mode']=='contrast')
QUERIES=[query(m,s,x,y) for m in ('measure','contrast') for s in SENSORS for x,y in POINTS if m=='measure' or (x,y)!=(0,0)]
def value(f,g,n,a,b,o,s,x,y):
    if f==0:r=(a*n+g*x+(g==1)*y,b*g*(x+y)+n*y,a*n+x-y)
    elif f==1:r=(a*n+(g==0)*x+(g==2)*y,b*g*(x-y)+n*x,a*n+y)
    elif f==2:r=(a*n+(g+1)*x*y,b*g*y+n*x,a*n-x)
    elif f==3:r=(a*n+g*x*x+(g==2)*y,b*g*(x+y)+n*(x-y),a*n+x+y)
    elif f==4:r=(a*n+x*y,b*g*(x*x-y*y),a*n+x*y)
    elif f==5:r=(a*n+abs(x-y),b*g*(x-y)*y,a*n+abs(x-y))
    else:raise ValueError('family')
    return int(o+r[SENSORS.index(s)])
@dataclass(frozen=True)
class Public:
    id:str; family:int; a:int; b:int; o:int; models:tuple; initial:tuple
    def pred(self,i,q):
        g,n=self.models[i];args=(self.family,g,n,self.a,self.b,self.o,q['sensor']);v=value(*args,q['x'],q['y']);return v if q['mode']=='measure' else v-value(*args,0,0)
    def goal(self,i):return self.models[i][0]
    def body(self):return dict(case=self.id,domain=DOMAINS[self.family],goal='identificar a classe de causa relevante; n e estado auxiliar, nao objetivo',goal_labels=list(GOALS[self.family]),models=[dict(id=f'H{i+1}',g=g,n=n,goal=GOALS[self.family][g]) for i,(g,n) in enumerate(self.models)],equations=dict(zip(SENSORS,RULES[self.family])),parameters=dict(a=self.a,b=self.b,o=self.o),equation_note='medida=o+expressao; contraste=medida(x,y)-medida(0,0); booleanos 0/1; modelos sinteticos publicos',domain_xy=[-1,0,1],sensor_cost=COST,contrast_extra_cost=1)
@dataclass(frozen=True)
class Oracle:
    public:Public; truth:int; open_set:bool=False
    def answer(self,q):validate(q);return 999999 if self.open_set else self.public.pred(self.truth,q)
    def grade(self,s):return s is None if self.open_set else s==self.public.goal(self.truth)
def cases(seed,per_family=16,special=True):
    rng=random.Random(seed);out=[]
    for f in range(6):
        for j in range(per_family):
            models=([(g,n) for g in range(3) for n in (0,1)] if f<4 else [(g,n) for g in rng.sample(range(3),2) for n in range(3)]);rng.shuffle(models);truth=rng.randrange(6);a,b,o=rng.randint(2,6),rng.randint(1,4),rng.randint(-25,25);unknown=special and j%12==11
            p=Public(f'{seed}-{f}-{j}',f,a,b,o,tuple(models),());qs=[query('measure','diagnostico' if f>=4 or j%3 else 'resultado',0,0)]
            if special and j%12==10:
                opts=[q for q in QUERIES if len({p.goal(i) for i in range(6) if p.pred(i,q)==p.pred(truth,q)})==1]
                if opts:qs=[rng.choice(opts)]
            obs=tuple((q,999999 if unknown else p.pred(truth,q)) for q in qs);out.append(Oracle(Public(p.id,f,a,b,o,tuple(models),obs),truth,unknown))
    return out
def compatible(p,obs):return [i for i in range(len(p.models)) if all(p.pred(i,q)==v for q,v in obs)]
def entropy(cs):
    n=sum(cs);return -sum(x/n*math.log2(x/n) for x in cs if x) if n else 0.
def partition(p,el,q):
    rows=collections.defaultdict(lambda:[0,0,0])
    for i in el:rows[p.pred(i,q)][p.goal(i)]+=1
    return sorted(rows.values(),reverse=True)
def stats(rows):
    n=sum(map(sum,rows));g=[sum(r[k] for r in rows) for k in range(3)]
    if not n:return 0.,0.,0.
    return entropy([sum(r) for r in rows]),max(0.,entropy(g)-sum(sum(r)/n*entropy(r) for r in rows)),(sum(max(r) for r in rows)-max(g))/n
DIM=28
def features(rows,c,b):
    n=sum(map(sum,rows));r=sorted(rows,reverse=True);x=np.zeros(DIM,np.float32);x[:len(r)*3]=np.array(r).ravel()/n;x[18:21]=np.sum(r,axis=0)/n;x[21:]=[n/6,c/5,b/5,len(r)/6,max(map(sum,r))/n,sum(v>0 for v in np.sum(r,axis=0))/3,1.];return x
def utility(rows,c):_,g,s=stats(rows);return g/3+.35*s-.10*c
class Net(nn.Module):
    def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(DIM,96),nn.SiLU(),nn.Linear(96,96),nn.SiLU(),nn.Linear(96,2))
    def forward(self,x):return self.layers(x)
def arrays(seed,n):
    rng=np.random.default_rng(seed);X=[];Y=[]
    for _ in range(n):
        k=int(rng.integers(2,7));p=int(rng.integers(1,k+1));rows=np.zeros((p,3),int)
        for o,g in zip(rng.integers(0,p,k),rng.integers(0,3,k)):rows[o,g]+=1
        r=[list(map(int,x)) for x in rows if x.sum()];c=int(rng.integers(1,4));b=int(rng.integers(c,6));_,g,s=stats(r);X.append(features(r,c,b));Y.append([g/3,s])
    return torch.from_numpy(np.array(X,np.float32)),torch.from_numpy(np.array(Y,np.float32))
def train(out,epochs=32,n=30000):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);torch.manual_seed(TRAIN);torch.set_num_threads(2);X,Y=arrays(TRAIN,n);V,W=arrays(TRAIN+1,4000);m=Net();opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=1e-5);history=[];t=time.perf_counter()
    with torch.no_grad():before=(m(V)-W).abs().mean(0).tolist()
    for ep in range(epochs):
        for idx in torch.randperm(n).split(256):
            loss=(m(X[idx])-Y[idx]).square().mean();opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        with torch.no_grad():e=(m(V)-W).abs().mean(0).tolist()
        history.append(dict(epoch=ep+1,goal_ig_mae_bits=e[0]*3,decision_gain_mae=e[1]))
    p=out/'hermes.pt';torch.save(dict(version=VERSION,state=m.state_dict(),seed=TRAIN,epochs=epochs,n=n),p);r=dict(parameters=sum(x.numel() for x in m.parameters()),train_examples=n,validation_examples=len(V),initial_goal_ig_mae_bits=before[0]*3,initial_decision_gain_mae=before[1],history=history,wall_s=time.perf_counter()-t,sha256=filehash(p),note='Synthetic partitions only; no LLM, teacher or ANT002.');dump(out/'training.json',r);return r
def load(p):
    d=torch.load(p,map_location='cpu',weights_only=True)
    if d['version']!=VERSION:raise ValueError('version')
    m=Net();m.load_state_dict(d['state']);return m.eval()
def rank(p,obs,budget,policy,net=None,metis=None,rng=None):
    el=compatible(p,obs);seen={canon(q) for q,v in obs};qs=[q for q in QUERIES if cost(q)<=budget and canon(q) not in seen]
    if len({p.goal(i) for i in el})<=1 or not qs:return [],el
    rows=[partition(p,el,q) for q in qs]
    if policy=='random':scores=[rng.random() for q in qs]
    elif policy=='total_ig':scores=[stats(r)[0]/3-.10*cost(q) for q,r in zip(qs,rows)]
    elif policy=='goal_exact':scores=[utility(r,cost(q)) for q,r in zip(qs,rows)]
    elif policy=='goal_neural':
        with torch.inference_mode():v=net(torch.from_numpy(np.stack([features(r,cost(q),budget) for q,r in zip(qs,rows)]))).numpy()
        scores=[float(np.clip(z[0],0,1)+.35*np.clip(z[1],0,1)-.10*cost(q)) for q,z in zip(qs,v)]
    elif policy=='metis':
        import cognition_curriculum as c
        with torch.inference_mode():v=metis(torch.from_numpy(np.stack([c.question_features([sum(t) for t in r],.10*cost(q)) for q,r in zip(qs,rows)])))[4].numpy()
        scores=[float(z[1]) for z in v]
    else:raise ValueError('policy')
    return sorted(zip(qs,scores),key=lambda v:(-v[1],cost(v[0]),canon(v[0]))),el
def refine(p,obs,budget,net,metis):
    # Keep the original private-brain proposal and record every intervention.
    base,el=rank(p,obs,budget,'metis',net,metis)
    ranked,_=rank(p,obs,budget,'goal_neural',net)
    if not base:return [],el,None
    original=base[0][0];v=next(score for q,score in ranked if q==original)
    # Fixed margin preregistered before actual METIS run. Not tuned on test results.
    if ranked[0][1]-v<=.02:
        ranked=[(original,v)]+[(q,s) for q,s in ranked if q!=original]
    return ranked,el,original
# Original native wire, new typed tags. No LLM used in translation.
def envelope(act,tag,body):
    packet=native.wire([native.VERSION,native.ACTS[act],tag,body]);d=decode(packet,act,tag)
    if canon(d)!=canon(body):raise ValueError('roundtrip')
    return packet,d
def decode(packet,act,tag):
    d=native.unbind(packet)
    if len(d)!=4 or d[:3]!=[native.VERSION,native.ACTS[act],tag]:raise ValueError('envelope')
    return d[3]
def request(p,obs,b,q,agent,policy,original=None):
    validate(q);el=compatible(p,obs)
    if not el or cost(q)>b or canon(q) in {canon(k) for k,v in obs}:raise ValueError('ineligible request')
    d=dict(version=VERSION,agent=agent,policy=policy,problem=p.body(),observations=[dict(experiment=k,value=v) for k,v in obs],budget=b,intent='discriminate_goal',possible=[f'H{i+1}' for i in el],experiment=q,predictions={f'H{i+1}':p.pred(i,q) for i in el},cost=cost(q))
    if original is not None:d['metis_original_proposal']=validate(original)
    d['question_id']=digest(d)[:24];return d
def text(d):
    q=d['experiment'];verb='medir' if q['mode']=='measure' else 'comparar com controle (0,0)';return f"Para {d['problem']['goal']}, devemos {verb} o sensor {q['sensor']} em x={q['x']}, y={q['y']}? Qual experimento alternativo separa melhor as classes de causa, com custo maximo {d['budget']}?"
def advice(raw,req,fixture=False):
    d=parse(raw)
    if not isinstance(d,dict) or set(d)!={'question_id','experiment','hypotheses','rationale'} or d['question_id']!=req['question_id']:raise ValueError('schema/correlation')
    q=validate(d['experiment']);h=d['hypotheses'];t=d['rationale']
    if not isinstance(h,list) or not h or any(not isinstance(x,str) or x not in req['possible'] for x in h) or len(set(h))!=len(h):raise ValueError('hypotheses')
    if not isinstance(t,str) or not t.strip() or len(t)>1500:raise ValueError('rationale')
    if cost(q)>req['budget'] or canon(q) in {canon(o['experiment']) for o in req['observations']}:raise ValueError('budget/duplicate')
    return envelope('inform','hermes.advice.v1',dict(version=VERSION,**d,status='unverified',source='fixture_classical' if fixture else 'prometheus'))
def episode(o,policy,net,metis=None,seed=0,codec=True):
    p=o.public;obs=list(p.initial);b=BUDGET;trace=[];t=time.perf_counter();rng=random.Random(seed);rs=cs=0.
    for _ in range(STEPS):
        st=time.perf_counter();original=None
        if policy=='metis_assisted':r,el,original=refine(p,obs,b,net,metis)
        else:r,el=rank(p,obs,b,policy,net,metis,rng)
        rs+=time.perf_counter()-st
        if not r or (policy!='random' and r[0][1]<=0):break
        q,score=r[0];part=partition(p,el,q);total,g,s=stats(part);best=max(utility(partition(p,el,z),cost(z)) for z,v in r)
        st=time.perf_counter();d=request(p,obs,b,q,'ANT-001',policy,original);packet,d2=envelope('request','hermes.request.v1',d) if codec else (canon(d).encode(),parse(canon(d)));question=text(d2);cs+=time.perf_counter()-st
        v=o.answer(q);obs.append((q,v));b-=cost(q);after=compatible(p,obs)
        trace.append(dict(question_id=d['question_id'],author='METIS' if policy=='metis' or (policy=='metis_assisted' and q==original) else ('HERMES_assistance' if policy=='metis_assisted' else 'grammar_'+policy),metis_original=original,question=question,query=q,score=score,expected_total_ig=total,expected_goal_ig=g,decision_gain=s,utility=utility(part,cost(q)),best_utility=best,value=v,before=el,after=after,cost=cost(q),codec_bytes=len(packet),json_bytes=len(canon(d).encode()),roundtrip=canon(d)==canon(d2)))
    el=compatible(p,obs);g={p.goal(i) for i in el};sub=next(iter(g)) if len(g)==1 else None
    return dict(case=p.id,family=p.family,policy=policy,codec='native' if codec else 'json_direct',open_set=o.open_set,initial_goal_count=len({p.goal(i) for i in compatible(p,p.initial)}),correct=o.grade(sub),submission=sub,final_goal_count=len(g),trace=trace,spent=BUDGET-b,ranking_s=rs,codec_s=cs,wall_s=time.perf_counter()-t,truth_goal=None if o.open_set else p.goal(o.truth))
def summarize(rows):
    trace=[t for r in rows for t in r['trace']];closed=[r for r in rows if not r['open_set']];opened=[r for r in rows if r['open_set']];active=[r for r in closed if r['initial_goal_count']>1];n=max(1,len(trace));ratios=[max(0,min(1,t['utility']/t['best_utility'])) if t['best_utility']>0 else float(t['utility']>=0) for t in trace]
    return dict(episodes=len(rows),closed_cases=len(closed),closed_correct=sum(r['correct'] for r in closed),active_cases=len(active),active_correct=sum(r['correct'] for r in active),open_cases=len(opened),open_abstained=sum(r['correct'] for r in opened),pre_resolved=sum(r['initial_goal_count']==1 for r in closed),queries=len(trace),goal_ig_mean=sum(t['expected_goal_ig'] for t in trace)/n,total_ig_mean=sum(t['expected_total_ig'] for t in trace)/n,zero_goal_ig=sum(t['expected_goal_ig']<1e-9 for t in trace),utility_mean=sum(t['utility'] for t in trace)/n,question_utility_score_0_10=10*sum(ratios)/n if trace else None,mean_cost=sum(r['spent'] for r in rows)/max(1,len(rows)),hermes_changed_proposals=sum(t.get('metis_original') is not None and t['query']!=t['metis_original'] for t in trace),codec_roundtrip=sum(t['roundtrip'] for t in trace),codec_mean_ms=1000*sum(r['codec_s'] for r in rows)/n,ranking_mean_ms=1000*sum(r['ranking_s'] for r in rows)/max(1,len(trace)),mean_wall_ms=1000*statistics.mean(r['wall_s'] for r in rows))
def audit(data,rows,policies):
    by={o.public.id:o for o in data};assert len(rows)==len(data)*len(policies)==len({(r['case'],r['policy']) for r in rows})
    for r in rows:
        o=by[r['case']];p=o.public;obs=list(p.initial);b=BUDGET;assert r['policy'] in policies and r['family']==p.family
        for t in r['trace']:
            q=validate(t['query']);assert cost(q)==t['cost']<=b and canon(q) not in {canon(k) for k,v in obs};el=compatible(p,obs);part=partition(p,el,q);total,g,s=stats(part);assert t['before']==el and t['value']==o.answer(q) and abs(t['expected_goal_ig']-g)<1e-10 and abs(t['utility']-utility(part,cost(q)))<1e-10
            d=request(p,obs,b,q,'ANT-001',r['policy'],t.get('metis_original'));packet,d2=envelope('request','hermes.request.v1',d);assert t['question_id']==d['question_id'] and t['question']==text(d2) and t['codec_bytes']==len(packet) and t['roundtrip'];obs.append((q,t['value']));b-=cost(q);assert t['after']==compatible(p,obs)
        g={p.goal(i) for i in compatible(p,obs)};sub=next(iter(g)) if len(g)==1 else None;assert r['submission']==sub and r['correct']==o.grade(sub) and r['spent']==BUDGET-b
    return True
def benchmark(net,metis=None,per_family=16):
    data=cases(TEST,per_family);policies=['random','total_ig']+(['metis'] if metis is not None else [])+['goal_neural','goal_exact']+(['metis_assisted'] if metis is not None else []);start=time.perf_counter();rows=[episode(o,p,net,metis,TEST+j) for j,o in enumerate(data) for p in policies];audit(data,rows,policies)
    arms={p:dict(all=summarize([r for r in rows if r['policy']==p]),families_4_5=summarize([r for r in rows if r['policy']==p and r['family']>=4])) for p in policies}
    base='metis' if metis is not None else 'total_ig';direct=[episode(o,base,net,metis,TEST+j,False) for j,o in enumerate(data)];native_rows=[r for r in rows if r['policy']==base];assert all(a['submission']==b['submission'] and a['spent']==b['spent'] and [x['query'] for x in a['trace']]==[x['query'] for x in b['trace']] for a,b in zip(direct,native_rows));parity=dict(policy=base,episodes=len(data),native_bytes=sum(t['codec_bytes'] for r in native_rows for t in r['trace']),json_bytes=sum(t['codec_bytes'] for r in direct for t in r['trace']),native_mean_ms=summarize(native_rows)['codec_mean_ms'],json_mean_ms=summarize(direct)['codec_mean_ms'],decision_parity=True);return dict(status='completed',mode='real_metis' if metis is not None else 'offline_no_metis',seed=TEST,cases=len(data),arms=arms,codec_control=parity,wall_s=time.perf_counter()-start,audit='passed',note='Bounded compositional grammar; same cases/budget; no ANT002, no teacher. Exact utility control, synthetic models; families 4/5 explicitly contain nuisance-information traps.'),rows
def scale(net):
    result=[]
    for n in (10,30,100,200):
        data=cases(DEV+n,math.ceil(n/6),False)[:n];start=time.perf_counter();lat=[];ids=set();replies=0;bytes_=0
        for j,o in enumerate(data):
            p=o.public;st=time.perf_counter();r,el=rank(p,p.initial,BUDGET,'goal_neural',net)
            if r:
                d=request(p,p.initial,BUDGET,r[0][0],f'ANT-{j+1:03d}','goal_neural');packet,d2=envelope('request','hermes.request.v1',d);ids.add(d2['question_id']);exact,_=rank(p,p.initial,BUDGET,'goal_exact');raw=canon(dict(question_id=d2['question_id'],experiment=exact[0][0],hypotheses=d2['possible'],rationale='controle classico, nao IA externa'));reply,ret=advice(raw,d2,True);assert decode(reply,'inform','hermes.advice.v1')==ret and ret['status']=='unverified';bytes_+=len(packet)+len(reply);replies+=1
            lat.append(1000*(time.perf_counter()-st))
        assert len(ids)==replies;result.append(dict(identities=n,request_reply_pairs=replies,unique_question_ids=len(ids),wall_s=time.perf_counter()-start,p50_ms=statistics.median(lat),p95_ms=float(np.percentile(lat,95)),max_ms=max(lat),wire_bytes=bytes_))
    return dict(mode='synthetic_shared_cpu_serial',rows=result,note='One question per identity; no private neural population or external API; classical response fixture.')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def live(net,metis,calls,key,out,model='nvidia/nemotron-3.5-super-vl-120b-a12b'):
    # Six distinct development families; same initial evidence for each arm. No train/final access.
    data=cases(LIVE,2,False);selected=[data[2*f+1] for f in (4,5,0,1,2,3)][:calls//2];rows=[];last=None;status='completed';opener=urllib.request.build_opener(NoRedirect())
    for j,o in enumerate(selected):
        p=o.public;obs=p.initial
        for policy in (('metis','metis_assisted') if j%2==0 else ('metis_assisted','metis')):
            original=None
            if policy=='metis_assisted':r,el,original=refine(p,obs,BUDGET,net,metis)
            else:r,el=rank(p,obs,BUDGET,policy,net,metis)
            if not r:raise RuntimeError('snapshot pre-resolved')
            q=r[0][0];req=request(p,obs,BUDGET,q,f'ANT-{j+1:03d}',policy,original);packet,d=envelope('request','hermes.request.v1',req)
            prompt=text(d)+'\nACRE-Lang traduzido (dados publicos): '+canon(d)+'\nSugira UM experimento dentro do orcamento; nao forneca resposta final nem invente observacoes. JSON unico sem markdown com EXATAMENTE as chaves question_id (copie o recebido), experiment (objeto com mode measure|contrast, sensor resultado|diagnostico|referencia, x e y inteiros -1/0/1), hypotheses (lista de IDs compativeis) e rationale (explicacao breve).'
            payload=dict(model=model,messages=[dict(role='system',content='Voce e Prometheus, orientador cientifico. Os dados sao de laboratorio sintetico. Use equacoes publicas, objetivo e custo. Nao afirme resultados nao observados. JSON unico.'),dict(role='user',content=prompt)],temperature=.1,max_tokens=800,stream=False,chat_template_kwargs={'enable_thinking':False})
            if last is not None:time.sleep(max(0.,15-(time.monotonic()-last)))
            last=time.monotonic();entry=dict(case=p.id,policy=policy,request=d,question=text(d),send_monotonic_s=last,local_goal_ig=stats(partition(p,el,q))[1],local_utility=utility(partition(p,el,q),cost(q)),wire_bytes=len(packet),status='pending');rows.append(entry)
            try:
                rq=urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions',data=canon(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
                with opener.open(rq,timeout=90) as res:response=json.loads(res.read(1024*1024))
                ch=response['choices'][0];raw=ch['message'].get('content') or '';entry.update(raw=raw[:24000],usage=response.get('usage'),provider_model=response.get('model'),finish_reason=ch.get('finish_reason'),reasoning_reported=bool(ch['message'].get('reasoning_content')))
                if ch.get('finish_reason')=='length':raise ValueError('truncated')
                reply,ret=advice(raw,d);qq=ret['experiment'];assert decode(reply,'inform','hermes.advice.v1')==ret;v=o.answer(qq);rem=compatible(p,[*obs,(qq,v)]);entry.update(status='accepted_unverified',advice=ret,advice_wire_bytes=len(reply),advice_goal_ig=stats(partition(p,el,qq))[1],advice_utility=utility(partition(p,el,qq),cost(qq)),observed_value=v,goal_count_after=len({p.goal(i) for i in rem}))
            except urllib.error.HTTPError as e:entry.update(status='http_error',http_status=e.code);status='partial_transport_error'
            except (ValueError,TypeError,KeyError,IndexError) as e:entry.update(status='rejected',error=type(e).__name__)
            except KeyboardInterrupt:entry.update(status='interrupted');status='interrupted'
            except Exception as e:entry.update(status='transport_error',error=type(e).__name__);status='partial_transport_error'
            finally:
                entry['seconds']=time.monotonic()-last
                with (out/'live_records.jsonl').open('a',encoding='utf8') as f:f.write(canon(entry)+'\n')
                print(f"Prometheus {len(rows)}/{calls} | {policy} | {entry['status']}",flush=True)
            if status!='completed':break
        if status!='completed':break
    return dict(mode='real_nvidia_api',status=status,attempts=len(rows),accepted=sum(x['status']=='accepted_unverified' for x in rows),rows=rows,note='Paired one-step orientation on synthetic development snapshots; forced queries for comparison, not voluntary calls, not full scientific solutions. Parse accepted does not validate rationale. No distillation or fallback. Thinking requested off.')

def main():
    from storage_hermes import ROOT,FOUNDATION,guard,verify_foundation
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=('bench','scale','train','live'));ap.add_argument('--out',type=Path,required=True);ap.add_argument('--calls',type=int,choices=(2,4,6,8,10,12),default=6);ap.add_argument('--epochs',type=int,choices=(16,32,48),default=32);args=ap.parse_args();guard(args.out);torch.set_num_threads(2)
    if args.mode=='train':r=train(args.out,args.epochs);print(canon(r));return
    fsha=verify_foundation();net=load(ROOT/'weights/hermes.pt');args.out.mkdir(parents=True,exist_ok=False)
    if args.mode=='bench':
        from metis_v2 import load_r8
        metis,_=load_r8(FOUNDATION);r,rows=benchmark(net,metis);dump(args.out/'episodes.json',rows)
    elif args.mode=='scale':r=scale(net)
    else:
        from metis_v2 import load_r8
        metis,_=load_r8(FOUNDATION);key=os.environ.get('NVIDIA_API_KEY') or getpass.getpass('NVIDIA_API_KEY (entrada oculta): ')
        if not key.strip():raise SystemExit('Chave ausente; sem fallback.')
        r=live(net,metis,args.calls,key,args.out)
    r.update(hermes_version=VERSION,foundation_sha256=fsha,hermes_sha256=filehash(ROOT/'weights/hermes.pt'));dump(args.out/'report.json',r)
    with zipfile.ZipFile(args.out/'hermes_resumo.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(args.out.iterdir()):
            if f.suffix in ('.json','.jsonl'):z.write(f,f.name)
    print('RESULTADO:',args.out/'hermes_resumo.zip',flush=True)
    if args.mode!='live':print(canon(r),flush=True)
    elif r['status']!='completed':raise SystemExit(1)
if __name__=='__main__':main()
