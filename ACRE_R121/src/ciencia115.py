"""R115. Investigação causal local, agenda independente e memória por direção."""
from collections import Counter,defaultdict,deque
from decimal import Decimal as D
import json
from r111_paper import digest,need,FEE,PRODUCTS,features
from r1115_execution import validate
from sobrevivencia import atual,montante,Sobrevivencia,chave
from r111_wallet import INITIAL
from economia import screen
from plasticidade import Trainer,fingerprints
from colonia import save
INVEST={'refutacao115','replica115','heranca115'}
def regime(obs):
    return (1 if obs['momentum5']>0 else -1 if obs['momentum5']<0 else 0,
            int(obs['volatility']>obs['spread']*3),int(abs(obs['trade_imbalance'])>.5))
def series(rows):
    out=[]
    for row in sorted(rows,key=lambda r:(r['inicio'],r['id'])):
        if not out or out[-1]['fim']<row['inicio']:out.append(row)
    return out[-8:]
def choice(p,d):
    return digest(p),d
def reason(r):
    net=D(r['flat_delta_native'])
    return ('lucro' if net>0 else 'taxas' if net+D(r['account']['fees'])>0 else
            'protecao' if any(v[1]=='risk_trigger' for v in r['events']) else 'direcao_ou_prazo')
def evidence(j,r,proof,at,frame):
    p=j['policy'];d=j['destino']['direcao'];net=D(r['flat_delta_native'])
    return dict(id=j['id'],autora=j['author'],mercado=p['market'],policy=p,hash=j['policy_hash'],
                inicio=j['start'],fim=r['settled_at'],publicado=at,direcao=d,proof=proof,
                causa=reason(r),liquido=str(net),taxas=r['account']['fees'],
                retorno=str(net/montante(p['market'],p,frame)),origem=j['origin'],
                regime=list(regime({k:D(v) for k,v in j['research']['observation'].items()})))

class Vida115(Sobrevivencia):
    def marcar(self,j,obs,tick):
        # Não consumir a reserva de exposição quando uma confirmação só pode ir ao laboratório.
        a=j['author'];k=j['start'];m=j['policy']['market'];h=chave(j);old=self.ultimo.get(a)
        d=super().marcar(j,obs,tick)
        d['regra']='lucro_liquido/2'
        why=None
        if j['origin'] in INVEST:why='investigacao_protegida'
        elif d['replicada']:
            hist=self.historico[h]
            # A terceira confirmação deve ocorrer depois das duas anteriores, isolada do saldo.
            keep=[v for i in d['anteriores'] for v in hist if v[4]==i]
            if len({z[3] for z in keep if z[5]>0})<3:why='aguarda_terceira'
        if why:
            via=d['via']
            if via!='laboratorio':
                self.ocupado.discard((m,k));self.repetida.discard((h,k))
                if old is None:self.ultimo.pop(a,None)
                else:self.ultimo[a]=old
                self.resultados['agendadas_'+via]-=1;self.resultados['agendadas_laboratorio']+=1
            self.resultados['motivo_'+d['motivo']]-=1;self.resultados['motivo_'+why]+=1
            d.update(via='laboratorio',motivo=why)
        return d
    def resumo(self):
        r=super().resumo();r.update(regra='lucro_liquido/2',objetivo=MISSAO);return r
    def score(self,a,frozen):
        u=self.autores[a.id];n=u['testes'];v=D(u['capital'])/D(INITIAL[a.market])
        # Saldo zero não recebe uma classe privilegiada. Incerteza penaliza amostras pequenas.
        mean=float(u['soma']/max(1,n))
        merit=float(v)*100+mean-.0015/(1+n)**.5
        return (int(not frozen),int(v>0),merit if n else -1.,float(v))

MISSAO=('Melhorar o resultado líquido depois dos custos. Explicar a perda, mudar uma variável '
        'e confrontar o controle em nova janela. Três autoras antes de uso regular. Nenhum crédito por atividade.')

