"""Lossless ACRE-Lang/MessagePack <-> bounded textual DSL gateway for Prometheus.
No eval, Python execution, inferred missing expressions, or holdout access.
"""
from __future__ import annotations
import hashlib, json, math, re
import acre_st039_finance_r2 as fin
import acre_st039_native as native
from r931_instruments import MACROS,lower

VERSION='acre-gateway/1'
METRICS=('liquidations','drawdown_worst','spot_min','coverage_mean','put_mean','funding_mean','return_mean','quality','costs_mean','es95_daily_mean','upside_capture','put_proxy_days')
OPS={'lt':'lt','gt':'gt','le':'le','ge':'ge','eq':'eq','<':'lt','>':'gt','<=':'le','>=':'ge','==':'eq'}
TOKEN=re.compile(r'\s*(?:([A-Za-z_][A-Za-z_0-9]*)|([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|([(),]))')


def expression(value):
    """Convert only the explicit function DSL, including if(...), into canonical AST."""
    if isinstance(value,list):
        if not value or not isinstance(value[0],str):raise ValueError('AST_OPERATOR')
        out=lower([value[0],*[expression(v) for v in value[1:]]])
        fin.check_expr(out);return out
    if not isinstance(value,str) or value in fin.FEATURES:
        fin.check_expr(value);return value
    value=value.strip()
    if len(value)>4096:raise ValueError('EXPR_SIZE')
    tokens=[];pos=0
    while pos<len(value):
        m=TOKEN.match(value,pos)
        if not m:raise ValueError('EXPR_TOKEN')
        tokens.append(next(x for x in m.groups() if x is not None));pos=m.end()
        if len(tokens)>256:raise ValueError('EXPR_TOKENS')
    idx=0
    def read(depth=0):
        nonlocal idx
        if depth>7 or idx>=len(tokens):raise ValueError('EXPR_DEPTH_OR_END')
        t=tokens[idx];idx+=1
        if t in (*fin.BIN,*fin.UN,'if',*MACROS) and idx<len(tokens) and tokens[idx]=='(':
            idx+=1;arity=MACROS.get(t,3 if t=='if' else 1 if t in fin.UN else 2);out=[t]
            for j in range(arity):
                if j:
                    if idx>=len(tokens) or tokens[idx]!=',':raise ValueError('EXPR_COMMA')
                    idx+=1
                out.append(read(depth+1))
            if idx>=len(tokens) or tokens[idx]!=')':raise ValueError('EXPR_CLOSE')
            idx+=1;return out
        if t in fin.FEATURES:return t
        try:return float(t)
        except ValueError:raise ValueError('EXPR_ATOM') from None
    out=lower(read())
    if idx!=len(tokens):raise ValueError('EXPR_TRAILING')
    fin.check_expr(out);return out


def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('DUPLICATE_JSON_KEY')
        out[k]=v
    return out


