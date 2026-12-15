"""Mérito econômico por autora. Laboratório não é capital."""
from collections import Counter,defaultdict
from decimal import Decimal as D
from decisao118 import Vida118
from sobrevivencia import chave,montante,lab
from r111_wallet import INITIAL

class Vida119(Vida118):
    def __init__(self,frames):
        super().__init__(frames)
        self.risk=defaultdict(Counter);self.evidence=defaultdict(list)
    def concluir(self,j,r,frame):
        super().concluir(j,r,frame)
        if not r['valid'] or r['state']!='closed':return
        a=j['author'];m=j['policy']['market'];net=D(r['flat_delta_native'])
        u=self.risk[a];ret=net/montante(m,j['policy'],frame)
        # A pesquisa desempata apenas quem ainda não realizou lucro.
        u['lab_down']+=min(D(0),ret)**2
        if lab(j):return
        u['n']+=1;u['wins']+=int(net>0);u['net']+=net;u['fees']+=D(r['account']['fees'])
        u['peak']=max(u['peak'],u['net']);u['dd']=max(u['dd'],u['peak']-u['net'])
        u['worst']=max(u['worst'],D(r.get('max_equity_decline','0')))
        key=a,chave(j),j['destino']['direcao']
        hist=self.evidence[key]
        if net>0 and (not hist or hist[-1]<j['start']):
            hist.append(r['settled_at'])
            if len(hist)>=2:u['replicas']+=1
        if net>0 and j['destino']['via']=='carteira' and j['destino']['autoras']>=3:
            u['confirmadas']+=1
    def score(self,a,frozen):
        u=self.risk[a.id];n=u['n'];initial=D(INITIAL[a.market])
        s=self.autores[a.id];k=s['testes'];v=D(u['net'])/initial
        reproducible=u['replicas']+u['confirmadas']>0
        # Taxas já estão no líquido. Penalizar o risco sem descontar duas vezes o mesmo custo.
        adj=float(v)*n/(n+3)-float(D(u['dd'])/initial)*.5-float(u['worst'])*.25
        research=(float(s['soma'])/(k+6)-.5*(float(u['lab_down'])/(k+6))**.5) if k else -1.
        return (int(not frozen),int(reproducible and v>0 and adj>0),int(adj>0 and v>0),
                round(adj,13),round(research,13),float(v))
    def resumo(self):
        z=super().resumo()
        z['merito119']=dict(positivas=sum(u['net']>0 for u in self.risk.values()),
            com_repeticao=sum(u['net']>0 and bool(u['replicas'] or u['confirmadas']) for u in self.risk.values()),
            por_autora={str(i):{k:str(v) for k,v in s.items()} for i,s in self.risk.items() if s['n']})
        return z