class Science:
    def __init__(self,e):
        self.e=e;self.records={};self.history=defaultdict(list);self.proofs={}
        self.ongoing={};self.reserved=set();self.research={};self.agenda={};self.proposals={}
        self.last={};self.stats=Counter();self.inherited={};self.ignore=set();self.samples=defaultdict(list)
        self.brier=Counter();self.track=defaultdict(Counter);self.notes=defaultdict(list);self.persisted=[]
        self.ancestors=[];self.cer=None
        if e.cfg.get('cerberos'):
            from cerberos115 import Advisor
            if e.cfg.get('aprende117'):
                from cerberos117 import Adaptive
                self.cer=Adaptive(e.cfg['cerberos'],e.cfg.get('relativo118',False))
            else:self.cer=Advisor(e.cfg['cerberos'])
        self.learn117=self.cer.learning if e.cfg.get('aprende117') else None
        for a in e.agents.values():self.birth(a,[])
        if e.live and not e.api_mock:
            from continuidade115 import restore
            restore(e,self)
        if self.learn117:e.log('inicio117',self.learn117.start())
        self.learn=Trainer(e,e.cfg['gradiente'])
        e.log('ciencia115',dict(cerberos=self.cer.identity if self.cer else None,herdadas=len(self.ancestors),
              objetivo=MISSAO,origem=digest(self.ancestors)))
    def birth(self,a,parents):
        a.notes['missao']=MISSAO;a.project['sobrevivencia']=MISSAO
        available=[r for b in parents for r in self.notes[b.id][-8:]]
        if available:
            successes=[r for r in available if D(r['liquido'])>0]
            losses=[r for r in available if D(r['liquido'])<0]
            notes=(successes[-2:]+losses[-2:])
            self.notes[a.id]=list(notes);self.inherited[a.id]=list(notes)
            self.e.log('heranca115',dict(ator=a.id,pais=[b.id for b in parents],provas=[r['proof'] for r in notes]))
            self.stats['provas_herdadas']+=len(notes)
    def tick(self):
        self.reserved.clear()
        e=self.e
        if self.ancestors:
            now=e.frames[e.k]['available']
            expired=[q for q in self.ancestors if q['vence_ms']<=now and not q.get('retirada')]
            for q in expired:
                self.history[q['hash'],q['direcao']].remove(q)
                q['retirada']=True
            if expired:self.stats['expiradas']+=len(expired)
        if self.cer and e.tick%6==0:
            if self.learn117:self.learn117.step(e)
            for m in PRODUCTS:
                self.cer.refresh(e,m,self.samples[m])
        for key in list(self.agenda):
            if e.tick-self.agenda[key]['tick']>36:
                self.agenda.pop(key);self.stats['agenda_expirou']+=1
    def decide(self,a,obs):
        """Intercala pesquisa dirigida e exploração independente."""
        e=self.e;self.proposals.pop(a.id,None)
        for key,task in list(self.agenda.items()):
            if task['mercado']!=a.market or a.id in task['autoras'] or key in self.ongoing or key in self.reserved:continue
            p=task['policy']
            if atual(a.market,p,obs)!=key[1] or not screen(a.market,obs,p['hold'])['passes']:continue
            if task['fim']>=e.k:continue
            self.proposals[a.id]=('replica115',p,None,task['provas'],'nova_autora',key)
            return 'replica115'
        # No máximo um reteste por prova. Não enfileirar perdas dos próprios retestes.
        v=self.research.get(a.id)
        if v and e.tick-v['tick']>14:
            self.research.pop(a.id);self.stats['plano_expirou']+=1;v=None
        if v and (a.id+e.tick)%4!=0:
            r=v['obs'];p=r['policy'];sig=atual(a.market,p,obs)
            if sig==r['direcao'] and r['fim']<e.k and (r['hash'],sig) not in self.ongoing:
                change=v['mudanca'];q=self.mutate(p,change)
                if q is not None:
                    self.proposals[a.id]=('refutacao115',q,p,[r['proof']],change,None)
                    return 'refutacao115'
        inherit=self.inherited.get(a.id)
        if inherit and a.age<=20:
            for r in inherit:
                if atual(a.market,r['policy'],obs)==r['direcao'] and r['fim']<e.k:
                    p=r['policy'];change='custo' if r['causa']=='taxas' else 'prazo'
                    q=self.mutate(p,change)
                    if q is not None:
                        self.proposals[a.id]=('heranca115',q,p,[r['proof']],change,None);return 'heranca115'
        return None
    @staticmethod
    def mutate(p,change):
        if change in ('encurtar','alongar'):
            from decisao118 import horizon
            return horizon(p,change)
        try:
            if change=='custo':
                # Filtro de entrada que recusa movimento curto sem margem.
                return validate(dict(p,signal=['if',['gt',['abs','momentum5'],str(2*FEE[p['market']])],p['signal'],'0']))
            if change=='lado' and p['market']!='spot':
                return validate(dict(p,signal=['neg',p['signal']]))
            if change=='saida' and p['exit']!='0':return validate(dict(p,exit='0'))
        except ValueError:return None
        h=p['hold'];return validate(dict(p,hold=max(p['wait'],h//2) if h>=160 else min(240,h+max(30,h//2))))
    def branch(self,a,action):
        origin,q,p,proofs,change,key=self.proposals[a.id]
        need(origin==action,'plano trocado')
        return q,p,origin,proofs,('Replicar com outra autora na mesma direção' if p is None else
            'Alterar somente '+change+' e comparar o resultado líquido com a regra da prova '+proofs[0][:12])
    def evidence_for(self,p,obs):
        d=atual(p['market'],p,obs);return (digest(p),d)
    def veto(self,a,action,p,obs):
        key=self.evidence_for(p,obs);e=self.e
        if not key[1]:return False
        if key in self.ongoing or key in self.reserved:
            self.stats['simultaneas_barradas']+=1;return True
        if action in INVEST:return False
        hist=self.history.get(key,[])
        if len(hist)>=2 and all(D(r['liquido'])<0 and r['regime']==list(regime(obs)) for r in hist[-2:]):
            # Réplicas explicitamente motivadas, intervenções e reserva determinística de exploração.
            if action not in ('challenge','coordinate','instrument') and int(digest([key,a.id,e.tick,e.seed])[:8],16)%8:
                self.stats['copias_adiadas']+=1;return True
            self.stats['exploracao_preservada']+=1
        return False
    def search(self,a,peer):
        e=self.e;e.c['searches']+=1
        obs=features(e.frames,e.k,a.market,e.specs)
        keys=list(dict.fromkeys(h for h,pr in a.inbox if (a.id,pr) in e.receipts)) if peer else e.index[a.market]
        if not keys:return
        options=[]
        for h in a.rng.sample(keys,min(len(keys),24)):
            p=e.cards[h]['policy'];d=atual(a.market,p,obs)
            if not d:continue
            rows=self.history.get((h,d),[])
            rows=[r for r in rows if r['proof'] in e.proofs and r['fim']<e.k and (not peer or (a.id,r['proof']) in e.receipts)]
            if not rows:continue
            last=rows[-1];recent=rows[-6:];g=sum(D(r['retorno']) for r in recent)/len(recent)
            score=min(2.,max(-2.,float(g)*1000))+.35*(last['regime']==list(regime(obs)))+.25*(last['autora']!=a.id)+a.rng.random()*.2
            options.append((score,h,last['proof']))
        if not options:return
        _,h,pr=max(options);e.c['hits']+=1;a.candidate=(h,pr)
        e.log('retrieve',dict(actor=a.id,project=a.project['id'],policy=h,proof=pr,peer=peer))
        return e.cards[h]['policy']
    def annotate(self,j,a,obs):
        e=self.e;d=j['destino']['direcao'];key=(j['policy_hash'],d)
        if d:self.reserved.add(key);self.ongoing[key]=j['id']
        kind=j['origin'];h=j['research'];m=a.market
        if kind in INVEST:
            _,_,_,_,var,k=self.proposals.pop(a.id)
            if k is not None:self.agenda.pop(k,None)
            if kind=='refutacao115':self.research.pop(a.id,None)
            if kind=='heranca115':self.inherited.pop(a.id,None)
            h['variavel']=var;h['provas_alvo']=j['parents']
        elif h['statement']==h['objective']:
            h['statement']=f"Testar {kind} em {m}, direção {d}, prazo {j['policy']['hold']}, regime {regime(obs)}. O retorno supera o custo e o controle?"
        h['criterion']='Exigir lucro líquido em outra janela e registrar a diferença para o controle, se disponível.'
        e.records[j['id']]['hipotese']=h['statement']
        q=self.track[m];base=(1+q['wins'])/(2+q['n'])
        prior=self.history.get(key,[])[-12:]
        h['prob115']=dict(mercado=base,estimada=(base*20+sum(D(r['liquido'])>0 for r in prior))/(20+len(prior)),amostra=len(prior))
        self.learn.planned(j,a)
        self.stats[kind+'_agendado']+=1
    def observe(self,j,r,other,proof):
        e=self.e;i=j['id'];a=j['author'];p=j['policy'];m=p['market'];d=j['destino']['direcao']
        key=(j['policy_hash'],d)
        if self.ongoing.get(key)==i:del self.ongoing[key]
        if not r['valid'] or not proof or r['state']!='closed':
            self.learn.observe(j,r,other,dict(proof=proof))
            if j['origin'] in INVEST:self.response(j,r,other,proof)
            return
        v=evidence(j,r,proof,e.k,e.frames[j['start']]);self.proofs[proof]=v
        self.history[key].append(v);self.notes[a].append(v);self.samples[m].append((v,j['research']['observation']))
        self.persisted.append(v)
        self.learn.observe(j,r,other,v)
        net=D(v['liquido']);win=int(net>0);self.track[m]['wins']+=win;self.track[m]['n']+=1
        for b in ('mercado','estimada'):self.brier[b]+=(j['research']['prob115'][b]-win)**2
        self.brier['n']+=1
        obs={k:D(q) for k,q in j['research']['observation'].items()}
        if self.learn117:self.cer.observe117(e,m,v,obs)
        elif self.cer:self.cer.observe(m,v,obs)
        if j['origin'] in INVEST:self.response(j,r,other,proof)
        if net<0:
            self.stats['perdas']+=1
            change=('custo' if v['causa']=='taxas' else 'lado' if m!='spot' and v['causa']!='protecao' else 'prazo')
            if self.cer and j['origin'] not in INVEST:
                change=self.cer.advise(m,obs,d,p,change,a)
                if self.learn117 and self.cer.comparison:
                    e.log('sugestao117',dict(id=i,prova=proof,**self.cer.comparison))
            if self.mutate(p,change) is None:change='prazo'
            if change=='lado' and m=='spot':change='prazo'
            row=dict(id=i,ator=a,proof=proof,causa=v['causa'],bruto=str(net+D(v['taxas'])),taxas=v['taxas'],liquido=v['liquido'],
                    mudanca=change,controle=j['policy_hash'],regime=v['regime'],encadear=j['origin'] not in INVEST)
            if row['encadear']:
                if a in self.research:self.stats['plano_substituido']+=1
                self.research[a]=dict(obs=v,tick=e.tick,mudanca=change)
            e.log('diagnostico115',row);self.last[a]=row;e.records[i]['diagnostico']=row
        # Recalcular a fila com as janelas disjuntas, sem carregar autorização de outra sessão.
        s=series([x for x in self.history[key] if x['proof'] in self.proofs])
        winners={x['autora'] for x in s if D(x['retorno'])>0}
        if len(winners)==2 and D(s[-1]['retorno'])>0 and sum(D(x['retorno']) for x in s)>0:
            self.agenda[key]=dict(mercado=m,tick=e.tick,policy=p,autoras=winners,fim=s[-1]['fim'],provas=[x['proof'] for x in s])
        else:self.agenda.pop(key,None)
    def response(self,j,r,other,proof):
        x=D(r['flat_delta_native']) if r['valid'] else None
        y=D(other['flat_delta_native']) if other and other['valid'] else None
        why=('inconclusivo' if x is None else 'replicou' if x>0 and j['origin']=='replica115' else
             'falhou' if j['origin']=='replica115' else 'inconclusivo' if y is None else
             'lucro_incremental' if x>0 and x>y else 'evitou' if x==0 and y<0 else 'reduziu' if y<x<0 else
             'igual' if x==y else 'piorou')
        rec=dict(id=j['id'],ator=j['author'],origem=j['origin'],provas=j['parents'],proof=proof,
                 resultado=why,variavel=j['research']['variavel'],liquido=str(x),controle=str(y))
        self.stats[why]+=1;self.last[j['author']]=rec;self.e.log('conclusao115',rec)
        self.e.records[j['id']]['conclusao']=rec
    def summary(self):
        q=self.brier
        return dict(continuidade=getattr(self,'meta',None),contagens=dict(self.stats),treino=self.learn.summary(),herdadas=len(self.ancestors),
                    em_fila=len(self.agenda),planos=len(self.research),
                    brier={k:q[k]/max(1,q['n']) for k in ('estimada','mercado')}|dict(n=q['n']),
                    cerberos=self.cer.summary() if self.cer else None)
    def finish(self):
        e=self.e
        need(fingerprints(e.minds.nets)==self.learn.current,'peso alterado fora do otimizador')
        from continuidade115 import export
        if self.learn117:
            e.log('fecho117',dict(grupos=self.learn117.samples))
            self.learn117.step(e)
            self.learn117.check()
        export(e,self)
        e.log('fim_ciencia115',self.summary())
