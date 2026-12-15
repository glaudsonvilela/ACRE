"""Medições posteriores ao fecho. Nenhuma medida volta à tomada de decisão."""
import json,statistics
from collections import Counter,defaultdict
from decimal import Decimal as D
from r1115_execution import check_pressure
from r111_paper import PRODUCTS,need,features
from verificar import lines
from funding import guarded
def dist(values):
    a=sorted(values)
    if not a:return {'n':0}
    return dict(n=len(a),min=a[0],mediana=statistics.median(a),p95=a[(95*len(a)-1)//100],max=a[-1])
def native(o):
    return json.loads(json.dumps(o,default=lambda v:format(v,'f') if isinstance(v,D) else str(v)))
def collect(d,t,r):
    from pesquisa import behavior,family
    frames=t['frames']
    jobs={j['id']:j for j in lines(d/'agendados.jsonl')}
    closed={}; losses=defaultdict(list);times=defaultdict(set);pairs=defaultdict(Counter)
    invalid=[];frozen=[];fam=set();pat=set()
    probes={m:[features(frames,i,m,t['specs']) for i in range(1,8)] for m in PRODUCTS}
    for j in jobs.values():
        p=j['policy'];m=p['market']
        fam.add(family(p));pat.add(behavior(p,probes[m]));times[m].add(j['start'])
    api_money=Counter()
    vetos=defaultdict(Counter);curva=defaultdict(Counter)
    # Somente resultados que já foram executados no laboratório. Nada volta à decisão.
    def queda(m):
        acc=peak=worst=D(0)
        for t in sorted(curva[m]):
            acc+=curva[m][t];peak=max(peak,acc);worst=max(worst,peak-acc)
        return worst
    execucoes=defaultdict(Counter);duracoes=defaultdict(list);sources=defaultdict(Counter)
    def records():
        for entry in lines(d/'episodios.jsonl'):
            i=entry['id'];j=jobs[i];a=entry['result'];b=entry['other'];m=j['policy']['market']
            via=j.get('destino',{}).get('via','carteira')
            grupo=via+'/'+m
            execucoes[grupo][a['state']]+=1
            doc=j.get('research',{}).get('study')
            if doc:sources[doc['id']+'/'+grupo][a['state']]+=1
            if not a['valid']:
                invalid.append(dict(job=i,market=m,actor=j['author'],reason=a.get('reason'),qty=a.get('unresolved',{}).get('qty')))
            elif a['state']=='closed':
                v=D(a['flat_delta_native']);closed[i]=int(v>0)
                if v<0:losses[m].append(v)
                if via=='laboratorio':
                    c=vetos[j['destino']['motivo']+'/'+m]
                    c['fechadas']+=1;c['positivas']+=int(v>0);c['negativas']+=int(v<0)
                    c['lucros']+=max(D(0),v);c['perdas']+=min(D(0),v);c['liquido']+=v
                else:curva[m][a['settled_at']]+=v
                elapsed=a['fills'][-1]['available']-a['fills'][0]['available']
                duracoes[grupo].append(elapsed)
                x=execucoes[grupo];x['ate_3_quadros']+=int(a['fills'][-1]['seq']-a['fills'][0]['seq']<=3)
                x['lucros']+=int(v>0);x['liquido']+=v;x['taxas']+=D(a['account']['fees'])
                for trigger in ('risk_trigger','exit_trigger'):
                    x[trigger]+=int(any(ev[1]==trigger for ev in a['events']))
                if doc:
                    bucket=sources[doc['id']+'/'+grupo];bucket['liquido']+=v;bucket['lucros']+=int(v>0)
            if j.get('api'):
                api_money['concluidas']+=1
                if a['valid'] and a['state']=='closed':
                    api_money['operacoes_fechadas']+=1
                    api_money['lucrativas' if D(a['flat_delta_native'])>0 else 'sem_lucro']+=1
            if b and a['valid'] and b['valid'] and not (guarded(a) or guarded(b)):
                x=D(a['flat_delta_native']);y=D(b['flat_delta_native']);q=pairs[j['origin']+'/'+m]
                if j.get('api'):
                    api_money['comparaveis']+=1
                    tag=('lucro_superior' if x>0 else 'perda_evitada' if x==0 else 'perda_reduzida') if x>y else ('empate' if x==y else 'piora')
                    api_money[tag]+=1
                q['pares']+=1;q['delta']+=x-y
                q['melhor' if x>y else 'pior' if x<y else 'igual']+=1
                if x>y:q['abstencao' if x==0 else 'perda_menor' if x<0 else 'lucro_maior']+=1
                if x==0 and y>0:q['ganho_descartado']+=1
            yield dict(job=j,result=a)
    pressure=check_pressure(records(),frames)
    rows=json.loads((d/'api.json').read_text())
    timings={}
    for start,end in [('send','worker'),('worker','read'),('queue','application'),('application','review')]:
        timings[start+'_'+end+'_ms']=dist([v[end+'_ms']-v[start+'_ms'] for v in rows if end+'_ms' in v and start+'_ms' in v])
    timings['idade_aplicacao_ms']=dist([v['application_ms']-frames[v['asof']]['available'] for v in rows if 'application_ms' in v])
    retired={x['retired'] for x in json.loads((d/'selecao.json').read_text())}
    for key,row in r['wallet']['rows'].items():
        if row['frozen'] and int(key.split(':')[0]) not in retired:frozen.append(key)
    brier=defaultdict(Counter)
    def score(tag,i,p):
        if i not in closed:return
        q=brier[tag];q['n']+=1;q['vitorias']+=closed[i];q['erro']+=(p-closed[i])**2
    for e in lines(d/'oracle.jsonl'):
        if e['kind']=='blind_prediction':
            v=e['data'];score(v['kind'],v['id'],v['estimate'])
    for i,j in jobs.items():
        h=j.get('research',{})
        if 'retained' in h:score('recibo',i,h['retained'])
    for q in brier.values():
        q['brier']=q['erro']/q['n'];q['brier_constante_zero']=q['vitorias']/q['n'];q['brier_constante_meio']=.25
    if 'novelty' in r:need(len(fam)==r['novelty']['families'] and len(pat)==r['novelty']['patterns'],'diversidade')
    clocks=json.loads((d/'tempo.json').read_text()) if (d/'tempo.json').exists() else []
    return native(dict(unidades=dict(spot='USDT',um='USDT',cm='BTC'),perdas={m:dist(losses[m]) for m in PRODUCTS},
        queda_maxima_realizada={m:queda(m) for m in PRODUCTS},laboratorio_por_motivo=vetos,
        execucao_por_via=execucoes,duracao_ms={group:dist(arr) for group,arr in duracoes.items()},genius_por_via=sources,
        ativos_congelados=frozen,invalidos=invalid,instantes_por_mercado={m:len(times[m]) for m in PRODUCTS},pares=pairs,
        diversidade=dict(familias=len(fam),padroes=len(pat),quadros_sonda=[1,2,3,4,5,6,7]),previsao=brier,
        api=dict(simulada=r['api']['simulated'],tempo=timings,resultados=dict(api_money),
                 comunicacao=Counter(v['error'] for v in rows if v['state']=='error'),rejeicoes=Counter(v.get('error') for v in rows if v['state']=='rejected')),
        capacidade=pressure,ciclo_s=dist([z['seconds'] for z in clocks]),pico_kib=max([z['rss_kib'] for z in clocks],default=None)))
