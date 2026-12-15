"""Campus Vivo • fornece somente o quadro em memória e o HTML autocontido."""
import threading,contextlib,time
from collections import Counter
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from colonia import ROLES
from r111_paper import digest,canonical,need
def snapshot(e,status):
    c=e.c;g=e.agora;ants=[];recent=[]
    for a in e.agents.values():
        role=a.market
        if a.action in ('assist','coordinate','delegate'):role='team'
        elif a.action in ('qualify','challenge'):role='audit'
        elif a.action in ('read','archive','finding','source','doc_compare'):role='research'
        p=a.project
        ants.append(dict(id=a.id,parent=a.parents[0] if a.parents else None,parents=a.parents,gen=a.generation,credits=round(a.credits,4),merit=round(a.merit,4),
              activity=a.action,action_tick=e.tick,market=a.market,objective=p['objective'],fin_lab_turns=a.turns,fin_known=len(a.inbox),
              project=dict(id=p['id'],stage=p['stage'],goal=p['objective'],proposals=p['attempts'],evidence=len(p['evidence'])),
              policy_tag=(digest(e.pending[a.id]['job']['policy']) if a.id in e.pending else digest(a.policy) if a.policy else 'Sem política ativa')[:18],
              r111_specialty=dict(id=role,label=ROLES[role][0],color=ROLES[role][1],activity=dict(a.skills))))
        recent.append(dict(action=a.action,kind='activity',ant=a.id,tick=e.tick))
    wires=[q for q in e.wires if q['tick']>=e.tick-1 and q['ant'] in e.agents]
    bypair={(q['direction'],q['ant']):q for q in wires}
    links=sorted(bypair.values(),key=lambda l:l['seq'],reverse=True)
    head=dict(seq=e.seq,hash=e.head)
    sy=dict(active=[],invitations=[],pending=0,counts=dict(tasks=c['tasks'],transferred_credits=round(e.credits_paid,4)))
    for x in e.invitations.values():
        row={k:x[k] for k in ('owner','helper','project','task','id','tick','status')}
        row.update(state='invited' if x['status']=='invited' else 'active',tasks_done=int('submitted' in x),tasks_required=1,pay=x.get('price',x['offer']))
        sy['invitations' if x['status']=='invited' else 'active'].append(row)
    sy['pending']=len(sy['invitations'])
    stats=dict(novel_useful=c['supported'],simulations=c['completed'],counterexamples=c['worse'],proposals=c['scheduled'],
               memory_received=c['peer_market_evidence_delivered'],memory_applied=c['genius_reuse']+c['peer_applied'],
               gateway_accepted=g.c['valid'],gateway_rejected=g.c['rejected'])
    summary=dict(oracle=head,recent=recent,stats=stats,peer_review=dict(pending=len(e.pending),pairs_closed=c['second_reviews'],promoted=0))
    chrono=dict(session_id=e.session,api_mock=e.api_mock,state=status)
    lab=None
    if hasattr(e,'actors'):
        historic={rec['ator']:rec for rec in e.records.values()}
        rows={}
        for i,b in e.biography.items():
            a=e.agents.get(i)
            rows[i]=dict(mercado=b['market'],pais=b['parents'],filhos=[j for j,c in e.biography.items() if i in c['parents']],
              creditos=round(a.credits,5) if a else None,
              maxima=str(e.book.peak[i]) if e.book and a else None,
              saldo=e.w.state(i,a.market)['balance'] if a else None,
              recibos=len(a.inbox) if a else 0,merito=round(a.merit,4) if a else 'inativo',tentativas=a.project['attempts'] if a else 0,
              ultimo=historic.get(i))
        if e.vida:
            for i,b in rows.items():
                u=e.vida.autores.get(i,{})
                b.update(liquido_pessoal=str(u.get('capital',0)),executadas=u.get('operacoes',0),testadas=u.get('testes',0))
        perf=e.perf[-1] if e.perf else dict(seconds=0,rss_kib=0)
        lab=dict(braco=e.variant,parametros=e.minds.report['parameters'],atores=rows,sugestoes=c['g3_sugerir'],
            usos=c['scheduled_chaos'],leituras=c['literature_read'],tempo=perf['seconds'],ram=round(perf['rss_kib']/1024))
        if getattr(e.finance,'school',None):
            lab['escola121']=e.finance.school.report()
            for i in e.agents:
                z=e.finance.school.books[i]
                rows[i]['disciplina121']=dict(licao=z['lembrete'] or 'explorar',ultimo=z['last'],
                    cautela=z['protecao'],erros=z['erros'],vitorias=z['vitorias'],revisoes=z['retorno'])
        if getattr(e,'runtime119',None):
            lab['r119']=dict(**e.runtime119.stats(),historico=e.finance.archive119.report()['avaliacoes'],
                 temas=dict(e.finance.use119),tipos=dict(e.finance.types119),formacao=e.initial119['estado'])
            for i,row in rows.items():
                if i in e.agents:row['especialidade119']=e.agents[i].notes.get('especialidade119')
        if e.vida:
            if getattr(e,'science',None):
                lab['ciencia115']=e.science.summary()
                for actor,b in rows.items():
                    b['investigacao']=e.science.last.get(actor)
                    b['plano']=e.science.research.get(actor,{}).get('mudanca')
            if getattr(e,'finance',None):
                from genetica116 import GENES,CAT,horizon
                fi=e.finance
                recent116=list(e.timeline[-48:])
                # Somente placares dos campos recentes. A série de preços é compartilhada por mercado.
                curves={m:{tag:[float(e.frames.snapshot.get((k,m),{}).get(tag)) if tag in e.frames.snapshot.get((k,m),{}) else None for k in recent116]
                            for tag in vals} for m,vals in e.frames.latest.items()}
                lab['fin116']=dict(catalogo=CAT,graficos=e.frames.chart,atuais=e.frames.latest,contexto=e.frames.facts,
                    pares=dict(fi.pairs),usos=dict(fi.kinds),horizontes=fi.ledger.summary(),serie=curves,
                    instantes=[e.frames[k]['available'] for k in recent116])
                for actor,b in rows.items():
                    genes=e.biography[actor]['genes']
                    b['financeiro116']=dict(genes={k:genes[k] for k in GENES},perfil=horizon(genes)[0],ultimo=fi.last.get(actor),
                        caderno=fi.ledger.slots.get(str(fi.seat.get(actor))))
            lab['carteira']={m:dict(net=str(z['net']),closed=z['closed'],positive=z['positive']) for m,z in e.totals.items()}
            lab['separacao']=dict(e.vida.resultados)
    return dict(emitido_ms=time.time_ns()//1000000,lab112=lab,format='ACRE-R1118',seed=e.seed,mode='REPLAY' if not e.live else 'PILOTO' if e.api_mock else 'PAPER',
        status=status,tick=e.tick,population=len(ants),ants=ants,finance=summary,synergy=sy,stats=dict(births=c['births'],deaths=c['replacements']),
        api=dict(mode='mock' if e.api_mock else 'real',quota_calls=g.limit,blocked_reason=g.blocked,pause_s=max(0,round(g.resume_at-time.monotonic())),calls=g.c['calls'],**{k:v for k,v in g.c.items() if k!='calls'}),
        r111=dict(chronos=chrono,counts=dict(c),pending=len(e.pending),asof=e.frames[e.k]['available'],dex=dict(ready=bool(e.dex)),
                  roles={k:dict(label=v[0],color=v[1]) for k,v in ROLES.items()}),
        r111_pok_visual=dict(session_id=e.session,tick=e.tick,head_seq=e.seq,head_hash=e.head,status='ok',links=links,counts=Counter(q['direction'] for q in wires)),
        economy=dict(pool_remaining=round(e.treasury,2)),
        genius=dict(library=dict(catalogued=len(e.cards),verified=sum(q['verified']>0 for q in e.cards.values()),lookups=c['searches'],reused=c['genius_reuse'])))
class Campus:
    def __init__(self,port=8060):
        self.data=b'{}';self.stage='Iniciando'
        html=Path(__file__).with_name('campus.html').read_bytes()
        panel=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                path=self.path.split('?')[0];typ='application/json'
                if path=='/':data=html;typ='text/html'
                elif path=='/state':data=panel.data
                elif path=='/startup':data=canonical(dict(stage=panel.stage,ready=0,total=1)).encode()
                elif path=='/r111-panel-version':data=b'"R117"'
                elif path=='/favicon.ico':self.send_response(204);self.end_headers();return
                else:self.send_error(404);return
                self.send_response(200);self.send_header('Content-Type',typ+'; charset=utf-8')
                self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)))
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Security-Policy',"connect-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
                self.end_headers()
                with contextlib.suppress(ConnectionError):self.wfile.write(data)
        self.server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
        self.port=self.server.server_port
    def __enter__(self):
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        print('Campus Vivo  http://127.0.0.1:%d/'%self.port,flush=True);return self
    def show(self,obj):
        need(obj.get('format')=='ACRE-R1118','Quadro incompatível')
        self.data=canonical(obj).encode()
    def __exit__(self,*args):
        self.server.shutdown();self.server.server_close();self.thread.join(3)
