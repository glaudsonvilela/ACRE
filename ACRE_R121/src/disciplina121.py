"""Economia individual PAPER. Exercícios e pesquisa não viram saldo nem prêmio."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal as D,localcontext
from functools import lru_cache
import math,random
import numpy as np
from r111_paper import digest,need,PRODUCTS
from funding import guarded

MISSION=('Aprender com o resultado líquido. Identificar custo, direção, prazo e risco. '
         'Testar outra hipótese após uma perda e conferir uma vitória em janela independente. '
         'Preservar os limites de exposição e as saídas de proteção. Sem punição por aguardar.')
def cases(seed,n,exam=False):
    # Valores em centésimos de ponto-base. Resultado conhecido, sem série futura.
    rng=random.Random(seed);out=[]
    for i in range(n):
        side=(-1,1)[rng.randrange(2)]
        entry=rng.choice((75,250,475,650,975) if exam else (0,100,200,400,600,800,1000))
        exit=rng.choice((25,125,375,575,825) if exam else (0,100,200,400,600,800,1000))
        funding=rng.choice((-150,0,150,225) if exam else (-300,-100,0,100,300))
        execution=rng.randrange(0,701)
        edge=entry+exit+execution-funding
        move=rng.randrange(-4000,4001)
        # Incluir bastante ganho bruto corroído pelos custos e pontos próximos ao equilíbrio.
        if i%4==0:move=edge
        elif i%4==1:move=rng.randint(1,max(1,edge-1))
        elif i%4==2:move=edge+rng.choice((-11,-2,1,13,75,350,800))
        raw=side*move
        net=side*raw+funding-entry-exit-execution
        out.append(((side*raw,entry,exit,funding,execution),net))
    return out

def sign(x):return (x>0)-(x<0)
@lru_cache(maxsize=600)
def educate(seed,i):
    train=cases(seed*100003+17*i,256)
    test=cases(seed*100003+17*i+9999991,96,True)
    need(not set(v for v,_ in train).intersection(v for v,_ in test),'caso de prova repetido')
    X=np.array([x for x,y in train],dtype=np.float64)
    Y=np.array([y for x,y in train],dtype=np.float64)
    weights,_,rank,_=np.linalg.lstsq(X,Y,rcond=None)
    need(rank==5 and np.isfinite(weights).all(),'formação individual degenerada')
    w=tuple(round(float(x),10) for x in weights)
    before=after=trap=0
    for x,y in test:
        before+=int(sign(x[0])==sign(y))
        after+=int(sign(round(sum(v*b for v,b in zip(w,x)),6))==sign(y))
        trap+=int(x[0]>0 and y<=0)
    need(after>=before and trap,'aprendizado aritmético sem validação')
    return w,(len(train),len(test),before,after,trap)

def economic(r):
    """Recebe somente o resultado liquidado. O preço preenchido já inclui impacto e spread."""
    if not r or not r['valid'] or r['state']!='closed' or guarded(r):return None
    with localcontext() as c:
        c.prec=70
        x=r['account'];fee=D(x['fees']);funding=D(x['funding']);gross=D(x['realized'])
        net=D(r['flat_delta_native'])
        need(fee>=0 and abs(gross+funding-fee-net)<=D('1e-20'),'identidade financeira divergente')
        if net>0:cause='lucro'
        elif net==0:cause='equilibrio'
        elif gross+funding>0:cause='taxas'
        elif gross>0 and funding<0:cause='financiamento'
        else:cause='perda_bruta'
        return dict(classe=cause,bruto=str(gross),taxas=str(fee),financiamento=str(funding),liquido=str(net))

def probability_break_even(gain,loss,cost):
    """Ganho, perda e custo não negativos no mesmo numerário. Acima de 1, o cenário é inviável."""
    g,l,c=map(D,(gain,loss,cost))
    need(g>=0 and l>=0 and g+l>0 and c>=0,'cenário financeiro inválido')
    return (l+c)/(g+l)

def history_update(h,out):
    # Cada observação fica na moeda do próprio mercado. A taxa já foi debitada no saldo.
    gross=D(out['bruto'])+D(out['financiamento'])
    fee=D(out['taxas']);net=D(out['liquido'])
    h['n']=h.get('n',0)+1
    h['pos']=h.get('pos',0)+int(gross>0)
    h['ganho']=str(D(h.get('ganho','0'))+max(gross,D(0)))
    h['perda']=str(D(h.get('perda','0'))+max(-gross,D(0)))
    h['custo']=str(D(h.get('custo','0'))+fee)
    h['evidence']=round(h.get('evidence',0.)+math.tanh(float(net/max(D('1e-14'),fee))),8)
def expectation(h):
    # Resultado descritivo, sem assumir independência ou previsão fora da amostra.
    n=h.get('n',0);wins=h.get('pos',0)
    if n<6 or not 0<wins<n:return None
    with localcontext() as ctx:
        ctx.prec=50
        g=D(h['ganho'])/wins;l=D(h['perda'])/(n-wins);fees=D(h['custo'])/n
        p=D(wins)/n
        return dict(amostras=n,frequencia_bruta=round(float(p),6),
                    equilibrio=round(float(probability_break_even(g,l,fees)),6),
                    media_liquida=str((D(h['ganho'])-D(h['perda'])-D(h['custo']))/n))
def fresh():
    return dict(last=None,history={},laboratorio={},carteira={},serie=0,protecao=0,erros=0,vitorias=0,retorno=0,lembrete=None)

class School:
    def __init__(self,seed,old=None):
        self.seed=seed;self.source=deepcopy(old or {});self.books={};self.weights={}
        self.tests=Counter();self.count=Counter();self.channels=Counter();self.actions=Counter()
        self.trace=[];self.per=Counter();self.closed=Counter()
    def start(self,i):
        need(i not in self.books,'identidade repetida na formação')
        w,check=educate(self.seed,i)
        self.weights[i]=w;self.books[i]=deepcopy(self.source.get(str(i),fresh()))
        self.tests.update(dict(zip(('exercicios','prova','acertos_bruto','acertos_modelo','armadilhas'),check)))
    def priors(self,i,pri):
        z=self.books[i];what=z['lembrete']
        if what=='rever_custo':
            pri['risk']+=.24;pri['optimize']+=.16
        elif what=='contestar':
            pri['challenge']+=.23;pri['symbolic']+=.12
        elif what=='replicar':
            pri['qualify' if 'qualify' in pri else 'financeiro116']+=.23
        if z['protecao']:pri['financeiro116']+=.10
        study=expectation(z['laboratorio'])
        if study and study['frequencia_bruta']>=.5 and D(study['media_liquida'])<=0:
            pri['optimize']+=.14
    def weight(self,i,name):
        h=self.books[i]['history'].get(name)
        if not h:return 1.
        # Nenhum resultado exclui uma técnica. Baixa confiança em sequências curtas.
        return 1.+.30*math.tanh(h['evidence']/(h['n']+5))
    def budget(self,i,proposed):
        return '100' if self.books[i]['protecao'] else proposed
    def plan(self,j):
        i=j['author'];m=j['policy']['market'];d=j['destino'];z=self.books[i]
        # O deslocamento observado é cenário de estudo. Não é probabilidade nem cotação futura.
        fee=D(j['rules']['fee'][m]);cost=D(d['custo']);spread=max(D(0),cost-2*fee)
        gross=D(d['projecao'])
        inputs=(gross,fee,fee,D(0),spread)
        estimated=sum(D(str(weight))*v for v,weight in zip(inputs,self.weights[i]))
        need(abs(estimated-(gross-cost))<D('1e-14'),'custo projetado divergente')
        tag='sem_sinal' if not d['direcao'] else ('cobre' if estimated>0 else 'nao_cobre')
        ref=expectation(z['laboratorio'])
        if ref and D(ref['media_liquida'])<=0 and ref['frequencia_bruta']>=.5:
            self.count['maioria_bruta_sem_lucro']+=1
        rec=dict(estudo_laboratorio=ref,estimativa_bp=str(round(estimated*10000,6)),custo_bp=str(round(cost*10000,6)),
                 cenario=tag,postura=z['lembrete'] or 'explorar',reducao_ativa=bool(z['protecao']),
                 reserva='sem taxa de financiamento presumida',anteriores=z['retorno'])
        self.per[i]+=1;self.actions[rec['postura']]+=1;self.count['cenario_'+tag]+=1
        if z['protecao'] and j['origin']=='financeiro116':self.count['curriculo_com_cautela']+=1
        return rec
    def observe(self,j,r,other):
        out=economic(r)
        if out is None:return
        i=j['author'];z=self.books[i];key=out['classe']
        self.closed[i]+=1;self.count[key]+=1;self.channels[j['destino']['via']]+=1
        counter=economic(other)
        with localcontext() as c:
            c.prec=65
            net=D(out['liquido']);fees=D(out['taxas'])
            better=bool(counter and net>D(counter['liquido']))
            if net<0 and better:self.count['perdeu_menos']+=1
            if net>0 and better:self.count['lucro_superior']+=1
            history_update(z['laboratorio' if j['destino']['via']=='laboratorio' else 'carteira'],out)
            lesson=j['research'].get('curso119')
            if lesson:
                name=lesson['nome'].split('+')[0]
                h=z['history'].setdefault(name,{})
                history_update(h,out)
        z['last']=out;z['retorno']+=1
        z['protecao']=max(0,z['protecao']-1)
        if net<0:
            z['erros']+=1;z['serie']+=1
            if z['serie']>=2:z['protecao']=3;self.count['cautela_apos_perdas']+=1
            z['lembrete']='rever_custo' if key in ('taxas','financiamento') else 'contestar'
        elif net>0:
            z['serie']=0;z['vitorias']+=1;z['lembrete']='replicar'
        else:
            z['serie']=0;z['lembrete']='rever_custo'
        if j['research']['disciplina121']['cenario']=='cobre' and net<0:
            self.count['cenario_falso_positivo']+=1
        if j['research']['disciplina121']['cenario']=='nao_cobre' and net>0:
            self.count['cenario_falso_negativo']+=1
        self.trace.append(dict(id=j['id'],ator=i,via=j['destino']['via'],mercado=j['policy']['market'],
                        resultado=out,melhor_que_par=better,proximo=z['lembrete'],cautela=z['protecao']))
    def state(self):
        return {str(i):v for i,v in self.books.items()}
    def report(self):
        return dict(formadas=len(self.books),provas=dict(self.tests),propostas=sum(self.per.values()),
             com_proposta=len(self.per),com_fechamento=len(self.closed),resultados=dict(self.count),
             revisoes=len(self.trace),por_via=dict(self.channels),posturas=dict(self.actions),assinatura=digest(self.trace),
             memoria=digest(self.state()),selecao=False,escopo='Aritmética sintética. Revisões isoladas por autora e via. Carteira PAPER.')
