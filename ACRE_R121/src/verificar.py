"""Releitura independente da cadeia, vínculos, carteiras e decisões."""
from pathlib import Path
import gzip,json
from decimal import Decimal as D
from collections import Counter
from r111_paper import validate_tape,digest,need,PRODUCTS
from r111_chronos import verify_public_origin
from r1115_execution import Order,replay,RULES
from r111_wallet import WalletBook
from mentes import BASE,ID
from colonia import control,money,save
from funding import guarded,unsafe_horizon
from r111_chronos import MAX_GAP

def tape_local():
    with gzip.open(BASE/'dados'/'mercado_publico.json.gz','rt') as f:tape=validate_tape(json.load(f,parse_float=D))
    verify_public_origin(tape)
    ticks=json.loads((BASE/'dados'/'instantes.json').read_text())
    need(len(ticks)==149 and ticks==sorted(set(ticks)) and 5<=ticks[0] and ticks[-1]<len(tape['frames']),'instantes')
    return tape,ticks
def lines(p):
    with p.open() as f:
        for line in f:yield json.loads(line)
def verify(out,tape,report):
    out=Path(out);frames=tape['frames'];spec=tape['specs']
    need(report['mission']==ID and not report['orders_real'] and report['scope']=='paper','missão')
    need(report['session']==tape.get('chronos',{}).get('session_id',tape['commitment']),'sessão')
    book=WalletBook('carry')
    from sobrevivencia import Sobrevivencia,lab
    from r1115_execution import GESTAO,atraso
    from r111_paper import features
    from types import SimpleNamespace
    cfg=report.get('configuration',{})
    vida=Sobrevivencia() if cfg.get('capital') else None
    if cfg.get('ciencia'):
        from ciencia115 import Vida115
        if cfg.get('merito119'):
            from selecao119 import Vida119
            vida=Vida119(frames)
        elif cfg.get('custos118'):
            from decisao118 import Vida118
            vida=Vida118(frames)
        else:vida=Vida115()
    slots=set()
    prev=digest([ID,report['session'],report['seed'],report['arm']]);cursor=-1
    jobs={j['id']:j for j in lines(out/'agendados.jsonl')}
    done={q['id']:q for q in lines(out/'episodios.jsonl')}
    pend=json.loads((out/'pendentes.json').read_text())
    need(set(jobs)==set(range(1,len(jobs)+1)) and len(jobs)==report['counts'].get('scheduled',0),'inventário')
    from creditos import Audit
    financial=report.get('configuration',{}).get('financial',False)
    audit=Audit(out,jobs,done) if financial else None
    commits={};proofs={};received=set();finished=set();replayed=0;reviews=0;reused=0
    for n,r in enumerate(lines(out/'oracle.jsonl'),1):
        h=r.pop('hash');t=r['kind'];v=r['data']
        need(n==r['seq'] and prev==r['prev'] and h==digest(r) and cursor<=r['frame']<len(frames),'cadeia')
        cursor=r['frame'];prev=h
        if report.get('variant','').startswith('r121'):
            need(t!='selection' and (t!='birth' or (r['tick']==0 and not v['parents'])),'troca de identidade proibida')
        if audit:audit.apply(t,v,r['tick'])
        if t=='schedule':
            j=jobs[v['id']];i=j['author']
            need(j['id'] not in commits and j['mission']==ID and digest(j)==v['sha'] and j['start']==cursor and j['rules']==RULES,'compromisso')
            need(j.get('gestao')==(GESTAO if cfg.get('tempos') else None),'gestão divergente')
            if vida:
                need(i not in slots,'teste simultâneo')
                slots.add(i)
                obs=features(frames,cursor,j['policy']['market'],spec)
                need(vida.marcar(j,obs,r['tick'])==j.get('destino'),'alocação sem prova anterior')
            else:need('destino' not in j,'alocação fora do braço')
            hold=max(j['policy']['hold'],j['alternative']['hold'] if j['alternative'] else 0)
            need(not unsafe_horizon(frames[cursor],j['policy']['market'],1+hold+atraso(j),j['decision_ms'],MAX_GAP),'janela de funding')
            need(j['wallet_start']==book.start(i,j['policy']['market'],cursor),'saldo inicial')
            if j['origin'] in ('genius','transfer','qualification','peer_recombine'):
                key,pr=j['parents'];need(pr in proofs and proofs[pr]['policy']==key,'fonte não revisada')
                if j['origin']=='peer_recombine':need((i,pr) in received,'recibo ausente')
                reused+=1
            commits[j['id']]=h
        elif t=='review':
            j=jobs[v['job']];r0=done[v['job']]
            need(v['commitment']==commits[j['id']] and r0['proof']==h and digest(r0['result'])==v['result'] and v['policy']==j['policy_hash'],'revisão')
            need(len(set([j['author']]+v['reviewers']))==3 and r0['reviewers']==v['reviewers'],'revisão própria')
            if guarded(r0['result']) or guarded(r0['other']):
                need(v['delta'] is None,'contrafactual suspenso por funding')
            proofs[h]=v;reviews+=1
        elif t in ('receipt','teach'):
            need(v['proof'] in proofs and proofs[v['proof']]['policy']==v['policy'],'prova')
            if t=='teach':need((v['sender'],v['proof']) in received,'transmissão sem recibo')
            received.add((v['id'],v['proof']))
        elif t=='selection':
            i=v['retired'];child=v['child']
            if vida:
                def ranking(who):return list(vida.score(SimpleNamespace(id=who,market=v['market']),book.state(who,v['market'])['frozen']))
                need(i not in slots and v['score']==ranking(i) and v['parent_scores']==[ranking(x) for x in v['parents']],'seleção sem mérito econômico')
                vida.herdar(i,child)
            for m in PRODUCTS:
                if (i,m) in book.rows:book.rows[child,m]=dict(book.rows[i,m])
            if i in book.last_end:book.last_end[child]=book.last_end[i]
        elif t=='result':
            idx=v['id'];j=jobs[idx];record=done[idx];main=record['result'];alt=record['other']
            need(idx not in finished and idx in commits and record['frame']==cursor and main['settled_at']<=cursor,'cronologia')
            need(digest(main)==v['hash'] and replay(spec,frames,j)==main and digest(alt)==v['control'],'reprodução')
            need((not main['valid'] and not record['proof']) or record['proof'] in proofs,'prova do resultado')
            if vida:
                slots.remove(j['author'])
                vida.concluir(j,main,frames[j['start']])
            if not lab(j):book.settle(j['author'],j,main)
            if j['alternative'] is not None:
                trial=Order(spec,frames,control(j,j['alternative']))
                need(trial.advance(frames,cursor)==alt,'contrafactual')
            finished.add(idx);replayed+=1
    need(prev==report['oracle']['head'] and n==report['oracle']['events'] and t=='close','selo final')
    need(set(jobs)==set(commits) and set(done)==finished and len(pend)+len(done)==len(jobs),'itens ausentes')
    for k,row in pend.items():
        j=jobs[row['job']];o=Order(spec,frames,j)
        need(j['author']==int(k) and j['id'] not in finished and o.advance(frames,cursor) is None and o.open_state()==row['state'],'pendência')
    need(book.report()==report['wallet'],'carteiras')
    if vida:
        stats=vida.resumo()
        if cfg.get('disciplina121'):
            from disciplina121 import MISSION
            stats['objetivo']=MISSION
        need(stats==report['sobrevivencia'] and stats['mercados']['laboratorio']==report['laboratorio'],'balanço de pesquisa')
        need(slots=={int(k) for k in pend},'propostas abertas')
    if report.get('variant','').startswith('r121'):
        need(report['counts']['births']==report['population'] and not report['counts'].get('replacements',0)
             and not json.loads((out/'selecao.json').read_text()),'alteração de população')
    catalog=json.loads((out/'GENIUS/catalogo.json').read_text());seen=set()
    need(catalog['mission']==ID and not catalog['eligible_for_teaching'],'identidade do catálogo')
    for m,names in catalog['by_market'].items():
        for h in names:
            card=json.loads((out/'GENIUS/financas'/(h+'.json')).read_text())
            need(card['mission']==ID and digest(card['policy'])==h==card['id'] and not card['teaching_eligible'] and card['market']==m,'GENIUS')
            for occ in card['occurrences']:
                idx=occ['id'];j=jobs[idx]
                need(j['policy_hash']==h and j['project']==occ['project'] and idx not in seen,'vínculo')
                if idx in done:
                    r=done[idx]['result'];v=money(r)
                    need(occ['status']==r['state'] and occ['net']==(str(v) if v is not None else None) and occ.get('proof')==done[idx]['proof'],'ficha divergente')
                else:need(occ['status']=='pending','pendente')
                seen.add(idx)
    need(seen==set(jobs) and len(checked:={j['policy_hash'] for j in jobs.values()})==report['genius']['finance'],'catálogo incompleto')
    if audit:audit.finish(report)
    for c in json.loads((out/'contratos.json').read_text()):
        if c.get('paid',0):
            idx=c['job'];row=done[idx]
            need(c['proof']==row['proof'] and c['proof'] in proofs and jobs[idx]['contract']==c['id'] and c['helper'] not in [c['owner']]+row['reviewers'],'pagamento')
            need(not guarded(row['result']) and not guarded(row['other']),'pagamento na pausa de funding')
            d=money(row['result'])-money(row['other'])
            if financial:
                need(d>0 and str(d)==c['delta'] and money(row['result'])>0 and 0<c['paid']<=c['price'],'prêmio de equipe')
            else:need(d!=0 and str(d)==c['delta'] and c['paid']==round(c['price'] if d>0 else c['price']*.4,4),'preço')
    out_api=json.loads((out/'api.json').read_text())
    from agora import audit_calls
    audit_calls(out_api,report)
    for rec in out_api:
        if 'job' in rec:
            j=jobs[rec['job']]
            need(j['api']==rec['ref'] and rec['policy_hash']==j['policy_hash'] and rec['answer_frame']<=j['start'],'aplicação da API')
            if (cfg.get('recente') or vida) and rec['job'] in done:
                row=done[rec['job']];v=money(row['result']);other=money(row['other'])
                need(rec.get('net')==(str(v) if v is not None else None) and rec.get('via')==j.get('destino',{}).get('via','carteira'),'atribuição da API')
                win=bool(row['proof'] and v is not None and v>0 and other is not None and v>other and not guarded(row['other']))
                need(rec.get('productive')==win,'lucro API divergente')
            if rec.get('productive'):
                row=done[rec['job']]
                need(not guarded(row['result']) and not guarded(row['other']),'mérito na pausa de funding')
                need(rec['proof'] in proofs and money(row['result'])>money(row['other']) and row['result']['state']=='closed','mérito API')
    return dict(passed=True,events=n,episodes=replayed,distinct_policies=len(checked),pairs_reviewed=reviews,
                archived=len(seen),reuse_links=reused,open_or_waiting=len(pend),tape=tape['commitment'],head=prev)
