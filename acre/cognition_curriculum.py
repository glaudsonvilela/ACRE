"""Locally generated, exact numerical tasks; no external answers or future market data."""
import numpy as np
import metis_science as legacy
DIM=160
# Inputs normalized in [0,1]; physical arguments are defined explicitly.
# Targets normalized by the declared scale. Analytic solvers are strong references.
TASKS=(
 ('det3','math','determinante 3x3; elementos 2u-1',6),
 ('matrix_trace_square','math','tr(A²), matriz 2x2, elementos 2u-1',4),
 ('newton_step','math','uma iteração Newton para x²=a, x=.1+u1, a=.1+u0',7),
 ('logistic','math','sigmoid(12u0-6)',1),
 ('eigen_max','math','maior autovalor de [[u0,u1],[u1,u2]]',2),
 ('weighted_mean','stats','média de u0,u1,u2 com pesos u3,u4,u5',1),
 ('posterior_two_tests','stats','P(H|++) com prior u0, sensibilidades u1,u2, falsos positivos u3,u4; independência condicional',1),
 ('entropy_binary','stats','entropia Bernoulli(u0) em bits',1),
 ('kl_bernoulli','stats','KL Bernoulli(u0)||Bernoulli(u1), nats',6),
 ('ols_slope','stats','inclinação OLS para x=(0,1,2), y=(u0,u1,u2)',1),
 ('net_strategy_pnl','finance','capital=10000u0; retorno=2u1-1; custo=0.03u2; PnL líquido',10000),
 ('two_period_drawdown','finance','equity=(1,1+u0-.5,(1+u0-.5)*(1+u1-.5)); drawdown máximo',1),
 ('portfolio_vol','finance','pesos u0 e 1-u0; desvios u1,u2; correlação 2u3-1',1),
 ('discounted_cashflows','finance','FC=(u0,u1,u2), taxa .01+.2u3, períodos 1,2,3',3),
 ('kelly_binary','finance','p=u0, odds líquidas=.1+3u1; Kelly limitado [0,1]',1),
 ('amm_output','defi','x=.1+u0,y=.1+u1,dx=.5u2,fee=.01u3; saída y',1.1),
 ('amm_price_impact','defi','x=.1+u0,dx=.5u1; impacto médio relativo sem taxa',1),
 ('lp_value_relative','defi','razão preço r=.05+5u0, LP/HODL sem taxas',1),
 ('liquidation_health','defi','colateral=1000u0, dívida=50+950u1, limiar=.5+.4u2; health factor',18),
 ('binary_search_upper','computing','n=1+floor(4095u0); ceil(log2(n+1))',13),
 ('merge_cost','computing','n=1+floor(1023u0); n*ceil(log2(n))',10240),
 ('birthday_collision','computing','n=1+floor(63u0); aproximação Poisson colisão em 256 caixas',1),
 ('harmonic_speedup','computing','fração paralela u0; p=1+floor(15u1); Amdahl',16),
 ('difference_in_differences','science','(u1-u0)-(u3-u2)',2),
)

def vals(u):
    a,b,c,d,e,f,g,h,i=np.moveaxis(u,-1,0); eps=1e-12
    aa=2*u-1
    n=1+np.floor(4095*a);m=1+np.floor(1023*a);k=1+np.floor(63*a);p=1+np.floor(15*b)
    z1=.5+a;z2=z1*(.5+b);dd=np.maximum.reduce([np.zeros_like(a),1-z1,1-z2,1-z2/z1]);
    prior=a*b*c;other=(1-a)*d*e
    return np.stack([np.linalg.det(aa.reshape(-1,3,3)),(2*a-1)**2+(2*d-1)**2+2*(2*b-1)*(2*c-1),
        .5*((.1+b)+(.1+a)/(.1+b)),1/(1+np.exp(-(12*a-6))),.5*(a+c+np.sqrt((a-c)**2+4*b*b)),
        (a*d+b*e+c*f)/np.maximum(eps,d+e+f),prior/np.maximum(eps,prior+other),
        -a*np.log2(np.maximum(a,eps))-(1-a)*np.log2(np.maximum(1-a,eps)),
        a*np.log(np.maximum(a,eps)/np.maximum(b,eps))+(1-a)*np.log(np.maximum(1-a,eps)/np.maximum(1-b,eps)),(c-a)/2,
        10000*a*(2*b-1-.03*c),dd,np.sqrt(np.maximum(0,a*a*b*b+(1-a)**2*c*c+2*a*(1-a)*b*c*(2*d-1))),
        a/(1.01+.2*d)+b/(1.01+.2*d)**2+c/(1.01+.2*d)**3,np.clip(a-(1-a)/(.1+3*b),0,1),
        (.1+b)*(.5*c*(1-.01*d))/(.1+a+.5*c*(1-.01*d)),.5*b/(.1+a+.5*b),2*np.sqrt(.05+5*a)/(1+.05+5*a),1000*a*(.5+.4*c)/(50+950*b),
        np.ceil(np.log2(n+1)),m*np.ceil(np.log2(m)),1-np.exp(-k*(k-1)/512),1/(1-a+a/p),(b-a)-(d-c)],axis=1)

def advanced(n,seed,shift=False):
    r=np.random.default_rng(seed); ids=np.arange(n)%len(TASKS);r.shuffle(ids)
    u=r.uniform(.03,.97,(n,9)) if not shift else r.uniform(.001,.029,(n,9)) + r.integers(0,2,(n,9))*.97
    x=np.zeros((n,DIM),np.float32);x[np.arange(n),96+ids]=1;x[:,120:129]=u
    y=vals(u)[np.arange(n),ids]/np.array([t[3] for t in TASKS])[ids]
    return x,y.astype(np.float32),ids

def pad(x):
    return np.pad(x,((0,0),(0,DIM-legacy.DIM))).astype(np.float32)

def question_features(counts,cost):
    counts=np.array(counts,dtype=float);assert 1<=len(counts)<=8 and counts.sum()>0
    p=np.sort(counts/counts.sum())[::-1];x=np.zeros(DIM,np.float32);x[129]=1;x[130:130+len(p)]=p;x[138]=cost;x[139]=min(1,counts.sum()/64)
    return x

def question_gain(counts):
    p=np.array(counts,float);p=p[p>0]/p.sum();return float(-np.sum(p*np.log2(p)))

def questions(n,seed):
    r=np.random.default_rng(seed);xs=[];ys=[]
    for _ in range(n):
        h=int(r.integers(2,65));k=int(r.integers(1,min(8,h)+1));c=r.multinomial(h,r.dirichlet(np.ones(k)));cost=float(r.uniform(.01,.6));ig=question_gain(c)
        xs.append(question_features(c,cost));ys.append([ig/3,ig/3-cost])
    return np.array(xs,np.float32),np.array(ys,np.float32)

def task_request(name,u):
    ids={t[0]:i for i,t in enumerate(TASKS)}
    if name not in ids or not isinstance(u,list) or len(u)!=9 or any(type(v) not in (int,float) or not np.isfinite(v) or not 0<=v<=1 for v in u):raise ValueError('tarefa/argumentos inválidos')
    i=ids[name];x=np.zeros(DIM,np.float32);x[96+i]=1;x[120:129]=u
    return x,float(TASKS[i][3])
