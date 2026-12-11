"""GENESIS joint lab: actual measurement selection -> typed evidence exchange ->
program generation -> development evaluation -> verified shared curriculum.
No central scientist/controller making intellectual choices; the deterministic
laboratory schedules a two-peer task and computes ground truth. No live colony.
"""
from __future__ import annotations
import argparse, copy, collections, hashlib, json, math, random, statistics
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
import genesis_r102_cuda as g
import genesis_cuda_runtime as accel
import hermes as h
import meduza as m
import daedalus16 as d
import daedalus_r10 as old

VERSION='genesis_joint/1.0'
SEEDS={'train':102900000,'validation':103100000,'benchmark':103300000}

def joint_case(i,split):
    seed=SEEDS[split]+i;r=np.random.default_rng(seed);rng=random.Random(seed);amp=float(r.uniform(.5,1.4));offset=float(r.uniform(-.6,.6));nuis=float(r.uniform(.12,.55));family={'train':0,'validation':1,'benchmark':2}[split]
    # Three causal shape families, two nuisance values per family. Common public
    # observations at x=0 and x=1 are identical, so the latent class is not revealed.
    def shape(group,x):
        if family==0:return (x,np.abs(x),x*x)[group]
        if family==1:return (x*(1+.25*(1-x)),np.abs(x)**.7,x**4)[group]
        return (np.tanh(2*x)/np.tanh(2),np.sqrt(np.abs(x)),np.maximum(0,x*x-.3)/.7)[group]
    models=[(k,j) for k in range(3) for j in (-1,1)];rng.shuffle(models);truth=rng.randrange(6)
    def predict(model,x):
        k,n=model;return offset+amp*shape(k,x)+n*nuis*x*(1-x)
    xq=np.array([-1.,-.55,.35,.70]);r.shuffle(xq);budget=rng.randint(2,4);qs=rng.sample([q for q in h.QUERIES if h.cost(q)<=budget],4)
    predictions=np.array([[int(round(float(predict(mod,x))*10)) for mod in models] for x in xq]);candidates=[]
    for x,q,ys in zip(xq,qs,predictions):
        groups=collections.defaultdict(lambda:[0,0,0])
        for y,(k,n) in zip(ys,models):groups[int(y)][k]+=1
        candidates.append({'experiment':h.QUERIES.index(q),'cost':h.cost(q),'rows':sorted(groups.values(),reverse=True)})
    snapshot=m.validate({'domain':6,'budget':budget,'candidates':candidates});x=np.sort(r.uniform(-1,1,25));xr=np.sort(r.uniform(-1.2,1.2,37));anchor=r.integers(0,16,6).tolist();donor=r.integers(0,16,6).tolist()
    c=dict(seed=seed,domain='mathematics',mode=d.MODES[i%len(d.MODES)],a=anchor,b=donor,dev=(x,predict(models[truth],x)),res=(xr,predict(models[truth],xr)),family=family,motif=[],snapshot=snapshot,xq=xq.tolist(),predictions=predictions.tolist(),models=models,truth=truth,public_y=[offset,offset+amp]);c['base']=g.generic_score(c,anchor,'dev');return c

def observed_context(c,choice,donor=None,motif=None,measurement=None):
    p=copy.copy(c);chosen=choice!=m.STOP
    # Full public prediction table and measurement mask, not the latent truth.
    # Only the verifier can retrieve the value at the selected experimental point.
    g.need((not chosen and measurement is None) or (chosen and isinstance(measurement,dict) and set(measurement)=={'x','y'}),'missing verified measurement');x=float(measurement['x']) if chosen else 0.;y=float(measurement['y']) if chosen else 0.
    p['obs']=np.array([0.,1.,*c['public_y'],*c['xq'],*np.asarray(c['predictions']).flatten()/10.,float(chosen),x,y],dtype=float)
    if donor is not None:p['b']=donor;p['motif']=motif
    p['ctx']=g.generic_context(p);g.need(len(p['ctx'])+17<=d.CTX,'joint context overflow');return p

