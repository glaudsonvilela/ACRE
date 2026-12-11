"""DAEDALUS pilot: causal generation of bounded HEPHAESTUS programs.
Not an open-domain language model or a demonstration of general creativity.
"""
from __future__ import annotations
import argparse,copy,json,math,random,time
from pathlib import Path
import torch
from torch import nn
import acre_st039_finance_r2 as fin
from athena_hephaestus import POLICY_OPS,policy_tool,validate_program
from atlas_r10 import write,sha
ROOT=Path(__file__).resolve().parent
VERSION='daedalus/0.1';GOALS=('drawdown','return','funding','spot','liquidations');TRAIN=104100;VALID=104200;TEST=104300
OPS=tuple(x for x in POLICY_OPS if x!='mutate')
VOCAB=['PAD','BOS','CREATE','EOS']+['G:'+x for x in GOALS]+['F:'+x for x in fin.FIELDS]+['OP:'+x for x in OPS]+['A:'+str(i) for i in range(16)]+['Q:'+str(i) for i in range(16)]+['X:'+x for x in fin.FEATURES]+['S:'+x for x in (*fin.BIN,*fin.LEGACY_UN,'if')]+['N:'+str(i) for i in range(16)]
ID={v:i for i,v in enumerate(VOCAB)};CONTEXT=80;WIDTH=288;LAYERS=4;HEADS=6;FF=1152;PAD=ID['PAD'];EOS=ID['EOS']
def cfg():return {'version':VERSION,'vocab':VOCAB,'context':CONTEXT,'width':WIDTH,'layers':LAYERS,'heads':HEADS,'ff':FF}
class Brain(nn.Module):
    def __init__(self):
        super().__init__();self.emb=nn.Embedding(len(VOCAB),WIDTH);self.pos=nn.Embedding(CONTEXT,WIDTH);layer=nn.TransformerEncoderLayer(WIDTH,HEADS,FF,dropout=0.,batch_first=True,norm_first=True,activation='gelu');self.blocks=nn.TransformerEncoder(layer,LAYERS,enable_nested_tensor=False);self.norm=nn.LayerNorm(WIDTH);self.head=nn.Linear(WIDTH,len(VOCAB),bias=False);self.head.weight=self.emb.weight;self.register_buffer('causal',torch.triu(torch.ones(CONTEXT,CONTEXT,dtype=torch.bool),diagonal=1),persistent=False)
    def forward(self,x):
        n=x.shape[1];z=self.emb(x)+self.pos(torch.arange(n,device=x.device));return self.head(self.norm(self.blocks(z,mask=self.causal[:n,:n],is_causal=True)))
    def count(self):return sum(p.numel() for p in self.parameters())
def bucket(v,lo,hi):return max(0,min(15,int(16*(float(v)-lo)/max(1e-8,hi-lo))))
def expr_tokens(x):
    if isinstance(x,str):return [ID['X:'+x]]
    if isinstance(x,list):return [ID['S:'+x[0]],*[z for a in x[1:] for z in expr_tokens(a)]]
    return [ID['N:'+str(bucket(x,-1,3))]]
def context(goal,policy,m):
    z=[ID['BOS'],ID['G:'+goal]]
    for k,lo,hi in [('return_mean',-.8,1),('drawdown_worst',0,1),('es95_daily_mean',0,.20),('costs_mean',0,500),('funding_mean',-500,500),('coverage_mean',0,1),('put_mean',0,1),('spot_min',0,1),('liquidations',0,4),('upside_capture',-1,2)]:z.append(ID['Q:'+str(bucket(m[k],lo,hi))])
    for k in ('short','put','reserve','leverage','trade','memory'):z.extend([ID['F:'+k],*expr_tokens(policy[k])[:6]])
    return z[:CONTEXT-15]+[ID['CREATE']]
def tokens(program):return [z for op,a,b,c in program for z in (ID['OP:'+op],ID['A:'+str(a)],ID['A:'+str(b)],ID['A:'+str(c)])]+[EOS]
def score(m,goal):
    feasible=m['spot_min']>=1-1e-8 and m['liquidations']==0
    term={'drawdown':-m['drawdown_worst'],'return':m['return_mean'],'funding':math.tanh(m['funding_mean']/100),'spot':m['spot_min'],'liquidations':-m['liquidations']}[goal]
    return float(m['quality']+.25*term-2*int(not feasible))
