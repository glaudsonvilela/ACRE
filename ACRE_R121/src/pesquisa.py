"""Medição da ciência individual e coletiva, com estado local a cada braço."""
from collections import Counter,defaultdict,deque
from functools import lru_cache
from decimal import Decimal as D
from datetime import datetime,timezone
import math, resource, time
import acervo,biblioteca
from creditos import Ledger
from sobrevivencia import Sobrevivencia,OBJETIVO,lab
from colonia import Colony,save,pick,money,compose,make_policy
from conjunto import Ensemble,capital,DOM
from economia import screen
from r111_paper import digest,need,evaluate,features,PRODUCTS
from r1115_execution import validate
from funding import paused
from r111_wallet import INITIAL
from mentes import ID
from r111_chronos import now_ms
AVAILABLE_MS=1797188760000
MODES={
 'r115':dict(capital=True,tempos=True,recente=True,ciencia=True,gradiente=True),
 'r115_fixo':dict(capital=True,tempos=True,recente=True,ciencia=True,gradiente=False),
 'r115_cerberos':dict(capital=True,tempos=True,recente=True,ciencia=True,gradiente=True,cerberos='completo'),
 'r115_cabecas':dict(capital=True,tempos=True,recente=True,ciencia=True,gradiente=True,cerberos='cabecas'),
 'r115_g2':dict(capital=True,tempos=True,recente=True,ciencia=True,gradiente=True,cerberos='g2'),
 'r114':{'capital':True,'tempos':True,'recente':True},
 'so_capital':{'capital':True},'so_janela':{'tempos':True},'so_fila':{'recente':True},
 'r114_sem_api':{'capital':True,'tempos':True,'recente':True,'queries':False},
 'r114_sem_selecao':{'capital':True,'tempos':True,'recente':True,'selection':'none'},
 'conjunto':{},'g84_controle':{'financial':False,'adaptive':False},'so_economia':{'adaptive':False},'so_nemotron':{'financial':False},'genius12':{},'genius12_rotativo':{},'olympus':{'chaos':False},'compacto':{'scale':'small'},'compacto4':{'scale':'small','chaos':False},
 'sem_selecao':{'selection':'none'},'global':{'selection':'global','financial':False},'por_mercado':{'selection':'market'},
 'sem_equipe':{'team':'none'},'so_sinal':{'team':'signal'},'so_saida':{'team':'exit'},'contrato_hf2':{'counter':'original'},
 'sem_busca':{'archive':'none'},'vazio':{'archive':'empty'},'literatura':{'archive':'literature'},'sessao':{'archive':'session'},
 'sem_retencao':{'personal':False},'filtro':{'filter':True},'sem_api':{'queries':False},'prompt_hf2':{'prompt':'old'}}
for _mode,_switch in {
 'r116':{},'r116_fixo':{'gradiente':False},'r116_sem_genes':{'genetica':False},'r116_sem_indicadores':{'instrumentos':False},
 'r116_cerberos':{'cerberos':'completo'},'r116_g2':{'cerberos':'g2'}
}.items():
    MODES[_mode]={**MODES['r115'],'financas':True,'genetica':True,'instrumentos':True,'horizontes':True,**_switch}
MODES['r116_cabecas']={**MODES['r116'],'cerberos':'cabecas'}
for _mode,_switch in {'r117':{}, 'r117_cerberos':{'cerberos':'completo','aprende117':True},
                      'r117_cabecas':{'cerberos':'cabecas','aprende117':True}}.items():
    MODES[_mode]={**MODES['r116'],'versao117':True,**_switch}
MODES['r118']={**MODES['r117'],'custos118':True}
for _suffix in ('cerberos','cabecas'):
    _legacy=MODES['r117_'+_suffix]
    for _prefix,_decision,_cost in [('r118_',True,True),('r118_decisao_',True,False),('r118_custo_',False,True)]:
        MODES[_prefix+_suffix]={**_legacy,'relativo118':_decision,'custos118':_cost}