def get_measurement(c,hn,mn,policy):
    s=c['snapshot'];orig=m.choose(mn,s);choice=orig if policy=='meduza' else m.label(s) if policy=='exact' else m.assisted_choice(hn,s,orig)
    g.need(choice==m.STOP or 0<=choice<4,'joint question out of range')
    # Evidence is communicated through the actual ACRE deterministic wire.
    body={'case':str(c['seed']),'source':'ANT-Q','recipient':'ANT-C','hypotheses':[{'id':i,'class':int(k),'nuisance':int(n)} for i,(k,n) in enumerate(c['models'])],'question':None if choice==m.STOP else s['candidates'][choice],'observation':None if choice==m.STOP else {'x':float(c['xq'][choice]),'y':float(c['predictions'][choice][c['truth']])/10},'status':'observed' if choice!=m.STOP else 'abstention'}
    packet,back=h.envelope('inform','genesis.measurement.v1',body);g.need(h.canon(body)==h.canon(back),'measurement wire mismatch')
    return choice,orig,back,len(packet)

def first_peer(c,net,budget,seed):
    ctx=observed_context(c,m.STOP);ps=g.generate_generic(net,ctx['ctx'],[seed+j for j in range(budget)]);return ctx,ps,[g.dev_trial(ctx,x,seed+j) for j,x in enumerate(ps)]

def send_donor(row):
    if not row:return None,None,0
    body={'author':'ANT-A','recipient':'ANT-B','policy':row['policy'],'program':row['program'],'development_gain':row['delta'],'status':'development_evaluated_not_reserved'};packet,back=h.envelope('inform','genesis.joint.donor.v1',body);g.need(h.canon(body)==h.canon(back),'donor wire mismatch');return back['policy'],back['program'],len(packet)

def measure_round(c,hn,mn,dn,budget,share,seed,policy='tandem'):
    n=budget//2;k=budget-n;choice,orig,message,wire=get_measurement(c,hn,mn,policy);first,programs,rows=first_peer(c,dn,n,seed);w=g.winner(rows);donor,motif,donor_bytes=send_donor(w) if share else (None,None,0)
    nxt=observed_context(c,choice,donor,motif,message['observation']);g.need(message['observation'] is None or (message['observation']['x']==c['xq'][choice] and message['observation']['y']==c['predictions'][choice][c['truth']]/10),'wire evidence mismatch')
    # Context is built from the verified observation, never from unmeasured truth.
    second=g.generate_generic(dn,nxt['ctx'],[seed+1000+j for j in range(k)]);allrows=rows+[g.dev_trial(nxt,x,seed+1000+j) for j,x in enumerate(second)]
    qcost=0 if choice==m.STOP else c['snapshot']['candidates'][choice]['cost'];us=m.utilities(c['snapshot']);utility=0. if choice==m.STOP else us[choice]
    return {'choice':choice,'original_choice':orig,'optimal_utility':max(0.,max(us)),'question_utility':utility,'question_cost':qcost,'wire_bytes':wire+donor_bytes,'donor_sent':donor is not None,'measurement':message['observation'],'rows':allrows,'first_context':first,'second_context':nxt,'first_programs':programs,'second_programs':second}

def targets(c,progs):
    a=np.array(c['a']);b=np.array(c['b']);br=g.generic_score(c,c['a'],'res');seen=set();rows=[]
    for pr in progs:
        q=g.apply_generic(pr,c['a'],c['b']);k=tuple(q);v=np.array(q);gd=g.generic_score(c,q,'dev')-c['base'];gr=g.generic_score(c,q,'res')-br
        if k in seen or gd<=1e-7 or gr<-.005:continue
        seen.add(k);rows.append(dict(program=pr,v=v,novelty=min(1.,float(min(np.mean(abs(v-a)),np.mean(abs(v-b))))/4),utility=min(1.,gd/.08),transfer=max(0.,min(1.,gr/.08)),efficiency=1-(len(pr)-1)/3))
    selected=[];out=[]
    while rows and len(out)<3:
        for x in rows:
            div=min(1.,min((float(np.mean(abs(x['v']-y))) for y in selected),default=float(np.mean(abs(x['v']-a))))/4);x['reward']=sum(d.WEIGHTS[k]*x[k] for k in ('novelty','utility','transfer','efficiency'))+d.WEIGHTS['diversity']*div
        x=max(rows,key=lambda z:z['reward']);rows=[z for z in rows if z is not x];selected.append(x['v']);out.append((c['ctx'],old.tokens(x['program']),.25+.75*x['reward']))
    return out

