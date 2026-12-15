"""R117. Refaz gradientes, registros de aconselhamento e contrastes financeiros sem alterar carteiras."""
from collections import Counter,defaultdict,deque
from decimal import Decimal as D
from types import SimpleNamespace
from r111_paper import need,PRODUCTS,digest
from cerberos117 import Adaptive
from ciencia115 import evidence,INVEST,Science
from colonia import control,guarded,unsafe_horizon,MAX_GAP
from r1115_execution import replay
from verificar import lines
from fechamento import durable,sha
from treino117 import Learning,mathematical,error

def attribution(d,t,jobs,done,choices,last):
    rows=[];totals=defaultdict(lambda:defaultdict(Counter));skip=Counter()
    for i,j in jobs.items():
        if j['origin']!='refutacao115':continue
        advice=choices.get(j['parents'][0])
        if not advice:continue
        if i not in done or not done[i]['other']:
            skip['pendente']+=1;continue
        p=j['alternative'];m=p['market'];s=j['start'];actual=done[i]['result'];other=done[i]['other']
        variants={};moves={};picks=advice['escolhas']
        for name,edit in advice['mudancas'].items():
            q=Science.mutate(p,edit)
            if q is None:q=Science.mutate(p,'prazo')
            need(q and q['market']==m,'contraste indefinido')
            variants[name]=q;moves[name]=digest(q)
        need(variants['adaptado']==j['policy'] and j['destino']['via']=='laboratorio','sugestão divergente')
        jobs0={digest(v):control(j,v) for v in [p,*variants.values()]}
        if any(v['end']>last for v in jobs0.values()):
            skip['janela_incompleta']+=1;continue
        if any(unsafe_horizon(t['frames'][s],m,v['end']-s,j['decision_ms'],MAX_GAP) for v in jobs0.values()):
            skip['funding']+=1;continue
        outcomes={k:replay(t['specs'],t['frames'],v) for k,v in jobs0.items()}
        need(outcomes[moves['adaptado']]==actual and outcomes[digest(p)]==other,'reteste sem reconciliação')
        if any(not v['valid'] or guarded(v) or v['state'] not in ('closed','flat') for v in outcomes.values()):
            skip['sem_execucao_comparavel']+=1;continue
        net={a:D(outcomes[h]['flat_delta_native']) for a,h in moves.items()}
        net['regra_anterior']=D(other['flat_delta_native']);x=net['adaptado']
        rows.append(dict(teste=i,fonte=advice['id'],mercado=m,autor=j['author'],quadro=s,moeda=actual['currency'],
            instrumentos=picks,mudancas=advice['mudancas'],liquido={k:str(v) for k,v in net.items()}))
        for k,y in net.items():
            if k=='adaptado':continue
            q=totals[m][k];q['pares']+=1;q['diferentes']+=int(moves.get(k,digest(p))!=moves['adaptado'])
            q['instrumento_diferente']+=int(k in picks and picks[k]!=picks['adaptado'])
            q['superior']+=int(x>y);q['inferior']+=int(x<y);q['lucro_superior']+=int(x>y and x>0)
            q['liquido']+=x;q['alternativa']+=y;q['delta']+=x-y
    save=d/'contrastes117.json';durable(save,rows)
    return dict(escopo='Contraprovas isoladas em laboratório. Delta do conjunto adaptado menos a alternativa, sem prêmio.',
        mercados={m:{k:{n:str(v) if isinstance(v,D) else v for n,v in c.items()} for k,c in z.items()} for m,z in totals.items()},
        moedas={'spot':'USDT','um':'USDT','cm':'BTC'},pares=len(rows),excluidos=dict(skip),sha256=sha(save))

