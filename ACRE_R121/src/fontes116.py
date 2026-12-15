"""Cotação pública de referência BTC e importação temporal estrita de fatos. Sem chaves."""
import json,math,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from r111_paper import need
from tecnica116 import PERIODOS,FUND
LOCAL='contexto116.json'
REF={'btc1':'1m','h1':'1h','d1':'1d'}
PUBLIC='https://data-api.binance.vision/api/v3/klines'
POOL='https://blockstream.info/api/mempool'
OI='https://fapi.binance.com/fapi/v1/openInterest'
def now():return time.time_ns()//1000000
def number(x):
    need(type(x) in (int,float) and math.isfinite(x) and abs(x)<1e30,'número inválido')
    return x
def validate(row):
    need(type(row)==dict and type(row.get('fonte'))==str and 0<len(row['fonte'].strip())<=220,'fonte inválida')
    at=row['disponivel_ms'];end=row['fim_ms']
    need(type(at)==type(end)==int and 0<end<=at,'cronologia externa inválida')
    typ=row['tipo'];base={'tipo','fonte','fim_ms','disponivel_ms'}
    if typ=='fato':
        need(set(row)==base|{'campo','valor','vence_ms'} and row['campo'] in FUND and row['campo'] not in ('livro','agressao','ritmo','base','funding'),'campo fundamental inválido')
        need(type(row['vence_ms'])==int and at<row['vence_ms']<=at+120*86400000,'validade do dado inválida')
        number(row['valor'])
    else:
        need(typ in REF and set(row)==base|{'barras'} and 1<=len(row['barras'])<=512,'série externa inválida')
        step=PERIODOS[typ];prev=end-step*len(row['barras'])
        for ar in row['barras']:
            t,o,h,l,c,v=ar
            need(type(t)==int and t==prev+step and t%step==0 and all(number(x)>0 for x in (o,h,l,c)) and
                 h>=max(o,c)>=min(o,c)>=l and number(v)>=0,'barra externa incompleta ou descontínua')
            prev=t
    return row
def local(path):
    if not path.exists():return []
    need(not path.is_symlink() and path.is_file() and path.stat().st_size<8*1024**2,'contexto local')
    a=json.loads(path.read_text())
    need(type(a)==list and len(a)<=3000,'esperada lista de observações')
    return [validate(z) for z in a]
def fetch(url,params):
    import requests
    with requests.Session() as s:
        s.trust_env=False
        r=s.get(url,params=params,timeout=(3,5),allow_redirects=False)
        need(r.status_code==200 and len(r.content)<1024**2,'indisponível')
        return r.json()
def public(k):
    try:
        if k in REF:
            end=now();step=PERIODOS[k]
            raw=fetch(PUBLIC,dict(interval=REF[k],symbol='BTCUSDT',limit=161,endTime=end-1))
            bars=[[int(z[6])+1,*map(float,z[1:6])] for z in raw if int(z[6])<end and int(z[6])+1-int(z[0])==step]
            need(len(bars)>=34 and 0<=end-bars[-1][0]<2*step,'histórico indisponível')
            return [validate(dict(tipo=k,fonte=PUBLIC,disponivel_ms=now(),fim_ms=bars[-1][0],barras=bars))]
        if k=='oi':
            z=fetch(OI,dict(symbol='BTCUSDT'));ts=now()
            need(z['symbol']=='BTCUSDT' and 0<=ts-int(z['time'])<=300000,'OI sem data válida')
            data={'oi':float(z['openInterest'])};src=OI;end=int(z['time'])
        else:
            z=fetch(POOL,{});ts=end=now();src=POOL
            data={'mempool':z['count'],'vbytes':z['vsize']}
            if z['vsize']>0:data['taxa_rede']=z['total_fee']/z['vsize']
        return [validate(dict(tipo='fato',fonte=src,disponivel_ms=ts,fim_ms=end,vence_ms=ts+360000,campo=n,valor=v)) for n,v in data.items()]
    except Exception as ex:
        print('R117 • fonte indisponível',k,type(ex).__name__,flush=True)
        return []
class Public:
    def __init__(self):
        self.pool=ThreadPoolExecutor(max_workers=5,thread_name_prefix='dados116')
        self.tasks={};self.last={}
    def launch(self,at):
        for k,ms in [('btc1',60000),('h1',3600000),('d1',86400000),('oi',120000),('fila',120000)]:
            if self.last.get(k)!=at//ms and k not in self.tasks:
                self.tasks[k]=self.pool.submit(public,k);self.last[k]=at//ms
    def poll(self,at,wait=False):
        self.launch(at);out=[]
        for k,f in list(self.tasks.items()):
            if wait or f.done():
                out+=f.result();del self.tasks[k]
        return out
    def close(self):self.pool.shutdown(wait=False,cancel_futures=True)
