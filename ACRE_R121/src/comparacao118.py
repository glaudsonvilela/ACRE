"""Reteste sobre uma agenda imutável. Não gera pesos, capital ou decisões futuras."""
from collections import Counter,defaultdict
from decimal import Decimal as D
from verificar import lines
from r111_paper import features,need,digest
from r1115_execution import replay
from colonia import control,guarded,unsafe_horizon,MAX_GAP
from ciencia115 import Science,Vida115
from decisao118 import Vida118
from reteste117 import bridge,read

def triage(d,r,t,jobs):
    frames=t['frames'];before=Vida115();after=Vida118(frames)
    done={v['id']:v for v in lines(d/'episodios.jsonl')}
    new={};changes=Counter();motives=Counter();ids=[]
    for row in lines(d/'oracle.jsonl'):
        tag=row['kind'];z=row['data']
        if tag=='selection':
            for life in (before,after):life.herdar(z['retired'],z['child'])
        elif tag=='schedule':
            i=z['id'];j=jobs[i];m=j['policy']['market'];k=j['start']
            need(k==row['frame'] and i not in new,'relógio de alocação divergente')
            obs=features(frames,k,m,t['specs'])
            old=before.marcar(j,obs,row['tick'])
            need(old==j['destino'],'destino original divergente')
            alt=after.marcar(j,obs,row['tick']);new[i]=dict(j,destino=alt)
            changes[old['via']+' -> '+alt['via']]+=1
            if old['via']!=alt['via'] or 'confirmacao118' in alt:
                motives[alt['motivo']]+=1
                ids.append(dict(id=i,mercado=m,quadro=k,antes=old['via'],depois=alt['via'],
                    motivo=alt['motivo'],evidencia=alt.get('confirmacao118')))
        elif tag=='result':
            i=z['id'];j=jobs[i];res=done[i]['result'];frame=frames[j['start']]
            before.concluir(j,res,frame);after.concluir(new[i],res,frame)
    need(len(new)==len(jobs) and before.resumo()==r['sobrevivencia'],'triagem original divergente')
    return dict(escopo='Agenda e resultados fixos, sem recalcular descendência ou saldo composto.',
        transicoes=dict(changes),motivos=dict(motives),casos=ids,
        anterior=before.resumo()['mercados'],nova=after.resumo()['mercados'])

def laboratory(d,r,t,jobs,before,after):
    totals=defaultdict(Counter);skips=Counter();delta=Counter();pairs=0;trace=[]
    rows=read(d/'contrastes117.json')
    for row in rows:
        i=row['teste'];j=jobs[i];k=j['start'];p=j['alternative'];m=p['market']
        def selected(choices,tag='adaptado'):
            edit=choices[row['fonte']]['mudancas'][tag]
            return Science.mutate(p,edit) or Science.mutate(p,'prazo')
        orig=selected(before);alt=selected(after)
        variants={'controle117_2':orig,'r118':alt,'referencia':selected(after,'original')}
        variants.update({n:selected(after,n) for n in after[row['fonte']]['mudancas'] if n.startswith('sem_')})
        need(all(variants.values()),'mudança impossível')
        changed=orig!=alt;delta['mudancas']+=int(changed)
        moves={n:digest(v) for n,v in variants.items()}
        tests={digest(v):control(j,v) for v in variants.values()}
        if any(v['end']>r['frame'] for v in tests.values()):
            skips['janela_incompleta']+=1;continue
        if any(unsafe_horizon(t['frames'][k],m,v['end']-k,j['decision_ms'],MAX_GAP) for v in tests.values()):
            skips['funding']+=1;continue
        results={h:replay(t['specs'],t['frames'],v) for h,v in tests.items()}
        if any(not o['valid'] or guarded(o) or o['state'] not in ('flat','closed') for o in results.values()):
            skips['sem_execucao_comparavel']+=1;continue
        net={n:D(results[h]['flat_delta_native']) for n,h in moves.items()}
        states={n:results[h]['state'] for n,h in moves.items()}
        pairs+=1;z=totals[m];z['pares']+=1;z['alteradas']+=int(changed)
        for n,x in net.items():
            z[n]+=x;z[n+'_'+states[n]]+=1;z[n+'_positivas']+=int(x>0)
            if n=='r118':continue
            gain=net['r118']-x
            z['delta_vs_'+n]+=gain
            z['melhor_vs_'+n]+=int(gain>0)
            z['pior_vs_'+n]+=int(gain<0)
            z['lucro_superior_vs_'+n]+=int(gain>0 and net['r118']>0)
        trace.append(dict(id=i,mercado=m,quadro=k,politicas=moves,liquidos={n:str(v) for n,v in net.items()}))
    need(len(rows)==pairs+sum(skips.values()),'pares incompletos')
    return dict(escopo='Resultados isolados de laboratório. Mesma autora, início, orçamento e latência por par.',
        solicitadas=len(rows),mudancas=delta['mudancas'],pares=pairs,excluidas=dict(skips),
        moedas={'um':'USDT','spot':'USDT','cm':'BTC'},sha256=digest(trace),
        mercados={m:{n:str(v) if isinstance(v,D) else v for n,v in z.items()} for m,z in totals.items()})

