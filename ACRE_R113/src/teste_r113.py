"""R113. Contrafactuais conhecidos, interrupções locais e chamadas inteiramente simuladas."""
import contextlib,io,json,runpy,tempfile,unittest,urllib.error
from copy import deepcopy
from decimal import Decimal as D
from pathlib import Path
from collections import Counter
from concurrent.futures import Future
from types import SimpleNamespace as NS
from unittest.mock import patch,Mock
from creditos import Ledger,Audit,evaluate_reward,TURN,UNIT
from pesquisa import Research,config
from r111_paper import fixture,canonical
from r111_wallet import WalletBook
from colonia import make_policy
from agora import Agora, BUDGET, audit_calls
from verificar import verify

class Dinheiro(unittest.TestCase):
    def setUp(self):
        self.p=make_policy('um','momentum5',20)
        self.j=dict(id=1,start=8,author=1,policy=self.p,alternative=dict(self.p,signal='momentum1'),
                    wallet_start={'balance':'10000'},contract=1)
        self.c=dict(id=1,owner=1,helper=2,distinct_family=True,price=.2)
    def result(self,v,st='closed',initial='10000'):
        return dict(valid=True,start=8,events=[],state=st,flat_delta_native=str(v),
                    account=dict(initial=initial,cash=str(D(initial)+D(str(v)))))
    def pay(self,v,q,st='closed',peak='10000',proof='ok',fee=TURN):
        return evaluate_reward(self.j,self.result(v,st),self.result(q),proof,D(peak),fee,self.c)
    def test_lucro_liquido(self):
        self.assertEqual(self.pay(1,-1),(D('10001'),100000,0,25000))
        self.assertEqual(self.pay(1,2)[1:],(100000,0,0))
        self.assertEqual(self.pay(1,1)[1:],(100000,0,0))
        self.assertEqual(self.pay(1,0,peak='10001')[1:],(0,0,0))
        self.assertEqual(self.pay(3,1,peak='10002')[1],100000)
        self.assertEqual(self.pay(250,0)[1],UNIT)
    def test_perda_nao_financia_novidade(self):
        self.assertEqual(self.pay(-1,1)[1:],(0,0,0))
        self.assertEqual(self.pay(-1,-1)[1:],(0,0,0))
        self.assertEqual(self.pay(-2,-1)[1:],(0,0,0))
        self.assertEqual(self.pay(5,-1,proof=None)[1:],(0,0,0))
    def test_reembolso_sem_lucro(self):
        self.assertEqual(self.pay(0,-3,'flat')[1:],(0,TURN,0))
        self.assertEqual(self.pay(-2,-3,fee=3200)[1:],(0,3200,0))
        self.assertEqual(self.pay(-2,-3,fee=0)[1:],(0,0,0))
        self.assertEqual(self.pay(0,-3,'cancelled')[1:],(0,0,0))
        self.assertEqual(self.pay(0,3,'flat')[1:],(0,0,0))
    def test_controle_incompativel(self):
        for k,v in [('hold',21),('budget','99'),('market','cm'),('wait',1),('entry_ticks',2)]:
            with self.subTest(k=k),patch.dict(self.j['alternative'],{k:v}):
                self.assertEqual(self.pay(0,-1,'flat')[2],0)
        for other in [None,dict(valid=False),dict(self.result(-2),events=[[8,'funding_guard']]),self.result(-2,initial='999')]:
            self.assertEqual(evaluate_reward(self.j,self.result(-1),other,'ok',D('10000'),TURN,self.c)[1:],(0,0,0))
    def test_moeda_inversa(self):
        self.j['policy']['market']='cm';self.j['wallet_start']['balance']='0.1'
        self.assertEqual(evaluate_reward(self.j,self.result('0.00001',initial='0.1'),None,'ok',D('0.1'),TURN)[1],100000)
    def test_heranca_e_pagamento_unico(self):
        b=Ledger();b.birth(1,'um',100);b.birth(2,'um',100)
        b.turn(1,1);b.turn(2,1);b.bind(self.j,1)
        row=dict(result=self.result(2),other=self.result(0),proof='ok')
        s=b.settle(self.j,row,self.c)
        self.assertEqual(s['profit_micro'],2*TURN)
        self.assertEqual(s['helper_micro'],12500)
        with self.assertRaises(ValueError):b.settle(self.j,row,self.c)
        b.birth(3,'um',b.balance[1]/UNIT);b.inherit(1,3)
        self.assertEqual(b.peak[3],D('10002'));self.assertTrue(b.report()['conservado'])
    def test_reputacao_nao_supera_dinheiro(self):
        e=NS(book=True,w=WalletBook('carry'),actors={1:Counter(science=10**9,revision=10**9),2:Counter()})
        a=NS(id=1,market='um',turns=50);b=NS(id=2,market='um',turns=50)
        e.w.rows[1,'um']=dict(balance='9999',frozen=False)
        self.assertGreater(Research.score(e,b),Research.score(e,a))
        e.w.rows[1,'um']['balance']='10000'
        self.assertGreater(Research.score(e,a),Research.score(e,b))
        e.w.rows[1,'um'].update(balance='12000',frozen=True)
        self.assertGreater(Research.score(e,b),Research.score(e,a))
    def test_reauditoria(self):
        t=fixture(200)
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            e=Research(d,t['specs'],t['frames'],t['commitment'],pop=12,limit=0)
            for i in range(6):e.step(8+20*i,20*i)
            r=e.close(199)
            self.assertTrue(verify(d,t,r)['passed'])
            self.assertEqual(r['economia']['por_pesquisa'],0)
            r['economia']['lucro_autor']+=.01
            with self.assertRaisesRegex(ValueError,'créditos'):verify(d,t,r)

