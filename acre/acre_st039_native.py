"""SOPHIA R2 native ontology, typed binary transport and numerical research.
No eval, arbitrary Python, live orders, wallet keys or unrestricted RPC.
"""
from __future__ import annotations
import copy, hashlib, math, statistics, zlib, json
import msgpack
import numpy as np
from scipy.optimize import linprog
import acre_st039_finance_r2 as fin

VERSION=1
# Wire codes are stable; do not reuse old numbers. Not a FIPA-compliant implementation.
ACTS={'teach':1,'replicate':2,'challenge':3,'fact':4,'oracle':5,'technology':6,'principle':7,'ack':8,'request':9,'inform':10,'reject':11}
ACT_NAMES={v:k for k,v in ACTS.items()}
CONCEPTS=('quantity','price','return','drawdown','expected_shortfall','variance','covariance','margin','liquidation','funding','fee','slippage','liquidity','coverage','spot','short','put','delta','gamma','vega','strike','tenor','hypothesis','counterexample','evidence','procedure','uncertainty','cause','condition','comparison','test','replicate','invariant','document','time','risk','regime','constraint')
CAPABILITIES=('arithmetic','conditional_DSL','risk_statistics','linear_programming','backtest','ablation','sensitivity','stress_test','document_search','binary_communication','hypothesis_verification')
MAX_PACKET=32768
OPS=(*fin.BIN,*fin.LEGACY_UN,'if')
WIRE_OPS=(*OPS,*fin.EXTRA_UN)

def wire(obj):
    b=msgpack.packb(obj,use_bin_type=True,strict_types=False)
    if len(b)>MAX_PACKET:raise ValueError('oversize packet')
    return b+zlib.crc32(b).to_bytes(4,'big')

def unbind(packet):
    if not isinstance(packet,bytes) or not 5<=len(packet)<=MAX_PACKET+4:raise ValueError('packet size')
    b=packet[:-4]
    if zlib.crc32(b)!=int.from_bytes(packet[-4:],'big'):raise ValueError('CRC')
    obj=msgpack.unpackb(b,raw=False,strict_map_key=True,max_str_len=4096,max_bin_len=MAX_PACKET,max_array_len=1024,max_map_len=256,max_ext_len=0)
    if not isinstance(obj,list) or len(obj)<2 or obj[0]!=VERSION or type(obj[1]) is not int or obj[1] not in ACT_NAMES:raise ValueError('version/act')
    return obj

DAG_TAG=len(WIRE_OPS)+1

def ast_pack(x):
    if fin.modular.is_dag(x):
        fin.modular.analyze(x);return [DAG_TAG,x]
    if type(x) in (int,float):return x
    if isinstance(x,str):return [0,fin.FEATURES.index(x)]
    return [1+WIRE_OPS.index(x[0]),*[ast_pack(v) for v in x[1:]]]

def ast_unpack(x,depth=0):
    if depth>7:raise ValueError('AST depth')
    if type(x) in (float,int):return x
    if not isinstance(x,list) or not x or type(x[0]) is not int:raise ValueError('AST tag')
    if x[0]==0:
        if len(x)!=2 or type(x[1]) is not int or not 0<=x[1]<len(fin.FEATURES):raise ValueError('feature')
        return fin.FEATURES[x[1]]
    if x[0]==DAG_TAG:
        if len(x)!=2:raise ValueError('DAG wire arity')
        fin.modular.analyze(x[1]);return x[1]
    if not 1<=x[0]<=len(WIRE_OPS):raise ValueError('op')
    return [WIRE_OPS[x[0]-1],*[ast_unpack(v,depth+1) for v in x[1:]]]

def pack_policy(intent,ident,policy,include):
    p=fin.normalize(policy);h=bytes.fromhex(fin.digest(p)); fields=[[j,ast_pack(p[k])] for j,k in enumerate(fin.FIELDS) if fin.canonical(p[k])!=fin.canonical(fin.DEFAULT[k])] if include else None
    return wire([VERSION,ACTS[intent],ident,h,fields])

def unpack_policy(packet):
    obj=unbind(packet)
    if len(obj)!=5 or ACT_NAMES[obj[1]] not in ('teach','replicate','challenge') or not isinstance(obj[2],str) or len(obj[2])>64 or not isinstance(obj[3],bytes) or len(obj[3])!=32:raise ValueError('policy schema')
    _,act,i,h,fields=obj;p=None
    if fields is not None:
        if not isinstance(fields,list) or len(fields)>len(fin.FIELDS):raise ValueError('fields')
        p={}
        for row in fields:
            if not isinstance(row,list) or len(row)!=2 or type(row[0]) is not int or not 0<=row[0]<len(fin.FIELDS):raise ValueError('field id')
            k=fin.FIELDS[row[0]]
            if k in p:raise ValueError('duplicate field')
            p[k]=ast_unpack(row[1])
        p=fin.normalize(p)
        if fin.digest(p)!=h.hex():raise ValueError('content hash')
    return ACT_NAMES[act],i,h.hex(),p

