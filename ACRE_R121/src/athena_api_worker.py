"""Worker isolated from cognitive state; no secret in args or stdout."""
import json,sys,urllib.request,urllib.error,time
from email.utils import parsedate_to_datetime
from math import ceil

def retry_after(value):
    if not value:return 0
    try:
        return max(0,int(value) if value.isdigit() else ceil(parsedate_to_datetime(value).timestamp()-time.time()))
    except (ValueError,TypeError,OverflowError,OSError):return 0
class SameEndpoint(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
try:
    d=json.load(sys.stdin);body={'model':d['model'],'messages':[{'role':'user','content':d['prompt']}],'temperature':.7,'max_tokens':d['max_tokens'],'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
    req=urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions',data=json.dumps(body,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+d['key'],'Content-Type':'application/json'})
    start=time.monotonic()
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),SameEndpoint()).open(req,timeout=d['timeout']) as resp:
        wire=resp.read(1048577)
        if len(wire)>1048576:raise ValueError('response_size')
        data=json.loads(wire)
    c=data['choices'][0];u=data.get('usage') or {};n=u.get('total_tokens')
    if type(n) is not int or n<0:raise RuntimeError('API_USAGE_UNKNOWN')
    def counter(k):
        v=u.get(k);return v if type(v) is int and v>=0 else None
    print(json.dumps({'ok':True,'response':{'raw':c['message'].get('content'),'finish_reason':c.get('finish_reason'),'tokens':n,'prompt_tokens':counter('prompt_tokens'),'completion_tokens':counter('completion_tokens'),'returned_model':data.get('model'),'thinking_requested':False,'reasoning_tokens':(u.get('completion_tokens_details') or {}).get('reasoning_tokens'),'latency_s':round(time.monotonic()-start,4)}},allow_nan=False))
except urllib.error.HTTPError as e:print(json.dumps({'ok':False,'error':'HTTP_'+str(e.code),'retry_after':retry_after(e.headers.get('Retry-After') if e.headers else None)}))
except Exception as e:print(json.dumps({'ok':False,'error':'API_USAGE_UNKNOWN' if isinstance(e,RuntimeError) and str(e)=='API_USAGE_UNKNOWN' else type(e).__name__}))
