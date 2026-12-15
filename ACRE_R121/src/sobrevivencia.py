"""R114. Só o resultado liquidado sustenta capital. A pesquisa tem orçamento separado."""
from collections import Counter,defaultdict
from decimal import Decimal as D,localcontext
from r111_paper import PRODUCTS,FEE,features,evaluate,need,digest
from r111_wallet import INITIAL
from economia import screen

REGRA='lucro_liquido/1'
ESPERA=36
MAX_ORCAMENTO=D(200)
OBJETIVO=('Preservar a linhagem pelo lucro líquido realizado após taxas e spread. '
          'Inventar e tentar refutar livremente em laboratório. Volume de ordens, inatividade, '
          'abstenções, leituras e pontos de revisão não geram renda. Uma hipótese precisa '
          'repetir lucro em janelas distintas com outra autora antes do uso regular.')
def lab(j):return j.get('destino',{}).get('via')=='laboratorio'
def chave(j):return (j['policy_hash'],bool(j.get('gestao')))
def montante(m,policy,frame):
    z=D(policy['budget'])
    if m=='cm':z/=D(frame['quotes'][m]['asks'][0][0])
    return z
def placar(congelada,variacao,n,media):
    # Sem preferência por contagem, reputação, inatividade ou economia de turnos.
    # Um pesquisador sem capital alocado concorre por mérito econômico experimental.
    classe=3 if variacao>0 else 2 if variacao==0 and n else 1 if variacao<0 else 0
    return (int(not congelada),classe,float(variacao),float(media))
def atual(m,policy,obs):
    try:
        with localcontext() as c:
            c.prec=50
            v=evaluate(policy['signal'],obs)
            return 1 if v>0 else -1 if v<0 and m!='spot' else 0
    except (ValueError,ArithmeticError,KeyError):return 0

class Sobrevivencia:
    def __init__(self):
        self.historico=defaultdict(list)
        self.autores=defaultdict(Counter)
        self.ultimo={};self.ocupado=set();self.repetida=set()
        self.totais=defaultdict(Counter);self.testados=set()
        self.resultados=Counter()
    def herdar(self,i,filho):
        if i in self.ultimo:self.ultimo[filho]=self.ultimo[i]
    def marcar(self,j,obs,tick):
        """Executado antes de qualquer acesso a um preço futuro. Via imutável."""
        p=j['policy'];m=p['market'];k=j['start'];a=j['author'];h=chave(j)
        sinal=atual(m,p,obs)
        filtro=screen(m,obs,p['hold'])
        custo=D(filtro['cost']);amplitude=D(filtro['amplitude'])
        evidencias=[z for z in self.historico.get(h,()) if z[1]<k and z[2]==sinal]
        # Não contar exposições coincidentes como replicações. Escolha por início e id.
        series=[]
        for z in sorted(evidencias,key=lambda x:(x[0],x[4])):
            if not series or series[-1][1]<z[0]:series.append(z)
        series=series[-8:]
        autoras={z[3] for z in series if z[5]>0}
        media=sum((z[5] for z in series),D(0))/max(1,len(series))
        validada=len(autoras)>=2 and media>0 and series[-1][5]>0
        # Projeção direcional exploratória. Não é probabilidade calibrada.
        projecao=obs['momentum5']*sinal*(D(p['hold'])/5).sqrt()
        via='laboratorio'
        if not sinal:motivo='sem_sinal'
        elif (m,k) in self.ocupado:motivo='exposicao_no_quadro'
        elif (h,k) in self.repetida:motivo='duplicada'
        elif not filtro['passes']:motivo='custo'
        elif validada and media>obs['spread'] and self.ultimo.get(a,-999)<tick-1:
            via='carteira';motivo='replicada'
        elif series and media<=0:motivo='historico_negativo'
        elif tick-self.ultimo.get(a,-999)<ESPERA:motivo='intervalo_sonda'
        elif D(p['budget'])>MAX_ORCAMENTO or p['hold']<30:motivo='limite_sonda'
        elif projecao<custo*D('1.25'):motivo='direcao_insuficiente'
        else:via='sonda';motivo='teste_limitado'
        if via!='laboratorio':
            self.ultimo[a]=tick;self.ocupado.add((m,k));self.repetida.add((h,k))
        self.resultados['agendadas_'+via]+=1
        self.resultados['motivo_'+motivo]+=1
        return dict(regra=REGRA,via=via,motivo=motivo,direcao=sinal,custo=str(custo),
                    projecao=str(projecao),media_liquida=str(media),replicada=validada,
                    anteriores=[z[4] for z in series],autoras=len(autoras))
    def concluir(self,j,r,frame):
        via=j['destino']['via'];p=j['policy'];m=p['market'];a=j['author']
        self.resultados[via+'_'+r['state']]+=1
        if not r['valid'] or r['state']!='closed':return
        h=chave(j);v=D(r['flat_delta_native']);taxas=D(r['account']['fees'])
        k=j['start'];ret=v/montante(m,p,frame)
        self.historico[h].append((k,r['settled_at'],j['destino']['direcao'],a,j['id'],ret))
        u=self.autores[a];u['testes']+=1;u['soma']+=ret
        if not lab(j):
            u['capital']+=v;u['operacoes']+=1
        if v>0:u['positivos']+=1
        t=self.totais[via,m];t['closed']+=1;t['positive']+=int(v>0);t['net']+=v;t['fees']+=taxas
        self.testados.add(a)
    def resumo(self):
        def linha(v):
            return dict(closed=v['closed'],positive=v['positive'],net=str(v['net']),fees=str(v['fees']))
        return dict(regra=REGRA,objetivo=OBJETIVO,contagens=dict(self.resultados),
            pesquisadoras_com_execucao=len(self.testados),
            mercados={via:{m:linha(self.totais[via,m]) for m in PRODUCTS}
                      for via in ('carteira','sonda','laboratorio')})
    def score(self,a,frozen):
        u=self.autores[a.id]
        return placar(frozen,D(u['capital'])/D(INITIAL[a.market]),u['testes'],u['soma']/max(1,u['testes']))
