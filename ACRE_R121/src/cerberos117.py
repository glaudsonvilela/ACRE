"""Os dois grupos recebem a mesma matriz. Os originais e a R8 permanecem imutáveis."""
from collections import defaultdict
import numpy as np
import torch
from cerberos115 import Advisor,old,PROGRAMS,vector
from treino117 import Learning,infer,Group,NAMES
from r111_paper import need

def combine(cols):
    return np.stack([cols['G1'],cols['G2'],np.mean([cols[n] for n in NAMES[2:]],axis=0)],axis=1)

def outputs(cols,mix):
    return {**cols,'G3':combine(cols)[:,2],'mistura':mix}

class Adaptive(Advisor):
    def __init__(self,mode,relative=False):
        self.relative=relative
        super().__init__(mode)
        need(mode in ('completo','cabecas'),'perfil sem treino')
        self.learning=Learning(self)
        self.control=defaultdict(list);self.comparison=None
        self.study={}
        self.identity['escopo']='instrumentos em laboratório, sem execução de carteira'
    def instrumentos117(self,h,new,prev,extra):
        X=self.X=(h.detach(),new,prev,extra)
        self.original={n:infer(net,n,X).numpy() for n,net in self.learning.fixed.items()}
        self.current={n:infer(net,n,X).numpy() for n,net in self.learning.nets.items()}
        return combine(self.current)
    def contexto117(self,m,pool,weights):
        w=np.stack([old.route(self.control[m],v,pool['context']) for v in pool['sig']])
        fixed=combine(self.original)
        pool.update(original=outputs(self.original,(w*fixed).sum(1)),atual=outputs(self.current,pool['mix']),
                    w=weights,fixos=fixed,X=self.X)
        # A previsão para aconselhamento pode mudar. A previsão que aguarda
        # quatro desfechos futuros conserva sua própria matriz e instante.
        if m not in self.study:
            self.study[m]=pool
            self.stats['janelas_abertas']+=1
        else:self.stats['janelas_preservadas']+=1
    def progress(self):
        return {m:dict(ate=p['ate'],observados=len(self.pending.get((m,p['context']),[])))
                for m,p in self.study.items()}
    def observe117(self,e,m,v,obs):
        pool=self.study.get(m)
        if not pool or v['inicio']<=pool['ate']:return
        key=m,pool['context']
        before=self.stats['observacoes']
        self._observe_pool(m,v,obs,pool)
        if before==self.stats['observacoes']:return
        q=self.pending[key];rows=self.records[m][-4:]
        ids=[z['id'] for z,_ in q]
        need(len(set(ids))==4 and all(z['inicio']>pool['ate'] for z,_ in q),'amostra prematura')
        for z,f in zip(rows,pool['fixos']):
            self.control[m].append(dict(z,expert=f.tolist()))
        self.control[m]=self.control[m][-128:]
        y=[z['y'] for z in rows]
        self.learning.score(Group(key[1],pool['ate'],e.k,pool['X'],torch.tensor(y,dtype=torch.float32)),
                            pool['original'],pool['atual'])
        self.stats['grupos_'+m]+=1
        del self.study[m], self.pending[key]
        e.log('bloco117',dict(mercado=m,contexto=key[1],ate=pool['ate'],alvos=ids,ganho=y,
            original={n:z.tolist() for n,z in pool['original'].items()},adaptado={n:z.tolist() for n,z in pool['atual'].items()}))
    def sugestoes117(self,m,obs,d,p,pool,s):
        # A mesma correção privada é mantida em todos os cenários desta decisão.
        extra=s-pool['mix'];weights=pool['w'];ex=pool['exp']
        variants={'adaptado':s,'original':pool['original']['mistura']+extra}
        for i,g in enumerate(('G1','G2','G3')):
            w=weights.copy();w[:,i]=0
            variants['sem_'+g]=(w*ex).sum(1)/w.sum(1)+extra
        for name in NAMES[2:]:
            other=[pool['atual'][n] for n in NAMES[2:] if n!=name]
            variants['sem_'+name]=s+weights[:,2]*(np.mean(other,axis=0)-ex[:,2])
        vx=np.array([vector(m,obs,d)])
        choices={k:int(score.argmax()) for k,score in variants.items()}
        if self.relative:
            from decisao118 import contrast
            moves,detail=contrast(m,obs,d,p,pool,choices)
            self.comparison=dict(contexto=pool['context'],escolhas=choices,mudancas=moves,comparacao118=detail)
            self.stats['intervencao_'+moves['adaptado']]+=1
            self.stats['sem_ganho_estimado']+=int(detail['melhor_delta']<=0)
            return
        edits={}
        for j in set(choices.values()):
            y=float(old.math_tool(PROGRAMS[j],pool['x'],pool['y'],vx)[0])
            edits[j]=('saida' if p['exit']!='0' else 'prazo') if y>=0 else ('custo' if np.argmax(pool['qs'])==2 else 'lado' if m!='spot' else 'prazo')
        self.comparison=dict(contexto=pool['context'],escolhas=choices,mudancas={k:edits[v] for k,v in choices.items()})
    def advise(self,*args):
        self.comparison=None
        answer=super().advise(*args)
        if self.comparison:need(answer==self.comparison['mudancas']['adaptado'],'divergência da recomendação')
        return answer
    def summary(self):
        return dict(super().summary(),treino117=self.learning.summary(),em_avaliacao=self.progress())
