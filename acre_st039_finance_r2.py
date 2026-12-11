"""SOPHIA R2: bounded financial research laboratory. Explicit historical or synthetic paths.
No exchange, order placement, wallet, external market data or arbitrary code execution.
"""
from __future__ import annotations
import hashlib, json, math, random, statistics as st
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
import r109_modular as modular

START=100_000.; BTC=1.; EPS=1e-9
FEATURES=('price_ratio','trend','momentum20','ma50','vol','funding','basis','sentiment','drawdown','cash_ratio','margin_ratio','coverage','spot_ratio','monthly','day','stress','memory','cash_btc','margin_headroom','put_coverage','iv_proxy','short_blocked','released_cash_btc')
BIN=('add','sub','mul','div','min','max','gt','lt','and','or')
LEGACY_UN=('abs','neg','not')
EXTRA_UN=('sin','cos','tanh','log1p_abs','sqrt_abs','exp_safe')
UN=LEGACY_UN+EXTRA_UN
FIELDS=('short','sale','put','leverage','reserve','strike','tenor','exit_multiple','defense','trade','memory')
DEFAULT={'short':0,'sale':0,'put':0,'leverage':2,'reserve':.2,'strike':.9,'tenor':90,'exit_multiple':6,'defense':.95,'trade':1,'memory':0}
BOUNDS={'short':(0,1),'sale':(-.25,1),'put':(0,1),'leverage':(1,3),'reserve':(0,.8),'strike':(.65,1.10),'tenor':(30,180),'exit_multiple':(1.5,12),'defense':(.80,.99),'trade':(0,1),'memory':(-2,2)}

def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def clip(x,lo,hi):
    if not math.isfinite(x) or not math.isfinite(lo) or not math.isfinite(hi) or lo>hi:raise ValueError("nonfinite value or invalid bounds")
    return min(hi,max(lo,x))
def require(x,msg):
    if not x:raise ValueError(msg)

def check_expr(x,depth=0):
    if modular.is_dag(x):return modular.analyze(x)['nodes']
    require(depth<=7,'expressão profunda')
    if type(x) in (int,float):require(math.isfinite(x) and abs(x)<=200,'constante');return 1
    if isinstance(x,str):require(x in FEATURES,'variável desconhecida');return 1
    require(isinstance(x,list) and len(x)>=2 and isinstance(x[0],str),'AST')
    op=x[0];require((op in BIN and len(x)==3) or (op in UN and len(x)==2) or (op=='if' and len(x)==4),'operador/aridade')
    n=1+sum(check_expr(y,depth+1) for y in x[1:]);require(n<=63,'AST grande');return n

def normalize(p):
    require(isinstance(p,dict) and not set(p)-set(FIELDS),'campos da política')
    q=deepcopy(DEFAULT);q.update(deepcopy(p))
    extended=False;cost=0;size=0
    for k,v in q.items():
        if modular.contains(v):
            extended=True;q[k]=v if modular.is_dag(v) else modular.lower(v)
            info=modular.analyze(q[k]);require(k=='memory' or not info['state'],'DAG_STATE_FIELD');cost+=info['cost'];size+=info['nodes']
        else:size+=check_expr(v)
    require(size<=(1024 if extended else 320),'programa grande');require(cost<=16384,'DAG_POLICY_COST');require(not extended or len(canonical(q).encode())<=16000,'DAG_POLICY_WIRE_BUDGET')
    return q

# Compile to pure closures, not Python eval/exec. Lazy conditional.
def compile_expr(x):
    if modular.is_dag(x):return modular.compile_dag(x)
    if type(x) in (int,float):return lambda f,v=float(x):v
    if isinstance(x,str):return lambda f,k=x:f[k]
    op=x[0];a=compile_expr(x[1]);b=compile_expr(x[2]) if len(x)>2 else None
    if op=='if':
        c=compile_expr(x[3]);return lambda f:b(f) if a(f)>.5 else c(f)
    if op in LEGACY_UN:return lambda f: abs(a(f)) if op=='abs' else -a(f) if op=='neg' else float(a(f)<=.5)
    if op in EXTRA_UN:
        def unary(f):
            u=a(f)
            require(math.isfinite(u),'nonfinite unary input')
            if op=='sin':z=math.sin(u)
            elif op=='cos':z=math.cos(u)
            elif op=='tanh':z=math.tanh(u)
            elif op=='log1p_abs':z=math.log1p(abs(u))
            elif op=='sqrt_abs':z=math.sqrt(abs(u))
            else:z=math.exp(clip(u,-20.,math.log(1000.)))
            return clip(z,-1000.,1000.)
        return unary
    def fn(f):
        u,v=a(f),b(f)
        if op=='add':z=u+v
        elif op=='sub':z=u-v
        elif op=='mul':z=u*v
        elif op=='div':z=u/v if abs(v)>1e-8 else 0.
        elif op=='min':z=min(u,v)
        elif op=='max':z=max(u,v)
        elif op=='gt':z=float(u>v)
        elif op=='lt':z=float(u<v)
        elif op=='and':z=float(u>.5 and v>.5)
        elif op=='or':z=float(u>.5 or v>.5)
        else:raise ValueError('op')
        return clip(z,-1000,1000)
    return fn

