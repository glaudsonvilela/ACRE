"""Genética, seleção dos instrumentos e testes pareados. Todas as entradas novas têm tradução determinística."""
from pathlib import Path
from decimal import Decimal as D
from collections import Counter,defaultdict
import random,json,math
from copy import deepcopy
from tecnica116 import CAT,CAT116,TEC,FUND,refs
from r111_paper import digest,need
from r1115_execution import validate
from mercado116 import Frames
from horizontes116 import Portfolio,horizon
GENES=('trend','reversal','fundamental','onchain','patience','risk','timeframe','confirmation','contrarian','indicator_selection')
def genotype(seed,i,parents,enabled=True):
    rng=random.Random(91600+seed*1000003+i)
    return {name:round(max(.2,min(2.,rng.choice(parents)[name]+rng.gauss(0,.11) if parents else rng.uniform(.4,1.6))),5) if enabled else 1.
        for name in GENES}
def read(path):return json.loads(path.read_text())
def prior(root,variant,session,stamp):
    from fechamento import sha
    ptr=root/('memoria-121-'+variant+'.json')
    if not ptr.exists():return {}
    need(not ptr.is_symlink(),'referência de caderno')
    data=read(ptr);source=root/data['dir']
    need(not source.is_symlink() and source.resolve().parent==root.resolve() and source.name.endswith('-60min'),'caminho do caderno')
    report=source/'relatorio.json'
    need(not report.is_symlink() and sha(report)==data['report'],'relatório anterior modificado')
    r=read(report);file=source/'linhagens116.json'
    need(r['mode']=='paper_nvidia' and r['tick']==149 and r['status']=='auditado' and not r['orders_real']
         and r['variant']==variant and r['session']!=session and r['audit']['passed'] and r['audit']['financeiro116']['validado']
         and r['financeiro116']['ate']<stamp and not file.is_symlink() and sha(file)==r['financeiro116']['estado'],'origem ou cronologia do caderno')
    return read(file)
def extract(policy):return refs(policy['signal']) if policy else set()
def genes_add(e,i,parents):
    genes=genotype(e.seed,i,[b.genes for b in parents],e.cfg['genetica'])
    if not parents and e.init116:
        genes=e.init116['genes'][str(i)]
        need(set(genes)==set(GENES) and all(.2<=v<=2 for v in genes.values()),'genes anteriores')
    return genes
def available(p,obs):return extract(p)<=set(getattr(obs,'fx',{}))
def genotype_only(a):return {k:a.genes[k] for k in GENES}
def branch(actor,tick,seed,values,learned):
    g=actor.genes;m=actor.market
    rand=random.Random(seed*100000007+tick*100007+actor.id)
    options=[];scores=[]
    for tag,(value,sign) in sorted(values.items()):
        _,period,tool=tag.split('_',2);typ=CAT[tool][0]
        if abs(sign)<.025 or typ=='risk':continue
        slow=period in ('btc1','h1','d1','m5')
        pref=g['timeframe'] if slow else 1.9-.8*g['timeframe']
        stat=learned.get(tag,[0,0]);weight=math.exp(max(-1,min(1,stat[1]/(3+stat[0]))))
        options.append(tag);scores.append(max(.05,pref)*g.get(typ,1)*(.25+abs(sign))*weight)
    if not options:return None
    first=rand.choices(options,scores)[0];sig=first
    if len(options)>1 and rand.random()<min(.86,.38*g['indicator_selection']):
        dx=options.index(first);options.pop(dx);scores.pop(dx)
        second=rand.choices(options,scores)[0]
        sig=rand.choice([['add',first,second],['if',['gt',['mul',first,second],'0'],first,'0'],['sub',first,second]])
    contrarian=rand.random()<.19*g['contrarian']
    threshold=round(.08*g['confirmation'],4)
    sig=['if',['gt',['abs',sig],str(threshold)],['neg',sig] if contrarian else sig,'0']
    hold=max(30,min(240,round((45 if first.split('_')[1]=='s10' else 125)*g['patience'])))
    budget='100' if g['risk']<=1 else '200'
    p=validate(dict(version='episteme/1',market=m,signal=sig,exit='0',hold=hold,entry_ticks=None,wait=3,budget=budget))
    control=validate(dict(p,signal='momentum5'))
    return p,control
