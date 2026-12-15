"""Garantias locais da R117. Nenhuma credencial ou chamada externa."""
import unittest,torch,tempfile,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from plasticidade import signature,fingerprints
from treino117 import NAMES,Group,TOTAL,save_weights,update,infer,TOL
from cerberos117 import Adaptive
from pesquisa import config

class Instrumentos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ad=Adaptive('cabecas')
    def setUp(self):
        self.learning=copy.deepcopy(self.ad.learning)
    def group(self,name,start,end,offset=.3):
        x,y=self.learning.bench
        return Group(name,start,end,tuple(a[:4].clone() for a in x),torch.full((4,),offset))
    def test_piloto_rejeita_fundacao_ausente(self):
        from principal import check_pilot
        bogus=dict(variant='r117_cerberos',ciencia115=dict(cerberos={'fundacao':None}))
        with self.assertRaisesRegex(RuntimeError,'Piloto sem CERBEROS'):check_pilot(bogus)
    def test_treino_sem_dados_suficientes(self):
        l=self.learning;events=[]
        l.step(SimpleNamespace(k=300,log=lambda *q:events.append(q)))
        self.assertFalse(events);self.assertEqual(l.initial,l.current)
    def test_cinco_especialistas(self):
        self.assertEqual(self.learning.n,TOTAL)
        self.assertEqual(len(self.learning.bench[1]),64)
        self.assertEqual(tuple(self.learning.nets),NAMES)
        self.assertTrue(all(p.requires_grad for net in self.learning.nets.values() for p in net.parameters()))
        self.assertFalse(any(p.requires_grad for net in self.ad.heads+self.ad.g3 for p in net.parameters()))
        self.assertEqual(self.learning.orig,self.learning.initial)
    def test_perfis(self):
        self.assertTrue(config('r117_cerberos')['aprende117'])
        self.assertTrue(config('r117_cerberos')['gradiente'])
        self.assertEqual(config('r117_cerberos')['cerberos'],'completo')
        self.assertNotIn('aprende117',config('r116_cerberos'))
        self.assertNotIn('aprende117',config('r117'))
        self.assertFalse(config('r116_fixo')['gradiente'])
    def step_candidate(self,n='G1',reverse=False,fail=False,nan=False):
        le=self.learning;net=le.nets[n];X,_=le.bench
        with torch.no_grad():base=infer(net,n,X)
        move=torch.full_like(base,.15 if not nan else float('nan'))
        return update(n,net,le.fixed[n],(X,base+move),(X,base+(-move if reverse else move)),
            le.bench,-1 if fail else le.baseline[n])
    def test_rota_com_fundacao(self):
        import cerberos115 as ce
        from contextlib import ExitStack
        with tempfile.TemporaryDirectory() as root,ExitStack() as st:
            if not ce.available():
                f=Path(root)/'fixture.pt'
                with torch.random.fork_rng(devices=[]):
                    torch.manual_seed(1717)
                    torch.save({'state':ce.old.CortexQuant().state_dict()},f)
                st.enter_context(patch.object(ce,'R8',f));st.enter_context(patch.object(ce,'HASH',ce.sha(f)))
            full=Adaptive('completo')
            self.assertTrue(all(not p.requires_grad for p in full.base.parameters()))
            self.assertTrue(all(not p.requires_grad for hd in full.heads for p in hd.q.parameters()))
            ref=signature(full.base);self.learning=full.learning
            for n in NAMES:
                z=self.step_candidate(n)
                self.assertTrue(z['aceito'],z);self.assertNotEqual(z['sha_antes'],z['sha_depois'])
            self.assertEqual(signature(full.base),ref)
    def test_passo_e_integridade(self):
        for n in NAMES:
            z=self.step_candidate(n)
            self.assertTrue(z['aceito'],z)
            self.assertNotEqual(z['sha_depois'],z['sha_antes'])
            self.assertLess(z['candidato'],z['antes'])
            self.assertLessEqual(z['passo'],.000501)
            self.assertEqual(signature(self.learning.fixed[n]),z['sha_antes'])
            self.assertTrue(all(p.grad is None for p in self.learning.nets[n].parameters()))
    def test_recusa_por_erro(self):
        z=self.step_candidate(reverse=True);self.assertEqual(z['motivo'],'validacao')
        self.assertEqual(z['sha_depois'],z['sha_antes'])
    def test_recusa_por_retencao(self):
        z=self.step_candidate(fail=True);self.assertEqual(z['motivo'],'retencao')
        self.assertEqual(z['sha_depois'],z['sha_antes'])
    def test_recusa_por_nan(self):
        z=self.step_candidate(nan=True);self.assertEqual(z['motivo'],'nao_finito')
        self.assertEqual(z['sha_depois'],z['sha_antes'])
    def test_janelas(self):
        l=self.learning;log=[]
        for idx in range(6):
            a=idx*30
            l.history.append(self.group(str(idx),a,a+24))
        e=SimpleNamespace(k=80,log=lambda k,v:log.append(v));l.step(e)
        self.assertFalse(log)
        e.k=180;l.step(e)
        self.assertEqual(len(log),1)
        self.assertEqual(log[0]['treino'],['0','1','2']);self.assertEqual(log[0]['validacao'],['3','4','5'])
        l.step(e);self.assertEqual(len(log),1)
        l.check()
    def test_refuse_duplicates(self):
        m={'mistura':np.zeros(4)}
        g=self.group('grupo',21,25)
        self.learning.score(g,m,m)
        with self.assertRaises(ValueError):self.learning.score(g,m,m)
        with self.assertRaises(ValueError):self.learning.score(self.group('ordem',22,22),m,m)
    def test_mudanca_fora_do_treino(self):
        self.step_candidate()
        with self.assertRaises(ValueError):self.learning.check()
    def test_estado(self):
        l=self.learning
        for n in NAMES:self.step_candidate(n)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'teste.pt';s=save_weights(f,l.nets)
            expected=fingerprints(l.nets)
            other=copy.deepcopy(self.ad.learning);other.restore(f,s,expected)
            self.assertEqual(other.initial,expected);self.assertNotEqual(other.initial,other.orig)
            other.check()
            with self.assertRaises(ValueError):other.restore(f,s,l.orig)
            with f.open('ab') as out:out.write(b'erro')
            with self.assertRaises(ValueError):other.restore(f,s,expected)
    def test_adaptacao_sem_alterar_referencia(self):
        ad=copy.deepcopy(self.ad)
        x=np.random.default_rng(75).normal(size=(24,3));y=x[:,0]*x[:,1]
        z=ad.predict(x,y)[0];ad.learning=self.learning
        self.step_candidate()
        q=ad.predict(x,y)[0];self.assertFalse(np.allclose(z[:,0],q[:,0]))
        self.assertTrue(np.allclose(z[:,0],ad.original['G1']))
        self.assertTrue(np.allclose(z[:,1:],q[:,1:]))