for _suffix in ('','_cabecas','_cerberos'):
    _baseline=MODES['r118_custo'+_suffix] if _suffix else MODES['r118']
    _full=dict(_baseline,curso119=True,formacao119=True,estrategias119=True,fluxos119=True,historico119=True,merito119=True)
    MODES['r119'+_suffix]=_full
    MODES['r119_motor'+_suffix]={**_full,**{k:False for k in ('formacao119','estrategias119','fluxos119','historico119','merito119')}}
    for _key in ('formacao','estrategias','fluxos','historico','merito'):
        MODES['r119_sem_'+_key+_suffix]={**_full,_key+'119':False}
    for _part,_school,_form in [('',True,True),('_controle',False,False),('_sem_disciplina',False,True),('_sem_formacao',True,False)]:
        MODES['r121'+_part+_suffix]=dict(_full,disciplina121=_school,taxas121=_school,formacao119=_form)
for _settings in MODES.values():_settings['selection']='none'
def config(name):
    need(name in MODES,'braço desconhecido')
    return dict(dict(scale='full',chaos=True,selection='none',team='both',counter='novel',archive='combined',
        personal=True,filter=False,queries=True,prompt='contract',financial=True,adaptive=True),**MODES[name])
def norm(x):
    if not isinstance(x,list):
        try:return format(D(x).normalize(),'f')
        except ArithmeticError:return x
    op=x[0];args=[norm(q) for q in x[1:]]
    if op in ('mul','add','min','max'):args.sort(key=str)
    if op=='neg' and isinstance(args[0],list) and args[0][0]=='neg':return args[0][1]
    return [op,*args]
def family(p):return digest([p['market'],norm(p['signal']),norm(p['exit']),p['hold'],p['wait'],p.get('entry_ticks')])
def behavior(p,probes):
    z=[]
    for x in probes:
        try:
            v=evaluate(p['signal'],x);w=evaluate(p['exit'],x)
            z.append([int(v>0)-int(v<0 and p['market']!='spot'),int(w>0)])
        except (ArithmeticError,ValueError):z.append(None)
    return digest([p['market'],z])
@lru_cache(256)
def reading(theme,day):
    found=acervo.search(theme,day,acervo.BASE/'genius/lsa.npz',k=3)
    return found
def dateof(stamp):return datetime.fromtimestamp(stamp/1000,timezone.utc).date().isoformat()
def quote(x):return {k:str(v) for k,v in x.items()}
def outcome(v):return int(D(v)>0)

