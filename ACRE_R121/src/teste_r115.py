"""Testes operacionais R115. CPU, sem credenciais e sem ordens."""
from pathlib import Path
from decimal import Decimal as D
import tempfile,unittest,json,torch
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import cerberos115 as cb
from ciencia115 import Science,Vida115,series,reason
from plasticidade import step_checked,signature
from sobrevivencia import atual
from pesquisa import config
from r111_paper import digest
from r1115_execution import upgrade
from principal import profile

def policy(m='um'):
    return upgrade(dict(market=m,signal='momentum5',exit='0',hold=80,wait=2,budget='100'))
class Experimento(unittest.TestCase):
    def test_perfis(self):
        self.assertFalse(config('r115_fixo')['gradiente']);self.assertTrue(config('r115')['gradiente'])
        self.assertNotIn('gradiente',config('r114'))
        with patch('cerberos115.available',return_value=False):
            self.assertEqual(profile('auto'),'r121')
            with self.assertRaises(RuntimeError):profile('sim')
        with patch('cerberos115.available',return_value=True):
            self.assertEqual(profile('auto'),'r121_cerberos')
            self.assertEqual(profile('nao'),'r121')
    def test_expiracao(self):
        from continuidade115 import TTL,fresh
        q=dict(disponivel_ms=100,vence_ms=100+TTL)
        self.assertTrue(fresh(q,101))
        self.assertFalse(fresh(q,100+TTL))
        with self.assertRaises(ValueError):fresh(q,99)
    def test_r8(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'foundation_r8.pt';self.assertFalse(cb.available(p))
            p.write_bytes(b'checkpoint invalido')
            with self.assertRaises((RuntimeError,ValueError)):cb.available(p)
    def test_cerberos(self):
        a=cb.Advisor('cabecas')
        self.assertIsNone(a.identity['fundacao'])
        self.assertEqual(a.identity['social_por_autora'],63985)
        r=np.random.default_rng(122);x=r.normal(size=(26,3));y=x[:,1]*x[:,2]
        z=a.predict(x,y)
        self.assertEqual(z[0].shape,(4,3));self.assertTrue(np.isfinite(z[0]).all())
        self.assertEqual(z[1].shape,(4,128))
        if cb.available():
            b=cb.Advisor('completo');self.assertEqual(b.identity['fundacao'],cb.HASH)
            self.assertTrue(np.isfinite(b.predict(x,y)[0]).all())
    def test_causas(self):
        for value,expected in [('1','lucro'),('-.1','taxas'),('-.3','direcao_ou_prazo')]:
            self.assertEqual(reason(dict(flat_delta_native=value,account={'fees':'.2'},events=[])),expected)
    def test_unico_fator(self):
        for change in ['prazo','lado','custo']:
            p=policy();v=Science.mutate(p,change)
            self.assertEqual(sum(v[k]!=p[k] for k in v),1)
        self.assertEqual(Science.mutate(policy('spot'),'lado')['signal'],'momentum5')
    def test_serie(self):
        z=series([dict(id=i,inicio=a,fim=b) for i,a,b in [(1,2,9),(2,5,8),(3,9,10),(4,11,15)]])
        self.assertEqual([r['id'] for r in z],[1,4])
    def test_protecao(self):
        obs=dict(momentum5=D('.01'),volatility=D('.001'),spread=D('.0001'));p=policy()
        j=dict(policy=p,start=200,author=4,policy_hash=digest(p),gestao=True,origin='replica115')
        life=Vida115();key=(digest(p),True)
        life.historico[key]=[(10,90,1,1,1,D('.01')),(91,180,1,2,2,D('.01'))]
        self.assertEqual(life.marcar(j,obs,10)['via'],'laboratorio')
        self.assertFalse(life.ocupado or life.ultimo)
        j['origin']='daedalus';self.assertEqual(life.marcar(j,obs,10)['motivo'],'aguarda_terceira')
        life.historico[key].append((181,190,1,3,3,D('.01')))
        self.assertEqual(life.marcar(j,obs,10)['via'],'carteira')
    def test_rejeicao_e_aceite(self):
        # O mesmo lote com rótulo invertido como controle força rollback.
        class Model(torch.nn.Module):
            def __init__(self):
                super().__init__();self.head=torch.nn.Linear(1,6);self.head.weight.data.zero_();self.head.bias.data.zero_()
            def forward(self,x):return dict(focus=self.head(x))
        m=Model();h=signature(m)
        x=[dict(x=[1.],focus='regime')];y=[dict(x=[1.],focus='custo')]
        self.assertFalse(step_checked(m,'hermes',x,y)['aceito']);self.assertEqual(signature(m),h)
        self.assertTrue(step_checked(m,'hermes',x,x)['aceito']);self.assertNotEqual(signature(m),h)
    def test_credito(self):
        a=SimpleNamespace(id=3,market='um');v=Vida115();v.autores[3]['testes']=1;v.autores[3]['soma']=D('-.02')
        self.assertEqual(v.score(a,False)[1],0);v.autores[3]['capital']=D('.02')
        self.assertEqual(v.score(a,False)[1],1)
