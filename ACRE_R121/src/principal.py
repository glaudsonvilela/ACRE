"""Aplicativo local da missão Mercado. Nenhum diretório de outra versão entra nos imports."""
import argparse,contextlib,fcntl,getpass,hashlib,json,os,shutil,sys,tempfile,time,uuid,zipfile
from pathlib import Path
SRC=Path(__file__).resolve().parent
BASE=SRC.parent
SSD=Path('/mnt/sherlock-ssd')
ST=SSD/'ChainArtex-Cognition/ACRE-ST-040'
TARGET=ST/BASE.name
ATLAS=ST/'R10-DISCOVERY/treinamento/atlas_market/dev_v22_20230401_20231231'
def require(ok,why):
    if not ok:raise RuntimeError(why)
def fingerprint(root):
    root=Path(root);files={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        code,name=line.split('  ',1)
        require(len(code)==64 and name not in files and (root/name).resolve().is_relative_to(root),'manifesto')
        files[name]=code
    present=set()
    for p in root.rglob('*'):
        require(not p.is_symlink(),'link externo na instalação')
        if not p.is_file():continue
        name=p.relative_to(root).as_posix()
        if name=='SHA256SUMS':continue
        require(name in files and hashlib.sha256(p.read_bytes()).hexdigest()==files[name],'Arquivo divergente ou extra em '+name)
        present.add(name)
    require(present==set(files),'Pacote incompleto')
    return files
def installed():
    return SSD.is_mount() and ST.is_dir() and ST.resolve()==ST
def install():
    require(installed(),'Monte o SSD do projeto')
    require(BASE.name=='ACRE_R121','Extraia o ZIP mantendo a pasta ACRE_R121')
    target=ST/'ACRE_R121'
    require(not target.is_symlink(),'Destino não pode ser link')
    if target.exists():
        require(fingerprint(target)==fingerprint(BASE),'Outra instalação existe. Nenhum arquivo foi sobrescrito.')
    else:
        with tempfile.TemporaryDirectory(prefix='instalando-r121-',dir=ST) as temp:
            stage=Path(temp)/'motor'
            shutil.copytree(BASE,stage)
            require(fingerprint(stage)==fingerprint(BASE),'Cópia incompleta')
            os.rename(stage,target)
    print('R121_INSTALADA',target)
def storage():
    if installed():return ST/'R112-DADOS'
    return Path.home()/'ACRE-R112-DADOS'
def check():
    from verificar import tape_local
    from mentes import Minds,ID
    import unittest,teste,teste_chronos,teste_funding,teste_r112
    tape,ticks=tape_local()
    from conjunto import Ensemble
    from cerberos115 import Advisor,available
    print('R121',list(Ensemble().nets),'36.500.000 parâmetros | testes de regressão na CPU | aprendizagem PAPER')
    full=available()
    from cerberos117 import Adaptive
    a=Adaptive('completo' if full else 'cabecas')
    print('CERBEROS',a.identity)
    print('CERBEROS | instrumentos treináveis',a.learning.n,'| retenção matemática',len(a.learning.bench[1]),'pares')
    del a
    print('Fundação R8', 'verificada' if full else 'ausente. Para a hora com CERBEROS use a fundação do SSD.')
    print('CONTROLE',', '.join(Minds().nets),'MISSÃO',ID[:16],'QUADROS',len(tape['frames']))
    suite=unittest.defaultTestLoader.loadTestsFromModule(teste)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_chronos))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_funding))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r112))
    import teste_genius
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_genius))
    import teste_r113
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r113))
    import teste_r114
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r114))
    import teste_r115
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r115))
    import teste_r116
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r116))
    import teste_r117,teste_duplo_cm,teste_cobertura117,teste_r118,teste_r119
    import teste_r121
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r121))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r119))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r118))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_cobertura117))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_duplo_cm))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(teste_r117))
    result=unittest.TextTestRunner(verbosity=1).run(suite)
    require(result.wasSuccessful(),'Falha nos testes locais')
    print('R121_CHECK_OK',result.testsRun,'testes locais')