class Research(Colony):
    def __init__(self,*args,variant='conjunto',**kw):
        self.science=None;self.variant=variant;self.cfg=cfg=config(variant)
        self.finance=None;self.init116={};self.runtime119=None;self.initial119=None
        events=kw.pop('contexto116',[]);provider=kw.pop('provider116',None)
        if cfg.get('financas') and kw.get('live') and kw.get('key'):
            from genetica116 import prior
            self.init116=prior(args[0].parent,variant,args[3],args[2][0]['available'])
        self.vida=Sobrevivencia() if cfg.get('capital') else None
        self.shadow={m:dict(closed=0,positive=0,net=D(0),fees=D(0)) for m in PRODUCTS}
        self.reads=Counter();self.per_reader=Counter();self.booked=Counter();self.ended=Counter()
        self.recall={};self.retired={};self.study=Counter();self.patterns=set();self.families=set();self.critique=set()
        self.actors=defaultdict(Counter);self.biography={};self.records={};self.observed={}
        self.memory_counts=defaultdict(Counter);self.learning=Counter();self.feedback={}
        self.timeline=[];self.perf=[];self.probes={};self.costs=Counter()
        self.task_only=cfg['team'] if cfg['team'] in ('signal','exit') else None
        if 'minds' not in kw:kw['minds']=Ensemble(cfg['scale'],cfg['chaos'])
        if cfg.get('curso119'):
            from runtime119 import Runtime
            from formacao119 import prepare
            self.initial119=prepare(kw['minds'],args[2][0]['available']) if cfg['formacao119'] else dict(estado='controle')
            self.runtime119=Runtime(kw['minds'])
        self.book=Ledger() if cfg['financial'] else None
        if not cfg['queries']:kw['limit']=0
        elif cfg['adaptive'] and 'limit' not in kw:kw['limit']=None
        super().__init__(*args,**kw)
        self.with_team=cfg['team']!='none';self.memory=cfg['archive'] in ('combined','session')
        self.evolve=False
        if cfg.get('ciencia'):
            from ciencia115 import Science,Vida115
            if cfg.get('merito119'):
                from selecao119 import Vida119
                self.vida=Vida119(self.frames)
            elif cfg.get('custos118'):
                from decisao118 import Vida118
                self.vida=Vida118(self.frames)
            else:self.vida=Vida115()
            self.science=Science(self)
            if self.runtime119:
                self.log('formacao119',self.initial119)
        if cfg.get('financas'):
            from genetica116 import Finance
            self.finance=Finance(self,events,provider)
        self.log('experimento',dict(version='R121.0' if variant.startswith('r121') else 'R119.0' if variant.startswith('r119') else 'R118.0' if variant.startswith('r118') else 'R117.0' if self.cfg.get('versao117') else 'R116.0' if self.finance else 'R115.0' if self.science else 'R114.0',variant=variant,config=self.cfg,models=self.minds.report,
            catalog=acervo.hashfile(acervo.CAT),library=biblioteca.SHA,clock='live' if self.live else 'replay-normalized',paper=True))
    def birth(self,*args):
        a=super().birth(*args)
        if self.vida:
            a.notes['missao']=OBJETIVO
            a.project['sobrevivencia']=OBJETIVO
        if self.cfg.get('curso119'):
            from estrategias119 import specialization
            a.notes['especialidade119']=specialization(a)
        if self.book:self.book.birth(a.id,a.market,a.credits)
        if self.science:self.science.birth(a,args[1] if len(args)>1 else ())
        self.biography[a.id]=dict(id=a.id,market=a.market,parents=a.parents,genes=a.genes,first=self.tick)
        return a
    def on_tick(self):
        self.timeline.append(self.k)
        if self.finance:self.finance.step()
        if self.science:self.science.tick()
        for actor,(due,trace,src,estimate) in list(self.recall.items()):
            if due>self.tick:continue
            del self.recall[actor];a=self.agents.get(actor)
            if a is None:self.learning['lost_by_selection']+=1;continue
            # Releitura sem Oráculo, caixa de entrada ou política. Apenas memória local.
            guess=a.notes.get('retained',{}).get(trace,.5)
            self.learning['delayed_n']+=1
            self.learning['delayed_match']+=int(guess==estimate)
            self.log('delayed_probe',dict(actor=actor,frame=self.k,concept=trace,receipt=False,prediction=guess,
                       expected_recall=estimate,original_frame=src,exact=guess==estimate))
        if not self.probes:
            self.probes={m:[features(self.frames,i,m,self.specs) for i in range(1,8)] for m in PRODUCTS}
        self.log('clock',dict(k=self.k,asof=self.frames[self.k]['available']))
    def step(self,k,clock):
        t=time.monotonic()
        if self.runtime119:
            self.runtime119.apply(self)
            if self.tick%6==0:self.runtime119.sample()
        super().step(k,clock)
        if self.science:self.science.learn.train()
        self.perf.append(dict(tick=self.tick,seconds=round(time.monotonic()-t,5),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        if self.runtime119:self.perf[-1]['runtime119']=self.runtime119.stats()
    def close(self,k):
        if self.runtime119:self.runtime119.apply(self)
        try:return super().close(k)
        finally:
            if self.runtime119:self.runtime119.stop()
    def generate(self,a,source):
        if source in ('daedalus','assist') and a.hint.get('program'):
            return validate(a.hint['program'])
        if source=='prometheus_mock':
            # Instrumento fixo de protocolo. A resposta não depende da rede ou do futuro.
            return make_policy(a.market,['neg','momentum5'],20)
        return super().generate(a,source)
    def question(self,a,st,obs):
        h=a.hint
        if h['reason'] in ('risco','pendencia','contexto_vencido') and h['route']=='consultar':
            self.c['meduza_conflict']+=1;return
        super().question(a,st,obs)
    def before_batch(self,agents):
        # Finalizar antes de preparar estado e pesos. Manter o projeto fixo até o fim do turno.
        for a in agents:
            p=a.project
            if (p['attempts']>=8 or p['qualified']) and not self.protected(a.id):
                self.terminate_project(a,'qualified' if p['qualified'] else 'completed')
                self.open_project(a);a.policy=None
                if self.vida:a.project['sobrevivencia']=a.notes['missao']
    def prepare_turn(self,a,obs):
        self.actors[a.id]['turns']+=1
        if self.w.state(a.id,a.market)['frozen']:self.actors[a.id]['frozen_cycles']+=1
        if a.id not in self.pending and self.w.can_start(a.id,a.market,self.k):self.actors[a.id]['opportunities']+=1
        if a.suggestion:
            ref,v=a.suggestion;r=self.agora.rows[ref]
            cap,frozen=capital(self,a)
            prazo=40 if self.cfg.get('recente') else 90
            if (r['project']!=a.project['id'] or r['market']!=a.market or self.k-r.get('asof',r['frame'])>prazo
                or ((self.live or self.cfg.get('recente')) and
                    (now_ms() if self.live else self.frames[self.k]['available'])-self.frames[r['asof']]['available']>prazo*1000)
                or cap<.07 or frozen or paused(self.frames[self.k],a.market)):
                a.suggestion=None;r.update(state='unapplied',discarded='context_or_safety',discard_frame=self.k)
                self.agora.c['unapplied']+=1;self.log('api_discard',r)
    def preferences(self,a,pri,free):
        h=a.hint
        if h['route']=='consultar':pri['question']+=.32
        if not free:return
        if self.finance and self.cfg['instrumentos']:
            pri['financeiro116']=.64*a.genes['indicator_selection']
        if self.vida:
            # A exploração acontece mesmo sem elegibilidade financeira.
            u=self.vida.autores[a.id]
            if u['capital']<=0:
                pri['optimize']+=.18;pri['symbolic']+=.13*a.genes['explore']
                if 'qualify' in pri:pri['qualify']+=.18
            if not u['testes'] and a.age>=6:pri['invent']+=.36*a.genes['explore']
        if h['constraint']!='livre':pri['risk']+=.22
        if h['chaos']['acao']=='sugerir':pri['associar']=.32*a.genes['explore']
        if self.cfg['archive'] in ('combined','literature'):
            if self.frames[self.k]['available']>=AVAILABLE_MS:pri['literatura']=.18*a.genes['archive']
            else:self.c['embargo']+=1
        if self.cfg['archive']=='empty':
            pri['consulta_vazia']=.18*a.genes['archive']
        # Somente a memória pessoal de experiências próprias altera a preferência.
        if self.cfg['personal']:
            fam=family(h['program']);past=self.memory_counts[a.id,fam]
            if past['n'] and past['wins']*2<past['n']:
                pri['challenge']+=.18;self.c['personal_action']+=1
            learned=a.notes.get('retained',{}).get(fam)
            if learned is not None:
                pri['challenge' if learned<.5 else 'invent']+=.12
                self.c['cultural_action']+=1
        if self.cfg.get('disciplina121'):
            self.finance.school.priors(a.id,pri)
    def branch(self,a,action,obs):
        h=a.hint;g=h['chaos'];base=h['program'];m=a.market
        if action=='associar':
            dest=g['associacao'];doc=None;origin='chaos';statement=g['hipotese']
            a.notes['associations'][DOM.index(dest)]+=1
            parents=[digest(base),digest(g)]
        else:
            topic=biblioteca.topic(h)
            day=dateof(self.frames[self.k]['available'])
            # Catálogo de formação selado após a gravação b4. Sem retroagir na fita antiga.
            if self.frames[self.k]['available']<AVAILABLE_MS:
                self.c['embargo']+=1;return None
            stamp=self.frames[self.k]['available']
            doc=biblioteca.choose(topic,a.id,self.per_reader[a.id],stamp,self.variant)
            if doc is None:
                topic=biblioteca.wording(topic,a.id,self.per_reader[a.id],stamp,self.variant)
                docs=reading(topic,day)
                if not docs:self.c['no_document']+=1;return None
                doc=docs[0]
            self.reads[doc['id']]+=1;self.per_reader[a.id]+=1
            self.c['literature_read']+=1
            self.log('study',dict(actor=a.id,ref=doc,query=topic,asof=stamp))
            if doc['id'] in biblioteca.INDEX:
                self.c['g84_read']+=1
                a.notes['ultima_ficha']=doc['id']
                pred=biblioteca.gate(doc,m,base,self.frames,self.k,self.specs)
                if pred is None:
                    self.c['g84_context' if not doc['filtro_paper'] else 'g84_missing']+=1
                    a.notes.setdefault('perguntas',{})[doc['id']]=doc['hipotese']
                    self.log('research_note',dict(actor=a.id,project=a.project['id'],source=doc['id'],
                        question=doc['hipotese'],needs=doc['dados'],limit=doc['limite'],paper_filter=False))
                    return None
                try:p=validate(dict(base,signal=['if',pred,base['signal'],'0']))
                except ValueError:self.c['composition_limit']+=1;return None
                a.notes['study']=doc
                return p,base,'estudo',[digest(base),doc['sha256']],doc['filtro_paper']
            dest={'1011.6402v3':'fluxo','1512.03492v1':'profundidade','1808.03668v6':'fluxo','1412.4503v3':'spread',
                  '2108.09750v1':'basis','2212.06888v7':'funding','1904.04912v3':'tendencia','1905.05023v1':'volatilidade',
                  '2407.16103v2':'reversao','2208.06046v6':'volatilidade','1105.3115v5':'spread','1601.00991v3':'reversao'}[doc['id']]
            if (dest=='basis' and m!='um') or (dest=='funding' and m=='spot'):
                self.c['unsupported_source']+=1;return None
            statement=doc['hipotese'];origin='estudo';parents=[digest(base),doc['sha256']]
            a.notes['study']=doc
        # As condições são hipóteses locais testáveis, não fórmulas atribuídas aos artigos.
        gate={'fluxo':['gt',['abs','trade_imbalance'],'0.5'],'tendencia':['gt',['abs','momentum5'],'spread'],
           'reversao':['lt',['mul','momentum1','momentum5'],'0'],'spread':['lt','spread','volatility'],
           'volatilidade':['gt','volatility','0.0001'],'funding':['gt','funding','0'],'basis':['gt','basis','0']}
        if dest=='profundidade':
            q=self.frames[self.k]['quotes'][m]
            ratio=min(sum(float(n) for _,n in q[s][:5]) for s in ('asks','bids'))/max(1e-10,max(sum(float(n) for _,n in q[s][:5]) for s in ('asks','bids')))
            predicate='1' if ratio>=.5 else '0'
        else:predicate=gate[dest]
        try:p=validate(dict(base,signal=['if',predicate,base['signal'],'0']))
        except ValueError:self.c['composition_limit']+=1;return None
        return p,base,origin,parents,statement
    def propose(self,a,action,obs):
        if action=='consulta_vazia':
            self.c['empty_lookups']+=1
            self.log('empty_lookup',dict(actor=a.id,project=a.project['id'],frame=self.k))
            return False
        return super().propose(a,action,obs)
    def admit(self,a,action,policy,obs):
        cap,frozen=capital(self,a)
        if cap<.07 or frozen or paused(self.frames[self.k],a.market):
            self.c['capital_or_funding_veto']+=1;return False
        if action=='instrument' and self.live:
            ref,_=a.suggestion
            if now_ms()-self.frames[self.agora.rows[ref]['asof']]['available']>(40000 if self.cfg.get('recente') else 90000):return False
        if self.science and self.science.veto(a,action,policy,obs):return False
        if self.cfg['filter'] and not screen(a.market,obs,policy['hold'])['passes']:
            self.c['filter_veto']+=1
            self.log('filter_veto',dict(actor=a.id,policy=policy,frame=self.k,cost=screen(a.market,obs,policy['hold'])))
            return False
        return True
    def annotate(self,a,j,obs,statement):
        p=j['policy'];f=family(p);b=behavior(p,self.probes[a.market]);h=a.hint
        need(h['bound_project']==j['project'],'projeto trocado após a inferência')
        fresh=b not in self.patterns
        self.patterns.add(b);self.families.add(f)
        doc=a.notes.get('study') if j['origin']=='estudo' else None
        g=h['chaos']
        refute=doc['refutacao'] if doc else (g['refutacao'] if j['origin']=='chaos' else h['refute'])
        criterion='Não superar o controle líquido no par observado. Exigir replicação em janela independente.'
        j['research']=dict(family=f,behavior=b,first_pattern=fresh,asof=self.k,observation=quote(obs),statement=statement,
            screen=screen(a.market,obs,p['hold']),objective=a.project['objective'],refute=refute,criterion=criterion,
            focus=h['focus'],route=h['route'],reason=h['reason'],metis=[h['action'],h['constraint']],
            program=digest(h['program']),g3=g,study=doc,inputs=h['x_sha'])
        self.records[j['id']]=dict(ator=a.id,quadro=self.k,projeto=j['project'],mercado=a.market,origem=j['origin'],
            hipotese=statement,politica=p,refutacao=refute,base=j['parents'],custo=j['research']['screen'],observacao=quote(obs),
            redes=[h['focus'],h['route'],h['action'],h['constraint'],g.get('associacao')],estado='pendente')
        if self.vida:
            self.records[j['id']]['destino']=j['destino']
            self.records[j['id']]['objetivo_economico']=a.notes['missao']
        if doc:
            self.booked[doc['id']]+=1
            if doc['id'] in biblioteca.INDEX:self.c['g84_scheduled']+=1
            self.records[j['id']]['estudo']={k:doc[k] for k in ('id','titulo','pagina')}
        a.notes['last_id']=j['id']
        self.actors[a.id]['scheduled']+=1
        if j['contract']:
            c=self.contracts[j['contract']]
            c.update(initial=j['alternative'] or p,combined=p,distinct_family=family(j['alternative'] or p)!=f)
        # Uma predição antes de ver o retorno. Sem olhar resultados em aberto.
        key=(a.id,f);past=self.memory_counts[key]
        if past['n']:self.feedback[j['id']]=('retencao',(1+past['wins'])/(2+past['n']))
        else:
            q=self.memory_counts[a.id,'context',a.market,h['focus']]
            if q['n']:self.feedback[j['id']]=('transferencia',(1+q['wins'])/(2+q['n']))
        if j['id'] in self.feedback:
            stage,value=self.feedback[j['id']]
            self.log('blind_prediction',dict(actor=a.id,id=j['id'],kind=stage,estimate=value,baseline=.5,receipt=False))
        retained=a.notes.get('retained',{}).get(f)
        if retained is not None:
            j['research']['retained']=retained
        if self.finance:self.finance.annotate(j,a)
        if self.science:self.science.annotate(j,a,obs)
    def payable(self,j,d,c):
        if self.cfg['counter']=='original':return True
        if not c['distinct_family']:return False
        key=(family(j['alternative']),family(j['policy']),c['task'])
        novel=key not in self.critique;self.critique.add(key)
        if not novel and d<0:self.c['duplicate_counterproof']+=1;return False
        if d<0:self.c['novel_counterproof']+=1
        return True
    def award(self,a,channel,points):
        k={'audit':'revision','team':'team','research':'science'}.get(channel,'market')
        self.actors[a.id][k]+=points
        if self.book and k=='market':
            a.skills[channel]+=1
            return
        super().award(a,channel,points)
    def review(self,item):
        j=item['job'];a=self.agents[j['author']];r=item['main'];s=self.actors[a.id]
        super().review(item)
        if self.vida:
            self.vida.concluir(j,r,self.frames[j['start']])
            if self.finance:self.finance.learn(j,r,item['other'])
            if self.science:self.science.observe(j,r,item['other'],item['occ'].get('proof'))
            a.notes['liquido_proprio']=str(self.vida.autores[a.id]['capital'])
            # Só a decisão prospectiva pode autorizar uso regular da carteira.
            if item['occ'].get('replication')=='supported' and not j['destino']['replicada']:
                item['occ']['replication']='aguarda_confirmacao'
                a.project['qualified']=False;self.c['supported']-=1
                self.persist(j['policy_hash']);self.save_project(a)
        row=item['occ'];d=row.get('delta');d=D(d) if d is not None else None
        v=money(r);h=j['research'];key=h['family'];rec=self.records[j['id']]
        rec.update(estado=r['state'],resultado=row['net'],taxas=r.get('account',{}).get('fees'),prova=row.get('proof'),revisores=row.get('reviewers',[]),delta=row.get('delta'))
        if d is not None:
            self.study[(j['origin']+'_par')]+=1;self.study[j['origin']+('_melhor' if d>0 else '_pior' if d<0 else '_igual')]+=1
            a.notes['disagree']=d<0
            if v==0 and d>0:s['useful_skip']+=1
            if v<0 and d>0:s['loss_reduction']+=1
            if d<0:s['refutation']+=1
        if v is not None and r['state']=='closed':
            if 'retained' in h:
                self.learning['receipt_forward_n']+=1
                self.learning['receipt_forward_brier_sum']+=(h['retained']-outcome(v))**2
            s['closed']+=1;s['wins']+=int(v>0);s['replicated']+=int(row.get('replication')=='supported')
            s['return_sum']+=float(r['return_native']);s['fees_relative']+=float(D(r['account']['fees'])/D(r['account']['initial']))
            if j['id'] in self.feedback:
                stage,yhat=self.feedback.pop(j['id']);self.learning[stage+'_n']+=1
                self.learning[stage+'_brier_sum']+=(yhat-outcome(v))**2
            if self.cfg['personal']:
                for q in [self.memory_counts[a.id,key],self.memory_counts[a.id,'context',a.market,h['focus']]]:
                    q['n']+=1;q['wins']+=outcome(v)
            s['new_behavior']+=int(h['first_pattern'])
            if j['origin']=='estudo':
                self.c['study_tested']+=1
                self.ended[h['study']['id']]+=1
                if h['study']['id'] in biblioteca.INDEX:self.c['g84_closed']+=1
    def search(self,a,peer=False):
        p=self.science.search(a,peer) if self.science else super().search(a,peer)
        if p and a.candidate:
            pid,pr=a.candidate
            rec=next(r for r in self.cards[pid]['occurrences'] if r.get('proof')==pr)
            q=self.memory_counts[a.id,family(p)]
            prior=(1+q['wins'])/(2+q['n']);post=(1+q['wins']+outcome(rec['net']))/(3+q['n'])
            self.log('receipt_probe',dict(actor=a.id,proof=pr,policy=pid,before=prior,with_receipt=post,
                no_receipt=prior,author=rec['author'],closed=rec['end'],online_training=False))
            self.learning['receipt_probe']+=1
            if a.id not in self.recall:
                self.recall[a.id]=(self.tick+3,family(p),self.k,post)
                if self.cfg['personal']:
                    a.notes.setdefault('retained',{})[family(p)]=post
            if rec['author']!=a.id:self.learning['cross_author']+=1
        return p
    def score(self,a):
        if getattr(self,'vida',None):
            return self.vida.score(a,self.w.state(a.id,a.market)['frozen'])
        if self.book:
            # A comparação ocorre dentro do mercado. O desempate científico nunca inverte o resultado econômico.
            s=self.actors[a.id];w=self.w.state(a.id,a.market)
            return (int(not w['frozen']),float(D(w['balance'])/D(INITIAL[a.market])-1),
                    (s['useful_skip']+s['loss_reduction'])/(5+s['opportunities']),
                    (s['science']+s['revision']+s['team']+.12*s['new_behavior']+.4*s['replicated'])/(5+a.turns))
        if self.cfg['selection']!='normalized':return a.score()
        s=self.actors[a.id];n=5+s['opportunities']
        return ((s['science']+.12*s['new_behavior']+.4*s['replicated']+.08*s['refutation']+s['team']+
                .15*s['useful_skip']+.12*s['loss_reduction']+s['market'])/n+s['revision']/(5+a.age)
                +20*s['return_sum']/(5+s['closed']))
    def finish_lab(self):
        if self.finance:self.finance.finish()
        if self.science:self.science.finish()
        save(self.out/'cientistas.json',{str(i):dict(b,account=dict(self.actors[i])) for i,b in self.biography.items()})
        save(self.out/'tempo.json',self.perf)
        save(self.out/'instantes.json',self.timeline)
        self.log('lab_close',dict(instantes=digest(self.timeline),contas=digest({str(i):dict(b,account=dict(self.actors[i])) for i,b in self.biography.items()}),
            distinct=len(self.families),patterns=len(self.patterns),learning=self.learning,pairs=self.study))
    def report(self):
        r=super().report()
        if self.book:r['economia']=self.book.report()
        if self.vida:
            r['sobrevivencia']=self.vida.resumo()
            r['laboratorio']=r['sobrevivencia']['mercados']['laboratorio']
            r['economia']['regra']='maximo_liquido_sem_reembolso_v2'
        r['biblioteca']=biblioteca.describe(self.reads,self.booked,self.ended)
        if self.finance:r.update(financeiro116=self.finance.done)
        if self.cfg.get('disciplina121'):
            from disciplina121 import MISSION
            r['sobrevivencia']['objetivo']=MISSION
        if self.runtime119:r.update(runtime119=self.runtime119.stats(),formacao119=self.initial119)
        if self.science:r.update(ciencia115=self.science.summary(),online_training=self.cfg['gradiente'])
        r.update(version='R121.0' if self.variant.startswith('r121') else 'R119.0' if self.variant.startswith('r119') else 'R118.0' if self.variant.startswith('r118') else 'R117.0' if self.cfg.get('versao117') else 'R116.0' if self.finance else 'R115.0' if self.science else 'R114.0',variant=self.variant,networks=self.minds.report,configuration=self.cfg,learning=dict(self.learning),
            novelty=dict(families=len(self.families),patterns=len(self.patterns),prefix=7),studies=dict(self.study))
        return r
