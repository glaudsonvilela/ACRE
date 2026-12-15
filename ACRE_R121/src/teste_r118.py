"""Invariantes da R118. Os casos sintéticos não definem critérios de aceitação financeira."""
import unittest
from unittest.mock import patch
from decimal import Decimal as D
import numpy as np
from decisao118 import old,alternatives,horizon,contrast,dataset,Vida118
from ciencia115 import Vida115,Science
from r1115_execution import upgrade
from r111_paper import digest
from sobrevivencia import chave
from pesquisa import config

def policy(m='um',**kw):
    return upgrade(dict(market=m,signal='momentum5',hold=80),**kw)

def observation():
    return dict(momentum5=D('.001'),spread=D('.00001'),trade_imbalance=D('.2'),volatility=D('.0002'))

def frames(a='100',b='100.1',end='100.2'):
    def frame(v):
        return {'quotes':{'um':{'asks':[[v,'1']],'bids':[[v,'1']]}}}
    return [frame(a)]*40+[frame(b)]*40+[frame(end)]*5

def job(i=1,k=80,**kw):
    p=policy()
    return dict(dict(policy=p,policy_hash=digest(p),author=i,id=i,start=k,origin='local'),**kw)

class Escolha(unittest.TestCase):
    def test_apenas_uma_variavel(self):
        for m in ['spot','um','cm']:
            for h in [1,29,30,80,240,300]:
                p=policy(m,hold=h)
                rows=alternatives(p)
                self.assertEqual('lado' in rows,m!='spot')
                for edit,q in rows.items():
                    self.assertEqual(sum(q[k]!=p[k] for k in p),1)
                    self.assertEqual(q,Science.mutate(p,edit))
                    if edit!='lado':self.assertTrue(30<=q['hold']<=300)
    def test_espera_e_teto(self):
        self.assertEqual(horizon(policy(wait=60),'encurtar')['hold'],60)
        self.assertIsNone(horizon(policy(wait=60,hold=60),'encurtar'))
        self.assertIsNone(horizon(policy(hold=300),'alongar'))
    def test_todas_negativas_nao_implica_mesma_escolha(self):
        y=np.array([[-.6,-.1,-.5,-.4],[-.6,-.5,-.1,-.4],[-.6,-.4,-.5,-.1],[-.6]*4])
        with patch.object(old,'math_tool',side_effect=y) as fn:
            a,b=contrast('um',observation(),1,policy(),dict(x=[],y=[]),dict(adaptado=0,original=1,sem_G2=2,sem_G1=3))
        self.assertEqual(fn.call_count,4)
        self.assertEqual([a['adaptado'],a['original'],a['sem_G2']],['alongar','encurtar','lado'])
        self.assertNotEqual(a['sem_G1'],'lado')
        self.assertAlmostEqual(b['melhor_delta'],.5)
        self.assertTrue(b['somente_laboratorio'])
    def test_igualdade_real(self):
        with patch.object(old,'math_tool',return_value=np.array([-.1,-.2,-.2,-.2])):
            a,b=contrast('um',observation(),1,policy(),dict(x=[],y=[]),dict(adaptado=0,original=1,sem_G3=2))
        self.assertEqual(len(set(a.values())),1)
        self.assertLess(b['melhor_delta'],0)
    def test_infinito_rejeitado(self):
        with patch.object(old,'math_tool',return_value=np.array([0,0,np.inf,0])):
            with self.assertRaises(ValueError):contrast('um',observation(),1,policy(),dict(x=[],y=[]),dict(adaptado=0))
    def test_prazo_e_alvo(self):
        x,y=dataset([(dict(mercado='um',direcao=d,policy=policy(hold=h),retorno='-.001'),observation())
                     for d,h in ((1,60),(-1,60),(1,120))])
        np.testing.assert_allclose(x[0,:2],-x[1,:2])
        self.assertEqual(x[0,2],0)
        self.assertGreater(x[2,2],0)
        self.assertTrue(all(y==y[0]) and y[0]<0)
    def test_perfis_independentes(self):
        for suffix in ('cabecas','cerberos'):
            for name,on,cost in [('r117_',False,False),('r118_',True,True),('r118_custo_',False,True),('r118_decisao_',True,False)]:
                c=config(name+suffix)
                self.assertTrue(c['aprende117'])
                self.assertEqual(bool(c.get('relativo118')),on)
                self.assertEqual(bool(c.get('custos118')),cost)