def summary(r):
    c=r['counts'];s=r['synergy'];a=r['api']
    print('Projetos',c.get('projects',0),'| agendados',c.get('scheduled',0),'| concluídos',c.get('completed',0),'| pendentes',r['pending'])
    print('Convites',c.get('invites',0),'| aceites',c.get('accepted',0),'| tarefas',c.get('tasks',0),'| créditos',s['paid'])
    print('GENIUS',r['genius']['finance'],'| buscas',c.get('searches',0),'| reusos',c.get('genius_reuse',0),'| substituições',c.get('replacements',0))
    if 'biblioteca' in r:
        b=r['biblioteca']
        print('GENIUS 84 | leituras totais',b['consultas'],'| fontes distintas',b['fontes_distintas'],
              '| novas distintas',b['novas_distintas'],'| filtros novos agendados',c.get('g84_scheduled',0),
              '| operações fechadas com filtro novo',c.get('g84_closed',0))
    if a.get('com_ficha'):print('Perguntas com ficha GENIUS',a['com_ficha'])
    if 'economia' in r:
        ledger=r['economia']
        print('Créditos por lucro | autores',ledger['lucro_autor'],'| equipe',ledger['lucro_ajudante'],
              '| reembolsos',ledger['reembolso'],'| por pesquisa e revisão',ledger['por_pesquisa']+ledger['por_revisao'])
    print('Cota de chamadas',a['limit'] if a['limit'] is not None else 'por demanda',
          '| erros',a.get('errors',0),'| rejeições',a.get('rejected',0),'| bloqueio',a.get('blocked_reason') or 'nenhum')
    print('API','SIMULADA' if a['simulated'] else 'REAL','| tentativas',a.get('calls',0),'| válidas',a.get('valid',0),'| aplicadas',a.get('applied',0),'| lucro superior' if r.get('configuration',{}).get('recente') or r.get('sobrevivencia') else '| superaram o controle',a.get('productive',0))
    pauses=r.get('chronos',{}).get('funding_paused_frames')
    if pauses:
        print('Funding | quadros com pausa',pauses,'| propostas adiadas',c.get('deferred_funding_um',0)+c.get('deferred_funding_cm',0),'| cancelamentos sem execução',c.get('funding_cancelled',0))
    eff=r.get('indicadores',{}).get('api',{}).get('resultados',{})
    if eff:
        print('API | lucrativas',eff.get('lucrativas',0),'| acima do controle com lucro',eff.get('lucro_superior',0),
              '| perdas reduzidas',eff.get('perda_reduzida',0),'| perdas evitadas',eff.get('perda_evitada',0))
    if r.get('sobrevivencia'):
        print('Laboratório separado | execuções',c.get('laboratorio_fechadas',0),'| formigas que testaram',r['sobrevivencia']['pesquisadoras_com_execucao'])
        print('Carteira PAPER | sondas',r['sobrevivencia']['contagens'].get('sonda_closed',0),'| uso regular',r['sobrevivencia']['contagens'].get('carteira_closed',0))
    if 'ciencia115' in r:
        q=r['ciencia115'];tr=q['treino']
        print('Treino em PAPER | parâmetros',tr['parametros'],'| passos aceitos',tr['aceitos'])
        print('Evidências anteriores',q['herdadas'],'| pesquisa',q['contagens'],'| erro de previsão',q['brier'])
        ce=q['cerberos'] or {}
        print('CERBEROS',ce.get('modo','desligado'),'| rodadas',ce.get('rodadas',0),'| consultas',ce.get('consultas',0))
        if ce.get('treino117'):
            x=ce['treino117']
            print('CERBEROS | aceitos',x['aceitos'],'| tentativas',x['tentativas'],'| recusas',x['recusas'])
            print('CERBEROS | grupos avaliados',x['grupos'],'| mudanças de instrumento',x['escolhas_diferentes'])
            print('CERBEROS | erro médio original e adaptado',x['mae'].get('original/mistura'),x['mae'].get('adaptado/mistura'))
            a=r.get('contribuicao117',{})
            print('Contraprovas financeiras no laboratório',a.get('pares',0),'| excluídas',a.get('excluidos',{}))
            if a:
                from reteste117 import differences
                contrast=differences(a)
                for name in ('original','sem_G1','sem_G2','sem_G3'):
                    if name in contrast:
                        print('CERBEROS |',name,'| instrumentos diferentes',contrast[name]['instrumento_diferente'],
                              '| estratégias diferentes',contrast[name]['diferentes'])
            for m,table in a.get('mercados',{}).items():
                print(m,a['moedas'][m],'| diferenças líquidas do adaptado menos cada alternativa',{k:v['delta'] for k,v in table.items()})
    if r.get('financeiro116',{}).get('disciplina121'):
        print('R121 | formação e revisão',r['financeiro116']['disciplina121'])
    if r.get('runtime119'):
        print('R121 | dispositivo e tempos',r['runtime119'])
        print('R121 | currículo',r['financeiro116']['curso119']['temas'],'| simulações históricas',r['financeiro116']['curso119']['historico']['avaliacoes'])
    if 'financeiro116' in r:
        z=r['financeiro116']
        print('Perfis financeiros',z['perfis'],'| instrumentos usados',len(z['ferramentas']),'| comparações',z['pares'])
        print('Cadernos simulados de BTC Spot',z['horizontes'])
        print('Registros externos',z['externos'],'| fatos válidos no fim',z['disponiveis'])
    print('Auditoria',r['audit']['passed'],'| fechadas na carteira',sum(t['closed'] for t in r['markets'].values()),'| positivas',sum(t['positive'] for t in r['markets'].values()))
    for m,t in r['markets'].items():print(m,t['net'],'BTC' if m=='cm' else 'USDT')
