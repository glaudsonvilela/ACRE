"""A auditoria pode recomeçar do recibo de fechamento, nunca reenvia uma consulta."""
import os,json,hashlib,shutil,signal,zipfile,tempfile,uuid,time,contextlib
from pathlib import Path
from r111_paper import need,digest,canonical,load_tape
from r111_chronos import verify_public_origin,verify_session,now_ms
from verificar import verify,lines
from economia import tape as recorded
from mentes import BASE

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def durable(path,obj):
    buf=(canonical(obj)+'\n').encode()
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,prefix='.pending-') as f:
        f.write(buf);f.flush();os.fsync(f.fileno())
    os.replace(f.name,path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def stage(out,name,ui=None):
    durable(out/'fase.json',dict(stage=name,at=now_ms()))
    print('R121',name,out.name,flush=True)
    if ui is not None:
        ui.stage=name
        data=json.loads(ui.data)
        if data:
            data['status']=name;data['emitido_ms']=now_ms()
            ui.show(data);durable(out/'quadro.json',data)
@contextlib.contextmanager
def defer_interrupt():
    # Em Linux, Ctrl+C é liberado após o gravador entregar o recibo. Não protege contra SIGKILL.
    mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGINT})
    try:yield
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
def closed(engine,k,t,extra,ui=None,hook=lambda name:None):
    d=engine.out
    with defer_interrupt():
        r=engine.close(k)
        r.update(extra)
        r.update(status='aguarda_auditoria',audit=None,tape=t['commitment'],sealed_frame=k,
                 closed_ms=now_ms(),build=sha(BASE/'SHA256SUMS') if (BASE/'SHA256SUMS').is_file() else 'development')
        durable(d/'provisorio.json',r)
        durable(d/'fecho.json',dict(sha256=sha(d/'provisorio.json'),head=r['oracle']['head'],tape=r['tape'],session=r['session']))
        if ui:
            from painel import snapshot
            ui.show(snapshot(engine,'aguarda_auditoria'))
        stage(d,'aguarda_auditoria',ui)
    hook('depois_close')
    return r