class Finance:
    def __init__(self,e,events,provider):
        self.school=None
        if e.cfg.get('disciplina121'):
            from disciplina121 import School,MISSION
            self.school=School(e.seed,e.init116.get('disciplina121'))
            for a in e.agents.values():
                self.school.start(a.id);a.notes['missao']=MISSION;a.project['sobrevivencia']=MISSION
        self.e=e;self.provider=provider;self.usage=Counter();self.kinds=Counter();self.pairs=Counter()
        self.skill=deepcopy(e.init116.get('resumo',{}));self.last={};self.ledger=Portfolio(e.init116.get('livros'))
        self.seat={i:i for i in e.agents};self.done=None;self.bars=[]
        e.frames=Frames(e.frames)
        self.archive119=None;self.plans119={};self.stats119={};self.use119=Counter();self.types119=Counter()
        if e.cfg.get('curso119'):
            from historico119 import Archive
            e.frames.institucional119=e.cfg['fluxos119']
            self.archive119=Archive(e.runtime119.pool)
            if e.cfg['historico119']:self.ledger.archive119=self.archive119
        for k,v in events:e.frames.add([v],k)
        e.log('inicio116',dict(versao=1,anterior=digest(e.init116),catalogo=digest(CAT if self.archive119 else CAT116)))
    def replace(self,old,new):self.seat[new]=self.seat.pop(old)
    def step(self):
        e=self.e;t=e.frames[e.k]['available']
        if self.provider:e.frames.add(self.provider.poll(t),e.k)
        h=e.frames.refresh(e.k,e.specs)
        e.log('mercado116',dict(k=e.k,sha=h,campos={m:len(z) for m,z in e.frames.latest.items()}))
        if self.archive119 and e.cfg['historico119']:
            proof=self.archive119.step(e.frames,e.k)
            e.log('historico119',dict(ate=e.k,sha=proof))
        n=len(self.ledger.records)
        if e.cfg.get('horizontes'):
            for i,a in sorted(e.agents.items()):
                if a.market=='spot':
                    self.ledger.step(self.seat[i],i,a.genes,e.frames[e.k],e.frames.latest['spot'],e.specs['spot'])
        for row in self.ledger.records[n:]:e.log('prazo116',row)
    def plan(self,a):
        e=self.e
        if self.archive119 and e.cfg['estrategias119']:
            from estrategias119 import plan
            v=e.frames.latest[a.market]
            candidate=plan(a,e.tick,e.seed,v,self.skill,self.archive119,self.stats119,self.school)
            if not candidate:return
            p,alt,lesson=candidate
            self.plans119[a.id]=lesson
            tags=sorted(extract(p)|extract(alt))
            return p,alt,'financeiro116',[digest([k,v[k]]) for k in tags], 'Teste pareado '+lesson['nome']+' com custos e prazo idênticos'
        z=branch(a,e.tick,e.seed,e.frames.latest[a.market],self.skill)
        if z is None:return
        p,alt=z;tags=sorted(extract(p))
        return p,alt,'financeiro116',[digest([k,e.frames.latest[a.market][k]]) for k in tags], 'Testar '+', '.join(tags)+' frente ao momentum de cinco quadros, com custos e prazo iguais.'
    def annotate(self,j,a):
        e=self.e;tags=extract(j['policy'])|extract(j['alternative'])
        if j['origin']=='financeiro116' and self.archive119 and e.cfg['estrategias119']:
            lesson=self.plans119.pop(a.id)
            j['research']['curso119']=lesson
            self.use119[lesson['tema']]+=1;self.types119[lesson['tipo']]+=1
        if self.school:
            j['research']['disciplina121']=self.school.plan(j)
            e.records[j['id']]['disciplina121']=j['research']['disciplina121']
        if not tags:return
        z={tag:e.frames.latest[a.market][tag] for tag in sorted(tags)}
        info=dict(quadros=e.k,campos=z,perfil=horizon(a.genes)[0])
        j['research']['financeiro116']=info;e.records[j['id']]['financeiro116']=info
        self.last[a.id]=info
        self.usage.update(sorted(tags));self.kinds.update(t.split('_',2)[2] for t in tags)
    def learn(self,j,r,other):
        from funding import guarded
        if getattr(self,'school',None):self.school.observe(j,r,other)
        if j['research'].get('curso119'):
            from estrategias119 import learn
            learn(self.stats119,j,r,other)
        if j['origin']!='financeiro116' or not (other and other['valid'] and r['valid']) or guarded(r) or guarded(other):return
        x,y=D(r['flat_delta_native']),D(other['flat_delta_native'])
        self.pairs['pares']+=1;self.pairs['melhor' if x>y else 'pior' if x<y else 'empate']+=1
        if x>y and x>0:self.pairs['lucro_superior']+=1
        if x==0 and y<0:self.pairs['perda_evitada']+=1
        # Critério de preferência por ferramenta. Não concede renda nem autorização de uso regular.
        for tag in sorted(extract(j['policy'])):
            z=self.skill.setdefault(tag,[0,0])
            z[0]+=1;z[1]+=int(x>y and x>0)-int(x<y)
    def finish(self):
        from fechamento import durable,sha
        e=self.e;d=e.out
        static=dict(anterior=e.init116,contexto=e.frames.known(e.k))
        durable(d/'insumos116.json',static)
        state=dict(livros=self.ledger.finish(),genes={str(self.seat[i]):genotype_only(a) for i,a in e.agents.items()},resumo=self.skill)
        if self.school:
            state['disciplina121']=self.school.state()
            durable(d/'revisoes121.json',self.school.trace)
        durable(d/'linhagens116.json',state);durable(d/'posicoes116.json',self.ledger.records)
        self.done=dict(ate=e.frames[e.k]['available'],estado=sha(d/'linhagens116.json'),insumos=sha(d/'insumos116.json'),
            ferramentas=dict(self.kinds),expressoes=dict(self.usage),pares=dict(self.pairs),horizontes=self.ledger.summary(),
            externos=len(static['contexto']),disponiveis=sorted(e.frames.facts),perfis=dict(Counter(horizon(a.genes)[0] for a in e.agents.values())))
        if self.archive119:
            self.archive119.sync()
            self.done['curso119']=dict(historico=self.archive119.report(),temas=dict(self.use119),orcamento=dict(self.types119),
                     aprendizado=self.stats119)
        if self.school:self.done['disciplina121']=self.school.report()
        e.log('fim116',self.done)