def targeted(r,goal):
    pool={'drawdown':('guard','margin_guard','loss_target','margin_cap','put_budget'),'return':('blend','turnover_band','funding_guard','shrink','substitute'),'funding':('funding_guard','turnover_band','margin_cap','shrink'),'spot':('margin_cap','put_budget','margin_guard','guard'),'liquidations':('margin_cap','margin_guard','loss_target','shrink','exit_control')}[goal]
    return [[r.choice(pool),r.randrange(16),r.randrange(16),r.randrange(16)] for _ in range(r.randint(1,3))]
def random_program(r):return [[r.choice(OPS),r.randrange(16),r.randrange(16),r.randrange(16)] for _ in range(r.randint(1,3))]
def synth_case(seed,shift=False):
    r=random.Random(seed);keys=[k for k in fin.BASELINES if k!='sale_trend'];anchor=copy.deepcopy(fin.BASELINES[r.choice(keys)]);other=copy.deepcopy(fin.BASELINES[r.choice(keys)]);goal=r.choice(GOALS);kinds=r.sample(list(fin.REGIMES),2);paths=[fin.scenario(seed*11+i,kind,30,1.6 if shift else 1.,1.8 if shift else 1.) for i,kind in enumerate(kinds)];m=fin.evaluate(anchor,paths)
    return goal,anchor,other,paths,m
def trial(program,anchor,other,paths,seed):
    validate_program(program,'finance');p=policy_tool(program,anchor,other,random.Random(seed));m=fin.evaluate(p,paths);return p,m
def examples(seed,n,bank=8):
    rows=[];simulations=0
    for i in range(n):
        case_seed=seed*10000+i;r=random.Random(case_seed+7);goal,a,b,paths,m=synth_case(case_seed);best=None
        for j in range(bank):
            program=targeted(r,goal) if j%2 else random_program(r);p,mm=trial(program,a,b,paths,case_seed+j);simulations+=len(paths)
            if p==a:continue
            val=score(mm,goal)
            if best is None or val>best[0]:best=(val,program)
        if best is not None and best[0]>score(m,goal)+1e-9:rows.append((context(goal,a,m),tokens(best[1])))
    if not rows:raise RuntimeError('no useful demonstrations')
    return rows,{'attempted_contexts':n,'positive_demonstrations':len(rows),'candidate_simulations':simulations,'source':'synthetic development, bounded teacher search'}
def tensors(rows):
    n=max(len(c)+len(y)-1 for c,y in rows);x=torch.full((len(rows),n),PAD,dtype=torch.long);y=torch.full_like(x,-100)
    for i,(c,t) in enumerate(rows):
        z=c+t;x[i,:len(z)-1]=torch.tensor(z[:-1]);y[i,len(c)-1:len(z)-1]=torch.tensor(t)
    return x,y
def loss(m,x,y):return nn.functional.cross_entropy(m(x).flatten(0,1),y.flatten(),ignore_index=-100)
@torch.inference_mode()
def val_loss(m,rows):
    x,y=tensors(rows);m.eval();total=0;den=0
    for i in range(0,len(x),16):
        yy=y[i:i+16];n=int((yy!=-100).sum());total+=float(loss(m,x[i:i+16],yy))*n;den+=n
    return total/max(1,den)
def load(path):
    d=torch.load(path,map_location='cpu',weights_only=True);assert d['config']==cfg(),'incompatible DAEDALUS';m=Brain();m.load_state_dict(d['model']);return m.eval(),d
def train(out,examples_n=512,epochs=2,threads=4):
    torch.set_num_threads(threads);torch.manual_seed(TRAIN);out=Path(out);out.mkdir(parents=True,exist_ok=True);checkpoint=out/'daedalus.pt';start=time.monotonic();m=Brain();o=torch.optim.AdamW(m.parameters(),lr=3e-4);history=[];begin=0
    if checkpoint.exists():
        m,d=load(checkpoint);assert d['examples']==examples_n,'resume curriculum mismatch';o=torch.optim.AdamW(m.parameters(),lr=3e-4);o.load_state_dict(d['optimizer']);history=d['history'];begin=d['epoch']
    rows,meta=examples(TRAIN,examples_n);vr,vmeta=examples(VALID,max(64,examples_n//8));x,y=tensors(rows);initial=val_loss(m,vr);print('DAEDALUS',m.count(),'demos',len(rows),'initial NLL',initial,flush=True)
    for ep in range(begin,epochs):
        m.train();g=torch.Generator().manual_seed(TRAIN+ep);order=torch.randperm(len(x),generator=g);t=time.monotonic()
        for j in range(0,len(x),16):
            z=order[j:j+16];o.zero_grad(set_to_none=True);l=loss(m,x[z],y[z]);l.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),1.);o.step()
        v=val_loss(m,vr);history.append({'epoch':ep+1,'validation_nll':v,'seconds':time.monotonic()-t});tmp=checkpoint.with_suffix('.tmp');torch.save({'config':cfg(),'model':m.state_dict(),'optimizer':o.state_dict(),'epoch':ep+1,'examples':examples_n,'history':history},tmp);tmp.replace(checkpoint);print('EPOCH',ep+1,v,flush=True)
    report={'status':'trained','parameters':m.count(),'curriculum':meta,'validation':vmeta,'initial_nll':initial,'history':history,'sha256':sha(checkpoint),'seconds':time.monotonic()-start};write(out/'training.json',report);return report