@lru_cache(maxsize=4096)
def compile_policy(wire):
    p=normalize(json.loads(wire));return {k:compile_expr(v) for k,v in p.items()}

def eval_policy(comp,f):return {k:clip(fn(f),*BOUNDS[k]) for k,fn in comp.items()}

def baseline_policies():
    trend=['lt','trend',0];m=['add',['gt','ma50',0],['gt','momentum20',0]]
    # trend feature is last completed monthly close divided by 10-month mean minus one.
    return {'hold_80_20':normalize({}), 'hold_100_proxy':normalize({'sale':-.25,'trade':0}), 'short_permanent':normalize({'short':.5,'leverage':3}),
      'trend_2x':normalize({'short':['if',trend,.5,0],'trade':'monthly','leverage':2}),
      'trend_3x':normalize({'short':['if',trend,.5,0],'trade':'monthly','leverage':3}),
      'trend_momentum':normalize({'short':['if',trend,['mul',.25,['sub',2,m]],0],'leverage':3}),
      'sale_trend':normalize({'sale':['if',trend,.5,0],'trade':'monthly'}),
      'put_proxy':normalize({'put':.5,'strike':.9,'tenor':90,'trade':'monthly','exit_multiple':6}),
      'fear_greed_proxy':normalize({'short':['if',['gt','sentiment',.8],.5,['if',['lt','sentiment',.6],0,'memory']],'memory':['if',['gt','sentiment',.8],.5,['if',['lt','sentiment',.6],0,'memory']]}),
      'stretched_proxy':normalize({'short':['if',['gt','price_ratio',1.5],.5,['if',['lt','price_ratio',1.2],0,'memory']],'memory':['if',['gt','price_ratio',1.5],.5,['if',['lt','price_ratio',1.2],0,'memory']],'trade':'monthly'})}

BASELINES=baseline_policies()
# Random grammar creates executable alternatives, including new condition structure and memory.
ATOMS=(0,.1,.25,.5,.75,1,2,3,.05,-.05,.2,.8,.95,30,60,90,120,*FEATURES)
def expr(r,depth=2,legacy_only=False):
    if depth<=0 or r.random()<.42:return r.choice(ATOMS)
    op=r.choice((*BIN,*(LEGACY_UN if legacy_only else UN),'if','if'))
    return [op,*[expr(r,depth-1,legacy_only) for _ in range(3 if op=='if' else 1 if op in UN else 2)]]

def mutate_expr(x,r,legacy_only=False):
    if isinstance(x,list) and r.random()<.60:
        y=deepcopy(x);i=r.randrange(1,len(y));y[i]=mutate_expr(y[i],r,legacy_only);return y
    if type(x) in (float,int) and r.random()<.45:return round(clip(x+r.gauss(0,max(.04,abs(x)*.22)),-200,200),4)
    if r.random()<.40:return ['if',['gt',r.choice(FEATURES),r.choice((0,.05,.2,.5))],deepcopy(x),expr(r,1,legacy_only)]
    return expr(r,r.randint(1,3),legacy_only)