def write_screen(engine,ui,status):
    from painel import snapshot
    from colonia import save
    state=snapshot(engine,status);ui.show(state);save(engine.out/'quadro.json',state)
    print(status,'| ciclo',engine.tick,'| projetos',engine.c['projects'],'| simulações',engine.c.get('completed',0),
          '| API',engine.agora.c['calls'],'| GENIUS',len(engine.cards),'| contratos pagos',engine.c['paid_tasks'],flush=True)
def capture(out,ui,atlas,dex,proc,secret=None,variant='r121'):
    from r111_chronos import Session,verify_public_origin
    from colonia import save
    from pesquisa import Research
    from conjunto import Ensemble
    from fechamento import closed,finalize,stage,now_ms
    from verificar import verify
    from mentes import Minds
    paid=bool(secret);seconds=3600 if paid else 240
    root=out/'CHRONOS';root.mkdir(parents=True,mode=0o700)
    print('SESSÃO',out,'| segundos de pesquisa',seconds,flush=True)
    ui.data=b'{}';ui.stage='Aguardando CHRONOS'
    minds=Ensemble()
    from fontes116 import Public,local,now
    from genetica116 import read
    custom=local(out.parent/'contexto116.json');provider=Public()
    feed=None;engine=None
    try:
        previous=out.parent/('memoria-121-'+variant+'.json')
        if paid and previous.is_file():
            from fechamento import sha
            ref=read(previous);folder=out.parent/ref['dir']
            require(folder.resolve().parent==out.parent.resolve() and not folder.is_symlink() and folder.name.endswith('-60min'),'referência de fontes')
            report=folder/'relatorio.json';require(sha(report)==ref['report'],'versão do contexto')
            archive=folder/'insumos116.json';require(sha(archive)==read(report)['financeiro116']['insumos'],'fonte anterior alterada')
            recent=[row for _,row in read(archive)['contexto'] if row['tipo']=='fato' and row['vence_ms']>now()]
            custom=recent[-100:]+custom
        batch=provider.poll(now(),wait=True)
        print('Contexto BTC | históricos', [q['tipo'] for q in batch if q['tipo']!='fato'],'| campos públicos',[q['campo'] for q in batch if q['tipo']=='fato'],'| anteriores e locais',len(custom))
        feed=Session(root,reference=paid)
        from saude_chronos import cm_status
        last_cm=cm_status(root)
        print(last_cm or 'COIN-M | conferindo conexões',flush=True)
        reader=feed.reader
        engine=Research(out,reader.header['specs'],reader,reader.session,live=True,atlas=atlas,dex=dex,key=secret,
                      seconds=seconds,limit=None if paid else 4,minds=minds,variant=variant,contexto116=[[0,row] for row in custom+batch],provider116=provider)
        engine.planned_ticks=149 if paid else 12
        t0=time.monotonic();begin=now_ms();due=0;interval=seconds/(149 if paid else 12)
        while True:
            elapsed=time.monotonic()-t0
            if elapsed>=seconds:break
            require(proc.poll() is None,'Fork encerrado')
            if elapsed<due:
                if engine.agora.pending and paid:engine.agora.poll()
                time.sleep(min(.25,due-elapsed));continue
            k=feed.refresh()-1
            previous_cm=cm_status(root)
            if previous_cm and last_cm!=previous_cm:print(previous_cm,flush=True)
            last_cm=previous_cm
            engine.step(k,elapsed)
            write_screen(engine,ui,'running')
            if variant=='r121_cerberos' and engine.tick%6==0:
                l=engine.science.learn117
                print('CERBEROS | grupos',l.samples,'| tentativas',sum(l.tries.values()),
                      '| aceitos',sum(l.accept.values()),'| etapa',l.reason,
                      '| em avaliação',{m:v['observados'] for m,v in engine.science.cer.progress().items()},flush=True)
            due=max(due+interval,time.monotonic()-t0+.1)
        ended=time.monotonic()-t0
        k=feed.refresh()-1
        write_screen(engine,ui,'selando')
        tape=feed.finish(defer_audit=True)
        print(cm_status(root),flush=True)
        # A auditoria demorada de eventos ocorre somente após o recibo de close.
        extra=dict(mode='paper_nvidia' if paid else 'pilot',elapsed=ended,started_ms=begin,
                   source='CHRONOS',branch=variant,atlas=True,
                   fork=dict(manifest=dex[1]['manifest_sha256'],pin=dex[1]['pin'],local=True))
        closed(engine,k,tape,extra,ui)
        report=finalize(out,tape,ui)
        summary(report)
        return report
    except BaseException as ex:
        if engine is not None:
            with contextlib.suppress(Exception):
                write_screen(engine,ui,'interrompido')
                status=dict(error=type(ex).__name__,tick=engine.tick,status='recovery_available' if (out/'fecho.json').exists() else 'incomplete')
                if type(ex).__name__=='FeedStopped':status['chronos']=str(ex)
                save(out/'interrupcao.json',status)
        raise
    finally:
        provider.close()
        if feed is not None:
            if not feed.closed:feed.abort()
            else:feed.reader.close()
        if engine:
            if getattr(engine,'runtime119',None):engine.runtime119.stop()
            if engine.agora.worker:engine.agora.worker.shutdown(wait=True,cancel_futures=True)
            engine.agora.key=None
            for file in (engine.journal,engine.ledger,engine.proposals):
                if not file.closed:file.close()
