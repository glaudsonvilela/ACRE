import unittest,tempfile,random,json,time,math
from pathlib import Path
from acre_st040_athena import Athena,parser,validate,library
from athena_hephaestus import aci,new_program,validate_program,policy_tool,math_score,task,math_tool,DEV_FAMILIES,TRANSFER_FAMILIES
from athena_forecast import make_contract,verify,settle,DAY,bars
from acre_st039_finance_r2 import DEFAULT,normalize,digest

class R4Tests(unittest.TestCase):
    def world(self,d,extra=(),mode='full'):
        a=parser().parse_args(['--population','8','--max-population','14','--ticks','40','--lab-slots','14','--market-days','30','--test-sets','1','--synthetic','--no-panel','--selection-every','4','--selection-min-turns','2','--career-turns','14',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(d),library(a.library))
    def test_aci(self):
        self.assertAlmostEqual(aci(.8,.7,.9,True),50.4);self.assertEqual(aci(.8,.7,.9,False),0);self.assertIsNone(aci(.8,.7,None,True));self.assertRaises(ValueError,aci,1.1,.7,.9,True)
    def test_bounded_programs(self):
        r=random.Random(42)
        for _ in range(100):
            p=new_program(r,'finance');a=policy_tool(p,DEFAULT,DEFAULT,random.Random(42));self.assertEqual(a,normalize(a));self.assertEqual(a,policy_tool(p,DEFAULT,DEFAULT,random.Random(42)))
        for bad in ([],[['exec',0,0,0]],[['cross',True,0,0]],[['ridge',16,0,0]]):
            with self.assertRaises(ValueError):validate_program(bad,'math')
    def test_numeric_tool(self):
        p=[['cross',1,2,0]];r=math_score(p,8,'interaction');self.assertGreater(r['relative_gain'],.95);self.assertLess(r['mse'],r['linear_mse']);self.assertTrue(math.isfinite(r['strong_gain']))
        for f in (*DEV_FAMILIES,*TRANSFER_FAMILIES):
            a=math_score(new_program(random.Random(7),'math'),17,f);self.assertTrue(math.isfinite(a['mse']))
    def test_integrated_freeze_at_time_limit(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d)
            for _ in range(36):
                if not w.ants:break
                w.step()
            r,f=w.close('time_limit');self.assertEqual(r['status'],'time_limit');self.assertTrue(r['audit']['holdout_binding']);self.assertTrue(r['audit']['hephaestus']['valid']);e=r['hephaestus']['evaluation'];self.assertTrue(e['summary']['frozen']);self.assertGreater(r['hephaestus']['summary']['method_count'],0);self.assertGreater(r['hephaestus']['summary']['counts'].get('math_trials',0),0);self.assertIn('hephaestus_fresh',r['finance']['blind']['revealed_suites']);self.assertEqual(f['hephaestus']['result']['frozen'],e['summary']['frozen']);self.assertGreater(len(r['finance']['blind']['aci_generation_sample']),0)
    def test_no_genetics(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,mode='no_genetics');p=w.ants[1];c=w.birth(p);self.assertEqual(c.parent,p.id);self.assertEqual(c.gen,p.gen+1);self.assertGreater(sum(abs(a-b) for a,b in zip(c.gene,p.gene)),2);w.close('interrupted')
    def test_solo_method_scope(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,mode='solo');s=w.ants[1];p=[['cross',1,2,0]];key=w.workshop.register(s,'math',p,[]);w.workshop.observe(s,key,.5,{'primary':{'relative_gain':.5,'strong_gain':.5},'confirm':{'relative_gain':.6,'strong_gain':.6}},True)
            for _ in range(20):w.workshop.choose_program(w.ants[2],'math')
            self.assertNotIn(key,w.workshop.local[2]);w.close('interrupted')
    def test_no_synergy_preserves_culture(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,mode='no_synergy');self.assertTrue(w.finlab.shared);self.assertFalse(w.synergy.enabled);w.close('interrupted')
    def test_absolute_work_budget(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--work-budget','20','--simulation-budget','200'));[w.step() for _ in range(6)];self.assertEqual(w.budget.spent.work,20);self.assertLessEqual(w.budget.spent.simulations,200);w.close('work_limit')
    def test_diminishing_and_category_opportunity(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];a=w.reward(s,.1,'finance_simplification','fixture:a');b=w.reward(s,.1,'finance_simplification','fixture:b');self.assertGreater(a,b);self.assertGreater(w.economy.selection_score(s),0);r,_=w.close('interrupted');self.assertTrue(r['audit']['economy']['valid'])
    def test_forecast_prospective_and_settlement_fixture(self):
        day=DAY*20000;now=day+DAY//2;rows=[{'open_ms':day-(120-j)*DAY,'close_ms':day-(119-j)*DAY-1,'close':100+j/10} for j in range(120)];feed={'bars':rows,'server_ms':now,'local_ms':now,'symbol':'BTCUSDT'};c=make_contract(feed,1,(20,False),7,now);self.assertGreater(c['target_close_ms'],now);c['previous']='0'*64;c['hash']=digest(c);book={'feed':feed,'head':c['hash'],'contracts':[c]};self.assertTrue(verify(book));self.assertEqual(settle(book,now,lambda *_:[])['settled'],0);t=c['target_close_ms'];result=settle(book,t+1,lambda start,end:[[start,0,0,0,200,0,end]]);self.assertEqual(result['settled'],1);self.assertLess(result['brier'],.25);book['contracts'][0]['probability']=.2;self.assertRaises(AssertionError,verify,book)
    def test_original_panel_keeps_navigation(self):
        s=(Path(__file__).parent/'acre_st040_athena_cinematic.html').read_text();self.assertIn('navClear',s);self.assertIn('WebAssembly.instantiate',s);self.assertIn('refreshHephaestus',s);self.assertIn('instrument:\'create\'',s);self.assertIn('value="all" selected',s)

if __name__=='__main__':unittest.main()
