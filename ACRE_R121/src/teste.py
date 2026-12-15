"""Testes locais. Sem rede, sem chave, sem ordens e sem promoção de pesos."""
import tempfile,unittest,json,shutil,sys,os,time,urllib.request
from unittest.mock import patch
from pathlib import Path
from decimal import Decimal as D
from r111_paper import fixture,digest,canonical,validate_tape
from r1115_execution import validate
from colonia import Colony,make_policy,compose
from mentes import BASE,ID,Minds,teacher,AXES,TARGETS
from agora import parse
from painel import snapshot,Campus
from verificar import verify,lines,tape_local

class Protocol(unittest.TestCase):
    def setUp(self):
        self.good=dict(hypothesis='Verificar custo na execução.',market_policy=make_policy('spot','momentum1',12))
    def test_response(self):
        self.assertEqual(parse(canonical(self.good),'stop','spot')['policy'],self.good['market_policy'])
    def test_dex_isolated(self):
        raw=canonical(dict(self.good,dex_action={'arbitrary':'no'}))
        self.assertTrue(parse(raw,'stop','spot')['dex_rejected'])
    def test_signed_decimal(self):
        wire=canonical(self.good).replace('"momentum1"','0.0002')
        self.assertEqual(parse(wire,'stop','spot')['policy']['signal'],'0.0002')
    def test_strict(self):
        raw=canonical(self.good)
        for t in [raw+raw,raw+' extra',raw.replace('12','99999'),'{"hypothesis":"x",'+raw[1:],raw.replace('"momentum1"','NaN'),raw.replace('"momentum1"','"funding"')]:
            with self.subTest(t=t),self.assertRaises(ValueError):parse(t,'stop','spot')
    def test_scope(self):
        with self.assertRaises(ValueError):parse(canonical(self.good),'stop','um')
        with self.assertRaises(ValueError):parse(canonical(self.good),'length','spot')
    def test_scope_order(self):
        with self.assertRaises(ValueError):validate(dict(self.good['market_policy'],order_url='external'))
    def test_composition(self):
        e='momentum1'
        for i in range(6):e=['neg',e]
        self.assertIsNone(compose('add',e,e))
    def test_random_init(self):
        self.assertEqual(Minds().report['origin'],'random_init')
        self.assertEqual(set(Minds().nets),set(TARGETS))
    def test_reject_weights(self):
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'pesos';shutil.copytree(BASE/'pesos',dest)
            file=dest/'hermes.npz';file.chmod(0o600);file.write_bytes(file.read_bytes()+b'x')
            with self.assertRaises(ValueError):Minds(dest)
    def test_neural_protocol(self):
        states=[tuple(0 for a in AXES),tuple(n-1 for n in AXES.values())]
        for row in Minds().infer(states):
            for key in TARGETS:
                for dist in row[key]:self.assertAlmostEqual(sum(dist.values()),1.,places=5)
    def test_source_binding(self):
        tape=fixture(20);tape['frames'][6]['quotes']['spot']['update_id']=-3
        with self.assertRaises(ValueError):validate_tape(tape)
    def test_stop_on_dirty_destination(self):
        t=fixture(32)
        with tempfile.TemporaryDirectory() as dest:
            (Path(dest)/'GENIUS/financas').mkdir(parents=True)
            with self.assertRaises(FileExistsError):Colony(dest,t['specs'],t['frames'],t['commitment'],pop=12)
    def test_unauthorized_transport(self):
        with self.assertRaises(ValueError):Colony(None,None,None,None,key='test')
    def test_bad_fork(self):
        from fontes import dex_steps
        class Fork:manifest={'chain_id':8453}
        with self.assertRaises(ValueError):dex_steps(Fork(),{},None)
    def test_pilot_gate(self):
        from principal import check_pilot
        with self.assertRaises(RuntimeError):check_pilot(dict(counts={},api={},audit={'passed':False}))