def pack_snapshots(rows):
    n=len(rows);X=np.empty((n,4,h.DIM),np.float32);Y=np.empty((n,4,2),np.float32);C=np.empty((n,4),np.float32);T=np.full((n,m.CONTEXT),m.PAD,np.int16);L=np.empty(n,np.int16);A=np.empty(n,np.int16);U=np.empty((n,5),np.float32)
    for i,s in enumerate(rows):
        a=m.label(s);seq=m.encode(s,a);T[i,:len(seq)]=seq;L[i]=len(seq);A[i]=a
        for j,c in enumerate(s['candidates']):
            X[i,j]=h.features(c['rows'],c['cost'],s['budget']);_,ig,sg=h.stats(c['rows']);Y[i,j]=[ig/3,sg];C[i,j]=c['cost']
        U[i,:4]=m.utilities(s);U[i,4]=0.
    return dict(X=X,Y=Y,C=C,T=T,L=L,A=A,U=U)

def joint_bank(out,n,val_n,budget,teacher_bank,hn,mn,dn,hashes):
    folder=out/'curriculum';spec={'version':VERSION,'code':g.sha(g.ROOT/'genesis_joint.py'),'base_codes':g.codes(),'seeds':SEEDS,'train':n,'validation':val_n,'budget':budget,'teacher_candidates_per_context':teacher_bank,'initial_weights':hashes};g.specfile(folder,spec);marker=folder/'generation_backend.json';now={'device':str(accel.model_device(dn)),'torch':str(torch.__version__)};existing=list(folder.glob('*/*.npz'));expected=math.ceil(n/32)+math.ceil(val_n/32);
    if len(existing)<expected:
        if marker.exists():g.need(json.loads(marker.read_text())==now,'curriculo conjunto parcial criado em outro backend: termine no backend original ou preserve e inicie outro experimento')
        elif existing:g.need(now['device']=='cpu','curriculo conjunto parcial legado: finalize em CPU antes de migrar')
        if not marker.exists():g.atomic_json(marker,now)
    result={};counts={};digests=[]
    for split,num in [('train',n),('validation',val_n)]:
        dd=folder/split;dd.mkdir(exist_ok=True);hm_parts=[];d_parts=[];stats=collections.Counter();digest=hashlib.sha256()
        for start in range(0,num,32):
            path=dd/f'{start:07d}.npz';proof=path.with_suffix('.sha256');k=min(num-start,32)
            if path.exists() and proof.exists():g.need(g.sha(path)==proof.read_text().strip(),'joint chunk corrupted')
            else:
                snaps=[];examples=[];metrics=collections.Counter()
                for i in range(start,start+k):
                    c=joint_case(i,split);e=measure_round(c,hn,mn,dn,budget,True,c['seed']+70000);snaps.append(c['snapshot']);metrics['episodes']+=1;metrics['questions']+=int(e['choice']!=m.STOP);metrics['donor_messages']+=int(e['donor_sent']);metrics['wire_bytes']+=e['wire_bytes'];metrics['neural_proposals']+=budget
                    rr=random.Random(c['seed']+80000)
                    for ctx,ps in [(e['first_context'],e['first_programs']),(e['second_context'],e['second_programs'])]:
                        taught=[g.generic_teacher(rr,ctx,j) for j in range(teacher_bank)];examples.extend(targets(ctx,ps+taught));metrics['teacher_proposals']+=len(taught);metrics['evaluation_calls_for_labeling']+=2*(len(ps)+len(taught))+1
                hmb=pack_snapshots(snaps);x=np.full((len(examples),d.CTX),d.PAD,np.int16);y=np.full_like(x,-100);w=np.empty(len(examples),np.float32)
                for ix,(ctx,t,weight) in enumerate(examples):
                    z=ctx+t;g.need(len(z)-1<=d.CTX,'joint sequence overflow');x[ix,:len(z)-1]=z[:-1];y[ix,len(ctx)-1:len(z)-1]=t;w[ix]=weight
                metrics['demonstrations']=len(examples);g.save_np(path,**{'hm_'+name:v for name,v in hmb.items()},d_X=x,d_Y=y,d_W=w,meta=np.array(json.dumps(dict(metrics))));proof.write_text(g.sha(path)+'\n')
            digest.update(proof.read_text().encode())
            with np.load(path,allow_pickle=False) as z:
                hm_parts.append({name[3:]:z[name] for name in z.files if name.startswith('hm_')});d_parts.append({name[2:]:z[name] for name in z.files if name.startswith('d_')});stats.update(json.loads(str(z['meta'])))
            if start%256==0 or start+k==num:print('JOINT CURRICULO',split,start+k,num,flush=True)
        def merge(parts):return {key:np.concatenate([p[key] for p in parts]) for key in parts[0]}
        result[split]=(merge(hm_parts),merge(d_parts));counts[split]=dict(stats);digests.append(digest.hexdigest())
    g.need(len(result['train'][1]['W']) and len(result['validation'][1]['W']),'empty joint demonstrations');report={'counts':counts,'hashes':digests,'note':'Shared verified curriculum from actual neural proposals plus deterministic candidate teachers. Training uses simulated math development and training-transfer samples; held-out benchmark never consulted. Sequential supervised co-training, not a shared end-to-end gradient.'};g.atomic_json(folder/'report.json',report);return result,report

