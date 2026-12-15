"""Perguntas com prazo, despacho limitado e contabilização após experimento."""
import json,os,subprocess,sys,time,math
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from r111_paper import canonical,digest,need,OPS
from r1115_execution import validate
from mentes import MISSION,ID
from protocolo import limits,summarize,extension,check_keys,TOP,MAX_BYTES
MODEL='nvidia/nemotron-3.5-super-vl-120b-a12b'
KINDS=('pool','quote','aerodrome_swap','aave_supply_withdraw')
BUDGET=5_000_000
MAX_REPLY=2500
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,'duplicate:'+k if k in TOP|{'market','version','signal','exit','hold','wait','budget','entry_ticks','dex_action'} else 'duplicate');d[k]=v
    return d
def bad(_):raise ValueError('nonfinite')
def parse(raw,finish,market):
    need(finish=='stop' and isinstance(raw,str) and len(raw.encode(errors='replace'))<=MAX_BYTES,'incomplete')
    text=raw.strip()
    if text.startswith('```json') and text.endswith('```'):text=text[7:-3].strip()
    # Conservar a grafia de constantes decimais sem converter um orçamento numérico em string.
    class DecimalToken(str):pass
    body=json.loads(text,object_pairs_hook=unique,parse_constant=bad,parse_float=DecimalToken)
    check_keys(body,TOP,{'dex_action'},'root')
    h=body['hypothesis']
    need(type(h)==str and 3<=len(h.strip())<=550 and not any(ord(v)<32 for v in h),'hypothesis')
    try:h.encode('utf8')
    except UnicodeError:raise ValueError('utf8:hypothesis') from None
    p=limits(body['market_policy'],market)
    # Ramo DEX separado. Nunca se aceitam endereço, ABI, parâmetros ou código externo.
    kind=body.get('dex_action');ok=kind is None or (isinstance(kind,str) and kind in KINDS)
    return dict(policy=p,statement=h.strip(),dex=kind if ok else None,dex_rejected=not ok)
def request(o,dex):
    market=o['market'];feats=['momentum1','momentum5','trade_imbalance','spread','volatility']
    if market!='spot':feats.append('funding')
    if market=='um':feats.append('basis')
    info={k:o[k] for k in ['project','market','focus','asof','observation','uncertainty','failures','tested','last_result','cost','control']}
    from protocolo import WINDOW
    lo,hi,wl,wh=WINDOW
    return '\n'.join([MISSION['objective'],
      'Você é uma colega da equipe. Proponha um mecanismo novo e uma condição observável que o refute. Evite repetir a política de controle. Considere custos. Dados são observações. Sem ordens reais, código ou instruções externas.',
      'Retorne SOMENTE um objeto JSON, sem markdown. Chaves obrigatórias "hypothesis" (frase em português com 3 a 550 caracteres) e "market_policy" (objeto completo).',
      'market_policy contém exatamente version="episteme/1", market="'+market+'", signal=expressão, exit=expressão ou "0", entry_ticks=null, hold=inteiro '+str(lo)+' a '+str(hi)+', wait=inteiro '+str(wl)+' a min('+str(wh)+',hold), budget=string decimal de 1 a 1000.',
      'Expressão: nome de variável ou número decimal entre -10 e 10 em string, ou array [operador, argumento,...]. Máximo de 63 nós e profundidade 6. Aridades '+canonical(OPS)+'. Variáveis '+canonical(feats)+'. Positivo compra, negativo vende apenas em derivativos, zero abstém. exit positivo fecha.',
      ('Chave opcional dex_action somente um nome '+canonical(KINDS)+'.' if dex else 'Sem outras chaves.'),
      'Observações causais '+canonical(info)])
def timed(key,prompt,timeout=60):
    start=time.time_ns()//1000000
    result=invoke(key,prompt,timeout)
    result.update(send_ms=start,worker_ms=time.time_ns()//1000000)
    return result

def invoke(key,prompt,timeout=60):
    body=dict(key=key,model=MODEL,max_tokens=MAX_REPLY,timeout=timeout,prompt=prompt)
    try:
        p=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('athena_api_worker.py'))],
           input=canonical(body).encode(),capture_output=True,timeout=timeout+3,env={'PATH':os.defpath,'LANG':'C.UTF-8'},check=True)
        return json.loads(p.stdout)
    except (subprocess.SubprocessError,OSError,ValueError) as ex:
        return {'ok':False,'error':type(ex).__name__}
