"""R117.2. Testes da cronologia, integridade e sinalização do treino do CERBEROS."""
import copy
import unittest
import tempfile
import io
from pathlib import Path
from types import SimpleNamespace
from contextlib import redirect_stdout
from decimal import Decimal as D
import torch
from cerberos117 import Adaptive
from principal import check_coverage
from reteste117 import differences,source_dir
from treino117 import Group,NAMES
from continuidade115 import publish

class Cobertura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.advisor=Adaptive('cabecas')
    def setUp(self):
        self.adv=copy.deepcopy(self.advisor)
        self.learning=self.adv.learning
        self.log=[]
        self.e=SimpleNamespace(k=100,log=lambda a,b:self.log.append((a,b)))
    def group(self,name,start,end):
        X,y=self.learning.bench
        return Group(name,start,end,tuple(q[:4] for q in X),y[:4].clone())
    def test_minimo_sem_esvaziar_treino(self):
        self.learning.history=[self.group('a',1,8),self.group('b',2,9),self.group('c',10,13)]
        self.learning.step(self.e)
        self.assertEqual(len(self.log),1)
        self.assertEqual(self.log[0][1]['treino'],['a','b'])
        self.assertEqual(self.log[0][1]['validacao'],['c'])
        self.assertEqual(self.learning.tries,dict.fromkeys(NAMES,1))
        self.learning.step(self.e)
        self.assertEqual(len(self.log),1)
    def test_conflito_de_tempo(self):
        self.learning.history=[self.group('a',1,10),self.group('b',1,20),self.group('c',20,31)]
        self.learning.step(self.e)
        self.assertFalse(self.log)
        self.assertEqual(self.learning.reason,'sem_dois_grupos_anteriores')
    def test_futuro_ignorado(self):
        self.learning.history=[self.group('a',1,8),self.group('b',2,9),self.group('c',10,101)]
        self.learning.step(self.e)
        self.assertFalse(self.log)
        self.assertEqual(self.learning.reason,'menos_de_tres_grupos')
    def test_uma_validacao_nao_reusar_retroativamente(self):
        self.learning.last=45
        self.learning.history=[self.group('a',1,8),self.group('b',2,9),self.group('c',40,60)]
        self.learning.step(self.e)
        self.assertFalse(self.log)
        self.assertEqual(self.learning.reason,'sem_grupo_novo')
    def test_ate_dez_e_tres(self):
        self.learning.history=[self.group(str(i),i*5,i*5+1) for i in range(16)]
        aa,bb,why=self.learning.split(100)
        self.assertEqual((len(aa),len(bb),why),(10,3,'tentativa'))
        self.assertLess(max(v.after for v in aa),min(v.before for v in bb))
    def sample(self,k):
        return (dict(id=k,inicio=k,mercado='um',direcao=1,retorno=str((k%4-1)*.00003)),
             dict(momentum5=D(k%11)/10000,volatility=D(k%5)/10000,trade_imbalance=D(k%3-1)/10))
    def test_conservar_previsao_ao_atualizar(self):
        ad=self.adv
        rows=[self.sample(i) for i in range(2,21)]
        ad.refresh(self.e,'um',rows)
        original=ad.study['um']
        self.e.k=150
        for k in (95,100,103,103,115,125):
            ad.observe117(self.e,'um',*self.sample(k))
        self.assertEqual(ad.progress()['um'],dict(ate=100,observados=3))
        ad.refresh(self.e,'um',rows+[self.sample(125)])
        self.assertNotEqual(ad.pools['um']['context'],original['context'])
        self.assertIs(ad.study['um'],original)
        self.e.k=160
        ad.observe117(self.e,'um',*self.sample(132))
        self.assertEqual(self.learning.samples,1)
        self.assertFalse(ad.pending)
        self.assertFalse(ad.progress())
        self.assertEqual(self.log[-1][1]['alvos'],[103,115,125,132])
        self.assertEqual(self.log[-1][1]['contexto'],original['context'])
        self.assertEqual(self.learning.history[0].before,100)
        ad.observe117(self.e,'um',*self.sample(132))
        self.assertEqual(self.learning.samples,1)
    def test_nao_aprova_zero_tentativas(self):
        tr=self.learning.summary()
        r=dict(audit=dict(cerberos117=dict(validado=True,grupos=0,tentativas=0)),
               ciencia115=dict(cerberos=dict(treino117=tr)))
        with redirect_stdout(io.StringIO()) as out:
            self.assertFalse(check_coverage(r,Path('campanha')))
        self.assertIn('COBERTURA_PARCIAL',out.getvalue())
    def test_recusar_todos_passos_ainda_testa_os_cinco(self):
        tr=self.learning.summary()
        tr['tentativas']=dict.fromkeys(NAMES,1);tr['recusas']={'validacao':5};tr['grupos']=3
        r=dict(audit=dict(cerberos117=dict(validado=True,grupos=3,tentativas=5)),
               ciencia115=dict(cerberos=dict(treino117=tr)))
        self.assertTrue(check_coverage(r,Path('campanha')))
    def test_recusa_publicar_parcial(self):
        r=dict(configuration=dict(aprende117=True),audit=dict(cerberos117=dict(validado=True)),
               ciencia115=dict(cerberos=dict(treino117=dict(tentativas={'G1':1}))))
        with self.assertRaisesRegex(ValueError,'CERBEROS não auditado'):publish(Path('campanha'),r)
    def test_decisao_mesmo_com_troca_de_instrumento(self):
        t={'mercados':{'spot':{'sem_G1':{'pares':3,'instrumento_diferente':2,'diferentes':0}}}}
        a=differences(t)['sem_G1']
        self.assertEqual(a['instrumento_diferente'],2)
        self.assertEqual(a['diferentes'],0)
    def test_localizar_sessao_sem_selecionar_piloto(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for item in ('R117-1-01-60min','R117-1-02-60min','R117-1-03-piloto','R117-2-05-60min'):
                (root/item).mkdir()
                (root/item/'relatorio.json').touch()
            self.assertEqual(source_dir(root).name,'R117-1-02-60min')
            with self.assertRaises(ValueError):source_dir(root,root/'R117-1-03-piloto')