def load_individual(out):
    hn,hr=g.verify_export(out/'hermes',h.load);(mn,_),mr=g.verify_export(out/'meduza',m.load);(dn,obj),dr=g.verify_export(out/'daedalus_16m',lambda p:d.load_model(p,'16m'));g.need(obj['genesis_schema']==g.VERSION,'not GENESIS weights');return (hn,mn.to(accel.device()),dn.to(accel.device())),{'hermes':hr['foundation_sha256'],'meduza':mr['foundation_sha256'],'daedalus_16m':dr['foundation_sha256']}

def joint_train(out,n=4096,val_n=256,budget=4,teacher_bank=4,epochs=4,save_every=100):
    (hn,mn,dn),hashes=load_individual(out);dst=out/'joint';banks,report=joint_bank(dst,n,val_n,budget,teacher_bank,hn,mn,dn,hashes);a,ad=banks['train'];b,bd=banks['validation'];spec={'version':VERSION,'source':g.sha(g.ROOT/'genesis_joint.py'),'initial':hashes,'bank':report['hashes'],'epochs':epochs,'patience':3};s=dict(spec,model='hermes',batch=256);X=a['X'].reshape(-1,h.DIM);Y=a['Y'].reshape(-1,2)
    def hs(net,opt,idx):
        opt.zero_grad(set_to_none=True);l=(net(torch.from_numpy(X[idx]))-torch.from_numpy(Y[idx])).square().mean();l.backward();opt.step();return float(l.detach())
    def hv(net):
        r=g.choice_metrics(b,g.rank_h(net,b));r['objective']=r['mean_regret'];return r
    def he(p,net,ep,s):accel.atomic_save(p,{'version':h.VERSION,'state':net.state_dict(),'seed':SEEDS['train'],'epochs':ep,'n':n*4,'joint':s})
    r1=g.train_loop(dst/'hermes',hn,torch.optim.AdamW(hn.parameters(),lr=.0001),s,epochs,256,n*4,hs,hv,he,save_every)
    def ms(net,opt,idx):
        dev=accel.model_device(net);ll=a['L'][idx].astype(np.int64);seq=torch.from_numpy(a['T'][idx,:int(ll.max())].astype(np.int64)).to(dev);z=net(seq[:,:-1]);y=seq[:,1:];logits=z[torch.arange(len(idx),device=dev),torch.from_numpy(ll-3).to(dev)][:,m.ACTION_IDS][:,[0,1,2,3,m.STOP]];labels=torch.from_numpy(np.where(a['A'][idx]==m.STOP,4,a['A'][idx]).astype(np.int64)).to(dev);loss=.25*F.cross_entropy(z.reshape(-1,z.shape[-1]),y.reshape(-1),ignore_index=m.PAD)+F.cross_entropy(logits,labels);opt.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();return float(loss.detach())
    def mv(net):
        r=g.choice_metrics(b,g.rank_m(net,b));r['objective']=r['mean_regret'];return r
    def me(p,net,ep,s):accel.atomic_save(p,{'config':m.config(),'state':net.state_dict(),'epoch':ep,'settings':s})
    r2=g.train_loop(dst/'meduza',mn,torch.optim.AdamW(mn.parameters(),lr=5e-5,foreach=False),dict(spec,model='meduza',batch=16),epochs,16,n,ms,mv,me,save_every)
    def ds(net,opt,idx):
        x,y,w=g.d_tensors(ad,idx,accel.model_device(net));opt.zero_grad(set_to_none=True);loss=d.weighted_loss(net,x,y,w);loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.);opt.step();return float(loss.detach())
    def dv(net):
        net.eval();total=den=0
        with torch.inference_mode():
            for i in range(0,len(bd['W']),8):
                x,y,w=g.d_tensors(bd,np.arange(i,min(i+8,len(bd['W']))),accel.model_device(net));w.fill_(1);total+=float(d.weighted_loss(net,x,y,w))*len(w);den+=len(w)
        return {'objective':total/den,'validation_nll':total/den,'demonstrations':den}
    def de(p,net,ep,s):accel.atomic_save(p,{'config':d.config('16m'),'model':net.state_dict(),'genesis_schema':g.VERSION,'joint_schema':VERSION,'epoch':ep,'training_spec':s})
    r3=g.train_loop(dst/'daedalus_16m',dn,torch.optim.AdamW(dn.parameters(),lr=5e-5,foreach=False),dict(spec,model='daedalus',batch=8),epochs,8,len(ad['W']),ds,dv,de,save_every)
    return {'status':'completed','curriculum':report,'best_epochs':{k:v['best_epoch'] for k,v in [('hermes',r1),('meduza',r2),('daedalus',r3)]},'live_allowed':False}

