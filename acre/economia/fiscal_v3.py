"""AGORA V3: integer-cent fiscal overlay. Historical Market is not edited."""
from fractions import Fraction
from statistics import median
from economia.market import Wallet, Market, split, clip, gini

ARMS = {'A': (False, False), 'B': (True, False), 'C': (False, True), 'D': (True, True)}
FUNDS = ('research','birth','access','emergency')
RATES = ((5,15,5),(15,30,10),(30,60,20),(60,None,30))

def tax_amount(gain, base):
    gain,base=Fraction(gain),Fraction(base)
    # Integer cents. Floor once at closing; exact marginal bands, even median of two.
    tax=Fraction(0)
    for lo,hi,rate in RATES:
        end=gain if hi is None else min(gain,base*hi/100)
        tax+=max(Fraction(0),end-base*lo/100)*rate/100
    return int(tax)

class FiscalWallet(Wallet):
    def __init__(self,n,arm='D',wealth=False,journal=None):
        self.funds={f:0 for f in FUNDS};self.tax_enabled,self.liquidity_enabled=ARMS[arm]
        self.arm=arm;self.journal=journal;self.income=[0]*n;self.costs=[0]*n;self.loss=[0]*n
        self.tax_paid=[0]*n;self.rewards=[0]*n;self.paid=[0]*n;self.period=0
        super().__init__(n,wealth);self.base=Fraction(median(self.energy));self._log('init',{'n':n,'arm':arm,'wealth':wealth})
    @property
    def total(self):return super().total+sum(self.funds.values())
    def check(self):
        super().check();assert self.minted==0 and all(type(x)==int and x>=0 for x in self.energy+self.escrow+[self.treasury]+list(self.funds.values()))
    def state(self):
        return {**super().state(),'funds':self.funds.copy(),'income':self.income.copy(),'costs':self.costs.copy(),'loss':self.loss.copy(),'tax_paid':self.tax_paid.copy(),'rewards':self.rewards.copy(),'paid':self.paid.copy(),'period':self.period,'median_base':[self.base.numerator,self.base.denominator]}
    def _log(self,kind,params):
        self.check()
        if self.journal is not None:self.journal(kind,params,self.state())
    def lock(self,p):
        super().lock(p);self._log('lock',{'parts':p})
    def settle(self,failed):
        parts=self.escrow.copy();result=super().settle(failed)
        if not failed:
            for i,x in enumerate(parts):self.costs[i]+=x;self.paid[i]+=x
        self._log('settle',{'failed':bool(failed)});return result
    def reward(self,merit,mode='clearing_adaptativo',emergency=False):
        assert mode=='clearing_adaptativo';assert len(merit)==len(self.energy) and all(type(x)==int and x>=0 for x in merit)
        # A/B: exact V2 base reward. C/D: bounded extra treasury release ONLY against merit.
        if not self.liquidity_enabled:
            p=super().reward(merit,mode)
        else:
            liquid=sum(self.energy)/self.total;gap=max(0.,.75-liquid)
            ceiling=sum(round(200*x/1000) for x in merit);factor=clip(1+2*(.75-liquid),.25,2)
            original=min(self.treasury,ceiling,round(.02*self.treasury*factor))
            extra=min(self.treasury-original,ceiling,round(.08*self.treasury*min(1.,gap/.25)),max(0,3*self.total//4-sum(self.energy)-original))
            p=split(original+extra,merit);self.treasury-=sum(p)
            for i,x in enumerate(p):self.energy[i]+=x
        # Fiscal funds pay for verified operational merit; never unconditional transfers.
        # Low-capital eligibility evaluated BEFORE fiscal bonus, relative to period-opening median.
        for name,eligible in [('research',merit),('access',[x if self.energy[i]<self.base else 0 for i,x in enumerate(merit)]),('emergency',[x if emergency and self.energy[i]<self.base else 0 for i,x in enumerate(merit)])]:
            ceiling=sum(round(200*x/1000) for x in eligible)
            amount=min(self.funds[name],ceiling)
            if amount:
                award=split(amount,eligible);self.funds[name]-=amount
                for i,x in enumerate(award):self.energy[i]+=x;p[i]+=x
        for i,x in enumerate(p):self.income[i]+=x;self.rewards[i]+=x
        self._log('reward',{'merit':merit,'mode':mode,'emergency':bool(emergency)});return p
    def births(self,k):
        assert k>0 and not any(self.escrow)
        each=min(2000,(self.treasury+self.funds['birth'])//k);amount=k*each
        funded=min(amount,self.funds['birth']);self.funds['birth']-=funded;self.treasury-=amount-funded
        self.energy.extend([each]*k);self.escrow.extend([0]*k)
        for field in (self.income,self.costs,self.loss,self.tax_paid,self.rewards,self.paid):field.extend([0]*k)
        self._log('births',{'k':k})
    def close_period(self):
        assert not any(self.escrow),'settle pending query before fiscal close'
        entries=[]
        for i,(r,c,l) in enumerate(zip(self.income,self.costs,self.loss)):
            net=r-c;gain=max(0,net-l);new_loss=max(0,l-net)
            due=tax_amount(gain,self.base) if self.tax_enabled else 0;charged=min(due,self.energy[i]);self.energy[i]-=charged;self.tax_paid[i]+=charged
            entries.append(dict(agent=i,rewards=r,costs=c,prior_loss=l,gain=gain,loss=new_loss,due=due,charged=charged,uncollected=due-charged));self.loss[i]=new_loss
        for f,v in zip(FUNDS,split(sum(e['charged'] for e in entries),[40,30,20,10])):self.funds[f]+=v
        self.period+=1;self.income=[0]*len(self.energy);self.costs=[0]*len(self.energy);old_base=self.base;self.base=Fraction(median(self.energy))
        self._log('close_period',{});return {'period':self.period,'median_base':[old_base.numerator,old_base.denominator],'entries':entries,'collected':sum(x['charged'] for x in entries),'funds':self.funds.copy()}

class FiscalMarket(Market):
    def __init__(self,n,arm='D',wealth=False,journal=None):
        super().__init__(n,'clearing_adaptativo',wealth);self.wallet=FiscalWallet(n,arm,wealth,journal)

def replay(events):
    """Replay wallet operations, reject changed values and illegal transitions."""
    w=None
    for e in events:
        kind,p,state=e['kind'],e['params'],e['state']
        if kind=='init':
            assert w is None;w=FiscalWallet(**p)
        elif kind=='lock':w.lock(p['parts'])
        elif kind=='settle':w.settle(p['failed'])
        elif kind=='reward':w.reward(**p)
        elif kind=='births':w.births(p['k'])
        elif kind=='close_period':w.close_period()
        else:raise ValueError(kind)
        assert w.state()==state,(kind,w.state(),state)
        assert sum(state['energy'])+sum(state['escrow'])+state['treasury']+sum(state['funds'].values())==w.initial
    assert w is not None;return w.state()
