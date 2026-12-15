"""Conta a partir do instante de disponibilidade. A leitura intradiária usa o livro do próprio mercado."""
import math
from collections import defaultdict,Counter
from decimal import Decimal as D
from tecnica116 import PERIODOS,signals,put,FUND
from fontes116 import REF,validate
from r111_paper import PRODUCTS,features,need,digest
class Frames:
    def __init__(self,base,context=()):
        self.base=base;self.snapshot={};self.chart={};self.at=-1;self.closed={};self.buf={};self.cache={}
        self.sources=[];self.add(context,0);self.facts={};self.times={};self.latest={}
    def __len__(self):return len(self.base)
    def __getitem__(self,i):return self.base[i]
    def add(self,context,k):
        for row in context:self.sources.append([k,validate(row)])
    def known(self,k):
        stamp=self.base[k]['available']
        return [[slot,row] for slot,row in self.sources if slot<=k and row['disponivel_ms']<=stamp]
    def bars(self,k):
        for i in range(self.at+1,k+1):
            f=self.base[i];t=f['available']
            for m in PRODUCTS:
                q=f['quotes'][m];v=float(q.get('buy_volume',0))+float(q.get('sell_volume',0))
                p=(float(q['asks'][0][0])+float(q['bids'][0][0]))*.5
                dv=max(0,v-self.times.get(m,v));self.times[m]=v
                for tf in ('s10','m1','m5'):
                    step=PERIODOS[tf];end=(t//step+1)*step;key=(m,tf)
                    prev=self.buf.get(key)
                    if prev is None or end!=prev[0]:
                        if prev and end==prev[0]+step and prev[0]-step>=self.base[0]['available']:
                            arr=self.closed.setdefault(key,[]);arr.append(prev);del arr[:-200]
                        elif prev and end!=prev[0]+step:self.closed[key]=[]
                        self.buf[key]=[end,p,p,p,p,dv]
                    else:
                        prev[2]=max(prev[2],p);prev[3]=min(prev[3],p);prev[4]=p;prev[5]+=dv
        self.at=k
    def outside(self,k,ts):
        refs={};by=defaultdict(dict)
        for slot,row in self.sources:
            if slot>k or row['disponivel_ms']>ts:continue
            typ=row['tipo'];stamp=row['fim_ms'],row['disponivel_ms']
            if typ in REF:
                if ts-stamp[0]<2*PERIODOS[typ] and (typ not in refs or stamp>refs[typ][0]):refs[typ]=stamp,row
            elif row['vence_ms']>ts:
                k0=row['campo'];old=by[k0].get(stamp[0])
                if not old or old['disponivel_ms']<stamp[1]:by[k0][stamp[0]]=row
        self.facts={};out={}
        for name,pool in by.items():
            vals=[pool[i] for i in sorted(pool)];last=vals[-1];x=last['valor'];delta=None
            if len(vals)>1:
                prev=vals[-2]['valor'];delta=(x-prev)/max(abs(prev),abs(x)*.01,1e-9)
            # Leituras relativas são hipóteses de pesquisa. Ausência de referência não é zero.
            z=None
            if name in ('sopr','mvrv'):z=math.tanh((1-x)*(5 if name=='sopr' else 1))
            elif name=='nupl':z=-math.tanh(x)
            elif name in ('exchanges','baleias','macro'):z=math.tanh(x)*(-1 if name=='exchanges' else 1)
            elif delta is not None:z=math.tanh(10*delta)*(-1 if name in ('juros','cpi','dolar','unlock','emissao','inflacao','liquidacoes','taxa_rede') else 1)
            self.facts[name]=dict(valor=x,sinal=z,em=last['disponivel_ms'],fonte=last['fonte'])
            if z is not None:put(out,name,x,z)
        return {tf:q[1]['barras'] for tf,q in refs.items()},out
    def refresh(self,k,spec):
        need(k>self.at,'relógio financeiro retrocedeu')
        self.bars(k);stamp=self.base[k]['available'];ext,common=self.outside(k,stamp)
        self.chart={};self.latest={}
        for m in PRODUCTS:
            q=self.base[k]['quotes'][m];ob=features(self.base,k,m,spec);data=dict(common)
            vol=lambda side:sum(float(n) for _,n in q[side][:5])
            left,right=vol('bids'),vol('asks');skew=(left-right)/max(left+right,1e-15)
            put(data,'livro',skew,skew)
            if ob['volume_rate']>0:
                flow=float(ob['trade_imbalance']);put(data,'agressao',flow,flow)
                put(data,'ritmo',float(ob['volume_rate']),flow*math.tanh(float(ob['volume_rate'])))
            for key,field in [('funding','funding'),('base','basis')]:
                if field in ob and m!='spot':put(data,key,float(ob[field]),-math.tanh(2000*float(ob[field])))
            if getattr(self,'institucional119',False):
                from estrategias119 import institutional
                institutional(data,self.base,k,m,ob)
            values={'fx_dado_'+name:v for name,v in data.items()};self.chart[m]={}
            for tf in PERIODOS:
                arr=ext.get(tf,[]) if tf in REF else self.closed.get((m,tf),[])
                if not arr:continue
                key=(m if tf not in REF else 'spot',tf)
                sig=(arr[-1][0],digest(arr) if tf in REF else '')
                if self.cache.get(key,(None,))[0]!=sig:
                    spot=self.closed.get(('spot',tf),[]) if m!='spot' and tf not in REF else []
                    self.cache[key]=sig,signals(arr,spot)
                rows=self.cache[key][1]
                values.update({'fx_'+tf+'_'+name:v for name,v in rows.items()})
                self.chart[m][tf]=dict(fim=arr[-1][0],n=len(arr),serie=[[r[0],r[4]] for r in arr[-100:]],indicadores=rows)
            self.latest[m]=values
            self.snapshot[k,m]={tag:D(str(pair[1])) for tag,pair in values.items()}
        return digest([k,self.latest,self.facts])