def joint_bench(out,cases=128,budget=8,retention_cases=48):
    original,hashes=load_individual(out);dst=out/'joint';h2,hr=g.verify_export(dst/'hermes',h.load);(m2,_),mr=g.verify_export(dst/'meduza',m.load);(d2,obj),dr=g.verify_export(dst/'daedalus_16m',lambda p:d.load_model(p,'16m'));g.need(obj['joint_schema']==VERSION,'not joint checkpoint');new=(h2,m2.to(accel.device()),d2.to(accel.device()));records=[]
    for i in range(cases):
        c=joint_case(i,'benchmark');seed=c['seed']+90000;dev={}
        for name,nets in [('individual',original),('joint',new)]:
            for share in (False,True):
                # Same per-case RNG and max query/candidate budget; exact verifier
                # opens reserve only after all arms select on development.
                arm=f'{name}_{"shared" if share else "isolated"}';v=measure_round(c,*nets,budget,share,seed);dev[arm]=v
        for arm,v in dev.items():records.append({'case':i,'arm':arm,**{k:v[k] for k in ('choice','original_choice','optimal_utility','question_utility','question_cost','wire_bytes','donor_sent','measurement')},**g.heldout(c,v['rows'])})
        if (i+1)%8==0 or i+1==cases:print('JOINT BENCH',i+1,cases,flush=True)
    def agg(rows):return {'cases':len(rows),'mean_reserve_gain':statistics.mean(x['reserve_gain'] for x in rows),'improved':sum(x['reserve_improved'] for x in rows),'functional_diversity':statistics.mean(x['functional_diversity'] for x in rows),'behavior_diversity':statistics.mean(x['behavior_diversity'] for x in rows),'mean_question_regret':statistics.mean(x['optimal_utility']-x['question_utility'] for x in rows),'mean_question_cost':statistics.mean(x['question_cost'] for x in rows),'donors_sent':sum(x['donor_sent'] for x in rows)}
    arms={a:agg([x for x in records if x['arm']==a]) for a in ('individual_isolated','individual_shared','joint_isolated','joint_shared')};r={'status':'completed','cases':cases,'candidate_budget':budget,'arms':arms,'initial_foundations':hashes,'joint_foundations':{'hermes':hr['foundation_sha256'],'meduza':mr['foundation_sha256'],'daedalus':dr['foundation_sha256']},'limitations':'Controlled synthetic math family with held-out shape variants. Equal maximum question/candidate budget, observed costs reported. Sequential two-peer lab, no private population or NEAT or Prometheus; does not establish general collective intelligence.','live_allowed':False};# Retention control: same independent foundation benchmark family and all four
    # domains, matched proposals. Joint checkpoints are never promoted automatically.
    bank=g.hm_chunk(0,max(128,cases),'benchmark');oldm=g.rank_m(original[1],bank);newm=g.rank_m(new[1],bank)
    r['retention_hm']={k:g.choice_metrics(bank,v) for k,v in {'individual_hermes':g.rank_h(original[0],bank),'joint_hermes':g.rank_h(new[0],bank),'individual_meduza':oldm,'joint_meduza':newm,'individual_tandem':g.assisted(original[0],bank,oldm),'joint_tandem':g.assisted(new[0],bank,newm)}.items()}
    hist=d.History();ret=[]
    for i in range(retention_cases):
        c=g.dcase(i,'benchmark',hist);seed=g.seed_for(i,'benchmark')+19000;rows={}
        for arm,nets in [('individual',original),('joint',new)]:rows[arm]=[g.dev_trial(c,p,seed+j) for j,p in enumerate(g.proposals(c,'16m',nets[2],budget,seed))]
        for arm,rr in rows.items():ret.append({'case':i,'domain':c['domain'],'arm':arm,**g.heldout(c,rr)})
    r['retention_daedalus']={domain:{arm:{'cases':len(sub),'mean_reserve_gain':statistics.mean(x['reserve_gain'] for x in sub),'feasible':sum(x['reserve_feasible'] for x in sub),'functional_diversity':statistics.mean(x['functional_diversity'] for x in sub)} for arm in ('individual','joint') for sub in [[x for x in ret if x['domain']==domain and x['arm']==arm]]} for domain in g.DOMAINS}
    g.atomic_json(dst/'benchmark.json',r);g.atomic_json(dst/'benchmark_trials.json',records);g.atomic_json(dst/'retention_trials.json',ret);return r