def verify_lab(d,r,t):
    from pesquisa import family,behavior,MODES,config,AVAILABLE_MS,reading,dateof
    from r111_paper import features,PRODUCTS
    from conjunto import NETS
    from economia import screen
    from collections import Counter
    import acervo,biblioteca
    from decimal import Decimal as D
    from sobrevivencia import lab
    chrono=t['frames']
    jobs={j['id']:j for j in lines(d/'agendados.jsonl')}
    done={q['id']:q for q in lines(d/'episodios.jsonl')}
    need(sum(1 for j in lines(d/'agendados.jsonl'))==len(jobs) and sum(1 for j in lines(d/'episodios.jsonl'))==len(done),'episódios duplicados')
    need(r['counts'].get('completed',0)==len(done) and r['pending']==len(jobs)-len(done),'contagem final')
    for m in PRODUCTS:
        rows=[v['result'] for i,v in done.items() if not lab(jobs[i]) and jobs[i]['policy']['market']==m and v['result']['state']=='closed']
        net=sum((D(u['flat_delta_native']) for u in rows),D(0))
        actual=r['markets'][m]
        need(len(rows)==actual['closed'] and net==D(actual['net']) and sum(D(u['flat_delta_native'])>0 for u in rows)==actual['positive']
            and sum((D(u['account']['fees']) for u in rows),D(0))==D(actual['fees']),'resultado agregado '+m)
    if 'variant' not in r:return dict(hf2=True)
    cfg=config(r['variant']);need(cfg==r['configuration'],'configuração')
    bound=json.loads((NETS/'par_chaos_s42.json').read_text())
    weights=dict(bound['controle']['arms'][cfg['scale']]['weights'])
    if cfg['chaos']:weights['chaos']=bound['chaos_peso']
    need(r['networks']['weights']==weights and r['online_training']==cfg.get('gradiente',False),'pesos')
    if cfg.get('ciencia'):
        from auditoria115 import verify115
        r['audit']['ciencia115']=verify115(d,r,jobs,done,chrono)
    p={m:[features(chrono,i,m,t['specs']) for i in range(1,8)] for m in PRODUCTS}
    reads=Counter();per_reader=Counter();booked=Counter();ended=Counter();notes={}
    ultima={};clock=[];seen=0;ledger=None;api={};links={};rows={};init=None;inputs=None
    for e in lines(d/'oracle.jsonl'):
        z=e['data'];k=e['kind'];at=e['frame']
        if k=='experimento':init=z
        elif k=='clock':clock.append(at);need(z['k']==at and chrono[at]['available']==z['asof'],'relógio')
        elif k=='inferencia':
            need(z['primeiro']==at-7 and z['ultimo']==at,'futuro')
            inputs={x['ator']:x for x in z['saidas']};seen+=len(inputs)
        elif k=='study':
            doc=z['ref'];need(z['asof']==chrono[at]['available'] and z['asof']>=AVAILABLE_MS,'leitura retroativa')
            actor=z['actor'];theme=biblioteca.topic(inputs[actor])
            need(cfg['archive'] in ('combined','literature'),'consulta sem permissão')
            expected=biblioteca.choose(theme,actor,per_reader[actor],z['asof'],r['variant'])
            if expected is None:
                theme=biblioteca.wording(theme,actor,per_reader[actor],z['asof'],r['variant'])
                expected=reading(theme,dateof(z['asof']))[0]
            need(z['query']==theme,'tema da consulta')
            need(doc==expected,'origem do estudo')
            per_reader[actor]+=1;reads[doc['id']]+=1
            links[actor]=(at,doc)
            if doc['id'] in biblioteca.INDEX:
                ultima[actor]=doc['id']
                base=inputs[actor]['program']
                if biblioteca.gate(doc,base['market'],base,chrono,at,t['specs']) is None:
                    notes[at,actor]=dict(actor=actor,project=inputs[actor]['projeto'],source=doc['id'],
                        question=doc['hipotese'],needs=doc['dados'],limit=doc['limite'],paper_filter=False)
        elif k=='research_note':
            need(notes.pop((at,z['actor']),None)==z,'anotação divergente')
        elif k=='schedule':
            j=jobs[z['id']];m=j['policy']['market'];meta=j['research']
            x=features(chrono,at,m,t['specs']);h=inputs[j['author']]
            need(h['x_sha']==meta['inputs'] and h['projeto']==j['project'] and digest(h['program'])==meta['program']
                 and meta['observation']=={key:str(v) for key,v in x.items()} and meta['screen']==screen(m,x,j['policy']['hold'])
                 and meta['family']==family(j['policy']) and meta['behavior']==behavior(j['policy'],p[m]),'contexto científico')
            if j['origin']=='estudo':
                doc=meta['study'];code=doc['id']
                need((at,doc)==links.pop(j['author'],None) and doc['sha256'] in j['parents'],'fonte')
                if code in biblioteca.INDEX:
                    base=h['program'];pred=biblioteca.gate(doc,m,base,chrono,at,t['specs'])
                    need(pred is not None and j['alternative']==base and j['policy']==dict(base,signal=['if',pred,base['signal'],'0'])
                         and meta['statement']==doc['filtro_paper'],'filtro sem sustentação')
                booked[code]+=1
                if j['id'] in done and done[j['id']]['result']['state']=='closed':ended[code]+=1
            if j['origin']=='chaos':need(h['chaos']['acao']=='sugerir' and j['alternative']==h['program'] and meta['g3']==h['chaos'],'CHAOS')
        elif k=='dispatch':
            if 'genius' in z:
                need(ultima.get(z['actor'])==z['genius'] and z['genius'] in z['request'],'ficha sem consulta')
            need(digest(z['request'])==z['prompt_sha256'],'pergunta');api[z['ref']]={key:z[key] for key in ('prompt_sha256','charge','reserve','actor','project','market','frame','tick','asof','dispatch_ms')}
            if z.get('genius'):api[z['ref']]['genius']=z['genius']
        elif k=='lab_close':ledger=z
        elif k=='close':need(z['counts']==r['counts'] and z['pending']==r['pending'],'balanço final')
    need(not notes and init['library']==biblioteca.SHA and r['biblioteca']==biblioteca.describe(reads,booked,ended),'balanço de leituras')
    for name,series in [('read',reads),('scheduled',booked),('closed',ended)]:
        need(sum(v for code,v in series.items() if code in biblioteca.INDEX)==r['counts'].get('g84_'+name,0),'contagem G84')
    need(sum(reads.values())==r['counts'].get('literature_read',0) and sum(booked.values())==r['counts'].get('scheduled_estudo',0)
        and sum(ended.values())==r['counts'].get('study_tested',0),'estudos')
    need(init['models']==r['networks'] and init['variant']==r['variant'] and init['catalog']==acervo.hashfile(acervo.CAT),'identidade')
    need(ledger and ledger['instantes']==digest(clock) and len(clock)==r['tick'] and clock==json.loads((d/'instantes.json').read_text())
         and ledger['contas']==digest(json.loads((d/'cientistas.json').read_text())) and seen==r['counts']['mv43'],'contas')
    need(ledger['learning']==r['learning'] and ledger['pairs']==r['studies'] and ledger['distinct']==r['novelty']['families'] and ledger['patterns']==r['novelty']['patterns'],'pesquisa')
    calls=json.loads((d/'api.json').read_text())
    need(len(api)==len(calls) and set(api)=={z['ref'] for z in calls},'inventário da API')
    need(sum('job' in z for z in calls)==r['api'].get('applied',0) and
         sum(bool(z.get('productive')) for z in calls)==r['api'].get('productive',0),'totais da API')
    need(sum('genius' in x for x in calls)==r['api'].get('com_ficha',0),'consultas com ficha')
    for z in calls:
        need(z.get('genius')==api[z['ref']].get('genius'),'vínculo de fonte da pergunta')
        need(all(z[key]==val for key,val in api[z['ref']].items()),'identidade API')
        need(z['simulated']==r['api']['simulated'] and z['asof']<=z['frame']<=z['answer_frame'],'cronologia da API')
        if cfg.get('recente'):
            need(z['frame']==z['asof'],'oferta antiga')
            if 'job' in z:need(0<=z['application_ms']-chrono[z['asof']]['available']<=40000,'sugestão antiga')
        if 'job' in z:
            j=jobs[z['job']]
            need(j['project']==z['project'] and j['policy']['market']==z['market'] and j['start']-z['asof']<=90 and z['application_ms']==j['decision_ms'],'aplicação')
    return dict(inputs=seen,cycles=len(clock),unique_frames=len(set(clock)),api_dispatch=len(api),markets=True)