class Comunicacao(unittest.TestCase):
    def setUp(self):
        self.logs=[]
        self.e=NS(tick=1,k=8,agents={},cfg=config('conjunto'),dex=None,pending={},duration=3600,
             book=None,treasury=0,live=False,w=WalletBook('carry'),team=lambda i:[],
             frames=fixture(200)['frames'],wire=lambda *a:None,log=lambda k,v:self.logs.append((k,deepcopy(v))),
             generate=lambda a,s:make_policy('spot','momentum5',20))
        self.api=Agora(self.e,None,None)
    def offer(self,i):
        self.e.tick=i;self.e.k=i+7
        a=NS(id=i,credits=100,market='spot',policy=None,hint={},suggestion=None,
             project=dict(id=str(i),stall=0,attempts=0,refuted=0,last=None))
        self.e.agents[i]=a
        self.api.offer(a,{'spread':'0.001'},'custo',.5,'0.01')
        return a
    def test_supera_96(self):
        self.e.planned_ticks=149
        for i in range(1,150):
            self.offer(i);self.api.dispatch(24*i);self.api.poll()
        self.assertEqual(self.api.c['calls'],148)
        self.assertEqual(self.api.c['valid'],148)
        self.assertIsNone(self.api.limit)
        report=dict(tick=149,configuration=self.e.cfg,api=dict(limit=None,simulated=True,used_or_reserved=0,**self.api.c))
        audit_calls(list(self.api.rows.values()),report)
        report['api']['used_or_reserved']=1
        with self.assertRaises(ValueError):audit_calls(list(self.api.rows.values()),report)
    def test_sem_teto_oculto(self):
        self.e.planned_ticks=175
        for i in range(1,176):
            self.offer(i);self.api.dispatch(20*i);self.api.poll()
        self.assertEqual(self.api.c['calls'],174)
    def test_recuperacao_de_tres_erros(self):
        with patch('agora.time.monotonic') as timer,contextlib.redirect_stdout(io.StringIO()):
            clock=100
            for i,wait in enumerate([15,30,60],1):
                timer.return_value=clock
                self.offer(i);self.api.dispatch(clock)
                row,_=self.api.pending
                self.api.pending=(row,dict(ok=False,error='HTTP_503'));self.api.poll()
                self.assertEqual(row['pause_s'],wait)
                clock+=wait+1
            timer.return_value=clock
            self.offer(4);self.api.dispatch(clock);self.api.poll()
        self.assertEqual(self.api.c['errors'],3)
        self.assertEqual(self.api.errors,0)
        self.assertEqual(self.api.c['valid'],1)
    def test_fila_e_intervalo(self):
        self.offer(1);self.api.dispatch(20)
        self.offer(2);self.api.dispatch(50)
        self.assertEqual(self.api.c['calls'],1)
        self.api.poll();self.api.dispatch(35)
        self.assertEqual(self.api.c['calls'],1)
        self.api.dispatch(36);self.api.poll()
        self.assertEqual(self.api.c['calls'],2)
    def test_retry_after_e_autorizacao(self):
        with patch('agora.time.monotonic') as timer,contextlib.redirect_stdout(io.StringIO()):
            timer.return_value=100
            self.api.failure(dict(error='HTTP_429',retry_after=83),{})
            self.offer(1);timer.return_value=182;self.api.dispatch(100)
            self.assertIsNone(self.api.pending)
            timer.return_value=184;self.api.dispatch(101);self.api.poll()
            self.assertEqual(self.api.c['valid'],1)
            self.api.failure(dict(error='HTTP_401'),{})
            self.offer(2);self.api.dispatch(140)
            self.assertTrue(self.api.full());self.assertEqual(self.api.c['calls'],1)
    def test_recusa_sem_expor_corpo(self):
        self.offer(1);self.api.dispatch(20);r,task=self.api.pending
        task['response']['raw']='{"hypothesis":"SEGREDO","market_policy":{"hold":3}}'
        self.api.poll()
        self.assertEqual(r['state'],'rejected')
        self.offer(2);self.api.dispatch(47)
        self.assertTrue(self.api.pending[0]['feedback'])
        self.assertNotIn('SEGREDO',str(self.logs))
        self.api.poll();self.assertIsNone(self.api.feedback)
    def test_orcamento_sem_chamada(self):
        self.api.spent=BUDGET-1
        self.offer(1);self.api.dispatch(20)
        self.assertEqual(self.api.c['budget_block'],1)
        self.assertEqual(self.api.c['calls'],0)
        self.assertEqual(self.e.treasury,0)
    def test_oferta_congelada(self):
        self.offer(1);self.e.w.rows[1,'spot']=dict(balance='100',frozen=True)
        self.api.dispatch(20)
        self.assertFalse(self.api.c['calls'])
    def test_falha_trabalhador(self):
        self.offer(1);self.api.dispatch(20);r,_=self.api.pending
        task=Future();task.set_exception(RuntimeError('SEGREDO'))
        self.api.pending=(r,task);self.api.key='simulado'
        with contextlib.redirect_stdout(io.StringIO()):self.api.poll()
        self.assertEqual(self.api.c['errors'],1)
        self.assertNotIn('SEGREDO',str(self.logs))
        self.assertEqual(self.api.spent,r['reserve'])
    def test_worker_http_sem_rede(self):
        worker=Path(__file__).with_name('athena_api_worker.py')
        opener=Mock();opener.open.side_effect=urllib.error.HTTPError('fixture',429,'',{'Retry-After':'135'},None)
        data=canonical(dict(model='teste',prompt='teste',key='SEGREDO',timeout=1,max_tokens=20))
        out=io.StringIO()
        with patch('urllib.request.build_opener',return_value=opener),patch('sys.stdin',io.StringIO(data)),contextlib.redirect_stdout(out):
            runpy.run_path(str(worker))
        self.assertEqual(json.loads(out.getvalue()),{'ok':False,'error':'HTTP_429','retry_after':135})
        self.assertNotIn('SEGREDO',out.getvalue())
    def test_resposta_valida_reinicia_pausa(self):
        with patch('agora.time.monotonic',return_value=100),contextlib.redirect_stdout(io.StringIO()):
            self.offer(1);self.api.dispatch(20)
            self.api.errors=2;self.api.poll()
            self.assertEqual(self.api.errors,0)
            self.assertIsNotNone(self.e.agents[1].suggestion)
            self.api.failure({'error':'HTTP_504'},{})
            self.assertEqual(self.api.resume_at,115)
    def test_consumo_ausente(self):
        self.offer(1);self.api.dispatch(20)
        row,task=self.api.pending
        task['response']['tokens']=None
        with contextlib.redirect_stdout(io.StringIO()):self.api.poll()
        self.assertEqual(row['error'],'API_USAGE_UNKNOWN')
        self.assertEqual(self.api.spent,row['reserve'])
        self.assertFalse(self.e.agents[1].suggestion)
    def test_uma_resposta_por_ciclo(self):
        self.offer(1);self.api.dispatch(20);self.api.poll()
        self.offer(2);self.e.tick=1
        self.api.dispatch(46)
        self.assertEqual(self.api.c['calls'],1)
