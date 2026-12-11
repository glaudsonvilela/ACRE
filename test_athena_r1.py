import unittest,tempfile,json,time,hashlib,ast,urllib.request
from pathlib import Path
from acre_st040_athena import Athena,parser,validate,library,View,serve,ROOT,Cost,Lab,mock_call
from athena_sophia import parse_answer
import acre_st039_finance_r2 as fin

class Integration(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def world(self,extra=(),mode='full',provider=None):
        a=parser().parse_args(['--population','4','--max-population','8','--ticks','18','--lab-slots','8','--market-days','60','--test-sets','1','--synthetic','--no-panel',*extra]);validate(a);a.key='';return Athena(a,42,mode,self.path,library(a.library),provider=provider)
    def test_original_integrity(self):
        d=ROOT/'r4_original';n=0
        for line in (d/'SHA256SUMS').read_text().splitlines():
            h,p=line.split(maxsplit=1);self.assertEqual(hashlib.sha256((d/p.strip('*')).read_bytes()).hexdigest(),h);n+=1
        self.assertGreaterEqual(n,40);self.assertEqual(hashlib.sha256((ROOT/'cinematic_original.html').read_bytes()).hexdigest(),'a3d45895103aff5bfa000c26a49a6a248674a12103a06f01a7b9410e07745656')
    def test_no_ecological_dependency(self):
        for f in ('acre_st040_athena.py','athena_lab_r1.py','athena_sophia.py','athena_prometheus.py'):
            t=ast.parse((ROOT/f).read_text());attrs={n.attr for n in ast.walk(t) if isinstance(n,ast.Attribute)};self.assertFalse(attrs & {'water','terrain','climate','distance_to','near_oracle','oracle_pos','energy','stock','predators','x','y','age'},f)
        w=self.world();self.assertFalse(hasattr(w,'terrain'));self.assertFalse(hasattr(w.ants[1],'water'));w.close('interrupted')
    def test_real_scientific_run(self):
        w=self.world()
        for _ in range(18):w.step()
        r,f=w.close('complete');self.assertGreater(r['finance']['stats']['proposals'],0);self.assertGreater(r['stats']['td_updates'],0);self.assertGreater(r['finance']['stats']['native_math_calls'],0);self.assertTrue(r['audit']['credit_projection']);self.assertTrue(r['audit']['oracle_chain']['mnemosyne']['valid']);self.assertTrue(r['audit']['holdout_binding']);self.assertEqual(r['finance']['blind']['scenario_commitment'],w.finlab.test_commit);self.assertEqual(f['schema'],'acre.athena.cinematic.v1');self.assertFalse(w.budget.reservations)
    def test_no_learning_keeps_tools(self):
        w=self.world(mode='no_learning')
        for _ in range(18):w.step()
        r,_=w.close('complete');self.assertGreater(r['finance']['stats']['proposals'],0);self.assertEqual(r['stats'].get('td_updates',0),0);self.assertEqual(r['finance']['stats'].get('learning_updates',0),0)
    def test_private_oracle(self):
        w=self.world(mode='solo')
        for _ in range(12):w.step()
        s=w.ants[1];other=next((i for i,v in w.finlab.nodes.items() if v['author'] not in (0,1)),None);self.assertIsNotNone(other);self.assertFalse(w.finlab._acquire(w,s,other,'test'));self.assertFalse(w.finlab.shared);self.assertFalse(w.finlab._available(s));r,_=w.close('complete');self.assertEqual(r['finance']['stats'].get('transfers',0),0)
    def test_extinction(self):
        w=self.world(['--career-turns','2'])
        for _ in range(3):w.step()
        self.assertFalse(w.ants);r,_=w.close('extinct');self.assertEqual(r['population'],0)
    def test_mock_valid_and_no_repeat(self):
        w=self.world(['--api-calls','3','--mock-api','--rpm','100']);s=w.ants[1];w.finlab._start_project(w,s);s.fin_pages.add(3);w.finlab.formulate(w,s);self.assertTrue(w.request_oracle(s));self.assertFalse(w.request_oracle(s));
        for _ in range(5):w.step();time.sleep(.01)
        r,_=w.close('complete');self.assertGreaterEqual(r['api']['valid'],1);self.assertEqual(r['api']['mode'],'mock');self.assertTrue(all(x['fixture'] for x in r['api']['records']));self.assertGreater(r['audit']['oracle_chain']['mnemosyne']['prometheus_contexts'],0)
    def test_invalid_mock_refund(self):
        def invalid(*_):return {'raw':'not DSL','tokens':2}
        w=self.world(['--api-calls','1','--mock-api'],provider=invalid);s=w.ants[1];w.finlab._start_project(w,s);s.fin_pages.add(3);w.finlab.formulate(w,s);self.assertTrue(w.request_oracle(s))
        for _ in range(3):w.step();time.sleep(.01)
        r,_=w.close('complete');self.assertEqual(r['api']['valid'],0);self.assertEqual(r['audit']['refunds'],1);self.assertEqual(s.life_spent,0)
    def test_parse_rejects_unsafe(self):
        self.assertIsNone(parse_answer('{"policy":{"short":"__import__(x)"}}'));self.assertIsNone(parse_answer('{"challenge":{"kind":"gap","shock":999,"cost":1}}'));self.assertIsNotNone(parse_answer('{"patch":{"short":0.2}}',fin.BASELINES['hold_80_20']))
    def test_http_contract(self):
        w=self.world();view=View();view.publish(w);srv=serve(0,view)
        try:
            base='http://127.0.0.1:'+str(srv.server_port);self.assertIn(b'WebAssembly.instantiate',urllib.request.urlopen(base+'/').read());self.assertEqual(json.load(urllib.request.urlopen(base+'/state'))['population'],4);self.assertTrue(json.load(urllib.request.urlopen(base+'/world'))['scientific_only'])
        finally:srv.shutdown();srv.server_close();w.close('interrupted')
    def test_tamper_chain(self):
        w=self.world();w.step();r,_=w.close('complete');p=self.path/'runtime_events.jsonl';s=p.read_text().replace('native_birth','native_tampered',1);p.write_text(s)
        from athena_core import Journal,IntegrationError
        with self.assertRaises(IntegrationError):Journal.audit(p)
    def test_neat_if_installed(self):
        import importlib.util
        if not importlib.util.find_spec('neat'):self.skipTest('NEAT-Python not installed; run preparar_st040.sh --neat in Ubuntu')
        w=self.world(['--neat']);parent=w.ants[1];child=w.birth(parent);self.assertIsNotNone(child.network);self.assertEqual(child.gen,1);self.assertEqual(child.fin_lab_turns,0);self.assertEqual(set(child.fin_brain),set(w.finlab.baselines.values()))
        for _ in range(3):w.step()
        r,_=w.close('complete');self.assertGreater(r['stats']['neat_activations'],0);self.assertGreaterEqual(r['stats']['neat_mutations'],1)

if __name__=='__main__':unittest.main(verbosity=2)