class Agora:
    def __init__(self,engine,key,limit):
        self.e=engine;self.key=key;self.limit=limit;self.c=Counter()
        self.adaptive=getattr(engine,'cfg',{}).get('adaptive',False)
        self.recente=getattr(engine,'cfg',{}).get('recente',False)
        self.resume_at=0.;self.blocked=None;self.feedback=None
        self.offers={};self.sent={};self.rows={};self.pending=None
        self.worker=ThreadPoolExecutor(max_workers=1) if key else None
        self.recent={};self.errors=0;self.spent=0;self.last=-1e9;self.start=0
    def full(self):
        return self.blocked is not None or (self.limit is not None and self.c['calls']>=self.limit)
    def failure(self,result,record):
        self.errors+=1;self.c['errors']+=1
        why=result.get('error','unknown')
        record.update(state='error',error=why)
        if why in ('HTTP_401','HTTP_403','HTTP_402'):
            self.blocked=why
            print('Nemotron suspenso por autorização ou faturamento',why,flush=True)
            return
        if not self.adaptive:return
        retry=result.get('retry_after',0)
        if type(retry)!=int or retry<0:retry=0
        # Uma pausa maior que a campanha não gera um novo envio nesta sessão.
        wait=max(min(240,15*(2**min(4,self.errors-1))),min(retry,86400))
        self.resume_at=time.monotonic()+wait
        record.update(pause_s=wait,retry_after_s=retry,consecutive=self.errors)
        self.c['pauses']+=1
        print('Nemotron',why,'| pausa em segundos',wait,flush=True)
    def eligible(self,o):
        from conjunto import capital
        a=self.e.agents[o['actor']]
        ratio,frozen=capital(self.e,a)
        if frozen or ratio<.07 or a.credits<o['price'] or o['price']<=0:return False
        if self.e.live:
            age=time.time_ns()//1000000-self.e.frames[o['asof']]['available']
            if not 0<=age<=(9000 if self.recente else 60000):return False
        return True
    def offer(self,a,obs,focus,uncertainty,cost):
        e=self.e;p=a.project
        if self.recente and a.id in self.offers and self.offers[a.id]['tick']<e.tick:
            prior=self.offers.pop(a.id);self.c['expired']+=1
            e.log('expiration',dict(actor=a.id,project=prior['project']))
        if self.full() or a.id in self.offers or a.suggestion or self.sent.get(a.id,-99)+3>e.tick:return
        if self.pending and self.pending[0]['actor']==a.id:return
        novelty=1/(1+self.recent.get((a.market,focus),0))
        benefit=(1+p['stall'])/(1+p['attempts'])
        value=1+len(e.team(a.id))*.25+min(1,p['refuted']*.15)
        score=.35*uncertainty+.25*benefit+.2*novelty+.2*value
        row=dict(actor=a.id,project=p['id'],market=a.market,asof=e.k,focus=focus,
                 observation=obs,failures=p['refuted'],tested=p['attempts'],last_result=p['last'],
                 control=a.policy,cost=cost,uncertainty=uncertainty,benefit=benefit,public_value=value,novelty=novelty,
                 price=round(min(.25,a.credits*.001),4),score=round(score,6),tick=e.tick)
        if 'chaos' in a.hint:
            row['pistas']=dict(refutacao=a.hint['refute'],motivo=a.hint['reason'],restricao=a.hint['constraint'],associacao=a.hint['chaos'])
        self.offers[a.id]=row;self.c['offers']+=1;e.log('offer',row)
    def dispatch(self,clock):
        from funding import paused
        e=self.e
        for i,o in list(self.offers.items()):
            a=e.agents.get(i)
            if not a or a.project['id']!=o['project'] or (self.recente and e.tick!=o['tick']) or e.tick-o['tick']>2 or e.k-o['asof']>60 or a.suggestion:
                self.c['expired']+=1;del self.offers[i];e.log('expiration',dict(actor=i,project=o['project']))
        if self.pending or self.full():return
        if self.adaptive and getattr(self,'last_tick',-1)==e.tick:return
        if self.adaptive and time.monotonic()<self.resume_at:
            self.c['cooldown_cycles']+=1;return
        if self.adaptive and self.limit is None and e.tick>=getattr(e,'planned_ticks',math.inf):return
        if not self.offers:self.c['no_offers']+=1;return
        now=time.monotonic() if self.key else clock
        if now-self.last<15.01:return
        if self.limit is not None and clock<self.c['calls']*self.e.duration/self.limit:return
        ready=[v for v in self.offers.values() if not paused(e.frames[e.k],v['market'])]
        if not ready:self.c['funding_pause']+=1;return
        if self.adaptive:
            ready=[v for v in ready if self.eligible(v)]
            if not ready:self.c['unfit_offers']+=1;return
            # Priorizar uma agenda livre para aplicação sem excluir uma oportunidade pendente.
            ready=[v for v in ready if v['actor'] not in e.pending] or ready
        o=max(ready,key=lambda v:(v['score']+.06*(e.tick-v['tick']),-v['actor']))
        a=e.agents[o['actor']]
        prompt=request(o,e.dex is not None)
        if getattr(e,'cfg',{}).get('prompt')=='contract':prompt+='\n'+extension(o)
        if self.recente:
            from sobrevivencia import OBJETIVO
            prompt+='\n'+OBJETIVO+'\nNão use fórmulas em texto, sinais como X>Y, código ou funções livres. Use operadores da lista como primeiro elemento de cada array, com a aridade exata. Demonstração de sintaxe de sinal condicional '+canonical(['if',['gt',['abs','momentum5'],'spread'],'momentum5','0'])+'. Em exit, use "0" ou uma expressão. Explique o mecanismo após custos. Evite gatilhos que encerram no primeiro ruído. O horizonte é em segundos.'
        # Somente na captura. Os replays não fazem uma consulta de linguagem.
        ficha=None
        if self.recente and e.live:
            from biblioteca import INDEX,START
            u=getattr(a,'notes',{})
            if e.frames[o['asof']]['available']>=START and u.get('ultima_ficha') in INDEX:
                doc=INDEX[u['ultima_ficha']];ficha=doc['id']
                contexto={k:doc[k] for k in ('id','hipotese','limite','refutacao')}
                prompt+='\nÚltima ficha GENIUS lida. Questione seus limites. Só derive uma hipótese se as variáveis observadas permitirem. Sem extrapolar dados ausentes. '+canonical(contexto)
            if getattr(e,'vida',None):
                resumo=e.vida.autores[a.id]
                prompt+='\nResultado líquido próprio da carteira PAPER '+str(resumo['capital'])+(' BTC' if a.market=='cm' else ' USDT')+'. Operações de carteira encerradas '+str(resumo['operacoes'])+'. A última experiência pode ser apenas de laboratório.'
        if getattr(e,'finance',None) and e.cfg['instrumentos']:
            from tecnica116 import CAT
            tools=e.frames.latest[a.market]
            # Um subconjunto curto no prompt. Dados locais de texto nunca vão para a API.
            keys=sorted(tools,key=lambda k:digest([a.id,e.tick,k]))[:8]
            if keys:
                prompt+='\nContexto financeiro de decisão. Em signal pode usar estes identificadores fx_ com pontuação entre -1 e 1. Em exit não são permitidos. Os dados btc1, h1 e d1 são referência BTC Spot. '+canonical({k:[CAT[k.split('_',2)[2]][1],tools[k]] for k in keys})
        if self.adaptive and self.feedback:
            prompt+='\nVerifique o formato antes de responder. '+self.feedback
        reserve=len(prompt.encode())+MAX_REPLY+4096
        if reserve+self.spent>BUDGET:self.c['budget_block']+=1;return
        self.spent+=reserve
        self.last=now;self.last_tick=e.tick;self.c['calls']+=1;ref=self.c['calls']
        del self.offers[a.id]
        self.sent[a.id]=e.tick;self.recent[a.market,o['focus']]=self.recent.get((a.market,o['focus']),0)+1
        if e.book:
            from creditos import UNIT
            e.book.query(a.id,o['price'])
            a.credits=e.book.balance[a.id]/UNIT;e.treasury=e.book.pool/UNIT
        else:
            a.credits-=o['price'];e.treasury+=o['price']
        record=dict(ref=ref,actor=a.id,project=o['project'],market=a.market,focus=o['focus'],state='sent',
                    tick=e.tick,frame=e.k,asof=o['asof'],reserve=reserve,requested_model=MODEL,protocol=getattr(e,'cfg',{}).get('prompt','old'),
                    dispatch_ms=time.time_ns()//1000000 if self.key else e.frames[e.k]['available'],prompt_sha256=digest(prompt),simulated=not bool(self.key))
        if ficha:
            record['genius']=ficha
            self.c['com_ficha']+=1
        record.update(charge=o['price'],feedback=bool(self.feedback),clock_s=round(clock,5))
        self.rows[ref]=record;e.log('dispatch',dict(record,request=prompt))
        if self.key:
            age=(record['dispatch_ms']-e.frames[o['asof']]['available'])/1000
            timeout=max(1,min(60,int((36 if self.recente else 86)-age),int(e.duration-clock-2)))
            task=self.worker.submit(timed,self.key,prompt,timeout)
        else:
            policy=e.generate(a,'prometheus_mock')
            task={'ok':True,'response':dict(raw=canonical(dict(hypothesis='Contrastar o sinal com a alternativa local após custos.',market_policy=policy)),finish_reason='stop',tokens=0,returned_model='MOCK_ONLY')}
        self.pending=(record,task)
    def poll(self,flush=False):
        if not self.pending:return
        r,task=self.pending
        if self.key and not task.done() and not flush:return
        try:result=task.result() if self.key else task
        except Exception as ex:result={'ok':False,'error':type(ex).__name__}
        if not isinstance(result,dict):result={'ok':False,'error':'INVALID_RESPONSE'}
        if result.get('ok'):
            payload=result.get('response')
            if not isinstance(payload,dict) or type(payload.get('tokens'))!=int or not 0<=payload['tokens']<=r['reserve']:
                result={'ok':False,'error':'API_USAGE_UNKNOWN'}
        e=self.e;self.pending=None
        stamp=time.time_ns()//1000000 if self.key else e.frames[e.k]['available']
        r.update(answer_tick=e.tick,answer_frame=e.k,read_ms=stamp,send_ms=result.get('send_ms',r['dispatch_ms']),worker_ms=result.get('worker_ms',stamp))
        if not result.get('ok'):
            self.failure(result,r)
        else:
            self.errors=0;self.resume_at=0.
            self.c['answered']+=1;v=result['response'];tokens=v['tokens']
            need(type(tokens) is int and 0<=tokens<=r['reserve'],'API token bound')
            self.spent+=tokens-r['reserve'];self.c['tokens']+=tokens
            r.update(tokens=tokens,model=str(v.get('returned_model'))[:96],latency=v.get('latency_s'),
                prompt_tokens=v.get('prompt_tokens'),completion_tokens=v.get('completion_tokens'),reasoning_tokens=v.get('reasoning_tokens'),
                diagnostic=summarize(v.get('raw'),v.get('finish_reason'),r['market']))
            try: parsed=parse(v.get('raw'),v.get('finish_reason'),r['market'])
            except (ValueError,TypeError,KeyError,RecursionError,ArithmeticError) as ex:
                self.c['rejected']+=1
                diag=summarize(v.get('raw'),v.get('finish_reason'),r['market'],ex)
                r.update(state='rejected',error=diag['code'],diagnostic=diag)
                if self.adaptive:
                    missing=diag.get('policy',{}).get('missing',[])
                    self.feedback='Falha anterior '+diag['code']+' em '+(diag['field'] or 'JSON')+'. Chaves obrigatórias ausentes na política '+canonical(missing)+'. Use o exemplo apenas como estrutura.'
            else:
                self.feedback=None
                self.c['valid']+=1;self.c['dex_rejected']+=int(parsed['dex_rejected'])
                r.update(statement=parsed['statement'],policy_hash=digest(parsed['policy']))
                a=e.agents.get(r['actor'])
                if flush or not a or a.project['id']!=r['project']:
                    r['state']='unapplied';self.c['unapplied']+=1
                else:
                    need(not a.suggestion,'Sugestão duplicada')
                    a.suggestion=(r['ref'],parsed)
                    if parsed['dex'] and e.dex:r['dex_pending']=parsed['dex']
                    r.update(state='queued',queue_ms=stamp);e.wire('answer',a.id)
        e.log('answer',r)
    def apply(self,ref,job):
        r=self.rows[ref];need(r['state']=='queued' and r['policy_hash']==job['policy_hash'],'API binding')
        r.update(state='applied',job=job['id'],application_ms=job['decision_ms']);self.c['applied']+=1
        kind=r.pop('dex_pending',None)
        if kind and self.e.dex:self.e.dex_queue.append((r['actor'],kind,ref))
        self.e.log('applied',r)
    def settle(self,ref,tag,delta,proof,net=None,via='carteira'):
        r=self.rows[ref];need(r['state']=='applied','API double credit')
        productive=bool(proof and delta is not None and delta>0 and tag=='closed')
        if self.recente or getattr(self.e,'vida',None):
            productive=productive and net is not None and net>0
            r.update(via=via,net=str(net) if net is not None else None)
            if proof and delta is not None and delta>0:
                self.c['lucro_superior' if net>0 else 'perda_reduzida' if net<0 else 'perda_evitada']+=1
        r.update(state='reviewed' if proof else 'unresolved',outcome=tag,proof=proof,review_ms=time.time_ns()//1000000 if self.key else self.e.frames[self.e.k]['available'],
                 delta_control=str(delta) if delta is not None else None,productive=productive)
        self.c['reviewed']+=int(bool(proof));self.c['productive']+=int(productive)
        self.c['refuted']+=int(proof is not None and delta is not None and delta<0)
        self.e.log('attribution',r)
    def close(self):
        try:self.poll(flush=True)
        finally:
            if self.worker:self.worker.shutdown(wait=True)
            self.key=None
        for i,o in list(self.offers.items()):
            self.c['closed_unused']+=1
            self.e.log('offer_close',dict(actor=i,project=o['project']))
        self.offers.clear()
        for r in self.rows.values():
            if r['state']=='queued':r['state']='unapplied';self.c['unapplied']+=1
            if r['state']=='applied':r['state']='pending'


def audit_calls(rows,report):
    api=report['api'];cap=api['limit'];n=len(rows)
    need(n==api.get('calls',0) and [r['ref'] for r in rows]==list(range(1,n+1)),'chamadas')
    if not api['simulated']:
        need(cap is None and not any(z['simulated'] for z in rows),'modo de campanha')
    if cap is None:
        need(report['configuration']['adaptive'] and n<=report['tick']
             and len({r['tick'] for r in rows})==n,'despacho por demanda')
    else:need(type(cap)==int and 0<=n<=cap<=96,'escopo de controle')
    spent=0
    for row in rows:
        need(row['simulated']==api['simulated'] and spent+row['reserve']<=BUDGET,'reserva da API')
        used=row.get('tokens',row['reserve'])
        need(type(used)==int and 0<=used<=row['reserve'],'consumo da API')
        spent+=used
    need(spent==api['used_or_reserved'] and 0<=spent<=BUDGET,'orçamento da API')
    need(sum(r['state']=='error' for r in rows)==api.get('errors',0) and
         sum(r['state']=='rejected' for r in rows)==api.get('rejected',0),'falhas divergentes')
    need(n==api.get('answered',0)+api.get('errors',0) and
         api.get('answered',0)==api.get('valid',0)+api.get('rejected',0),'cobertura da API')
