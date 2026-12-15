"""Testes da captura redundante sem internet, API nem sessão financeira."""
import asyncio
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from duplo_cm import DualCM, LIMIT
from r111_ws_capture import VenueFeed, CaptureError
from saude_chronos import classify, diagnose, cm_status

def book(u, pu=None):
    return dict(e='depthUpdate',s='BTCUSD_PERP',E=100000+u,U=u,u=u,
                pu=u-1 if pu is None else pu,b=[['10',str(u)]],a=[])
def mark(t):
    return dict(e='markPriceUpdate',s='BTCUSD_PERP',E=t,p='10',i='10',r='0.00001',T=900000)
def trade(i):
    return dict(e='aggTrade',s='BTCUSD_PERP',E=100000,a=i,p='10',q='3',m=False,f=i,l=i,T=99900)
def dual():
    d=DualCM()
    for i in range(2):d.opened(i)
    return d
def snapshot():
    return dict(bids=[['10','1']],asks=[['11','2']],lastUpdateId=1)

class CM(unittest.TestCase):
    def setUp(self):
        self.d=dual()
        self.f=VenueFeed('cm',asyncio.Queue())
        self.f.dual=self.d
        self.f.book.snapshot(snapshot())
    def send(self,i,k,e,t):
        if self.d.admit(i,k,e,t):
            self.f._consume((k,e,t))
            return True
        return False
    def test_falhas_alternadas(self):
        for i in range(1,61):
            t=100000+i*1000
            for slot in [0,1]:
                if (10<=i<=24 and slot==0) or (31<=i<=45 and slot==1):continue
                self.send(slot,'depth',book(i),t)
                self.send(slot,'mark',mark(t),t)
                self.send(slot,'trade',trade(i),t)
            with patch('r111_ws_capture.now_ms',return_value=t):self.f._check_fresh()
        self.assertEqual((self.f.trade_count,self.f.buy_volume,self.f.book.last_id),(60,180,60))
        self.assertEqual(self.d.links[1]['aceitos']['trade'],15)
        self.assertEqual(self.f.book.gaps,0)
    def test_mark_vencido_nao_se_renova(self):
        self.send(0,'depth',book(1),100460)
        self.send(0,'mark',mark(100000),100002)
        self.assertFalse(self.send(1,'mark',mark(100000),105000))
        with patch('r111_ws_capture.now_ms',return_value=105000):self.f._check_fresh()
        with patch('r111_ws_capture.now_ms',return_value=105001):
            with self.assertRaisesRegex(ValueError,'mark price stale'):self.f._check_fresh()
        self.assertIn('depth_ms=4541 mark_ms=5001',self.f.failure_info)
        self.assertIn('cm2 online=True', self.f.failure_info)
    def test_duas_sem_livro(self):
        self.send(0,'depth',book(1),100001)
        self.send(1,'mark',mark(105002),105002)
        self.assertFalse(self.send(1,'depth',book(1),105002))
        with patch('r111_ws_capture.now_ms',return_value=105002):
            with self.assertRaisesRegex(ValueError,'feed stale'):self.f._check_fresh()
    def test_sem_progresso_com_duplicata(self):
        for i in (0,1):
            for ts in (100000,105999):
                self.d.admit(i,'depth',book(1),ts)
                self.d.admit(i,'mark',mark(100000),ts)
        self.assertEqual(self.d.info(105999)['ativas'],0)
    def test_origem_atrasada_mesmo_com_recepcao_recente(self):
        self.send(0,'depth',book(1),106000)
        self.send(0,'mark',mark(106000),106000)
        with patch('r111_ws_capture.now_ms',return_value=106000):
            with self.assertRaisesRegex(ValueError,'stale websocket depth event'):self.f.frame()
    def test_conflitos(self):
        for kind,event,key in [('depth',book(1),'b'),('trade',trade(1),'q'),('mark',mark(10000),'p')]:
            self.d.admit(0,kind,event,100000)
            with self.assertRaisesRegex(ValueError,'replica mismatch'):
                self.d.admit(1,kind,dict(event,**{key:'999'}),100001)
    def test_janela_limitada(self):
        for i in range(1,LIMIT+7):self.d.admit(0,'mark',mark(i),i)
        self.assertEqual(len(self.d.cache['mark']),LIMIT)
        self.assertFalse(self.d.admit(1,'mark',mark(1),LIMIT+7))
    def test_reconexao_sem_salto(self):
        self.send(0,'depth',book(1),100001)
        self.send(1,'depth',book(1),100002)
        self.d.lost(0,'teste')
        self.send(1,'depth',book(2),100003)
        self.d.opened(0)
        self.assertFalse(self.send(0,'depth',book(4),100004))
        self.send(1,'depth',book(3),100005)
        self.assertTrue(self.send(1,'depth',book(4),100006))
        self.assertTrue(self.send(0,'depth',book(5),100007))
        self.assertEqual(self.d.info(100009)['reconexoes_fisicas'],1)
    def test_identidades(self):
        for t in (dict(trade(1),s='BTCUSDT'),dict(trade(1),a=True),dict(trade(1),E=-1)):
            with self.assertRaisesRegex(ValueError,'identity'):self.d.admit(0,'trade',t,100001)
    def test_dois_negocios_no_mesmo_instante(self):
        for a in [11,12]:
            for i in [0,1]:self.send(i,'trade',trade(a),100001)
        self.assertEqual((self.f.trade_count,self.f.buy_volume),(2,6))
    def test_lacunas(self):
        self.d.admit(0,'depth',book(1),100001)
        self.d.admit(0,'trade',trade(1),100001)
        with self.assertRaisesRegex(ValueError,'pu discontinuity'):self.d.admit(0,'depth',book(3),100003)
        with self.assertRaisesRegex(ValueError,'sequence gap'):self.d.admit(0,'trade',trade(3),100003)
    def test_desconexao_total(self):
        self.d.admit(0,'depth',book(1),100001)
        self.d.lost(0,'fim')
        with self.assertRaisesRegex(ValueError,'both links'):self.d.lost(1,'fim')
        self.assertTrue(self.d.outage)
    def test_classificacao_sem_confundir_id(self):
        self.assertEqual(classify('mark price stale | depth_ms=429 mark_ms=5451 fila=0 update_id=1942900'),('DADOS ATRASADOS',True))
        self.assertEqual(classify('HTTP status=429')[1],False)
    def test_diagnostico_da_hora(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Path(tmp)/'R117-20261213-233335-eff9a6a-60min'
            folder=s/'CHRONOS'
            folder.mkdir(parents=True)
            self.d.path=folder/'saude_cm.json'
            self.d.record(force=True)
            self.assertIn('COIN-M',cm_status(folder))
            (folder/'failed.json').write_text(json.dumps(dict(error='cm | mark price stale',frames=157)))
            f=io.StringIO()
            with contextlib.redirect_stdout(f),patch('saude_chronos.disk_check',return_value=20000000000):
                diagnose(s.parent,s)
                diagnose(s.parent)
            self.assertEqual(f.getvalue().count('quadros 157'),2)

async def messages(*events):
    for event in events:
        yield json.dumps(dict(data=event))

class Transporte(unittest.IsolatedAsyncioTestCase):
    async def test_recepcao(self):
        f=VenueFeed('cm',asyncio.Queue())
        f.dual=dual()
        await asyncio.gather(*(f._receive(messages(book(1),mark(100002),trade(1)),i) for i in [0,1]))
        self.assertEqual(f.queue.qsize(),3)
    async def test_fila_cheia(self):
        f=VenueFeed('cm',asyncio.Queue(maxsize=1))
        f.dual=dual()
        with self.assertRaisesRegex(CaptureError,'overflow'):
            await f._receive(messages(book(1),trade(1)),0)
    async def test_queda_de_um_soquete(self):
        f=VenueFeed('cm',asyncio.Queue())
        f.dual=dual()
        f.dual.admit(1,'depth',book(1),100001)
        class Link:
            async def __aenter__(self):raise ConnectionResetError()
            async def __aexit__(self,*args):pass
        with patch('duplo_cm.asyncio.sleep',side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):
                await f.dual.link(0,lambda *a,**kw: Link(),'local',f._receive)
        await f._receive(messages(book(2)),1)
        self.assertEqual(f.queue.get_nowait()[1]['u'],2)
        self.assertEqual(f.dual.links[0]['quedas'],1)
    async def test_erro_de_integridade_nao_repete(self):
        f=VenueFeed('cm',asyncio.Queue())
        f.dual=dual()
        class Link:
            async def __aenter__(self):return messages(book(1),book(3))
            async def __aexit__(self,*args):pass
        with self.assertRaisesRegex(ValueError,'pu discontinuity'):
            await f.dual.link(0,lambda *a,**kw: Link(),'local',f._receive)