def main():
    from metis_storage import PROJECT
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['train','bench']);p.add_argument('--experiment',default='full');p.add_argument('--cases',type=int,default=None);p.add_argument('--validation',type=int,default=256);p.add_argument('--budget',type=int,default=None);p.add_argument('--retention-cases',type=int,default=48);p.add_argument('--teacher-bank',type=int,default=4);p.add_argument('--epochs',type=int,default=4);p.add_argument('--threads',type=int,default=4);p.add_argument('--save-every',type=int,default=100);a=p.parse_args();g.need(a.experiment.isascii() and a.experiment.replace('-','').replace('_','').isalnum() and len(a.experiment)<=40,'experiment');n=a.cases or (4096 if a.mode=='train' else 128);budget=a.budget or (4 if a.mode=='train' else 8);g.need(8<=n<=(8192 if a.mode=='train' else 512) and 8<=a.validation<=1024 and 4<=budget<=16 and 2<=a.teacher_bank<=12 and 1<=a.epochs<=15 and 1<=a.threads<=8 and 1<=a.save_every<=1000 and 8<=a.retention_cases<=128 and a.retention_cases%4==0,'configuration');torch.set_num_threads(a.threads);out=g.check_paths(PROJECT/'treinamento/genesis'/a.experiment);r=joint_train(out,n,a.validation,budget,a.teacher_bank,a.epochs,a.save_every) if a.mode=='train' else joint_bench(out,n,budget,a.retention_cases);print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False),flush=True)
if __name__=='__main__':main()