def _object(raw):
    if not isinstance(raw,str) or not raw.strip() or len(raw)>30000:raise ValueError('RESPONSE_SIZE_OR_TYPE')
    text=raw.strip()
    if text.startswith('```'):
        m=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',text,re.I)
        if not m:raise ValueError('INCOMPLETE_FENCE')
        text=m[1]
    # Do not salvage nested fragments or guess a truncated object.
    obj=json.loads(text,object_pairs_hook=_unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
    if not isinstance(obj,dict):raise ValueError('RESPONSE_OBJECT')
    if set(obj)-{'hypothesis','principle','patch','policy','challenge','claims'}:raise ValueError('UNKNOWN_RESPONSE_FIELD')
    return obj


def _envelope(act, tag, body):
    packet=native.wire([native.VERSION,native.ACTS[act],tag,body]);decoded=native.unbind(packet)
    if decoded[:3]!=[native.VERSION,native.ACTS[act],tag] or fin.canonical(decoded[3])!=fin.canonical(body):raise ValueError('GATEWAY_ROUNDTRIP')
    return decoded[3],{'wire_sha256':hashlib.sha256(packet).hexdigest(),'wire_bytes':len(packet),'canonical_sha256':fin.digest(body),'native_version':native.VERSION,'gateway':VERSION}


def request(body):
    return _envelope('request','athena.gateway.request.v1',body)


def response(raw,anchor,question_ref,finish_reason=None):
    meta={'gateway':VERSION,'status':'rejected','errors':[],'converted_fields':[],'artifacts':{},'raw_sha256':hashlib.sha256(str(raw).encode()).hexdigest()}
    if finish_reason=='length':meta['errors'].append('TRUNCATED_PROVIDER_RESPONSE');return None,meta
    try:obj=_object(raw)
    except (ValueError,TypeError,RecursionError) as e:meta['errors'].append('JSON:'+str(e)[:120]);return None,meta
    policy=challenge=None;claims=[]
    if 'policy' in obj or 'patch' in obj:
        try:
            if 'policy' in obj and 'patch' in obj:raise ValueError('AMBIGUOUS_POLICY')
            kind='patch' if 'patch' in obj else 'policy';p=obj[kind]
            if not isinstance(p,dict) or not p or set(p)-set(fin.FIELDS):raise ValueError('POLICY_FIELDS')
            q={k:expression(v) for k,v in p.items()}
            meta['converted_fields']=[k for k in p if fin.canonical(p[k])!=fin.canonical(q[k])]
            policy=fin.normalize({**anchor,**q} if kind=='patch' else q)
            # Real native policy codec validates byte-level hash, CRC, ontology and AST.
            ident='Q'+str(question_ref);packet=native.pack_policy('teach',ident,policy,True);act,i,h,decoded=native.unpack_policy(packet)
            if act!='teach' or i!=ident or h!=fin.digest(policy) or fin.canonical(decoded)!=fin.canonical(policy):raise ValueError('POLICY_ROUNDTRIP')
            meta['artifacts']['policy']={'status':'accepted','hash':h,'wire_bytes':len(packet),'wire_sha256':hashlib.sha256(packet).hexdigest()};policy=decoded
        except (ValueError,TypeError,OverflowError,RecursionError) as e:
            policy=None;meta['artifacts']['policy']={'status':'rejected','error':str(e)[:120]};meta['errors'].append('POLICY:'+str(e)[:120])
    if 'challenge' in obj:
        try:
            c=obj['challenge']
            if not isinstance(c,dict) or set(c)!={'kind','shock','cost'} or c['kind'] not in fin.REGIMES or type(c['shock']) not in (int,float) or type(c['cost']) not in (int,float) or not .3<=c['shock']<=3 or not .5<=c['cost']<=5:raise ValueError('CHALLENGE_SCHEMA')
            challenge={'kind':c['kind'],'shock':c['shock'],'cost':c['cost']};meta['artifacts']['challenge']={'status':'accepted'}
        except (ValueError,TypeError,KeyError) as e:meta['artifacts']['challenge']={'status':'rejected','error':str(e)[:120]};meta['errors'].append('CHALLENGE:'+str(e)[:120])
    if 'claims' in obj:
        cl=obj['claims']
        if not isinstance(cl,list) or len(cl)>6:meta['errors'].append('CLAIMS_SCHEMA')
        else:
            for j,c in enumerate(cl):
                if not isinstance(c,dict) or set(c)!={'metric','op','value'} or c.get('metric') not in METRICS or not isinstance(c.get('op'),str) or c['op'] not in OPS or type(c.get('value')) not in (int,float) or not math.isfinite(c['value']):meta['errors'].append('CLAIM_INVALID:'+str(j));continue
                claims.append({'metric':c['metric'],'op':OPS[c['op']],'value':float(c['value'])})
        if policy is None and claims:meta['errors'].append('CLAIMS_WITHOUT_VALID_POLICY');claims=[]
    if policy is None and challenge is None:meta['errors'].append('NO_EXECUTABLE_ARTIFACT');return None,meta
    text=obj.get('hypothesis',obj.get('principle',''))
    if not isinstance(text,str):meta['errors'].append('HYPOTHESIS_TYPE');text=''
    body={'policy':policy,'challenge':challenge,'hypothesis':text[:900],'claims':claims,'question_ref':question_ref}
    try:body,wire=_envelope('inform','athena.gateway.response.v1',body)
    except (ValueError,TypeError,OverflowError) as e:meta['errors'].append('WIRE:'+str(e)[:120]);return None,meta
    meta.update(wire,status='partial' if meta['errors'] else 'accepted');return body,meta


def compare(actual,op,value):
    # Strict inequality remains strict; do not convert lt -> le or gt -> ge.
    return {'lt':lambda:actual<value,'gt':lambda:actual>value,'le':lambda:actual<=value+1e-9,'ge':lambda:actual>=value-1e-9,'eq':lambda:abs(actual-value)<=1e-9}[op]()
