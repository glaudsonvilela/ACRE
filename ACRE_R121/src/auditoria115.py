"""Checagem independente da cronologia científica, da atualização e do escopo do saldo."""
from collections import Counter,defaultdict
from decimal import Decimal as D
import math
from verificar import lines
from r111_paper import digest,need
from ciencia115 import INVEST,reason
from plasticidade import NAMES
from funding import paused

def verify115(path,report,jobs,done,frames):
    from fechamento import sha
    c=report['ciencia115'];train=c['treino'];cfg=report['configuration'];actors=set()
    need(train['ativos']==cfg['gradiente'] and train['parametros']==(36500000 if cfg['gradiente'] else 0),'contrato neural')
    ready={};proven={};seen=set();answers=set();scheduled=set();active={};infer=set();acts=set()
    course=None
    tries=Counter();ok=Counter();initial=None;last=None;weights={};agenda=Counter();blocks=set()
    markets={};deliveries=defaultdict(set);expected={};rounds=set();paused_slots=0
    forecasts=Counter();decisions=0;diagnostics={};memory=None
    for e in lines(path/'oracle.jsonl'):
        k=e['kind'];v=e['data'];f=e['frame'];tick=e['tick']
        if k=='birth':
            i=v['id'];need(i not in markets,'identidade repetida');actors.add(i);markets[i]=v['market']
        elif k=='selection':actors.remove(v['retired'])
        elif k=='receipt':
            who=v['id'];pr=v['proof']
            need(who in actors and who not in deliveries[pr],'destinatário repetido ou ausente')
            deliveries[pr].add(who)
        elif k=='funding_pause':
            need(paused(frames[f],v['market']),'pausa sem transição')
            blocks.add((tick,v['market']))
        elif k=='inferencia':
            z={(tick,q['ator']) for q in v['saidas']}
            need(len(z)==len(v['saidas']) and not z&infer and all(i in actors for _,i in z),'inferência duplicada')
            able={i for i in actors if not paused(frames[f],markets[i])}
            need(len(actors)==report['population'] and {i for _,i in z}==able and tick not in rounds,'formiga fora da cobertura')
            need(all((tick,markets[i]) in blocks for i in actors-able),'pausa não registrada')
            rounds.add(tick);paused_slots+=len(actors-able)
            infer.update(z)
        elif k=='acao115':
            z=(tick,v['ator']);need(z in infer and z not in acts,'ação sem origem');acts.add(z)
        elif k=='formacao119':
            need(cfg.get('curso119') and course is None and tick==0 and initial,'início da formação')
            course=v
            if v['estado']=='aplicada':
                from formacao119 import TAPE,SECOND,UNTIL,NAMES as MAIN
                need(cfg['formacao119'] and v['fontes']==[TAPE,SECOND] and v['ate']==UNTIL<frames[0]['available']
                     and {n:initial[n] for n in MAIN}==v['redes'] and not memory,'formação fora do tempo ou dos pesos')
            elif v['estado']=='continuidade':
                need(memory and memory['origem']==v['origem'],'carregamento sem continuidade')
            else:
                from formacao119 import UNTIL
                need(initial.keys()==report['networks']['weights'].keys() and not memory and
                     v['estado']==('controle' if not cfg['formacao119'] else 'bloqueada_por_data' if frames[0]['available']<=UNTIL else 'sem_formacao_local'),
                     'origem inicial desconhecida')
        elif k=='pesos_iniciais':
            need(initial is None and v['treinaveis']==train['parametros'],'inicialização')
            initial=v['sha'];weights=dict(initial)
        elif k=='memoria115':
            need(memory is None and v['ate']<frames[0]['available'] and v['quantidade']==c['herdadas'],'continuidade temporal')
            memory=v
        elif k=='heranca115':
            for proof in v['provas']:
                need(proof in proven,'herança sem experiência')
        elif k=='schedule':
            i=v['id'];j=jobs[i];d=j['destino'];g=j['research'];key=j['policy_hash'],d['direcao']
            if d['direcao']:
                need(key not in active,'experimento em duplicidade')
                active[key]=i
            if j['origin'] in INVEST:
                need(d['via']=='laboratorio' and j['parents'] and j['parents']==g['provas_alvo'],'experimento sem isolamento')
                for pr in j['parents']:
                    need(pr in proven and done[proven[pr]]['result']['settled_at']<f,'origem da pesquisa')
                if j['origin']=='replica115':
                    authors=set()
                    for pr in j['parents']:
                        old=jobs[proven[pr]]
                        need(old['policy']==j['policy'] and old['destino']['direcao']==d['direcao'],'replicação distinta')
                        if D(done[old['id']]['result']['flat_delta_native'])>0:authors.add(old['author'])
                    need(len(authors)>=2 and j['author'] not in authors,'replicação da própria autora')
                else:
                    prev=jobs[proven[j['parents'][0]]]
                    need(j['alternative']==prev['policy'] and sum(prev['policy'][a]!=j['policy'][a] for a in j['policy'])==1,'controle ou variável')
                    if j['origin']=='refutacao115':
                        need(prev['author']==j['author'] and prev['id'] in diagnostics,'refutação sem perda')
            if d['via']=='carteira':need(d['replicada'] and d['autoras']>=3,'replicação insuficiente')
            scheduled.add(i)
        elif k=='result':
            i=v['id'];j=jobs[i];res=done[i]['result'];d=j['destino']
            if d['direcao']:need(active.pop((j['policy_hash'],d['direcao']))==i,'reserva')
            if res['valid'] and v['proof']:
                ready[i]=f
                if res['state']=='closed':
                    eligible={a for a in actors if markets[a]==j['policy']['market']}-{j['author'],*done[i]['reviewers']}
                    expected[v['proof']]=min(3,len(eligible))
                    need(deliveries[v['proof']]<=eligible,'destinatários inelegíveis')
                    proven[v['proof']]=i;win=int(D(res['flat_delta_native'])>0)
                    for key in ('estimada','mercado'):
                        p=j['research']['prob115'][key];need(0<=p<=1,'probabilidade')
                        forecasts[key]+=(p-win)**2
                    forecasts['n']+=1
        elif k=='diagnostico115':
            i=v['id'];res=done[i]['result']
            need(i in ready and v['proof']==done[i]['proof'] and D(res['flat_delta_native'])<0 and v['causa']==reason(res)
                 and i not in diagnostics and v['controle']==jobs[i]['policy_hash'],'diagnóstico')
            diagnostics[i]=v
        elif k=='conclusao115':
            i=v['id'];need(i in done and i not in answers and v['provas']==jobs[i]['parents'] and v['proof']==done[i]['proof'],'conclusão')
            answers.add(i)
        elif k=='gradiente':
            name=v['rede'];ids=v['ajuste'];hold=v['guarda']
            need(cfg['gradiente'] and weights[name]==v['sha_antes'] and ids and hold and not set(ids)&set(hold),'passo neural')
            need(all(i in ready and ready[i]<=f for i in ids+hold) and max(ready[i] for i in ids)<min(jobs[i]['start'] for i in hold),'vazamento temporal')
            for i in ids+hold:
                job=jobs[i];s=done[i]
                if name=='daedalus':need(job['origin']=='daedalus' and job['policy_hash']==job['research']['program'],'autoria neural')
                if name=='chaos':need(job['origin']=='chaos' and s['other'] and s['other']['valid'],'controle CHAOS')
                else:need(s['result']['state']=='closed','estado para aprendizagem')
            need(all(math.isfinite(v[k]) for k in ('antes','depois_candidato','treino','norma','delta_l2')),'passo não finito')
            tries[name]+=1
            if v['aceito']:
                need(v['depois_candidato']<v['antes'] and 0<v['delta_l2']<=.000501 and v['sha_depois']!=weights[name],'atualização sem teste')
                ok[name]+=1
            else:need(v['sha_depois']==weights[name] and not v['delta_l2'],'rollback')
            weights[name]=v['sha_depois']
        elif k=='cerberos115':
            need(cfg.get('cerberos') and all(i in ready for i in v['ids']) and v['ate']<=f,'CERBEROS usou futuro')
            decisions+=1
        elif k=='fim_ciencia115':last=v
    if cfg.get('curso119'):
        need(course and report['formacao119']==course and report['runtime119']['dispositivo'] in ('cpu','cuda') and
             Counter(report['runtime119']['passos'])==tries,'balanço do processamento R119')
    need(rounds==set(range(1,report['tick']+1)) and len(acts)+paused_slots==report['population']*report['tick'],'ciclos incompletos')
    need(set(deliveries)==set(proven),'publicações divergentes')
    for proof,i in proven.items():
        j=jobs[i];same={a for a,m in markets.items() if m==j['policy']['market']}
        group=deliveries[proof];others={j['author'],*done[i]['reviewers']}
        need(len(group)==expected[proof] and group<=same and not group&others,'destinatários da prova')
    need(acts==infer and len(acts)==report['counts']['mv43'] and scheduled==set(jobs),'cobertura individual')
    need(last==c and initial==train['sha_inicial'] and set(weights)==set(NAMES) and weights==train['sha_final']
         and tries==Counter(train['tentativas']) and ok==Counter(train['aceitos']),'encadeamento neural')
    need(set(diagnostics)=={i for i in proven.values() if D(done[i]['result']['flat_delta_native'])<0},'perda sem diagnóstico')
    need(answers=={i for i in done if jobs[i]['origin'] in INVEST},'conclusão ausente')
    need(forecasts['n']==c['brier']['n'] and all(abs(forecasts[k]/max(1,forecasts['n'])-c['brier'][k])<1e-10 for k in ('mercado','estimada')),'calibração')
    if cfg.get('cerberos'):need(c['cerberos']['rodadas']==decisions,'rodadas CERBEROS')
    if c['herdadas']:need(memory,'memória sem origem')
    if c['continuidade']:
        meta=c['continuidade']
        need(sha(path/'memoria115.json')==meta['memoria'] and sha(path/'pesos115.pt')==meta['pesos'],'checkpoint divergente')
    return dict(identidades=len(markets),pausas=paused_slots,recibos=sum(map(len,deliveries.values())),acoes=len(acts),diagnosticos=len(diagnostics),respostas=len(answers),passos=sum(ok.values()),cerberos=decisions)
