"""Ensaios locais de contabilidade, memória, comportamento e identidade."""
from decimal import Decimal as D
from types import SimpleNamespace as Bag
import unittest
from pathlib import Path
from copy import deepcopy
import json,tempfile
from disciplina121 import School,cases,economic,expectation,history_update,probability_break_even
from pesquisa import config,MODES
from estrategias119 import menu,plan
from genetica116 import GENES
from historico119 import Archive
from formacao119 import tokens,lessons
from resultado119 import intervals

def result(gross,fee,funding='0'):
    return dict(valid=True,state='closed',events=[],account=dict(realized=str(gross),fees=str(fee),funding=str(funding)),
                flat_delta_native=str(D(gross)+D(funding)-D(fee)))

def job(actor=1):
    return dict(id=actor,author=actor,policy=dict(market='um',budget='200'),rules=dict(fee={'um':'0.0006'}),
        destino=dict(custo='0.0013',via='laboratorio',projecao='0.0012',direcao=1),origin='financeiro116',
        research=dict(curso119={'nome':'tendencia'}))

class Ganho(unittest.TestCase):
    def test_ganho_bruto_abaixo_das_taxas(self):
        self.assertEqual(economic(result('0.10','.13'))['classe'],'taxas')
    def test_equilibrio(self):
        self.assertEqual(economic(result('0.13','.13'))['classe'],'equilibrio')
    def test_perda_bruta(self):
        self.assertEqual(economic(result('-.02','.13'))['classe'],'perda_bruta')
    def test_recebimento(self):
        self.assertEqual(economic(result('-.02','.13','.16'))['classe'],'lucro')
    def test_pagamento(self):
        self.assertEqual(economic(result('.05','.01','-.08'))['classe'],'financiamento')
    def test_ignorar_pendente_e_cancelamento(self):
        for status in ('open','flat','cancelled'):
            self.assertIsNone(economic(dict(state=status,valid=True)))
        self.assertIsNone(economic(dict(valid=False)))
        self.assertIsNone(economic(dict(state='closed',valid=True,events=[[1,'funding_guard']])))
    def test_nao_pagar_duas_vezes(self):
        a=result('0.30','.11');self.assertEqual(D(economic(a)['liquido']),D('.19'))
        a['flat_delta_native']='.08'
        with self.assertRaises(ValueError):economic(a)
    def test_cenario_inviavel(self):
        self.assertGreater(probability_break_even('1','1','1.2'),1)
        self.assertEqual(probability_break_even('2','1','.2'),D('.4'))
    def test_maioria_de_acertos_com_prejuizo(self):
        h={}
        for gross in ['1','1','1','1','1','-6']:history_update(h,economic(result(gross,'.1')))
        x=expectation(h)
        self.assertGreater(x['frequencia_bruta'],.8)
        self.assertLess(x['frequencia_bruta'],x['equilibrio'])
        self.assertLess(D(x['media_liquida']),0)

