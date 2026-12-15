"""R118 experimental. Cenários de laboratório e confirmação de sondas em PAPER."""
from decimal import Decimal as D,localcontext
import math
import numpy as np
from r111_paper import FEE,mid,need
from r1115_execution import validate
from sobrevivencia import chave
from ciencia115 import Vida115
from cerberos115 import old,PROGRAMS

def point(m,obs,d,h):
    # O prazo faz parte do problema porque é uma variável manipulável.
    need(d in (-1,1) and 1<=h<=300,'cenário sem direção ou prazo')
    return [math.tanh(float(obs['momentum5'])*d/float(FEE[m])),
            float(obs['trade_imbalance'])*d,math.log(h/60)/math.log(60)]

def dataset(rows):
    X=[point(v['mercado'],obs,v['direcao'],v['policy']['hold']) for v,obs in rows]
    # Mesmo retorno líquido dos episódios, sem reembolsar nenhuma taxa.
    y=[math.tanh(float(v['retorno'])/(2*float(FEE[v['mercado']]))) for v,_ in rows]
    return np.asarray(X),np.asarray(y)

def horizon(p,edit):
    h=p['hold']
    if edit=='encurtar':h=max(30,p['wait'],h//2)
    elif edit=='alongar':h=min(300,h+max(30,h//2))
    else:raise ValueError('mudança de prazo desconhecida')
    if edit=='encurtar' and h>=p['hold'] or edit=='alongar' and h<=p['hold']:return None
    return validate(dict(p,hold=h))

def alternatives(p):
    rows={}
    for name in ('alongar','encurtar'):
        q=horizon(p,name)
        if q:rows[name]=q
    if p['market']!='spot':
        try:rows['lado']=validate(dict(p,signal=['neg',p['signal']]))
        except ValueError:pass
    need(rows and all(sum(p[k]!=q[k] for k in p)==1 for q in rows.values()),'contraprova inválida')
    return rows

def contrast(m,obs,d,p,pool,choices):
    # As candidatas mudam uma variável. Nenhum preço futuro ou resultado do
    # reteste é acessível aqui. O controle original será executado em paralelo.
    candidates=alternatives(p)
    keys=list(candidates)
    probe=np.asarray([point(m,obs,d,p['hold'])]+[
        point(m,obs,-d if edit=='lado' else d,q['hold']) for edit,q in candidates.items()])
    # A mesma matriz é usada no conjunto adaptado e em todas as ablações.
    predictions=np.stack([old.math_tool(program,pool['x'],pool['y'],probe) for program in PROGRAMS])
    need(np.isfinite(predictions).all(),'regressão não finita')
    scores=np.clip(predictions,-1.,1.)
    delta=scores[:,1:]-scores[:,0,None]
    selected={}
    for name,i in choices.items():
        # Empates numéricos não justificam inverter o lado. Nunca gerar uma
        # mudança artificial só para distinguir dois especialistas.
        best=float(max(delta[i]))
        near=[k for k,x in enumerate(delta[i]) if best-float(x)<=1e-8]
        idx=min(near,key=lambda k:(keys[k]=='lado',abs(candidates[keys[k]]['hold']-p['hold']),k))
        selected[name]=keys[idx]
    j=choices['adaptado']
    return selected,dict(variaveis=keys,controle=scores[:,0].tolist(),diferencas=delta.tolist(),
                          melhor_delta=float(max(delta[j])),somente_laboratorio=True)

class Vida118(Vida115):
    """Sondas com evidência de movimento anterior e sem sobreposição no mercado."""
    def __init__(self,frames):
        super().__init__()
        self.frames=frames
        self.active={}

    def confirmation(self,j,d):
        p=j['policy'];m=p['market'];k=j['start']
        h=min(180,p['hold'])
        if k<h:return 'aquecimento_sonda',dict(prazo=h)
        with localcontext() as c:
            c.prec=40
            px=lambda idx:mid(self.frames[idx]['quotes'][m])
            end=px(k)
            a,b=[d['direcao']*(end/px(k-n)-1) for n in (h,h//2)]
            cost=D(d['custo'])
            evidence=dict(prazo=h,janela=str(a),metade=str(b),custo=str(cost))
            if m in self.active:return 'sonda_em_aberto',evidence
            if min(a,b)<=0:return 'tendencia_divergente',evidence
            if max(a,b)<cost:return 'movimento_abaixo_do_custo',evidence
        return None,evidence

    def marcar(self,j,obs,tick):
        a=j['author'];k=j['start'];m=j['policy']['market'];previous=self.ultimo.get(a)
        d=super().marcar(j,obs,tick)
        d['regra']='lucro_liquido/3'
        if d['via']!='sonda':return d
        reason,d['confirmacao118']=self.confirmation(j,d)
        if not reason:
            self.active[m]=j['id']
            return d
        self.ocupado.discard((m,k));self.repetida.discard((chave(j),k))
        if previous is None:self.ultimo.pop(a,None)
        else:self.ultimo[a]=previous
        self.resultados['agendadas_sonda']-=1
        self.resultados['motivo_'+d['motivo']]-=1
        self.resultados['agendadas_laboratorio']+=1
        self.resultados['motivo_'+reason]+=1
        d.update(via='laboratorio',motivo=reason)
        return d

    def concluir(self,j,r,frame):
        if j['destino']['via']=='sonda':
            need(self.active.pop(j['policy']['market'],None)==j['id'],'sonda divergente')
        super().concluir(j,r,frame)

    def resumo(self):
        s=super().resumo()
        s.update(regra='lucro_liquido/3',sondas_em_aberto=dict(self.active))
        return s