def check_pilot(r):
    if r.get('variant') in ('r117_cerberos','r118_cerberos','r118_custo_cerberos','r119_cerberos','r121_cerberos'):
        from treino117 import TOTAL
        from cerberos115 import HASH
        ce=r['ciencia115']['cerberos']
        require(ce['fundacao']==HASH and ce['treino117']['treinaveis']==TOTAL and
                r['audit'].get('cerberos117',{}).get('validado'),'Piloto sem CERBEROS íntegro')
    c=r['counts'];api=r['api']
    require(r['audit']['passed'] and r['audit'].get('financeiro116',{}).get('validado') and r['tick']==12 and r['chronos']['passed'] and r['chronos']['frames']>=240 and r['elapsed']>=240 and
        r.get('variant') in ('r117','r117_cerberos','r118','r118_cerberos','r118_custo_cerberos','r119','r119_cerberos','r121','r121_cerberos') and r.get('financeiro116') and r['financeiro116']['ferramentas'] and r.get('online_training') and r.get('ciencia115') and r.get('sobrevivencia') and r['economia']['reembolso']==0 and
        api['simulated'] and 0<api.get('applied',0)<=api.get('calls',0)<=4 and c.get('dex_batches',0)==c.get('dex_replay_matches',0)>0 and
        all(c.get(k,0)>0 for k in ('atlas','invites','accepted','tasks','searches','independent_replays','projects','complete_trades'))
        and c.get('scheduled_chaos',0)>0 and c.get('mv43',0)>0 and r['networks']['parameters']==36500000 and r['genius']['finance']>0 and r['population']==100 and not r['orders_real'],'Piloto sem cobertura suficiente. API real não iniciada.')
