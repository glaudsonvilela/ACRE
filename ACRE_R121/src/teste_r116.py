"""Regressão offline da R116. As barras artificiais servem apenas para validar o código."""
import math,json,random,tempfile,unittest,copy
from decimal import Decimal as D
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from tecnica116 import *
from genetica116 import genotype,GENES,branch,Frames,Portfolio,horizon
from fontes116 import public,validate,local
from r111_paper import evaluate,features,check_expr
from teste_funding import tape_1s
from horizontes116 import H
from r1115_execution import validate as policy

def bars(n=112,step=H):
    return [[(i+1)*step,100+i,102+i,99+i,101+i,1+i] for i in range(n)]
def external(x,**kw):
    return dict(dict(tipo='fato',fonte='teste',fim_ms=x-10,disponivel_ms=x,vence_ms=x+2000,campo='mvrv',valor=.8),**kw)
def source():
    return dict(tipo='h1',fonte='teste',fim_ms=112*H,disponivel_ms=112*H+1,barras=bars())
class Novo(unittest.TestCase):
    def test_genes(self):
        a,b=genotype(11,1,[]),genotype(11,2,[])
        self.assertEqual(set(a),set(GENES));self.assertNotEqual(a,b)
        self.assertEqual(genotype(11,3,[a,b]),genotype(11,3,[a,b]))
        self.assertTrue(all(.2<=v<=2 for v in genotype(11,3,[a,b]).values()))
        self.assertTrue(all(v==1 for v in genotype(11,3,[a,b],False).values()))
    def test_tecnicos(self):
        a=signals(bars(),bars())
        self.assertEqual(a['rsi'][0],100);self.assertAlmostEqual(a['ema'][0],6)
        self.assertAlmostEqual(a['sma'][0],202.5);self.assertAlmostEqual(a['atr'][0],3)
        self.assertAlmostEqual(a['regressao'][0],1)
        self.assertAlmostEqual(a['macd'][0],0)
        self.assertEqual(a['correlacao'][0],1)
        self.assertTrue('ichimoku' in a and 'perfil' in a and 'obv' in a)
    def test_sem_aquecimento(self):
        self.assertNotIn('ema',signals(bars(20)))
        self.assertNotIn('macd',signals(bars(33)))
        self.assertNotIn('rsi',signals(bars(14)))
        self.assertNotIn('ichimoku',signals(bars(77)))
        self.assertNotIn('correlacao',signals(bars(),bars(110)))
    def test_mercado_plano(self):
        a=signals([[k,200.,200.,200.,200.,0] for k in range(80)])
        self.assertNotIn('vwap',a);self.assertEqual(a['rsi'],[50.,0.])
        self.assertTrue(all(math.isfinite(x) for v in a.values() for x in v))
    def test_publico(self):
        with patch('fontes116.fetch',return_value=dict(vsize=10,count=2,total_fee=120)):
            self.assertEqual(public('fila')[2]['valor'],12)
        with patch('fontes116.fetch',return_value=[[t-H,*([str(x) for x in z]),t-1] for t,*z in bars()]),patch('fontes116.now',return_value=H*112+10):
            self.assertEqual(public('h1')[0]['barras'],bars())
    def test_externo(self):
        x=112*H+10000;z=Frames([], [external(x),source()])
        self.assertNotIn('h1',z.outside(0,112*H)[0]);self.assertIn('h1',z.outside(0,112*H+1)[0])
        self.assertNotIn('mvrv',z.outside(0,x-1)[1]);self.assertIn('mvrv',z.outside(0,x)[1])
        self.assertNotIn('mvrv',z.outside(0,x+2000)[1]);self.assertNotIn('h1',z.outside(0,114*H)[0])
        z.add([external(x+5,campo='sopr')],17)
        self.assertNotIn('sopr',z.outside(16,x+6)[1]);self.assertIn('sopr',z.outside(17,x+6)[1])
    def test_exportacao_cronologica(self):
        a,b=external(100),external(120)
        f=Frames([{'available':110},{'available':125}],[a,b])
        f.add([a],1)
        self.assertEqual(f.known(0),[[0,a]])
        self.assertEqual(f.known(1),[[0,a],[0,b],[1,a]])
    def test_dado_incompleto(self):
        for v in [external(100,fim_ms=110),external(100,valor=float('nan')),external(100,campo='fake'),external(100,fonte='')]:
            with self.assertRaises(ValueError):validate(v)
        z=source();z['barras'].pop(60)
        with self.assertRaises(ValueError):validate(z)
    def test_linha_do_tempo(self):
        t=tape_1s(310);b=t['frames'];s=t['specs']
        f=Frames(b);f.refresh(7,s);f.refresh(260,s)
        x=features(f,260,'um',s)
        self.assertIn('fx_s10_ema',x.fx)
        self.assertEqual(evaluate('fx_s10_ema',x),x.fx['fx_s10_ema'])
        with self.assertRaises(ValueError):evaluate('fx_m1_ema',x)
        with self.assertRaises(ValueError):check_expr('fx_indicador_desconhecido')
        b1=copy.deepcopy(b[:261]);z=Frames(b1);z.refresh(260,s)
        self.assertEqual(f.latest,z.latest);self.assertEqual(f.chart,z.chart)
        self.assertTrue(all(row['fim']<=b[260]['available'] for d in f.chart.values() for row in d.values()))
    def test_gramatica(self):
        sample={('fx_s10_'+k):v for k,v in signals(bars()).items()}
        for i in range(1,201):
            a=SimpleNamespace(market='um',genes=genotype(42,i,[]),id=i)
            p,alt=branch(a,i,42,sample,{})
            self.assertEqual(p['hold'],alt['hold']);self.assertEqual(p['budget'],alt['budget'])
            self.assertTrue(refs(p['signal'])<=set(sample))
            with self.assertRaises(ValueError):policy(dict(p,exit='fx_s10_ema'))
    def test_cadernos(self):
        for x,profile,hours in [(1,'day',2),(1.16,'swing',72),(1.5,'position',720)]:
            g={k:x for k in GENES};z=Portfolio()
            self.assertEqual(horizon(g)[0],profile)
            v={'fx_'+tf+'_'+k:[1,.8] for tf in ('m1','h1','d1') for k in ('ema','kama','macd')}
            spec=dict(step='.00001',min_qty='.00001',max_qty='10',min_notional='10')
            def advance(t):
                z.step(1,1,g,dict(available=t,quotes={'spot':{'bids':[['99.90','10']],'asks':[['100','10']]}}),v,spec)
            advance(100000);self.assertNotIn('pos',z.slots['1'])
            advance(124000);self.assertIn('pos',z.slots['1'])
            z=Portfolio(json.loads(json.dumps(z.finish())))
            advance(124001+hours*H);self.assertTrue(z.slots['1']['pos']['vender_em'])
            advance(148001+hours*H);self.assertEqual(z.summary()['encerradas'],1)
            self.assertTrue(D(z.summary()['realizado'])<0)
            self.assertEqual(z.records[-1]['motivo'],'prazo')
    def test_swing_sem_historico(self):
        g={k:1.5 for k in GENES};z=Portfolio();f=dict(available=5,quotes={'spot':{'bids':[['90','10']],'asks':[['91','10']]}})
        z.step(4,4,g,f,{},{});self.assertNotIn('buy',z.slots['4'])
        with self.assertRaises(ValueError):z.step(4,4,g,f,{},{})
    def test_diferenca(self):
        z=Frames([],[external(100,campo='oi',valor=20),external(110,campo='oi',valor=30)])
        self.assertNotIn('oi',z.outside(0,105)[1]);self.assertGreater(z.outside(0,111)[1]['oi'][1],0)