def invent(parent,r,other=None,legacy_only=False):
    # An optional new stateful operation, without altering legacy neural vocabularies.
    if not legacy_only and r.random()<.05:
        from r109_science import experimental_memory,experimental_vector
        try:return (experimental_memory if r.random()<.5 else experimental_vector)(parent,r)
        except ValueError:pass
    for _ in range(16):
        p=deepcopy(parent);keys=list(FIELDS);r.shuffle(keys)
        for k in keys[:r.randint(1,3)]:
            if other is not None and r.random()<.65:
                p[k]=deepcopy(other[k]) if r.random()<.5 else ['if',['gt',r.choice(FEATURES),0],deepcopy(parent[k]),deepcopy(other[k])]
            else:p[k]=mutate_expr(p[k],r,legacy_only)
        try:
            p=normalize(p)
            if p!=parent:return p
        except ValueError:pass
    return normalize(dict(parent,short=r.random()))

@dataclass(frozen=True)
class Day:
    open:float; high:float; low:float; close:float; mark_open:float; mark_high:float; mark_close:float; funding:float; iv:float; fee:float; slip:float; f:dict; conservative:bool=False

# Finite synthetic scenario families. Parameters are public for exploration; seeds/holdout not fed to agents.
REGIMES=('bear','bull','sideways','whipsaw','rally_crash','crash_rebound','funding_squeeze','gap')
def scenario(seed,kind,days=240,shock=1.,cost=1.):
    require(kind in REGIMES and 1<=days<=800 and .3<=shock<=3 and .5<=cost<=5,'scenario')
    rng=random.Random(seed);closes=[];months=[];s=80000.;rets=[];out=[];prior_funding=0.
    # 300-day warm-up, 30-day synthetic months; no historical prices.
    for d in range(-300,days):
        if d<0:drift=.00025;vol=.018
        else:
            z=d/max(days,1);drift={'bear':-.003,'bull':.004,'sideways':0,'whipsaw':.004*math.sin(z*20),'rally_crash':.009 if z<.32 else -.009 if z<.66 else .001,'crash_rebound':-.009 if z<.3 else .006,'funding_squeeze':.0025 if z<.5 else -.005,'gap':.0008}[kind];vol=.026 if kind in ('whipsaw','gap','rally_crash') else .017
        ret=rng.gauss(drift,vol*shock);gap=rng.gauss(0,vol*.22)
        if d>=0 and kind=='gap' and d in (days//4,days//2):gap+=(.38 if d==days//4 else -.37)*shock
        op=s*math.exp(clip(gap,-1.5,1.5));c=op*math.exp(clip(ret-gap,-.8,.8));hi=max(op,c)*math.exp(abs(rng.gauss(0,vol*.6))*shock);lo=min(op,c)*math.exp(-abs(rng.gauss(0,vol*.6))*shock)
        if d>=0:
            hist=closes;monthly=float(d%30==0);ma=sum(hist[-50:])/50;mom=s/hist[-21]-1;std=st.pstdev(rets[-20:]);mavg=sum(months[-10:])/10;prior_month=months[-1];trend=prior_month/mavg-1
            basis=clip(rng.gauss(0,.0018)*shock,-.04,.04);fund=clip(.00015+drift*.075+rng.gauss(0,.0003)*shock+(-.0018 if kind=='funding_squeeze' and d<days//2 else 0),-.01,.01)
            iv=clip(std*math.sqrt(365)+.20,.25,1.8);f={'price_ratio':prior_month/mavg,'trend':trend,'momentum20':mom,'ma50':s/ma-1,'vol':std*math.sqrt(365),'funding':prior_funding,'basis':basis,'sentiment':clip(.5+2*mom,0,1),'monthly':monthly,'day':d/max(1,days-1),'stress':float(std>.035)}
            # Last settled funding is observable; actual current funding applied after the decision.
            out.append(Day(op,hi,lo,c,op*(1+basis),hi*(1+basis),c*(1+basis),fund,iv,.0005*cost,.0002*cost,f));prior_funding=fund
        closes.append(c);rets.append(math.log(c/s));s=c
        if (d+1)%30==0:months.append(c)
    # normalize first open to 80k; scale all price quantities, not indicators
    ratio=80000/out[0].open
    return tuple(Day(x.open*ratio,x.high*ratio,x.low*ratio,x.close*ratio,x.mark_open*ratio,x.mark_high*ratio,x.mark_close*ratio,x.funding,x.iv,x.fee,x.slip,x.f) for x in out)

def put_price(s,k,days,iv):
    if days<=0:return max(k-s,0.)
    t=days/365;v=iv*math.sqrt(t);d1=(math.log(s/k)+.5*v*v)/v;d2=d1-v
    n=lambda z:.5*(1+math.erf(z/math.sqrt(2)))
    return max(k*n(-d2)-s*n(-d1),0.)

class Book:
    """USD cash, spot units, isolated linear short collateral, purchased synthetic puts."""
    def __init__(self):
        self.cash=20000.;self.spot=1.;self.q=0.;self.entry=0.;self.margin=0.;self.lev=0.;self.pq=0.;self.strike=0.;self.expiry=0;self.premium=0.;self.costs=0.;self.funding=0.;self.liquidations=0;self.defenses=0;self.turnover=0.;self.blocked=False;self.short_days=0;self.coverage=0.;self.put_coverage=0.;self.trades=0;self.liquidation_collateral=0.;self.put_requested_strike=None;self.put_requested_tenor=None;self.put_rolls=0;self.put_premiums_paid=0.;self.put_proceeds=0.
    def value(self,s,m,iv,t):return self.cash+self.spot*s+self.margin+self.q*(self.entry-m)+self.pq*put_price(s,self.strike,self.expiry-t,iv) if self.pq else self.cash+self.spot*s+self.margin+self.q*(self.entry-m)
    def close_short(self,m,fee,slip,forced=False):
        if self.q<=EPS:return
        q=self.q;cost=q*m*(fee+slip);net=self.margin+q*(self.entry-m)-cost
        # Model limited to posted isolated collateral. Gap loss beyond collateral is truncated;
        # not a claim about actual venue deficit/insurance rules.
        if net<0:self.liquidations+=1;self.liquidation_collateral+=self.margin;cost=min(cost,max(0.,self.margin+q*(self.entry-m)));net=0.;forced=True
        self.cash+=net;self.costs+=cost;self.turnover+=q*m;self.trades+=1;self.q=self.margin=self.entry=self.lev=0.
        if forced:self.blocked=True
    def liquidate(self,m,fee,slip):
        if not self.q:return
        self.liquidations+=1;self.liquidation_collateral+=self.margin;self.turnover+=self.q*m;self.trades+=1;self.q=self.margin=self.entry=self.lev=0.;self.blocked=True
    def check_short(self,x,m,defense):
        if self.q<=EPS:return
        liq=(self.entry+self.margin/self.q)/(1+.005);trigger=max(0.,defense*liq)
        if m>=liq:self.liquidate(m,x.fee,x.slip)
        elif m>=trigger:self.defenses+=1;self.close_short(m,x.fee,x.slip,True)
    def close_put(self,s,iv,t,fee):
        if not self.pq:return
        v=self.pq*put_price(s,self.strike,self.expiry-t,iv);cost=v*fee;self.cash+=v-cost;self.costs+=cost;self.turnover+=v;self.trades+=1;self.put_proceeds+=v;self.pq=0.
    def trade_spot(self,target,x):
        # Spot order cost uses same fee/slip proxy in synthetic model.
        change=target-self.spot;c=x.fee+x.slip
        if change>0:change=min(change,max(0.,self.cash)/(x.open*(1+c)))
        if abs(change)<1e-7:return
        fee=abs(change)*x.open*c;self.cash-=change*x.open+fee;self.spot+=change;self.costs+=fee;self.turnover+=abs(change)*x.open;self.trades+=1
    def trade_short(self,target,lev,reserve,x):
        target=min(target,self.spot)
        if target<=EPS:self.blocked=False
        if self.blocked:return
        if abs(target-self.q)<.005 and (not self.q or abs(lev-self.lev)<.01):return
        self.close_short(x.mark_open,x.fee,x.slip)
        if self.blocked or target<=EPS:return
        unit=x.mark_open*(1/lev+x.fee+x.slip);q=min(target,max(0.,self.cash*(1-reserve))/unit)
        if q<.005:return
        self.q=q;self.entry=x.mark_open;self.lev=lev;self.margin=q*self.entry/lev;fee=q*self.entry*(x.fee+x.slip);self.cash-=self.margin+fee;self.costs+=fee;self.turnover+=q*self.entry;self.trades+=1
    def trade_put(self,target,strike,tenor,t,x):
        target=min(target,self.spot)
        require(math.isfinite(target) and math.isfinite(strike) and math.isfinite(tenor),'put terms')
        # Compare requested contractual terms, not current moneyness or remaining days.
        # A constant 90%/90-day instruction does not roll just because spot or time changes.
        changed=bool(self.pq and (self.put_requested_strike is None or
            abs(strike-self.put_requested_strike)>=.005 or tenor!=self.put_requested_tenor))
        if self.pq and abs(target-self.pq)<.005 and not changed:return
        if target<.005:
            self.close_put(x.open,x.iv,t,x.fee+x.slip);return
        k=x.open*strike;v=put_price(x.open,k,tenor,x.iv);unit=v*(1+x.fee+x.slip)
        if unit<EPS:return
        # Don't discard existing protection if the replacement cannot be bought.
        old_value=self.pq*put_price(x.open,self.strike,self.expiry-t,x.iv) if self.pq else 0.
        available=self.cash+old_value*(1-x.fee-x.slip)
        q=min(target,max(0.,available)/unit)
        if q<.005:return
        was_open=bool(self.pq)
        self.close_put(x.open,x.iv,t,x.fee+x.slip)
        q=min(q,max(0.,self.cash)/unit)
        if q<.005:return
        self.pq=q;self.strike=k;self.expiry=t+tenor;self.premium=v
        self.put_requested_strike=strike;self.put_requested_tenor=tenor
        self.cash-=q*unit;self.costs+=q*v*(x.fee+x.slip);self.turnover+=q*v;self.trades+=1
        self.put_premiums_paid+=q*v;self.put_rolls+=int(was_open)


def simulate(policy,path,curve=False,observer=None):
    comp=compile_policy(canonical(normalize(policy)));b=Book();prev=peak=START;dd=0.;returns=[];trace=[];mem=0.;last=DEFAULT.copy();exposure=[];spot_min=1.;upside_btc=upside_portfolio=0.;put_days=0;state={k:0. for k in modular.SLOTS}
    for t,x in enumerate(path):
        b.check_short(x,x.mark_open,last['defense'])
        if b.pq and (t>=b.expiry or put_price(x.open,b.strike,b.expiry-t,x.iv)>=b.premium*last['exit_multiple']):b.close_put(x.open,x.iv,t,x.fee+x.slip)
        e=b.value(x.open,x.mark_open,x.iv,t);f=dict(x.f,drawdown=clip(1-e/max(peak,EPS),0,2),cash_ratio=b.cash/max(e,1),margin_ratio=b.margin/max(e,1),coverage=b.q,spot_ratio=b.spot,memory=mem)
        # Observable at decision time; no current close/high/future funding in the policy.
        released=max(0.,b.margin+b.q*(b.entry-x.mark_open)-b.q*x.mark_open*(x.fee+x.slip))
        liq=(b.entry+b.margin/b.q)/(1+.005) if b.q>EPS else 0.
        f.update(cash_btc=max(0.,b.cash)/max(x.mark_open,EPS),released_cash_btc=max(0.,b.cash+released)/max(x.mark_open,EPS),margin_headroom=max(0.,liq/max(x.mark_open,EPS)-1) if b.q>EPS else 1.,put_coverage=b.pq,iv_proxy=x.iv,short_blocked=float(b.blocked))
        f.update(state);p=eval_policy(comp,f);mem=p['memory']
        if observer is not None:observer.decision(t,f,p,comp)
        if isinstance(comp['memory'],modular.Compiled) and comp['memory'].state:
            _,updates=comp['memory'].evaluate(f,include_state=True);state.update(updates)
        if p['trade']>.5 or t==0:
            last=p;desired_spot=1-p['sale']
            # Close protection before selling the backing BTC; no naked short.
            if b.q>desired_spot+EPS:b.close_short(x.mark_open,x.fee,x.slip)
            if b.pq>desired_spot+EPS:b.close_put(x.open,x.iv,t,x.fee+x.slip)
            b.trade_spot(desired_spot,x);b.trade_short(p['short'],p['leverage'],p['reserve'],x);b.trade_put(p['put'],p['strike'],round(p['tenor']),t,x)
        # Synthetic intraday continuous high after open. Defense executes at threshold
        # unless open already gapped above liquidation. Explicit funding at close if open.
        if b.q:
            liq=(b.entry+b.margin/b.q)/(1+.005);trigger=last['defense']*liq
            if x.mark_high>=trigger:
                b.check_short(x,x.mark_high if x.conservative else max(x.mark_open,trigger),last['defense'])
        if b.q:
            pay=b.q*x.mark_close*x.funding;b.margin+=pay;b.funding+=pay
            b.check_short(x,x.mark_close,last['defense'])
        put_days+=int(b.pq>EPS)
        if t==len(path)-1:
            # All derivatives closed at terminal mark, spot stays marked.
            b.close_short(x.mark_close,x.fee,x.slip);b.close_put(x.close,x.iv,t+1,x.fee+x.slip)
        spot_min=min(spot_min,b.spot);val=b.value(x.close,x.mark_close,x.iv,t+1);require(math.isfinite(val) and b.cash>=-1e-5 and b.spot>=-1e-8 and b.q<=b.spot+1e-7 and b.pq<=b.spot+1e-7,'contabilidade inválida')
        prior_btc=path[t-1].close if t else path[0].open
        if x.close>prior_btc:upside_btc+=x.close-prior_btc;upside_portfolio+=val-prev
        peak=max(peak,val);dd=max(dd,(peak-val)/peak);returns.append(val/max(prev,EPS)-1);prev=val;b.coverage+=b.q;b.put_coverage+=b.pq;b.short_days+=int(b.q>EPS)
        if t%15==0 or t==len(path)-1:exposure.extend((round(b.spot,2),round(b.q,2),round(b.pq,2)))
        if observer is not None:observer.outcome(t,b,val)
        if curve:trace.append(round(val,4))
    n=max(1,math.ceil(.05*len(returns)));es=-sum(sorted(returns)[:n])/n
    return {'return':prev/START-1,'drawdown':dd,'es95_daily':es,'liquidations':b.liquidations,'defenses':b.defenses,'costs':b.costs,'put_premiums_paid':b.put_premiums_paid,'put_proceeds':b.put_proceeds,'put_rolls':b.put_rolls,'liquidation_collateral':b.liquidation_collateral,'funding':b.funding,'turnover':b.turnover,'spot_final':b.spot,'spot_min':spot_min,'short_mean':b.coverage/len(path),'put_mean':b.put_coverage/len(path),'trades':b.trades,'upside_btc_usd':upside_btc,'upside_portfolio_usd':upside_portfolio,'put_proxy_days':put_days,'behavior':exposure,**({'curve':trace} if curve else {})}

def aggregate(rows):
    n=len(rows);require(n>0,'sem cenários')
    avg=lambda k:sum(r[k] for r in rows)/n
    # One predeclared scalar for local selection, not universal financial advice.
    quality=avg('return')-1.25*avg('drawdown')-2*avg('es95_daily')-.08*avg('liquidations')-.05*max(0,1-avg('spot_final'))
    return {'return_mean':avg('return'),'drawdown_mean':avg('drawdown'),'drawdown_worst':max(r['drawdown'] for r in rows),'return_worst':min(r['return'] for r in rows),'es95_daily_mean':avg('es95_daily'),'liquidations':sum(r['liquidations'] for r in rows),'defenses':sum(r['defenses'] for r in rows),'costs_mean':avg('costs'),'put_premiums_mean':sum(r.get('put_premiums_paid',0.) for r in rows)/n,'put_proceeds_mean':sum(r.get('put_proceeds',0.) for r in rows)/n,'put_rolls':sum(r.get('put_rolls',0) for r in rows),'funding_mean':avg('funding'),'coverage_mean':avg('short_mean'),'put_mean':avg('put_mean'),'spot_final_mean':avg('spot_final'),'spot_min':min(r['spot_min'] for r in rows),'spot_final_min':min(r['spot_final'] for r in rows),'quality':quality,'upside_capture':sum(r.get('upside_portfolio_usd',0.) for r in rows)/max(EPS,sum(r.get('upside_btc_usd',0.) for r in rows)),'put_proxy_days':sum(r.get('put_proxy_days',0) for r in rows),'n':n,'signature':digest([r['behavior'] for r in rows])[:20]}

def evaluate(p,paths):return aggregate([simulate(p,path) for path in paths])

def dominates(a,b):
    ka=(a['return_mean'],-a['drawdown_worst'],-a['liquidations'],a['spot_final_mean'],-a['costs_mean'],-a.get('es95_daily_mean',0.),a.get('upside_capture',0.));kb=(b['return_mean'],-b['drawdown_worst'],-b['liquidations'],b['spot_final_mean'],-b['costs_mean'],-b.get('es95_daily_mean',0.),b.get('upside_capture',0.));return all(x>=y-1e-9 for x,y in zip(ka,kb)) and any(x>y+1e-9 for x,y in zip(ka,kb))