def profile(option):
    from cerberos115 import available
    if option=='nao':return 'r121'
    present=available()
    if option=='sim' and not present:
        from cerberos115 import R8
        raise RuntimeError('Fundação original do CERBEROS não localizada em '+str(R8)+'. Campanha não iniciada.')
    return 'r121_cerberos' if present else 'r121'
def check_coverage(live,session):
    from treino117 import NAMES
    from reteste117 import coverage
    ce=live['ciencia115']['cerberos']
    audit=live['audit']['cerberos117']
    tr=ce['treino117']
    require(audit['validado'] and audit['grupos']==tr['grupos'] and
            audit['tentativas']==sum(tr['tentativas'].values()),'Auditoria CERBEROS divergente')
    if coverage(tr)['completos']:return True
    missing=', '.join(n for n in NAMES if not tr['tentativas'].get(n))
    print('R121_COBERTURA_PARCIAL | hora auditada | pesos não publicados')
    print('Sem tentativa para',missing,'| grupos completos',tr['grupos'],'| esperas',tr.get('esperas',{}))
    print('Em avaliação',ce.get('em_avaliacao',{}))
    print('ZIP preservado',session.parent/('RESULTADOS_'+session.name+'.zip'),flush=True)
    return False

def market(mode,key,root,run,port,variant):
    from functools import partial
    if variant=='r121_cerberos':
        print('R121 | confirmação de sondas ativa | população fixa | revisão financeira individual ativa')
        print('CERBEROS_R121_ATIVO | R8 verificada | G1 + G2 + 3 G3 | 37.880.751 parâmetros compartilhados treináveis')
    else:print('SEM CERBEROS | somente as cinco redes principais')
    print('Perfil experimental',variant,'| PAPER | diagnóstico, reteste, gradientes e memória')
    capture_live=partial(capture,variant=variant)
    import validar_base_fork as fork
    from fontes import Atlas
    from r1115_fork import bind
    from r111_dex import DexFork
    from painel import Campus
    from saude_chronos import disk_check,pilot
    import websockets,web3,requests
    require(installed() and root==ST/'R112-DADOS','Ambiente do SSD necessário')
    require(websockets.__version__=='15.0.1','Necessário websockets 15.0.1 no ambiente R6')
    require(fork.ANVIL.is_file(),'Anvil ausente no SSD')
    disk_check(root)
    require(ATLAS.is_dir(),'Arquivo ATLAS V22 não localizado')
    with contextlib.closing(Atlas(ATLAS)) as atlas, Campus(port) as ui:
        require(fork.OUT.resolve()==fork.OUT,'Destino de teste redirecionado')
        folder=fork.OUT/run;folder.mkdir(mode=0o700,parents=True)
        pin=fork.get_pin();fork.verify_pin(pin);fork.write_new(folder/'pin.json',pin)
        print('Bloco Base finalizado',pin['number'],'| Anvil local 127.0.0.1:18545')
        with fork.local_fork(pin,folder) as proc:
            cert=fork.validate(folder,pin)
            d=DexFork(folder/'r111_dex_manifest.json');bind(d,cert)
            r=pilot(capture_live,root,run,ui,atlas,(d,cert),proc)
            check_pilot(r);print('R121_PILOTO_OK')
            if mode=='teste':
                if not key:
                    require(sys.stdin.isatty(),'Informe a chave NVIDIA somente no terminal local')
                    key=getpass.getpass('NVIDIA_API_KEY local (oculta) > ').strip()
                require(key and not any(ch.isspace() for ch in key),'Chave inválida')
                require(proc.poll() is None,'Fork encerrado')
                live=capture_live(root/(run+'-60min'),ui,atlas,(d,cert),proc,key)
                require(live['elapsed']>=3600 and live['audit']['passed'] and live['chronos']['frames']>=3600,'Campanha curta')
                require(not live['api'].get('blocked_reason'),'Serviço externo suspenso. Consulte o diagnóstico do relatório.')
                require(live['api'].get('answered',0)>0 and live['api'].get('applied',0)>0,'API sem aplicação, resultado parcial')
                require(live['tick']==149 and live['networks']['parameters']==36500000 and live['counts'].get('scheduled_chaos',0)>0,'Campanha sem cobertura integral')
                if variant=='r121_cerberos' and not check_coverage(live,root/(run+'-60min')):
                    raise SystemExit(4)
                from continuidade115 import publish
                publish(root/(run+'-60min'),live)
                print('R121_PAPER_60MIN_OK',root/(run+'-60min'))