def compare(d,r,t,mode):
    before={};after={}
    control_run=bridge(d,r,t,mode,False,recomendacoes=before)
    result=bridge(d,r,t,mode,True,recomendacoes=after)
    need(result['grupos']==control_run['grupos'] and set(before)==set(after),'agenda não pareada')
    result['versao']='R118'
    result['escopo']='Agenda original fixa. Simulações isoladas. Nenhum lucro composto ou publicação de pesos.'
    result['fundacao_r8']=mode=='completo'
    result['controle117_2']=dict(treino=control_run['novo'],decisoes=control_run['comparacao_na_nova_janela'])
    jobs={j['id']:j for j in lines(d/'agendados.jsonl')}
    result['triagem118']=triage(d,r,t,jobs)
    result['saidas118']=exits(d,t,jobs,r['frame'])
    result['laboratorio118']=laboratory(d,r,t,jobs,before,after)
    return result

def exits(d,t,jobs,last):
    """Contrafactual isolado. Preservar a proteção de risco, o prazo e todos os custos."""
    done={q['id']:q['result'] for q in lines(d/'episodios.jsonl')}
    counts=Counter();examples=[];markets=defaultdict(Counter)
    for i,j in jobs.items():
        if j['destino']['via']!='sonda' or i not in done:continue
        a=done[i]
        if not a['valid'] or a['state']!='closed':continue
        counts['encerradas']+=1
        triggers={v[1] for v in a['events']}
        if 'risk_trigger' in triggers:
            counts['risco']+=1;continue
        if 'exit_trigger' not in triggers:
            counts['prazo']+=1;continue
        counts['sinal']+=1
        m=j['policy']['market'];k=j['start'];b=control(j,dict(j['policy'],exit='0'))
        if b['end']>last or unsafe_horizon(t['frames'][k],m,b['end']-k,j['decision_ms'],MAX_GAP):
            counts['sem_janela']+=1;continue
        need(replay(t['specs'],t['frames'],j)==a,'sonda não reproduzível')
        alt=replay(t['specs'],t['frames'],b)
        if not alt['valid'] or guarded(alt) or alt['state']!='closed':
            counts['sem_par']+=1;continue
        need(a['fills'][0]==alt['fills'][0],'entrada divergente')
        old=D(a['flat_delta_native']);new=D(alt['flat_delta_native'])
        q=markets[m];q['pares']+=1;q['melhor']+=int(new>old);q['pior']+=int(new<old)
        q['positivas_sem_sinal_saida']+=int(new>0);q['delta']+=new-old
        examples.append(dict(id=i,mercado=m,com_saida=str(old),sem_sinal_saida=str(new),
                            prazo=j['policy']['hold'],fim=a['settled_at'],fim_alternativo=alt['settled_at']))
    return dict(contagens=dict(counts),casos=examples,mercados={
        m:{k:str(v) if isinstance(v,D) else v for k,v in q.items()} for m,q in markets.items()})
