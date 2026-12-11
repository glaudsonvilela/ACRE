"""AGORA V2 economy, cents of virtual energy, no external transactions."""
from statistics import median
ARMS=('fixo_emissao','dinamico_emissao','dinamico_tesouro','adaptativo','fixo_tesouro')
CORRECTIONS=('clearing_tesouro','clearing_adaptativo')
def clip(x,a,b):return min(b,max(a,x))
def split(total,w):
    den=sum(w);assert total>=0 and all(x>=0 for x in w)
    if not den:assert total==0;return [0]*len(w)
    p=[total*x//den for x in w]
    for i in sorted(range(len(w)),key=lambda i:(-(total*w[i]%den),i))[:total-sum(p)]:p[i]+=1
    assert sum(p)==total;return p
def gini(v):
    v=sorted(v);n=len(v);return sum((2*i-n-1)*x for i,x in enumerate(v,1))/(n*sum(v)) if sum(v) else 0.
class Wallet:
    def __init__(self,n,wealth=False):
        self.energy=[10000]*n;self.treasury=10000*n//3;self.escrow=[0]*n;self.minted=0;self.initial=self.total
        if wealth:
            for i in range(1,n):self.energy[i]-=6000;self.energy[0]+=6000
        self.check()
    @property
    def total(self):return sum(self.energy)+self.treasury+sum(self.escrow)
    def state(self):return dict(energy=self.energy.copy(),treasury=self.treasury,escrow=self.escrow.copy(),minted=self.minted,total=self.total)
    def check(self):assert min(self.energy+self.escrow+[self.treasury])>=0 and self.total==self.initial+self.minted
    def lock(self,p):
        assert len(p)==len(self.energy) and not any(self.escrow) and all(type(x)==int and 0<=x<=e//4 for x,e in zip(p,self.energy))
        for i,x in enumerate(p):self.energy[i]-=x;self.escrow[i]=x
        self.check()
    def settle(self,failed):
        total=sum(self.escrow)
        for i,x in enumerate(self.escrow):
            if failed:self.energy[i]+=x
            else:self.treasury+=x
            self.escrow[i]=0
        self.check();return (0,total) if failed else (total,0)
    def reward(self,merit,mode):
        assert len(merit)==len(self.energy) and all(type(x)==int and x>=0 for x in merit)
        fixed=[round(200*x/1000) for x in merit];ceiling=sum(fixed)
        if mode.endswith('emissao'):p=fixed;self.minted+=sum(p)
        else:
            liquid=sum(self.energy)/max(1,self.total);factor=clip(1+2*(.75-liquid),.25,2)
            budget=min(self.treasury,ceiling) if mode=='fixo_tesouro' else min(self.treasury,ceiling,round(.02*self.treasury*factor))
            p=split(budget,fixed if mode=='fixo_tesouro' else merit);self.treasury-=budget
        for i,x in enumerate(p):self.energy[i]+=x
        self.check();return p
    def births(self,k):
        each=min(2000,self.treasury//k);self.treasury-=k*each;self.energy.extend([each]*k);self.escrow.extend([0]*k);self.check()
class Market:
    def __init__(self,n,mode,wealth=False):
        assert mode in ARMS+CORRECTIONS;self.mode=mode;self.wallet=Wallet(n,wealth);self.q=.01;self.med=10000.;self.learn={};self.wins=[0]*n;self.begin()
    def begin(self):self.used=[0]*len(self.wallet.energy)
    @property
    def price(self):return 100 if self.mode.startswith('fixo') else max(1,round(self.med*self.q))
    def bid(self,o):
        i=o['brain'];a,b=self.learn.get((i,o.get('domain','all')),(2,2));f=clip(2*a/(a+b),.5,1.5) if self.mode in ('adaptativo','clearing_adaptativo') else 1
        return min(self.wallet.energy[i]//4,int(self.wallet.energy[i]*.25*o['uncertainty']*o['benefit']*o['public_value']*f))
    def candidates(self,offers,coalition=True,priority=False):
        # An agent cannot bid against its own coalition: one offer per slot.
        selected={}
        for o in offers:
            i=o['brain'];b=self.bid(o)
            if self.used[i]>=2 or (priority and not (o['uncertainty']>=.3 or o.get('need_hypothesis'))):continue
            r=dict(o,bid=b);old=selected.get(i)
            if old is None or (b,o['benefit'],o['scope'])>(old['bid'],old['benefit'],old['scope']):selected[i]=r
        groups={}
        for o in selected.values():groups.setdefault(o['scope'],[]).append(o)
        out=[]
        for scope,rows in groups.items():
            rep=max(rows,key=lambda o:(o['bid'],o['benefit'],-o['brain']));parts=[0]*len(self.wallet.energy)
            for o in rows if coalition else [rep]:parts[o['brain']]=o['bid']
            out.append(dict(scope=scope,representative=rep,parts=parts,bid=sum(parts),members=rows))
        return sorted(out,key=lambda c:(-c['bid'],-c['representative']['benefit'],c['scope']))
    def select(self,offers,coalition=True,priority=False,remaining=1):
        raw=[x for x in self.candidates(offers,coalition,priority) if x['bid']>0]
        self.effective_reserve=self.price
        # A soft clearing ceiling protects capacity from reserve-price starvation.
        # Lowering a reserve never overrides the second price or a bid cap.
        if self.mode in CORRECTIONS and raw:
            k=min(max(1,remaining),len(raw));self.effective_reserve=min(self.price,max(1,int(.8*raw[k-1]['bid'])))
        c=[x for x in raw if x['bid']>=self.effective_reserve]
        if not c:return None,c,0,[0]*len(self.wallet.energy)
        price=max(self.effective_reserve,c[1]['bid'] if len(c)>1 else 0);parts=split(price,c[0]['parts']);assert all(x<=b for x,b in zip(parts,c[0]['parts']));return c[0],c,price,parts
    def observe(self,win,ok,failed):
        if failed:return
        for i,p in enumerate(win['parts']):
            if p:
                self.used[i]+=1;self.wins[i]+=1;k=(i,win['representative'].get('domain','all'));a,b=self.learn.get(k,(2,2));self.learn[k]=(a+int(ok),b+int(not ok))
    def update(self,demand,supply):
        if not self.mode.startswith('fixo'):
            self.med=.8*self.med+.2*median(self.wallet.energy)
            if supply>0:self.q=clip(self.q*(1+clip(.10*(demand-supply)/supply,-.125,.125)),.002,.25)
        return self.price