class Triagem(unittest.TestCase):
    def test_bloqueio_devolve_reserva(self):
        a=Vida118(frames('100','100.01','100.03'));j=job()
        self.assertEqual(Vida115().marcar(j,observation(),60)['via'],'sonda')
        v=a.marcar(j,observation(),60)
        self.assertEqual(v['motivo'],'movimento_abaixo_do_custo')
        self.assertFalse(a.ocupado or a.repetida or a.ultimo or a.active)
        self.assertEqual(a.resultados['agendadas_sonda'],0)
        self.assertEqual(a.resultados['agendadas_laboratorio'],1)
    def test_aquecimento(self):
        a=Vida118([])
        self.assertEqual(a.marcar(job(k=79),observation(),60)['motivo'],'aquecimento_sonda')
    def test_divergencia(self):
        a=Vida118(frames('100','101','100.2'))
        self.assertEqual(a.marcar(job(),observation(),60)['motivo'],'tendencia_divergente')
    def test_liberar_apos_encerramento(self):
        a=Vida118(frames());j=job();obs=observation()
        j['destino']=a.marcar(j,obs,60)
        self.assertEqual(j['destino']['via'],'sonda')
        self.assertEqual(a.marcar(job(2,81),obs,61)['motivo'],'sonda_em_aberto')
        a.concluir(j,dict(state='invalid',valid=False),{})
        self.assertEqual(a.marcar(job(2,82),obs,62)['via'],'sonda')
    def test_tres_autoras_preservam_uso_regular(self):
        a=Vida118([]);j=job(5,80)
        a.historico[chave(j)]=[(n,n+1,1,n,n,D('.003')) for n in [1,4,7]]
        self.assertEqual(a.marcar(j,observation(),60)['via'],'carteira')
    def test_pesquisa_continua(self):
        a=Vida118([])
        self.assertEqual(a.marcar(job(origin='refutacao115'),observation(),60)['via'],'laboratorio')
    def test_so_preco_disponivel(self):
        f=frames()[:81]
        a=Vida118(f);b=Vida118(f+frames('10','50','8'))
        self.assertEqual(a.marcar(job(),observation(),45),b.marcar(job(),observation(),45))
    def test_venda_exige_queda(self):
        obs=observation();obs['momentum5']*=-1
        self.assertEqual(Vida118(frames('101','100.4','100')).marcar(job(),obs,45)['via'],'sonda')
        self.assertEqual(Vida118(frames()).marcar(job(),obs,45)['via'],'laboratorio')

class Padrao(unittest.TestCase):
    def test_sem_promocao_da_regressao(self):
        from principal import profile
        with patch('cerberos115.available',return_value=True):
            c=config(profile('sim'))
            self.assertTrue(c['custos118'] and c['aprende117'])
            self.assertFalse(c['relativo118'])
    def test_fundacao_exigida_no_piloto(self):
        from principal import check_pilot
        bogus=dict(variant='r118_custo_cerberos',ciencia115=dict(cerberos={'fundacao':None}))
        with self.assertRaisesRegex(RuntimeError,'Piloto sem CERBEROS'):check_pilot(bogus)
    def test_risco_preservado(self):
        from comparacao118 import exits
        j=job();j['destino']=dict(via='sonda')
        r=dict(valid=True,state='closed',events=[[10,'risk_trigger'],[11,'reduce']])
        from pathlib import Path
        with patch('comparacao118.lines',return_value=[dict(id=1,result=r)]),patch('comparacao118.replay') as replay:
            z=exits(Path('offline'),{}, {1:j},100)
            self.assertEqual(z['contagens'],{'encerradas':1,'risco':1})
            replay.assert_not_called()
    def test_laboratorio_nao_desbloqueia_sonda(self):
        a=Vida118(frames());j=job()
        j['destino']=a.marcar(j,observation(),50)
        q=job(2,81,origin='refutacao115')
        q['destino']=a.marcar(q,observation(),51)
        a.concluir(q,dict(state='invalid',valid=False),{})
        self.assertEqual(a.active,{'um':1})
    def test_repor_ultimo_da_autora(self):
        a=Vida118(frames('100','100.01','100.03'))
        a.ultimo[1]=2
        self.assertEqual(a.marcar(job(),observation(),60)['via'],'laboratorio')
        self.assertEqual(a.ultimo,{1:2})
