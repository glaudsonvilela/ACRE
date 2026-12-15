"""Comparação pequena para compartilhar, sem chaves, prompts ou pesos."""
from decimal import Decimal as D
from statistics import median
import json
from pathlib import Path
from r111_paper import need,PRODUCTS
from fechamento import durable,sha
from verificar import lines
import runtime119 as runtime

def intervals(path,jobs):
    # Diagnóstico feito após encerrar. Não toca no motor ou no estado das formigas.
    if not (path/'CHRONOS/tape.json').is_file():return []
    tape=json.loads((path/'CHRONOS/tape.json').read_text())
    grid=json.loads((path/'instantes.json').read_text())
    t=[f['available'] for f in tape['frames']];start=t[grid[0]]
    rows={}
    def band(k):
        slot=max(0,(t[k]-start)//900000)
        return rows.setdefault(slot,dict(minuto_inicial=slot*15,propostas=0,autorizadas=0,fechadas=0,positivas=0,perdas_por_taxas=0))
    for j in jobs.values():
        z=band(j['start']);z['propostas']+=1
        z['autorizadas']+=int(j['destino']['via']!='laboratorio')
    for e in lines(path/'episodios.jsonl'):
        j=jobs[e['id']];r=e['result']
        if j['destino']['via']=='laboratorio' or not r['valid'] or r['state']!='closed':continue
        z=band(j['start']);v=D(r['flat_delta_native']);z['fechadas']+=1
        z['positivas']+=int(v>0);z['perdas_por_taxas']+=int(v<0<v+D(r['account']['fees']))
    return [rows[k] for k in sorted(rows)]
def summary(path):
    r=json.loads((path/'relatorio.json').read_text())
    need(r['mode']=='replay' and r['status']=='auditado' and r['audit']['passed'] and r['api']['simulated'] and not r['orders_real'],'replay não aprovado')
    c=r['ciencia115'];ce=c.get('cerberos') or {};tr=ce.get('treino117',{})
    perf=json.loads((path/'tempo.json').read_text())
    sec=sorted(z['seconds'] for z in perf)
    need(len(sec)==r['tick'] and sec,'ciclos não medidos')
    ms={}
    for z in perf:
        for name,v in z.get('runtime119',{}).get('redes_ms',{}).items():ms.setdefault(name,[]).append(v)
    # Relatos de lucro anterior às taxas: reverter apenas as taxas cobradas.
    jobs={v['id']:v for v in lines(path/'agendados.jsonl')}
    costs={};participants=set()
    for v in lines(path/'episodios.jsonl'):
        a=v['result'];j=jobs[v['id']];m=j['policy']['market']
        if j['research'].get('curso119'):participants.add(j['author'])
        if a['state']!='closed' or not a['valid']:continue
        net=D(a['flat_delta_native']);gross=net+D(a['account']['fees'])
        record=costs.setdefault(j['destino']['via'],{}).setdefault(m,dict(fechadas=0,antes_taxas=0,positivas=0,perdidas_por_taxa=0))
        record['fechadas']+=1;record['antes_taxas']+=int(gross>0)
        record['positivas']+=int(net>0);record['perdidas_por_taxa']+=int(gross>0>=net)
    for m,row in r['markets'].items():
        for key,key2 in [('positive','positivas'),('closed','fechadas')]:
            need(row[key]==sum(costs.get(kind,{}).get(m,{}).get(key2,0) for kind in ('sonda','carteira')),'alocação divergente')
    return dict(arm=r['variant'],fita=r['tape'],grade=sha(path/'instantes.json'),semente=r['seed'],populacao=r['population'],
          ciclos=r['tick'],por_inicio_15min=intervals(path,jobs),identidades=r['counts']['births'],concluidas=r['counts']['completed'],gatilhos=costs,carteira=r['markets'],
          disciplina121=r['financeiro116'].get('disciplina121'),laboratorio=r['laboratorio'],merito=r['sobrevivencia'].get('merito119'),selecao=r['counts'].get('replacements',0),
          curso=r['financeiro116'].get('curso119'),autoras_com_proposta_do_curso_concluida=len(participants),
          cadernos=r['financeiro116']['horizontes'],inicial=r.get('formacao119'),runtime=r.get('runtime119'),
          segundos_por_ciclo=dict(mediana=round(median(sec),5),p95=sec[int(.95*(len(sec)-1))],maximo=max(sec)),
          segundos_replay=r['elapsed'],segundos_auditoria=r['audit_seconds'],medianas_inferencia_ms={n:round(median(v),3) for n,v in ms.items()},
          treino=c['treino'],cerberos={k:tr.get(k) for k in ('grupos','tentativas','aceitos','recusas','mae')},
          fundacao_r8=bool(ce.get('fundacao')),auditoria_cerberos=r['audit'].get('cerberos117',{}).get('validado'),
          relatorio=sha(path/'relatorio.json'),auditado=True)

def write(dst,paths,form=None):
    rows={name:summary(p) for name,p in paths.items()}
    need(len({tuple(r[k] for k in ('fita','grade','populacao','ciclos','semente','fundacao_r8')) for r in rows.values()})==1,
         'comparação exige condições iguais')
    need(all(k==v['arm'] for k,v in rows.items()),'braço trocado')
    base=next(iter(rows))
    for name,v in rows.items():
        v['delta_vs_primeiro']={m:str(D(v['carteira'][m]['net'])-D(rows[base]['carteira'][m]['net'])) for m in PRODUCTS}
    out=dict(versao='R121',referencia=base,perfis=rows,ordens_reais=False,api_nova=0,publicacao=False,
             escopo='Mesma fita, latência zero, API simulada, decisões recalculadas. UM e Spot em USDT, CM em BTC.')
    if form and form.is_file():
        meta=json.loads(form.read_text())
        if any((row.get('inicial') or {}).get('pesos')==meta['pesos'] for row in rows.values()):
            out['formacao']=meta
    durable(dst,out)
    print('R121_RESUMO_OFFLINE',dst,flush=True)