@torch.inference_mode()
def generate(m,ctx,seed,max_steps=3):
    m.eval();r=torch.Generator().manual_seed(seed);z=list(ctx);program=[]
    for j in range(max_steps):
        allowed=[ID['OP:'+op] for op in OPS]+([EOS] if program else [])
        logits=m(torch.tensor([z]))[0,-1,allowed];ix=int(torch.multinomial(torch.softmax(logits/.85,0),1,generator=r));t=allowed[ix];z.append(t)
        if t==EOS:break
        op=VOCAB[t][3:];a=[]
        for _ in range(3):
            allowed=[ID['A:'+str(i)] for i in range(16)];logits=m(torch.tensor([z]))[0,-1,allowed];ix=int(torch.multinomial(torch.softmax(logits/.85,0),1,generator=r));a.append(ix);z.append(allowed[ix])
        program.append([op,*a])
    return validate_program(program,'finance')
def benchmark(model,out,cases=24,budget=4,threads=4):
    torch.set_num_threads(threads);m,d=load(model);records=[];start=time.monotonic()
    for i in range(cases):
        seed=TEST*10000+i;goal,a,b,paths,base=synth_case(seed,shift=True);ctx=context(goal,a,base)
        for arm in ('random','heuristic','daedalus'):
            rr=random.Random(seed);rows=[];t=time.monotonic()
            for j in range(budget):
                pr=generate(m,ctx,seed+j) if arm=='daedalus' else targeted(rr,goal) if arm=='heuristic' else random_program(rr);p,mm=trial(pr,a,b,paths,seed+j);rows.append({'program':pr,'policy_hash':fin.digest(p),'metrics':mm,'delta':score(mm,goal)-score(base,goal),'changed':p!=a})
            best=max(rows,key=lambda r:r['delta']);records.append({'case':i,'goal':goal,'arm':arm,'base':base,'trials':rows,'best_delta':best['delta'],'improved':best['delta']>1e-9,'dominant':any(x['metrics']['spot_min']>=1-1e-8 and x['metrics']['liquidations']==0 and fin.dominates(x['metrics'],base) for x in rows),'seconds':time.monotonic()-t})
    report={'status':'completed','cases':cases,'per_arm_candidate_budget':budget,'simulations_per_arm':cases*budget*2,'foundation_sha256':sha(model),'parameters':m.count(),'distribution':'distinct synthetic seeds, stronger stress and costs; candidate selection on development case; not reserve superiority','arms':{}}
    for arm in ('random','heuristic','daedalus'):
        rows=[r for r in records if r['arm']==arm];report['arms'][arm]={'improved':sum(r['improved'] for r in rows),'dominant':sum(r['dominant'] for r in rows),'mean_best_delta':sum(r['best_delta'] for r in rows)/len(rows),'distinct_policies':len({t['policy_hash'] for r in rows for t in r['trials']}),'seconds':sum(r['seconds'] for r in rows)}
    report['wall_seconds']=time.monotonic()-start;out=Path(out);out.mkdir(parents=True,exist_ok=True);write(out/'benchmark.json',report);write(out/'trials.json',records);return report
def main():
    from metis_storage import confined
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['train','bench']);p.add_argument('--examples',type=int,default=4096);p.add_argument('--epochs',type=int,default=4);p.add_argument('--threads',type=int,default=4);p.add_argument('--cases',type=int,default=48);a=p.parse_args();assert 128<=a.examples<=100000 and 1<=a.epochs<=32 and 1<=a.threads<=8 and 12<=a.cases<=512
    out=confined(ROOT/'treinamento/daedalus');out.mkdir(parents=True,exist_ok=True)
    r=train(out,a.examples,a.epochs,a.threads) if a.mode=='train' else benchmark(out/'daedalus.pt',out/'benchmark',a.cases,4,a.threads);print(json.dumps(r,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