def execute():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['formar','hardware','retestar','install','check','estudos','replay','comparar','piloto','teste','painel','recuperar','execucao','ablacoes','analisar','diagnostico','captura'])
    p.add_argument('--cerberos',choices=['auto','sim','nao'],default=None)
    p.add_argument('--dispositivo',choices=['auto','cuda','cpu'],default='auto')
    p.add_argument('--porta',type=int,default=8062)
    p.add_argument('--busca')
    p.add_argument('--data')
    p.add_argument('--sessao',type=Path)
    p.add_argument('--bracos')
    p.add_argument('--contexto',type=Path,help='Insumos BTC locais para ensaio offline')
    p.add_argument('--ciclos',type=int)
    p.add_argument('--segundos',type=int,help='Duração de captura pública isolada, de 60 a 600 s')
    p.add_argument('--semente',type=int,default=42)
    p.add_argument('--referencia',action='store_true',help='Fita anterior de 3.610 quadros')
    p.add_argument('--campus',action='store_true')
    p.add_argument('--sem-quadro',action='store_true')
    args=p.parse_args();mode=args.mode;key=os.environ.pop('NVIDIA_API_KEY','') if mode=='teste' else ''
    if args.segundos is not None and (mode!='captura' or not 60<=args.segundos<=600):p.error('Use --segundos de 60 a 600 somente com captura')
    if args.cerberos is None:args.cerberos='sim' if mode=='teste' else 'auto'
    os.environ.pop('NVIDIA_API_KEY',None)
    require(1024<=args.porta<65536,'Porta inválida')
    fingerprint(BASE)
    if mode=='install':return install()
    sys.path.insert(0,str(SRC))
    import runtime119 as rt
    rt.configure(storage(),args.dispositivo)
    if mode=='hardware':
        from conjunto import Ensemble
        nets=Ensemble()
        runtime=rt.Runtime(nets)
        try:
            print('R121_DISPOSITIVO',runtime.device,runtime.reason,flush=True)
            print('Tempos de inferência, lote de oito exemplos, ms',rt.bench(nets.nets,runtime.device))
            print('R121_HARDWARE_OK',runtime.stats())
        finally:runtime.stop()
        return
    if mode=='check':
        if args.cerberos=='sim':profile('sim')
        return check()
    if mode=='estudos':
        import acervo,datetime
        require(args.busca,'Indique --busca com o tema')
        hits=acervo.full_search(args.busca,args.data or datetime.date.today().isoformat())
        print(json.dumps(hits,indent=2,ensure_ascii=False));return
    root=storage();require(root.resolve()==root,'Diretório redirecionado');root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if args.referencia:require(mode in ('replay','comparar','ablacoes') and not args.sessao,'Escolha uma única gravação')
    if args.sessao:require(mode in ('retestar','diagnostico','analisar','painel','recuperar','replay','comparar','ablacoes'),'Modo incompatível com --sessao')
    if args.contexto:require(mode in ('comparar','replay','ablacoes'),'Use o contexto local só em replay')
    if mode in ('teste','piloto'):
        require(args.ciclos is None and args.semente==42 and args.bracos is None and not args.sem_quadro,'Não alterar plano da captura')
    if mode=='diagnostico':
        from saude_chronos import diagnose
        return diagnose(root,args.sessao)
    if mode in ('painel','analisar'):
        matches=[p for p in root.glob('R121-*/**/relatorio.json') if (p.parent/'quadro.json').is_file()]
        if args.sessao:matches=[args.sessao/'relatorio.json']
        require(matches,'Nenhuma sessão R121 completa')
        recent=max(matches,key=lambda f:f.stat().st_mtime_ns)
        print(recent);summary(json.loads(recent.read_text()))
        if mode=='painel':
            from painel import Campus
            with Campus(args.porta) as ui:
                ui.show(json.loads((recent.parent/'quadro.json').read_text()))
                while True:time.sleep(1)
        return
    run='R121-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:7]
    with (root/'motor.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if mode=='formar':
            from formacao119 import build
            return build(root)
        if mode=='retestar':
            from reteste117 import retest
            require(args.ciclos is None and not args.bracos and args.cerberos!='nao' and args.semente==42,
                    'O reteste utiliza a sessão inteira com a fundação R8 do SSD')
            try:
                a=retest(root,args.sessao,root/('RETESTE_CERBEROS_'+run+'.json'))
            except (ValueError,OSError,KeyError) as exc:
                print('RETESTE INTERROMPIDO |',exc,file=sys.stderr)
                raise SystemExit(3) from exc
            if not a['novo']['completos']:raise SystemExit(4)
            return
        if mode=='captura':
            from saude_chronos import probe
            require(installed(),'Monte o SSD do projeto')
            return probe(root,run,args.segundos or 90)
        if mode=='recuperar':
            from fechamento import recover
            require(args.sessao is not None,'Indique --sessao /caminho/exato')
            return recover(args.sessao,root/(run+'-reconstruido'))
        if mode=='execucao':
            from economia import audit
            dst=root/(run+'-execucao')
            r=audit(dst);print('EXECUCAO_OK',r['case6357'],dst);return
        if mode in ('piloto','teste'):
            check()
            return market(mode,key,root,run,args.porta,profile(args.cerberos))
        from campanha import experiment,ARMS,Campus
        if args.bracos:
            arms=args.bracos.split(',')
            if any(x.endswith(('_cerberos','_g2')) for x in arms):profile('sim')
        else:
            variant=profile(args.cerberos)
            suffix='_cerberos' if variant=='r121_cerberos' else '' if args.cerberos=='nao' else '_cabecas'
            control='r121_controle'+suffix
            arms=[variant] if mode=='replay' else [control,'r121'+suffix]
            if mode=='ablacoes':
                arms+=['r121_sem_'+part+suffix for part in ('formacao','disciplina')]
        require(set(arms)<=set(ARMS) and len(set(arms))==len(arms),'Escolha sem repetição entre '+str(ARMS))
        require(not(args.campus and args.sem_quadro),'Escolha com ou sem painel')
        with Campus(args.porta) if args.campus else contextlib.nullcontext() as ui:
            if any(n.endswith('_cabecas') for n in arms):
                print('DIAGNÓSTICO SEM R8 | vetor latente nulo | resultados não representam o CERBEROS completo')
            experiment(root/(run+'-replay'),arms,args.semente,args.sessao,ui,args.ciclos,not args.sem_quadro,args.referencia,args.contexto)
if __name__=='__main__':
    try:execute()
    except KeyboardInterrupt:print('Sessão interrompida. Consulte os registros locais.');sys.exit(130)
    except BlockingIOError:print('Já existe uma sessão ativa no SSD.');sys.exit(2)
    except ValueError as exc:
        print('Validação interrompida |',exc,file=sys.stderr);sys.exit(3)
    except RuntimeError as exc:
        if type(exc).__name__!='FeedStopped' and not str(exc).startswith('Fundação original do CERBEROS não localizada'):raise
        print(str(exc),file=sys.stderr);sys.exit(3)