class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base=Path(cls.tmp.name);cls.t=fixture(352);t=cls.t
        e=Colony(cls.base,t['specs'],t['frames'],t['commitment'],pop=24,limit=10,seconds=330)
        cls.clean=all(not a.policy and not a.suggestion and a.project['stage']=='diagnose' and not a.inbox for a in e.agents.values()) and not e.cards
        cls.e=e
        for i in range(7,338,6):e.step(i,i)
        cls.v=snapshot(e,'running');cls.r=e.close(351)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_clean(self):self.assertTrue(self.clean)
    def test_coverage(self):
        for k in ['invites','accepted','tasks','paid_tasks','peer_applied','genius_reuse','searches','second_reviews','scheduled_prometheus']:
            with self.subTest(k=k):self.assertGreater(self.r['counts'].get(k,0),0)
    def test_archive(self):
        self.assertEqual(len(list((self.base/'GENIUS/financas').glob('*.json'))),self.r['genius']['finance'])
        self.assertTrue(all(not v['teaching_eligible'] for v in self.e.cards.values()))
    def test_balances(self):
        self.e.check_balances();self.assertGreater(self.e.credits_paid,0)
        for c in self.e.contracts.values():
            if c.get('paid'):self.assertTrue(c['proof'] and D(c['delta'])!=0)
    def test_project(self):
        for a in self.e.agents.values():
            p=json.loads((self.base/'projetos'/(a.project['id']+'.json')).read_text())
            self.assertEqual(p['author'],a.id);self.assertEqual(p['mission'],ID)
    def test_replay(self):self.assertTrue(verify(self.base,self.t,self.r)['passed'])
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            dst=Path(t)/'tmp';shutil.copytree(self.base,dst);p=dst/'oracle.jsonl'
            p.write_text(p.read_text().replace('"kind":"init"','"kind":"bad"',1))
            with self.assertRaises(ValueError):verify(dst,self.t,self.r)
    def test_pending(self):
        self.assertEqual(self.r['counts']['scheduled']-self.r['counts']['completed'],self.r['pending'])
        self.assertEqual(len(json.loads((self.base/'pendentes.json').read_text())),self.r['pending'])
    def test_deferred_reward(self):
        a=self.e.agora
        self.assertTrue(a.c['answered']>=a.c['valid']>=a.c['applied']>=a.c['reviewed']>=a.c['productive'])
        self.assertLessEqual(a.c['calls'],10)
        for r in a.rows.values():
            if r.get('productive'):self.assertTrue(r.get('proof') and D(r['delta_control'])>0)
        with self.assertRaises(ValueError):a.settle(1,'closed',D(1),'x')
    def test_panel(self):
        v=self.v
        self.assertEqual(v['format'],'ACRE-R1118')
        self.assertTrue(all(a['project'] for a in v['ants']))
        self.assertTrue(v['r111_pok_visual']['links'])
        self.assertEqual(v['r111_pok_visual']['head_hash'],v['finance']['oracle']['hash'])
        self.assertTrue(all(q['tick']>=v['tick']-1 for q in v['r111_pok_visual']['links']))
    def test_loopback(self):
        with Campus(0) as ui:
            ui.show(self.v);url='http://127.0.0.1:%d/'%ui.port
            http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with http.open(url+'state',timeout=5) as f:self.assertEqual(json.load(f)['tick'],self.v['tick'])
            with http.open(url,timeout=5) as f:self.assertIn(b'trilha112',f.read())
            with self.assertRaises(urllib.error.HTTPError):http.open(url+'arquivo',timeout=5)
    def test_no_future(self):
        q=self.t['frames']
        class Prefix:
            def __len__(self):return len(q)
            def __getitem__(self,n):
                if n>13:raise AssertionError('futuro')
                return q[n]
        with tempfile.TemporaryDirectory() as tmp:
            e=Colony(tmp,self.t['specs'],Prefix(),'teste',pop=12,limit=0)
            e.step(13,0);e.close(13)
    def test_without_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Colony(tmp,self.t['specs'],self.t['frames'],'teste',pop=12,arm='solo',limit=0)
            for i in range(7,107,5):e.step(i,i)
            e.close(108)
            self.assertFalse(e.contracts);self.assertFalse(e.agora.rows)
    def test_preservar_formigas_e_projetos(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Colony(tmp,self.t['specs'],self.t['frames'],'teste',pop=24,limit=0)
            for a in e.agents.values():a.age=a.turns=35;a.merit=a.id
            prior={i:id(a) for i,a in e.agents.items()}
            e.agora.offers[1]={'project':e.agents[1].project['id']}
            for tick in (36,72,108,144):
                e.tick=tick;e.selection()
                self.assertEqual(prior,{i:id(a) for i,a in e.agents.items()})
            self.assertEqual(e.c['replacements'],0)
            self.assertEqual(e.c['births'],24)
            e.close(24)
    def test_pilot_contract(self):
        from principal import check_pilot
        class SimDex:
            def execute_batch(self,i,t,steps):
                return dict(valid=True,actions=[],state_reverted=True,teaching_eligible=False)
        class SimAtlas:
            def explore(self,rng,now):return dict(asof=now,change='0.3')
        with tempfile.TemporaryDirectory() as tmp,patch('colonia.dex_steps',return_value=[]):
            from teste_funding import tape_1s
            t=tape_1s(352)
            t.pop('commitment')
            sess=t['commitment']=digest(t)
            from pesquisa import Research
            e=Research(tmp,t['specs'],t['frames'],sess,variant='r117',pop=100,atlas=SimAtlas(),dex=(SimDex(),{}),seconds=240,limit=4)
            for i in range(12):e.step(8+20*i,i*20)
            report=e.close(248)
            from auditoria116 import validate116
            report['mode']='pilot'
            tape116, audit116=validate116(Path(tmp),report,t)
            report.update(elapsed=240,chronos=dict(passed=True,frames=249),audit=verify(Path(tmp),tape116,report))
            report['audit']['financeiro116']=audit116
            check_pilot(report)
            self.assertEqual(report['variant'],'r117')
            self.assertEqual(report['economia']['reembolso'],0)
            self.assertGreater(report['counts']['laboratorio_fechadas'],0)
            self.assertGreater(report['sobrevivencia']['pesquisadoras_com_execucao'],0)
            wrong=dict(report,variant='conjunto')
            with self.assertRaises(RuntimeError):check_pilot(wrong)
            self.assertGreater(report['counts'].get('scheduled_estudo',0),0)
            report['counts']['dex_replay_matches']-=1
            with self.assertRaises(RuntimeError):check_pilot(report)
    def test_stale_frame(self):
        with tempfile.TemporaryDirectory() as tmp,patch('colonia.now_ms',return_value=10**14):
            e=Colony(tmp,self.t['specs'],self.t['frames'],'teste',pop=12,live=True)
            e.step(9,0);e.close(9)
            self.assertEqual(e.c['scheduled'],0)
if __name__=='__main__':unittest.main()