def validate117(d,r,t):
    cfg=r['configuration'];c=r['ciencia115']['cerberos'];info=c['treino117']
    ad=Adaptive(cfg['cerberos'],cfg.get('relativo118',False));learner=ad.learning
    need(c['fundacao']==ad.identity['fundacao'] and (r['mode']=='replay' or cfg['cerberos']=='completo'),'fundação incompatível')
    if info['restaurado']:
        need(r['mode']=='paper_nvidia','pesos herdados indevidamente')
        learner.restore(d/'inicio117.pt',info['restaurado'],info['sha_inicial'])
    jobs={v['id']:v for v in lines(d/'agendados.jsonl')};done={v['id']:v for v in lines(d/'episodios.jsonl')}
    samples=defaultdict(list);choices={};expected=deque()
    e=SimpleNamespace(k=0,tick=0)
    def logger(tag,payload):expected.append((tag,e.k,e.tick,digest(payload)))
    e.log=logger
    logger('inicio117',learner.start());clocks=set();ready=set();sealed=False
    for ev in lines(d/'oracle.jsonl'):
        tag=ev['kind'];z=ev['data'];e.k=ev['frame'];e.tick=ev['tick']
        if tag=='fecho117':
            need(not sealed and not expected and len(clocks)==r['tick'] and e.k==r['frame'] and
                 e.tick==r['tick'] and z==dict(grupos=learner.samples),'fecho inválido do CERBEROS')
            sealed=True
            learner.step(e)
        elif tag=='mercado116':
            need(e.tick not in clocks,'ciclo CERBEROS repetido');clocks.add(e.tick)
            if e.tick%6==0:
                learner.step(e)
                for m in PRODUCTS:ad.refresh(e,m,samples[m])
        elif tag=='result':
            need(not sealed,'resultado após fecho')
            i=z['id'];j=jobs[i];q=done[i];res=q['result'];proof=q['proof']
            if not proof or not res['valid'] or res['state']!='closed':continue
            need(i not in ready and res['settled_at']<=e.k and q['frame']==e.k,'desfecho prematuro')
            ready.add(i)
            v=evidence(j,res,proof,e.k,t['frames'][j['start']]);m=v['mercado']
            obs=j['research']['observation'];samples[m].append((v,obs))
            numeric={k:D(x) for k,x in obs.items()}
            ad.observe117(e,m,v,numeric)
            if D(v['liquido'])<0 and j['origin'] not in INVEST:
                change='custo' if v['causa']=='taxas' else 'lado' if m!='spot' and v['causa']!='protecao' else 'prazo'
                ad.advise(m,numeric,v['direcao'],j['policy'],change,j['author'])
                if ad.comparison:
                    choices[proof]=dict(id=i,prova=proof,**ad.comparison);logger('sugestao117',choices[proof])
        elif tag in ('inicio117','ajuste117','bloco117','sugestao117','cerberos115'):
            need(expected and expected.popleft()==(tag,e.k,e.tick,digest(z)),'divergência CERBEROS em '+tag+' no quadro '+str(e.k))
    learner.check()
    need(sealed and not expected and ad.summary()==c and len(clocks)==r['tick'],'sumário CERBEROS divergente')
    meta=r['ciencia115']['continuidade']
    need(bool(meta)==(r['mode']=='paper_nvidia'),'checkpoint fora da campanha')
    if meta:
        verify=Learning(ad)
        verify.restore(d/'instrumentos117.pt',meta['instrumentos117'],info['sha_final'])
    # A segunda sequência é somente leitura. Não é usada como alvo nem como critério de aceite.
    unseen=mathematical(ad,seed=117911)
    retention={n:dict(original=error(learner.fixed[n],n,unseen),
                      final=error(net,n,unseen)) for n,net in learner.nets.items()}
    financial=attribution(d,t,jobs,done,choices,r['frame'])
    return dict(validado=True,retencao_externa=retention,casos_externos=len(unseen[1]),grupos=learner.samples,propostas=len(choices),pares=financial['pares'],
        passos=sum(learner.accept.values()),tentativas=sum(learner.tries.values())),financial
