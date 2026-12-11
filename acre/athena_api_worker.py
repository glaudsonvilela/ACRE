"""Worker isolated from cognitive state; no secret in args or stdout."""
import json,sys,urllib.request,urllib.error,time
try:
    d=json.load(sys.stdin);body={'model':d['model'],'messages':[{'role':'user','content':d['prompt']}],'temperature':.7,'max_tokens':d['max_tokens'],'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
    req=urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions',data=json.dumps(body,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+d['key'],'Content-Type':'application/json'})
    start=time.monotonic()
    with urllib.request.urlopen(req,timeout=d['timeout']) as resp: data=json.load(resp)
    c=data['choices'][0];u=data.get('usage') or {};n=u.get('total_tokens')
    if type(n) is not int or n<0:raise RuntimeError('API_USAGE_UNKNOWN')
    def counter(k):
        v=u.get(k);return v if type(v) is int and v>=0 else None
    print(json.dumps({'ok':True,'response':{'raw':c['message'].get('content'),'finish_reason':c.get('finish_reason'),'tokens':n,'prompt_tokens':counter('prompt_tokens'),'completion_tokens':counter('completion_tokens'),'returned_model':data.get('model'),'thinking_requested':False,'reasoning_tokens':(u.get('completion_tokens_details') or {}).get('reasoning_tokens'),'latency_s':round(time.monotonic()-start,4)}},allow_nan=False))
except urllib.error.HTTPError as e:print(json.dumps({'ok':False,'error':'HTTP_'+str(e.code)}))
except Exception as e:print(json.dumps({'ok':False,'error':'API_USAGE_UNKNOWN' if isinstance(e,RuntimeError) and str(e)=='API_USAGE_UNKNOWN' else type(e).__name__}))
