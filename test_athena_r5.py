import unittest,tempfile,random,time,json,copy,importlib.util
from pathlib import Path
import numpy as np
from acre_st040_athena import Athena,parser,validate,library,ACTIONS,mock_call
from athena_genius import CATALOG,CATALOG_HASH,canonical_program,compose_programs,audit_inheritance
from athena_hephaestus import new_program,math_tool,task,policy_tool,basis,math_score,validate_program
import acre_st039_finance_r2 as fin
import acre_st039_memory_r4 as mem

class GeniusTests(unittest.TestCase):
    def world(self,d,extra=(),mode='full',provider=None):
        a=parser().parse_args(['--population','6','--max-population','16','--ticks','24','--lab-slots','16','--backtests-per-tick','160','--market-days','30','--synthetic','--test-sets','1','--selection-every','6','--selection-min-turns','2','--no-panel',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(d),library(a.library),provider=provider)
    def test_congenital_reference_is_not_mastery(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];self.assertEqual(set(s.fin_brain),set(w.finlab.baselines.values()));self.assertTrue(all(v==mem.RECEIVED for v in s.fin_brain.values()));self.assertEqual(s.merit,0);self.assertFalse(s.fin_pages);self.assertEqual(fin.digest(CATALOG),CATALOG_HASH);self.assertGreater(len(w.genius.cards(s,'math')),0);w.close('interrupted')
    def test_inheritance_exact_union_and_grandchild(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,['--no-congenital']);l=w.finlab;a,b=w.ants[1],w.ants[2];l.remember(a,l.baselines['hold_80_20']);other=next(v for v in l.baselines.values() if v not in a.fin_brain);l.remember(b,other,l.nodes[other]['train']);f1=l._fact(a,'fixture',{'x':1});f2=l._fact(b,'fixture',{'x':2});m1=w.workshop.register(a,'math',[['square',1,0,0]],[]);m2=w.workshop.register(b,'math',[['cross',1,2,0]],[]);a.fin_pages.add(2);b.fin_pages.add(3);a.fin_q[(('fixture',),'invent')]=1.;a.merit=0. # never award by mutation in fixture
            child=w.birth(a,b);self.assertEqual(child.parents,[1,2]);self.assertEqual(set(child.fin_brain),set(a.fin_brain)|set(b.fin_brain));self.assertEqual(child.genetic_fact_refs,a.fin_fact_refs|b.fin_fact_refs);self.assertEqual(set(w.workshop.local[child.id]),{m1,m2});self.assertEqual(child.inherited_pages,{2,3});self.assertFalse(child.fin_pages);self.assertFalse(child.fin_q);self.assertEqual(child.merit,0);self.assertTrue(all(v==mem.RECEIVED for v in child.fin_brain.values()));grand=w.birth(child,w.ants[3]);self.assertEqual(grand.genetic_fact_refs,child.genetic_fact_refs|child.fin_fact_refs|w.ants[3].fin_fact_refs);self.assertEqual(grand.inherited_pages,{2,3});r,_=w.close('interrupted');self.assertTrue(r['audit']['genius']['valid']);self.assertEqual(r['audit']['genius']['dual_parent_births'],2);self.assertGreater(r['audit']['genius']['inherited_method_refs'],0)
            bad=copy.deepcopy(r);bad['genius']['births'][-1]['refs']['facts']=[];self.assertRaises(AssertionError,audit_inheritance,Path(d),bad)
    def test_scope_and_heritage_controls(self):
        for mode in ('solo','no_heritage','asexual_no_heritage'):
            with tempfile.TemporaryDirectory() as d:
                w=self.world(d,mode=mode);p=w.ants[1];w.finlab._fact(p,'fixture',{'value':1});k=w.workshop.register(p,'math',[['cross',1,2,0]],[]);c=w.birth(p);self.assertFalse(c.genetic_fact_refs);self.assertNotIn(k,w.workshop.local[c.id]);r,_=w.close('interrupted');self.assertTrue(r['audit']['genius']['valid'])
    def test_equivalence_numeric_and_policy(self):
        r=random.Random(63);x,y=task(61,'mixed')
        for _ in range(140):
            m=new_program(r,'math');cm=canonical_program(m,'math');np.testing.assert_allclose(math_tool(m,x[:32],y[:32],x[32:]),math_tool(cm,x[:32],y[:32],x[32:]),rtol=1e-10,atol=1e-10)
            p=new_program(r,'finance');cp=canonical_program(p,'finance');self.assertEqual(policy_tool(p,fin.DEFAULT,fin.BASELINES['hold_80_20'],random.Random(1)),policy_tool(cp,fin.DEFAULT,fin.BASELINES['hold_80_20'],random.Random(1)))
    def test_composition_rebases_subtool_columns(self):
        a=[['square',1,9,7],['scale',4,3,5]];b=[['cross',1,2,8],['tanh',4,3,9]];p=compose_programs([a,b],'math');x,y=task(11,'mixed');A,*_=basis(a,x);B,*_=basis(b,x);P,*_=basis(p,x);np.testing.assert_allclose(P,np.column_stack([A,B[:,4:]]));self.assertRaises(ValueError,compose_programs,[a*4,b*4],'math')
    def test_library_alias_and_sampled_similarity(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];a=w.workshop.register(s,'math',[['square',1,2,3]],[]);b=w.workshop.register(s,'math',[['square',1,9,11]],[]);self.assertEqual(a,b);self.assertEqual(w.workshop.count['library_exact_aliases'],1);w.workshop.behavior_signature=lambda *_:'fixture';c=w.workshop.register(s,'math',[['sin',1,0,1]],[]);d2=w.workshop.register(s,'math',[['tanh',1,2,3]],[]);self.assertNotEqual(c,d2);self.assertEqual(w.workshop.methods[d2]['sampled_similar_to'],c);w.close('interrupted')
    def test_real_math_tool_composition_in_library(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];ps=[[['hinge',1,2,8]],[['hinge',1,2,8],['ridge',0,0,1]]];ids=[]
            for p in ps:
                k=w.workshop.register(s,'math',p,[]);primary=math_score(p,321,'threshold');confirm=math_score(p,322,'threshold');gain=min(primary['strong_gain'],confirm['strong_gain']);self.assertGreater(gain,.05);w.workshop.observe(s,k,gain,{'family':'threshold','primary':primary,'confirm':confirm},True);ids.append(k)
            child=compose_programs([w.workshop.methods[k]['program'] for k in ids],'math');k=w.workshop.register(s,'math',child,ids);self.assertTrue(w.workshop.methods[k]['meta']);self.assertIn(k,w.workshop.meta_ids);primary=math_score(child,323,'threshold');confirm=math_score(child,324,'threshold');gain=min(primary['strong_gain'],confirm['strong_gain']);w.workshop.observe(s,k,gain,{'family':'threshold','primary':primary,'confirm':confirm},gain>.05);r,_=w.close('complete');self.assertTrue(r['audit']['genius']['valid']);self.assertEqual(r['genius']['library']['meta_tools'],1)
    def test_pacing_and_recovery(self):
        n=[0]
        def provider(*args):
            n[0]+=1
            if n[0]==1:raise RuntimeError('HTTP_429')
            return mock_call(*args)
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,['--api-calls','20','--token-budget','1000000','--mock-api','--rpm','100','--api-recovery-base','1'],provider=provider);self.assertEqual(w.api_quota()[0],4);s=w.ants[1];w.finlab._start_project(w,s);w.finlab.formulate(w,s);self.assertTrue(w.request_oracle(s));w.api_step();time.sleep(.03);w.api_step();self.assertFalse(w.oracle_active);self.assertFalse(w.api_permanent_failure);w.api_retry_at=time.monotonic()-1;w.api_step();self.assertTrue(w.oracle_active);self.assertTrue(w.api_half_open);w.tick=12;self.assertGreater(w.api_quota()[0],4);s2=w.ants[2];w.finlab._start_project(w,s2);s2.fin_focus='funding';w.finlab.formulate(w,s2);self.assertTrue(w.request_oracle(s2));w.finlab.local_remaining=160;w.api_step();time.sleep(.03);w.api_step();self.assertEqual(w.stats['api_recoveries'],1);self.assertEqual(w.api_valid,1);r,_=w.close('interrupted');self.assertEqual(r['api']['calls'],2);self.assertEqual(r['api']['errors'],{'HTTP_429':1})
    def test_neat_biparental_if_installed(self):
        if not importlib.util.find_spec('neat'):self.skipTest('NEAT-Python 1.1.0 unavailable')
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,['--neat']);a,b=w.ants[1],w.ants[2];child=w.birth(a,b);self.assertEqual(w.stats['neat_crossovers'],1);self.assertEqual(len(child.network.activate([0.]*10)),len(ACTIONS));self.assertNotEqual(child.gene,a.gene);self.assertNotEqual(child.gene,b.gene);w.close('interrupted')
    def test_integrated_and_garden(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,['--ticks','32']);[w.step() for _ in range(24)];r,f=w.close('time_limit');self.assertTrue(r['audit']['genius']['valid']);self.assertTrue(r['audit']['hephaestus']['valid']);self.assertTrue(r['finance']['blind']);self.assertGreater(f['genius']['catalog_cards'],0);self.assertTrue((Path(d)/'method_library.json').exists());self.assertIsNotNone(r['genius']['heritage_evaluation']);self.assertGreater(r['hephaestus']['summary']['counts']['congenital_retrievals'],0)

if __name__=='__main__':unittest.main()
