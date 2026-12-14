"""Contrato textual e diagnóstico limitado. Nunca armazena corpos rejeitados."""
import json,hashlib,math,re
from r111_paper import dec,OPS,canonical,need,check_expr,digest
from r1115_execution import validate,VERSION,API_KEYS
from mentes import MISSION
WINDOW=(3,120,2,60)
MAX_BYTES=65536
TOP={'hypothesis','market_policy'}
def check_keys(x,keys,opt,field):
    need(type(x)==dict,'type:'+field)
    need(keys<=set(x),'missing:'+field)
    need(set(x)<=keys|opt,'extra:'+field)
def limits(p,market):
    check_keys(p,API_KEYS,set(),'market_policy')
    need(p['version']==VERSION,'version:version')
    need(p['market']==market,'market:market')
    need(p['entry_ticks'] is None,'entry:entry_ticks')
    lo,hi,wl,wh=WINDOW
    need(type(p['hold']) is int and lo<=p['hold']<=hi,'window:hold')
    need(type(p['wait']) is int and wl<=p['wait']<=min(wh,p['hold']),'window:wait')
    need(type(p['budget']) is str,'type:budget')
    try:need(re.fullmatch(r'[0-9]+(?:[.][0-9]+)?',p['budget']) and 1<=dec(p['budget'])<=1000,'range:budget')
    except (ValueError,ArithmeticError):raise ValueError('range:budget') from None
    def decimal_tokens(v):
        if isinstance(v,list):return [decimal_tokens(x) for x in v]
        return str(v) if isinstance(v,str) else v
    p=dict(p,signal=decimal_tokens(p['signal']),exit=decimal_tokens(p['exit']))
    for key in ('signal','exit'):
        try:
            check_expr(p[key])
            validate(dict(p,**{('signal' if key=='exit' else 'exit'):'0'}))
        except (ValueError,KeyError,ArithmeticError,TypeError):raise ValueError('expression:'+key) from None
    return validate(p)
def summarize(raw,finish,market,err=None):
    wire=raw.encode(errors='replace') if isinstance(raw,str) else b''
    out={'bytes':len(wire),'sha256':hashlib.sha256(wire).hexdigest(),'finish':finish if finish in ('stop','length','content_filter','tool_calls') else 'other'}
    keys=TOP|API_KEYS|{'dex_action'}
    if err is not None:
        s=str(err) if type(err)==ValueError else type(err).__name__
        head,_,field=s.partition(':')
        out.update(code=head if head in {'type','range','entry','market','version','window','missing','extra','expression','duplicate','nonfinite','incomplete','hypothesis','JSONDecodeError','RecursionError','utf8'} else 'invalid',field=field if field in keys|{'root'} else None)
    if not wire or len(wire)>MAX_BYTES:return out
    try:
        data=json.loads(raw.strip().removeprefix('```json').removesuffix('```').strip())
        if isinstance(data,dict):
            for name,v,expected,optional in [('root',data,TOP,{'dex_action'}),('policy',data.get('market_policy'),API_KEYS,set())]:
                if isinstance(v,dict):
                    out[name]=dict(missing=sorted(expected-set(v)),extras=[k if re.fullmatch('[a-z_]{1,26}',k) and k in {'action','policy','instrument','trigger','strategy','stop','size','entry','symbol','direction','amount','reason','confidence','horizon','fee','slippage','side','params','type'} else '#'+digest(k)[:12] for k in sorted(set(v)-expected-optional)[:12]],types={k:type(v[k]).__name__ for k in set(v)&keys})
    except (ValueError,RecursionError,TypeError,UnicodeError):pass
    return out
def extension(o):
    market=o['market'];lo,hi,wl,wh=WINDOW
    demo=dict(hypothesis='Exemplo de formato. Não copiar o mecanismo.',market_policy=validate(dict(version=VERSION,market=market,signal='momentum1',exit='0',hold=20,entry_ticks=None,wait=3,budget='100')))
    limits(demo['market_policy'],market)
    return '\n'.join(['Contrato fechado. Não renomeie nem aninhe campos. Os números de hold e wait são inteiros JSON. Não inclua chaves de execução.',
      'Chaves exatas '+canonical(sorted(API_KEYS))+f'. hold de {lo} a {hi}. wait de {wl} a min({wh},hold).',
      'Exemplo sintático '+canonical(demo),'Pistas a criticar, sem obrigação de usar '+canonical(o.get('pistas',{}))])