class Aprendizado(unittest.TestCase):
    def setUp(self):
        self.c=School(42);self.c.start(1);self.c.start(2)
    def observe(self,v,other=None):
        j=job();j['research']['disciplina121']=self.c.plan(j);self.c.observe(j,v,other)
    def test_treinamento_e_exame_disjuntos(self):
        self.assertEqual(self.c.tests['exercicios'],512);self.assertEqual(self.c.tests['prova'],192)
        self.assertEqual(self.c.tests['acertos_modelo'],192)
        train=set(x for x,_ in cases(9,256))
        self.assertFalse(any(x in train for x,_ in cases(9,96,True)))
    def test_contabilidade_de_friccao(self):
        x=self.c.plan(job())
        self.assertEqual(D(x['estimativa_bp']),-1);self.assertEqual(x['cenario'],'nao_cobre')
    def test_perder_menos_ainda_e_perder(self):
        self.observe(result('-1','.1'),result('-2','.1'))
        self.assertEqual(self.c.count['perdeu_menos'],1);self.assertEqual(self.c.books[1]['vitorias'],0)
        self.assertEqual(self.c.books[1]['lembrete'],'contestar')
    def test_efeito_concreto_da_memoria(self):
        self.observe(result('.02','.13'))
        pri=dict(risk=.1,optimize=.1,financeiro116=.1);self.c.priors(1,pri)
        self.assertGreater(pri['risk'],.1);self.assertLess(self.c.weight(1,'tendencia'),1.)
        self.assertEqual(self.c.weight(2,'tendencia'),1.)
        self.assertEqual(self.c.books[2]['retorno'],0)
    def test_recuperacao_sem_dobrar(self):
        for _ in range(2):self.observe(result('-.03','.12'))
        self.assertEqual(self.c.budget(1,'200'),'100')
        self.assertEqual(self.c.budget(2,'200'),'200')
        for _ in range(3):self.observe(result('.34','.12'))
        self.assertEqual(self.c.budget(1,'200'),'200')
        self.assertEqual(self.c.books[1]['lembrete'],'replicar')
    def test_orcamento_da_proposta_e_do_par(self):
        for _ in range(2):self.observe(result('-.01','.1'))
        a=Bag(id=1,market='um',genes={g:1.6 for g in GENES})
        vals={'fx_m1_ema':[1,.5],'fx_m1_macd':[1,.65]}
        p,q,_=plan(a,1,42,vals,{},{'h1':None},{},self.c)
        self.assertEqual((p['budget'],q['budget']),('100','100'))
    def test_canais_diferentes(self):
        self.observe(result('10','1'));j=job();j['destino']['via']='sonda'
        j['research']['disciplina121']=self.c.plan(j)
        self.c.observe(j,result('-8','1'),None)
        self.assertEqual(self.c.books[1]['carteira']['pos'],0)
        self.assertEqual(self.c.books[1]['laboratorio']['pos'],1)
    def test_continuidade_sem_misturar_autoras(self):
        self.observe(result('1','2'))
        new=School(42,self.c.state());new.start(1);new.start(2)
        self.assertEqual(self.c.state(),new.state())
        self.observe(result('1','2'));self.assertNotEqual(self.c.state(),new.state())
    def test_sem_eliminacao_em_todos_os_perfis(self):
        for key in MODES:self.assertEqual(config(key)['selection'],'none')
    def test_ablacoes(self):
        for tail in ('','_cerberos','_cabecas'):
            self.assertTrue(config('r121'+tail)['disciplina121'])
            self.assertFalse(config('r121_controle'+tail)['formacao119'])
            self.assertFalse(config('r121_sem_disciplina'+tail)['disciplina121'])
            self.assertFalse(config('r121_sem_formacao'+tail)['formacao119'])
    def test_tecnicas_com_fonte(self):
        opts={'fx_m1_kama':[1,.6],'fx_m1_regressao':[1,.4]}
        self.assertFalse(menu(opts,'spot'))
        self.assertEqual(menu(opts,'spot',True)[0][1],'alinhamento_adaptativo')
        self.assertFalse(menu({'fx_m1_kama':[1,.6]},'spot',True))
    def test_revisao_nunca_vai_ao_gerador(self):
        a=dict(inicio=5,fim=86,x=[0],revisao=[1],causa='lucro',estrategia='tendencia')
        b=dict(a,causa='taxas',estrategia='aguardar')
        self.assertTrue(all(t['x']==[0] for t in lessons([a,b],'daedalus')))
        self.assertEqual(len(lessons([a,b],'hermes')),4)
        for h in (45,80):self.assertEqual(tokens('um','momentum5',h)[0]['hold'],h)
    def test_janela_meramente_descritiva(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'CHRONOS').mkdir()
            (root/'CHRONOS/tape.json').write_text(json.dumps({'frames':[dict(available=t) for t in [0,899999,900000]]}))
            (root/'instantes.json').write_text('[0,1,2]')
            (root/'episodios.jsonl').write_text('')
            data={v:dict(job(v+1),start=v) for v in (1,2)};old=deepcopy(data)
            self.assertEqual([x['minuto_inicial'] for x in intervals(root,data)],[0,15]);self.assertEqual(old,data)
