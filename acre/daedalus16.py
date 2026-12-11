"""DAEDALUS R10.1: bounded creative program generation, offline experimental lab.
No exchange access, arbitrary code, live integration or independent financial claims.
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, random, statistics, time
from collections import Counter
from pathlib import Path
import numpy as np
import torch
from torch import nn
import acre_st039_finance_r2 as fin
import acre_st039_market_r2 as market
import daedalus_r10 as old
from athena_hephaestus import validate_program, policy_tool, functional_vector
from atlas_r10 import checked, sha, write

ROOT = Path(__file__).resolve().parent
VERSION = 'daedalus16/1.0'
MODES = ('combine','analogy','diverge','counterfactual','transform')
WEIGHTS = dict(novelty=.30, utility=.30, diversity=.20, transfer=.15, efficiency=.05)
SEEDS = dict(train=91011001, validation=91021001, benchmark=91031001)
VOCAB = old.VOCAB + ['MODE:'+x for x in MODES] + ['DONOR','MOTIF','NONE']
ID = {s:i for i,s in enumerate(VOCAB)}
CTX = 144
MAX_OPS = 4
SHAPES = {'16m':(512,5,8,2048),'4m':(288,4,6,1152)}
PAD, EOS = ID['PAD'], ID['EOS']
HIST = ROOT/'data/btcusdt.csv'

def require(ok, msg):
    if not ok: raise ValueError(msg)

def config(size):
    w,l,h,f=SHAPES[size]
    return dict(version=VERSION,size=size,vocab=VOCAB,context=CTX,width=w,layers=l,heads=h,ff=f,max_ops=MAX_OPS)

class Brain(nn.Module):
    def __init__(self,size='16m'):
        super().__init__(); self.size=size; c=config(size); w=c['width']
        self.emb=nn.Embedding(len(VOCAB),w); self.pos=nn.Embedding(CTX,w)
        self.blocks=nn.TransformerEncoder(nn.TransformerEncoderLayer(w,c['heads'],c['ff'],dropout=0.,batch_first=True,norm_first=True,activation='gelu'),c['layers'],enable_nested_tensor=False)
        self.norm=nn.LayerNorm(w); self.head=nn.Linear(w,len(VOCAB),bias=False); self.head.weight=self.emb.weight
        # Tied head: avoid huge initial logits in the previous model.
        nn.init.normal_(self.emb.weight,std=.02); nn.init.normal_(self.pos.weight,std=.02)
        self.register_buffer('causal',torch.triu(torch.ones(CTX,CTX,dtype=torch.bool),diagonal=1),persistent=False)
    def forward(self,x):
        n=x.shape[1]; require(n<=CTX,'context too long'); z=self.emb(x)+self.pos(torch.arange(n,device=x.device)); return self.head(self.norm(self.blocks(z,mask=self.causal[:n,:n],is_causal=True)))
    def count(self): return sum(p.numel() for p in self.parameters())

class History:
    def __init__(self,path=HIST,extended=None):
        _,self.record=checked(path); self.m=market.Market(path)
        self.dev=self.m.specs('2021-01-01','2022-12-31',60,20)
        self.transfer=self.m.specs('2023-01-01','2023-12-31',60,20)
        self.test_dev=self.m.specs('2024-01-01','2024-12-31',60,20)
        self.test_res=self.m.specs('2025-01-01','2025-12-31',60,20)
        self.new=None; self.new_rec=None; self.new_specs=[]
        if extended:
            _,self.new_rec=checked(extended); self.new=market.Market(extended)
            self.new_specs=self.new.specs('2026-01-01','2026-11-30',60,20)
            require(bool(self.new_specs),'extended lacks complete 2026 windows')
        require(all(len(x)>=2 for x in (self.dev,self.transfer,self.test_dev,self.test_res)),'insufficient verified history')
    def describe(self):
        return {'base':self.record,'training_development':self.dev,'training_transfer':self.transfer,'benchmark_development':self.test_dev,'benchmark_reserve_reused':self.test_res,'extended':self.new_rec,'2026_windows':self.new_specs,'options':'simulated premiums only; no real quotes'}

def paths_for(seed, split, hist, historical):
    r=random.Random(seed+17)
    if historical:
        a,b=(hist.dev,hist.transfer) if split=='train' else (hist.test_dev,hist.test_res)
        da=r.sample(a,2); db=r.sample(b,2)
        return [hist.m.scenario(s) for s in da],[hist.m.scenario(s) for s in db],{'source':'historical','dev':da,'transfer':db}
    kinds=r.sample(list(fin.REGIMES),4); shock=1.0 if split=='train' else 1.5
    spec=[dict(seed=seed*13+i,kind=k,days=30,shock=shock*(1 if i<2 else 1.15),cost=(1. if i<2 else 1.5)*shock) for i,k in enumerate(kinds)]
    return [fin.scenario(**s) for s in spec[:2]],[fin.scenario(**s) for s in spec[2:]],{'source':'synthetic','dev':spec[:2],'transfer':spec[2:]}

def context(goal,mode,a,b,base,motif):
    # Anchor metrics are from development only. Reserve metrics never enter context.
    z=old.context(goal,a,base)[:-1]; z.insert(2,ID['MODE:'+mode]); z += [ID['DONOR']]
    for k in ('short','put','reserve','leverage','trade','memory'):
        z += [ID['F:'+k],*old.expr_tokens(b[k])[:5]]
    z += [ID['MOTIF']]+(old.tokens(motif)[:-1] if motif else [ID['NONE']]); z += [ID['CREATE']]
    require(len(z)+4*MAX_OPS+1<=CTX,'context overflow'); return z

def make_case(i,split,hist):
    seed=SEEDS[split]+i; r=random.Random(seed); keys=[k for k in fin.BASELINES if k!='sale_trend']
    goal=old.GOALS[i%len(old.GOALS)]; mode=MODES[(i//len(old.GOALS))%len(MODES)]
    a=copy.deepcopy(fin.BASELINES[r.choice(keys)]); b=copy.deepcopy(fin.BASELINES[r.choice(keys)])
    if i%3==0: a=fin.invent(a,r,b,legacy_only=True)
    if i%4==0: b=fin.invent(b,r,a,legacy_only=True)
    # Motif is a known candidate building block, evaluated anew; not a claim of prior success.
    motif=old.targeted(r,goal)[:2] if mode in ('analogy','combine','counterfactual') else []
    historical=split!='validation' and i%4==0
    dev,res,meta=paths_for(seed,split,hist,historical); base=fin.evaluate(a,dev)
    return dict(seed=seed,goal=goal,mode=mode,a=a,b=b,motif=motif,dev=dev,res=res,base=base,meta=meta,ctx=context(goal,mode,a,b,base,motif))

def teacher(r,c,j):
    g,mode=c['goal'],c['mode']; p=old.targeted(r,g) if j%2 else old.random_program(r)
    if j%5==0: return old.random_program(r)
    if mode=='combine': p=(p[:2]+(c['motif'] or old.targeted(r,g))[:2])
    elif mode=='analogy': p=copy.deepcopy(c['motif'] or p); p[r.randrange(len(p))][r.randint(1,3)]=r.randrange(16)
    elif mode=='diverge': p=old.random_program(r)+old.random_program(r)[:1]
    elif mode=='counterfactual': p=old.targeted(r,g)+[['guard',r.randrange(16),r.randrange(16),r.randrange(16)]]
    elif mode=='transform': p=old.targeted(r,g)+[old.random_program(r)[0]]
    return validate_program(p[:MAX_OPS],'finance')

def feasible(m): return m['spot_min']>=1-1e-8 and m['liquidations']==0

def gain(m,b,g): return old.score(m,g)-old.score(b,g)
def unit(x): return min(1.,max(0.,float(x)))
def distance(a,b): return float(np.mean(np.abs(a-b)))
def novelty(d): return unit(d/.12)

def curriculum_case(c,bank):
    seed=c['seed']; r=random.Random(seed+91); a,b=c['a'],c['b']; base=c['base']; br=fin.evaluate(a,c['res']); v0=functional_vector(a); vb=functional_vector(b); rows=[]; seen=set()
    for j in range(bank):
        pr=teacher(r,c,j); p,md=old.trial(pr,a,b,c['dev'],seed+j); mr=fin.evaluate(p,c['res']); v=functional_vector(p)
        # Count both evaluations for every candidate including duplicates and invalid/no-op candidates.
        key=fin.digest(np.round(v,3).tolist()); gd=gain(md,base,c['goal']); gr=gain(mr,br,c['goal'])
        if key in seen or not(feasible(md) and feasible(mr)) or gd<=1e-7 or gr<-0.01 or distance(v,v0)<1e-5: continue
        seen.add(key); rows.append(dict(program=pr,vector=v,key=key,gd=gd,gr=gr,nov=novelty(min(distance(v,v0),distance(v,vb))),utility=unit(gd/.15),transfer=unit(gr/.15),efficiency=1-(len(pr)-1)/(MAX_OPS-1)))
    selected=[]
    while rows and len(selected)<3:
        for x in rows:
            div=novelty(min((distance(x['vector'],y['vector']) for y in selected),default=distance(x['vector'],v0)))
            x['parts']=dict(novelty=x['nov'],utility=x['utility'],diversity=div,transfer=x['transfer'],efficiency=x['efficiency'])
            x['reward']=sum(WEIGHTS[k]*x['parts'][k] for k in WEIGHTS)
        ix=max(range(len(rows)),key=lambda i:rows[i]["reward"]); selected.append(rows.pop(ix))
    return {'seed':seed,'mode':c['mode'],'goal':c['goal'],'source':c['meta']['source'],'context':c['ctx'],'simulations':bank*4+4,'targets':[{'tokens':old.tokens(x['program']),'program':x['program'],'reward':x['reward'],'parts':x['parts'],'dev_gain':x['gd'],'transfer_gain':x['gr'],'functional_key':x['key']} for x in selected]}

def atomic_save(path,data):
    tmp=path.with_suffix('.tmp'); torch.save(data,tmp); os.replace(tmp,path)

def load_model(path,size):
    d=torch.load(path,map_location='cpu',weights_only=True); require(d['config']==config(size),'incompatible checkpoint'); m=Brain(size); m.load_state_dict(d['model']); return m.eval(),d

def curriculum(out,hist,examples,bank):
    out.mkdir(parents=True,exist_ok=True); spec={'version':VERSION,'examples':examples,'bank':bank,'seeds':SEEDS,'weights':WEIGHTS,'historical_sha256':hist.record['sha256'],'source_hash':sha(__file__)}; path=out/'curriculum_config.json'
    if path.exists(): require(json.loads(path.read_text())==spec,'curriculum changed; use another experiment directory')
    else: write(path,spec)
    result={}
    for split,n in [('train',examples),('validation',max(64,min(1024,examples//16)))]:
        d=out/split; d.mkdir(exist_ok=True); allrows=[]
        for start in range(0,n,64):
            f=d/f'{start:06}.json'; count=min(64,n-start)
            if f.exists(): rows=json.loads(f.read_text()); require(len(rows)==count and [x['seed'] for x in rows]==list(range(SEEDS[split]+start,SEEDS[split]+start+count)),'corrupt curriculum chunk')
            else: rows=[curriculum_case(make_case(i,split,hist),bank) for i in range(start,start+count)]; write(f,rows)
            allrows+=rows
            if start%512==0 or start+count==n: print(f'CURRICULO {split} {start+count}/{n}',flush=True)
        result[split]=allrows
    report={s:{'contexts':len(rows),'useful_contexts':sum(bool(x['targets']) for x in rows),'demonstrations':sum(len(x['targets']) for x in rows),'simulations':sum(x['simulations'] for x in rows),'modes':dict(Counter(x['mode'] for x in rows)),'sources':dict(Counter(x['source'] for x in rows))} for s,rows in result.items()}; write(out/'curriculum_report.json',report)
    return result,report

def flatten(rows):
    return [(x['context'],t['tokens'],.25+.75*t['reward']) for x in rows for t in x['targets']]

def batch(rows,idx):
    sample=[rows[int(i)] for i in idx]; x,y=old.tensors([(c,t) for c,t,w in sample]); return x,y,torch.tensor([w for c,t,w in sample])

def weighted_loss(m,x,y,w):
    raw=nn.functional.cross_entropy(m(x).transpose(1,2),y,ignore_index=-100,reduction='none'); per=raw.sum(1)/(y!=-100).sum(1).clamp_min(1); return (per*w).sum()/w.sum()

@torch.inference_mode()
def val_loss(m,rows,bs):
    m.eval(); vals=[]; total=0; count=0
    for i in range(0,len(rows),bs):
        x,y,w=batch(rows,range(i,min(i+bs,len(rows)))); w.fill_(1); n=len(w); total+=float(weighted_loss(m,x,y,w))*n;count+=n
    return total/max(1,count)

def train(out,hist,size,examples=32768,bank=12,epochs=4,threads=4,bs=8,save_every=100):
    torch.set_num_threads(threads); torch.manual_seed(SEEDS['train']); start=time.monotonic(); rows,report=curriculum(out/'curriculum',hist,examples,bank); a,b=flatten(rows['train']),flatten(rows['validation']); require(bool(a) and bool(b),'empty demonstrations')
    d=out/size; d.mkdir(exist_ok=True); ck=d/'checkpoint.pt'; spec={'examples':examples,'bank':bank,'batch':bs,'curriculum_sha256':fin.digest([sha(f) for f in sorted((out/'curriculum').glob('*/*.json'))])}; m=Brain(size); opt=torch.optim.AdamW(m.parameters(),lr=2e-4,foreach=False); ep=step=0; histloss=[]
    if ck.exists():
        m,s=load_model(ck,size); require(s['training_spec']==spec,'incompatible resume'); opt=torch.optim.AdamW(m.parameters(),lr=2e-4,foreach=False); opt.load_state_dict(s['optimizer']); ep=s['epoch'];step=s['step'];histloss=s['history'];initial=s['initial_nll']; require(ep<=epochs,'epochs below checkpoint')
    else: initial=val_loss(m,b,bs)
    def save(): atomic_save(ck,dict(config=config(size),model=m.state_dict(),optimizer=opt.state_dict(),training_spec=spec,epoch=ep,step=step,history=histloss,initial_nll=initial))
    print('DAEDALUS',size,m.count(),'demos',len(a),'resume',ep,step,'NLL inicial',initial,flush=True)
    while ep<epochs:
        m.train(); order=torch.randperm(len(a),generator=torch.Generator().manual_seed(SEEDS['train']+ep)); t=time.monotonic(); nb=math.ceil(len(a)/bs)
        for j in range(step,nb):
            x,y,w=batch(a,order[j*bs:(j+1)*bs]); opt.zero_grad(set_to_none=True); l=weighted_loss(m,x,y,w); require(bool(torch.isfinite(l)),'nonfinite loss'); l.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(),1.);opt.step();step=j+1
            if step%save_every==0: save(); print(f'{size} EPOCH {ep+1}/{epochs} batch {step}/{nb} loss {float(l.detach()):.4f}',flush=True)
        v=val_loss(m,b,bs);ep+=1;step=0;histloss.append({'epoch':ep,'validation_nll':v,'seconds_this_segment':time.monotonic()-t});save(); print(size,'EPOCH',ep,'validation',v,flush=True)
    result={'status':'trained','parameters':m.count(),'config':config(size),'training_spec':spec,'curriculum':report,'initial_nll':initial,'history':histloss,'checkpoint_sha256':sha(ck),'seconds_this_invocation':time.monotonic()-start,'weights':WEIGHTS,'objective':'reward-weighted supervised imitation of multiple verified candidates; not reinforcement learning'};write(d/'training.json',result);return result

@torch.inference_mode()
def generate_batch(m,ctx,seeds,temperatures):
    """Independent seeds and temperatures, shared batched forward passes. No shared ideas."""
    m.eval(); rng=[torch.Generator().manual_seed(x) for x in seeds]; z=[list(ctx) for _ in seeds]; p=[[] for _ in seeds]; active=list(range(len(seeds)))
    def draw(indices,allowed):
        logits=m(torch.tensor([z[i] for i in indices]))[:,-1,allowed]; picks=[]
        for row,i in enumerate(indices):
            t=allowed[int(torch.multinomial(torch.softmax(logits[row]/temperatures[i],0),1,generator=rng[i]))];z[i].append(t);picks.append(t)
        return picks
    for step in range(MAX_OPS):
        if not active:break
        allowed=[ID['OP:'+op] for op in old.OPS]+([EOS] if step else [])
        ops=draw(active,allowed); keep=[(i,t) for i,t in zip(active,ops) if t!=EOS];active=[i for i,t in keep]
        for i,t in keep:p[i].append([VOCAB[t][3:]])
        if not active:break
        for _ in range(3):
            for i,t in zip(active,draw(active,[ID['A:'+str(j)] for j in range(16)])):p[i][-1].append(int(VOCAB[t][2:]))
    return [validate_program(pr,'finance') for pr in p]

def generate(m,ctx,seed,temperature=1.):return generate_batch(m,ctx,[seed],[temperature])[0]

def bootstrap_lower(diffs,seed=99003):
    if not diffs:return None
    r=random.Random(seed); n=len(diffs); vals=sorted(sum(r.choices(diffs,k=n))/n for _ in range(2000));return vals[49]

def benchmark(out,hist,cases=96,budget=8,threads=4,include_legacy=True):
    torch.set_num_threads(threads); models={}; hashes={}; counts={}; specs={}; epochs={}; t0=time.monotonic()
    for size in ('4m','16m'):
        p=out/size/'checkpoint.pt'; m,d=load_model(p,size); require(d['epoch']>=1 and d['step']==0,'complete epoch required'); models[size]=m;hashes[size]=sha(p);counts[size]=m.count();specs[size]=d['training_spec']; epochs[size]=d['epoch']; del d
    require(specs['4m']==specs['16m'],'matched curriculum required')
    e4,e16=epochs['4m'],epochs['16m']; require(e4==e16,'matched training epochs required')
    for size in SHAPES:
        report=json.loads((out/size/'training.json').read_text()); require(report['checkpoint_sha256']==hashes[size] and report['history'][-1]['epoch']==epochs[size],'training report/checkpoint mismatch')
    arms=['random','heuristic','4m','16m']; legacy=ROOT/'validation_r10/daedalus_pilot/daedalus.pt'
    if include_legacy and legacy.is_file(): models['legacy4m'],_=old.load(legacy); arms.append('legacy4m');hashes['legacy4m']=sha(legacy);counts['legacy4m']=models['legacy4m'].count()
    records=[]
    for i in range(cases):
        c=make_case(i,'benchmark',hist); seed=c['seed']; br=fin.evaluate(c['a'],c['res']); v0=functional_vector(c['a']);
        for arm in arms:
            rr=random.Random(seed+55); rows=[];t=time.monotonic()
            proposed=generate_batch(models[arm],c['ctx'],[seed+j for j in range(budget)],[(.85,1.,1.15,1.3)[j%4] for j in range(budget)]) if arm in SHAPES else None
            for j in range(budget):
                if arm=='random': pr=old.random_program(rr)+([old.random_program(rr)[0]] if rr.random()<.25 else [])
                elif arm=='heuristic': pr=teacher(rr,c,j)
                elif arm=='legacy4m': pr=old.generate(models[arm],old.context(c['goal'],c['a'],c['base']),seed+j)
                else:pr=proposed[j]
                p,md=old.trial(pr,c['a'],c['b'],c['dev'],seed+j); v=functional_vector(p);gd=gain(md,c['base'],c['goal']); rows.append(dict(program=pr,policy=p,dev=md,delta=gd,feasible=feasible(md),functional_key=fin.digest(np.round(v,3).tolist()),functional_novelty=novelty(distance(v,v0))))
            # Select using development only; keep anchor if no feasible positive option. Do not peek at reserve.
            options=[x for x in rows if x['feasible'] and x['delta']>1e-7]; winner=max(options,key=lambda x:x['delta']) if options else None
            p=winner['policy'] if winner else c['a']; mr=fin.evaluate(p,c['res']); rec={'case':i,'goal':c['goal'],'mode':c['mode'],'source':c['meta']['source'],'scenario_specs':c['meta'],'arm':arm,'base_dev':c['base'],'base_reserve':br,'trials':rows,'selected_program':winner['program'] if winner else None,'selected_dev_delta':winner['delta'] if winner else 0.,'reserve':mr,'reserve_delta':gain(mr,br,c['goal']),'reserve_dominant':feasible(mr) and fin.dominates(mr,br),'reserve_feasible':feasible(mr),'seconds':time.monotonic()-t};records.append(rec)
        if (i+1)%8==0 or i+1==cases: print(f'BENCH {i+1}/{cases}',flush=True)
    result={'status':'completed','cases':cases,'candidate_budget':budget,'candidate_dev_simulations_per_arm':cases*budget*2,'selected_reserve_simulations_per_arm':cases*2,'shared_anchor_simulations':cases*4,'foundation_hashes':hashes,'parameters':counts,'matched_epochs':e4,'dataset':hist.describe(),'arms':{},'strata':{},'limitations':['synthetic transfer and historical 2024/2025 reused; not prospective','historical windows overlap across cases; no independent CI on historical','4m legacy trained differently; diagnostic only','bounded existing financial DSL; simulated options','five curriculum modalities are procedural training proxies, not proof of domain-general analogy or creativity']}
    def agg(rows):
        n=len(rows);return {'cases':n,'changed_selected':sum(x['selected_program'] is not None for x in rows),'reserve_improved':sum(x['reserve_delta']>1e-7 for x in rows),'reserve_dominant':sum(x['reserve_dominant'] for x in rows),'reserve_feasible':sum(x['reserve_feasible'] for x in rows),'mean_reserve_delta':statistics.mean(x['reserve_delta'] for x in rows),'mean_dev_delta':statistics.mean(x['selected_dev_delta'] for x in rows),'distinct_functional_per_case_mean':statistics.mean(len({t['functional_key'] for t in x['trials']})/budget for x in rows),'distinct_behavior_per_case_mean':statistics.mean(len({t['dev']['signature'] for t in x['trials']})/budget for x in rows),'mean_novelty':statistics.mean(t['functional_novelty'] for x in rows for t in x['trials']),'seconds':sum(x['seconds'] for x in rows)}
    for arm in arms:result['arms'][arm]=agg([x for x in records if x['arm']==arm])
    for source in ('synthetic','historical'):
        if any(x['source']==source for x in records):result['strata'][source]={arm:agg([x for x in records if x['arm']==arm and x['source']==source]) for arm in arms}
    syn=[x for x in records if x['source']=='synthetic']; ref={x['case']:x for x in syn if x['arm']=='16m'}; comparisons={}
    for arm in ('random','heuristic','4m'):
        diffs=[ref[x['case']]['reserve_delta']-x['reserve_delta'] for x in syn if x['arm']==arm];comparisons[arm]={'mean_paired_gain':statistics.mean(diffs),'bootstrap_lower_95':bootstrap_lower(diffs)}
    result['synthetic_paired']=comparisons; s=result['strata']['synthetic']; a=s['16m']; checks={'at_least_96_cases':cases>=96,'at_least_8_proposals':budget>=8,'full_curriculum':specs['16m']['examples']>=32768,'at_least_4_epochs':e4>=4,'positive_paired_lower_vs_all':all(x['bootstrap_lower_95']>0 for x in comparisons.values()),'feasibility_not_worse':all(a['reserve_feasible']>=s[x]['reserve_feasible'] for x in ('random','heuristic','4m')),'functional_diversity_not_worse_than_4m':a['distinct_functional_per_case_mean']>=s['4m']['distinct_functional_per_case_mean'],'realized_diversity_not_worse_than_4m':a['distinct_behavior_per_case_mean']>=s['4m']['distinct_behavior_per_case_mean']}
    result['gate']={'checks':checks,'status':'eligible_for_private_adapter_pilot_only' if all(checks.values()) else 'not_approved','live_allowed':False,'note':'Exploratory gate, not a final preregistered confirmation. Synthetic paired bootstrap, unadjusted for multiple comparisons.'};result['wall_seconds']=time.monotonic()-t0;d=out/'benchmark';d.mkdir(exist_ok=True);write(d/'benchmark.json',result);write(d/'trials.json',records);return result

def main():
    from metis_storage import confined,require_mount
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['info','train','bench']);p.add_argument('--size',choices=SHAPES,default='16m');p.add_argument('--examples',type=int,default=32768);p.add_argument('--bank',type=int,default=12);p.add_argument('--epochs',type=int,default=4);p.add_argument('--threads',type=int,default=4);p.add_argument('--batch',type=int,default=8);p.add_argument('--cases',type=int,default=96);p.add_argument('--budget',type=int,default=8);p.add_argument('--experiment',default='full');a=p.parse_args()
    require(a.experiment.isascii() and a.experiment.replace('-','').replace('_','').isalnum() and len(a.experiment)<=40,'bad experiment name');require(64<=a.examples<=65536 and 4<=a.bank<=24 and 1<=a.epochs<=32 and 1<=a.threads<=8 and 2<=a.batch<=16 and 8<=a.cases<=512 and 2<=a.budget<=16,'configuration range')
    require_mount(10);out=confined(ROOT/'treinamento/daedalus16'/a.experiment,10);out.mkdir(parents=True,exist_ok=True);torch.set_num_threads(a.threads)
    if a.mode=='info': r={s:{'parameters':Brain(s).count(),'config':config(s)} for s in SHAPES}
    else:
        h=History();r=train(out,h,a.size,a.examples,a.bank,a.epochs,a.threads,a.batch) if a.mode=='train' else benchmark(out,h,a.cases,a.budget,a.threads)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