def ack_packet(i,h):return wire([VERSION,ACTS['ack'],i,bytes.fromhex(h)])

def pack_fact(body):
    kind=body['type']
    if kind=='fact': payload=[body['pos'],body['observed'],body['terrain'],body['stock']]
    elif kind=='oracle': payload=[body['pos']]
    elif kind=='technology':payload=[body['tech'],body['recipe'],bool(body.get('demonstrated'))]
    elif kind=='principle':payload=[body['ref'],body['text']]
    else:raise ValueError('kind')
    return wire([VERSION,ACTS[kind],*payload])

def unpack_fact(packet):
    a=unbind(packet);kind=ACT_NAMES[a[1]]
    if kind=='fact' and len(a)==6:return {'type':kind,'pos':a[2],'observed':a[3],'terrain':a[4],'stock':a[5]}
    if kind=='oracle' and len(a)==3:return {'type':kind,'pos':a[2]}
    if kind=='technology' and len(a)==5:return {'type':kind,'tech':a[2],'recipe':a[3],'demonstrated':a[4]}
    if kind=='principle' and len(a)==4:return {'type':kind,'ref':a[2],'text':a[3]}
    raise ValueError('fact schema')

def corrupt(packet):
    return bytes([packet[0]^1])+packet[1:]

def statistics_report(rows):
    # Path-level expected shortfall (worst ceil(5%)), not daily ES of base score.
    a=np.asarray([r['return'] for r in rows],dtype=float)
    b=np.asarray([r['drawdown'] for r in rows],dtype=float)
    if not len(a) or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('risk sample')
    n=max(1,math.ceil(.05*len(a)))
    return {'n':len(a),'mean':float(a.mean()),'sd':float(a.std(ddof=1)) if len(a)>1 else 0.,'terminal_es95':float(-np.sort(a)[:n].mean()),'worst_return':float(a.min()),'mean_dd':float(b.mean()),'worst_dd':float(b.max()),'return_dd_cov':float(np.cov(a,b,ddof=1)[0,1]) if len(a)>1 else 0.,'liquidations':sum(r['liquidations'] for r in rows)}

def hedge_lp(paths,leverage=2.,reserve=.2,min_retained=.8):
    """Minimax terminal-loss linear approximation, before fees/funding; *proposal*, not a backtest.
    Variables q short fraction of initial BTC, c sale fraction, t worst loss (normalized).
    Constraints include retained >= .8 BTC fraction and conservative initial collateral budget.
    """
    lev=float(leverage); reserve=float(reserve)
    if not 1<=lev<=3 or not 0<=reserve<=.8 or not 0<=min_retained<=1:raise ValueError('constraint')
    # 80% initial BTC / 20% initial cash. No future path given to agent at decision time;
    # this is offline optimization using observed DEVELOPMENT scenarios only.
    rr=[float(p[-1].close/p[0].open-1) for p in paths]
    A=[]; rhs=[]
    for r in rr:
        # loss=-.8*(1-q-c)*r <= t -> .8*r*q+.8*r*c-t <= .8*r
        A.append([.8*r,.8*r,-1.]);rhs.append(.8*r)
    A.extend([[1.,1.,0.],[.8/lev,-.8*(1-reserve),0.]])
    rhs.extend([1.,.2*(1-reserve)])
    result=linprog([.003,.006,1.],A_ub=A,b_ub=rhs,bounds=[(0,1),(0,1-min_retained),(None,None)],method='highs')
    if not result.success:raise RuntimeError('LP failed: '+str(result.status))
    q,c,t=map(float,result.x)
    if max(np.asarray(A)@result.x-np.asarray(rhs))>1e-7:raise RuntimeError('LP feasibility')
    return {'short':q,'sale':c,'worst_terminal_loss_proxy':t,'leverage':lev,'reserve':reserve,'n':len(rr),'status':'optimal_in_linear_approximation'}

def greeks(s,k,days,iv):
    if min(s,k,days,iv)<=0:raise ValueError('positive inputs')
    t=days/365.;d1=(math.log(s/k)+iv*iv*t/2)/(iv*math.sqrt(t));phi=math.exp(-d1*d1/2)/math.sqrt(2*math.pi);cdf=(1+math.erf(d1/math.sqrt(2)))/2
    return {'price':fin.put_price(s,k,days,iv),'delta':cdf-1,'gamma':phi/(s*iv*math.sqrt(t)),'vega_per_1_vol_point':s*phi*math.sqrt(t)/100,'assumption':'Black-Scholes European put, zero rate; not observed option prices'}