def bundle(d,hook=lambda name:None):
    final=d.parent/('RESULTADOS_'+d.name+'.zip')
    need(not final.exists(),'ZIP final já existe')
    tmp=final.with_suffix('.'+uuid.uuid4().hex+'.part')
    names={}
    with zipfile.ZipFile(tmp,'x',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for p in sorted(d.rglob('*')):
            need(not p.is_symlink(),'link na saída')
            if not p.is_file() or p.name.startswith('.') or p.name in ('fase.json','chronos_capture.log','stop.request') or p.name.endswith(('-shm','-wal','.part')):continue
            name=p.relative_to(d).as_posix()
            if name.startswith('CHRONOS/') and p.name not in ('saude_cm.json','tape.json','session.json','sealed.json','frames.sqlite','tape.cm.events.jsonl.gz','tape.um.events.jsonl.gz','tape.spot.events.jsonl.gz'):continue
            if p.parent==d and p.suffix not in ('.json','.jsonl'):continue
            if p.parent!=d and name.split('/')[0] not in ('GENIUS','projetos','CHRONOS'):continue
            names[name]=sha(p);z.write(p,name)
            if len(names)==2:hook('durante_zip')
        z.writestr('CONTEUDO.sha256',''.join(h+'  '+k+'\n' for k,h in names.items()))
    with zipfile.ZipFile(tmp) as z:
        need(z.testzip() is None and all(hashlib.sha256(z.read(k)).hexdigest()==h for k,h in names.items()),'ZIP corrompido')
    with tmp.open('rb') as f:os.fsync(f.fileno())
    os.link(tmp,final);tmp.unlink()
    print('ARQUIVO PARA ANÁLISE',final,flush=True)
    return final

def finalize(d,t,ui=None,recovered=False,hook=lambda name:None,pack=True):
    orig=json.loads((d/'fecho.json').read_text());r=json.loads((d/'provisorio.json').read_text())
    need(sha(d/'provisorio.json')==orig['sha256'] and orig['head']==r['oracle']['head'] and r['status']=='aguarda_auditoria'
        and orig['tape']==r['tape']==t['commitment'] and r['session']==orig['session'],'recibo provisório')
    stage(d,'auditando',ui)
    hook('durante_auditoria')
    start=time.monotonic()
    verify_public_origin(t)
    if r['mode'] in ('paper_nvidia','pilot'):
        need((d/'CHRONOS'/'sealed.json').is_file(),'falta selo')
        r['chronos']=verify_session(d/'CHRONOS',t)
    elif r.get('source')=='referencia3610':
        from verificar import tape_local
        need(t['commitment']==tape_local()[0]['commitment'],'fita de referência')
    elif r.get('source')=='b4c0720':
        need(t['commitment']=='383d6255405b60f10a5e3f3a419b1ee950058d6a2e68afcbbbc4d3ec0d8dfcb6','fita')
    else:need(r['mode']=='replay' and r['source']=='sessao_selada','origem')
    check=None
    if r.get('configuration',{}).get('financas'):
        from auditoria116 import validate116
        t,check=validate116(d,r,t)
    r['audit']=verify(d,t,r);r['audit']['research']=verify_lab(d,r,t)
    if check:r['audit']['financeiro116']=check
    if r.get('configuration',{}).get('aprende117'):
        from auditoria117 import validate117
        r['audit']['cerberos117'],r['contribuicao117']=validate117(d,r,t)
    from indicadores import collect
    r['indicadores']=collect(d,t,r)
    r['status']='reconstruido_offline' if recovered else 'auditado'
    r['recovered']=recovered
    r['audit_seconds']=round(time.monotonic()-start,4)
    r['audit_build']=sha(BASE/'SHA256SUMS') if (BASE/'SHA256SUMS').is_file() else 'development'
    r['duration_to_audit_s']=None if recovered else (now_ms()-r['started_ms'])/1000
    durable(d/'relatorio.json',r)
    if ui:stage(d,'auditoria_aprovada',ui)
    if pack:
        stage(d,'empacotando',ui)
        bundle(d,hook)
    stage(d,'reconstruido_offline' if recovered else 'complete',ui)
    return r

def recover(src,dst):
    src=Path(src).resolve(strict=True);dst=Path(dst).resolve()
    need(src.is_dir() and not dst.exists() and not dst.is_relative_to(src) and not dst.is_relative_to(BASE),'destino exclusivo')
    need(not any(p.is_symlink() for p in src.rglob('*')),'link inesperado')
    missing=[n for n in ('fecho.json','provisorio.json','oracle.jsonl','pendentes.json','api.json','agendados.jsonl','episodios.jsonl') if not (src/n).is_file()]
    if not missing:
        provisional=json.loads((src/'provisorio.json').read_text())
        required=['selecao.json','contratos.json','GENIUS/catalogo.json','instantes.json']
        if 'variant' in provisional:required+=['cientistas.json','tempo.json']
        if provisional.get('source') not in ('b4c0720','referencia3610'):required+=['CHRONOS/tape.json']
        if provisional.get('mode') in ('paper_nvidia','pilot'):
            required+=['CHRONOS/'+n for n in ['frames.sqlite','session.json','sealed.json',*('tape.'+m+'.events.jsonl.gz' for m in ('spot','um','cm'))]]
        missing+=[n for n in required if not (src/n).is_file()]
    if missing:raise ValueError('Parcial, sem aprovação. Faltam '+', '.join(missing))
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('*.part','*.tmp','*-shm','relatorio.json','fase.json'))
    r=json.loads((dst/'provisorio.json').read_text())
    if r.get('source')=='b4c0720':t,_=recorded()
    elif r.get('source')=='referencia3610':
        from verificar import tape_local
        t,_=tape_local()
    else:t=load_tape(dst/'CHRONOS/tape.json')
    if (dst/'quadro.json').exists():
        screen=json.loads((dst/'quadro.json').read_text());screen['status']='reconstruido_offline_pendente'
        durable(dst/'quadro.json',screen)
    result=finalize(dst,t,recovered=True,pack=False)
    if (dst/'quadro.json').exists():
        screen['status']='reconstruido_offline';durable(dst/'quadro.json',screen)
    bundle(dst)
    return result
