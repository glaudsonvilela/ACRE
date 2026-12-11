import json,tempfile,unittest
from pathlib import Path
from acre_st040_athena import Athena,parser,validate,library
from athena_economy import award_values,audit_economy
from athena_synergy import competence_scores,REFERENCE
class R31Tests(unittest.TestCase):
    def world(self,d,extra=(),mode='full'):
        a=parser().parse_args(['--population','8','--max-population','12','--ticks','32','--lab-slots','12','--backtests-per-tick','256','--market-days','45','--test-sets','1','--synthetic','--no-panel','--scientific-credit-pool','10',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(d),library(a.library))
    def test_equal_credit_rules_and_review_not_profitable(self):
        r=award_values('finance_peer_review_verified',.03,100,10,0,100,40,10,.25);self.assertLess(r[1],.025+4*.002)
        for kind,raw in [('finance_verified_gain',.12),('finance_simplification',.1),('finance_counterexample',.25),('finance_reproduced_teaching',.06),('finance_coordination',.12)]:
            v,c,m=award_values(kind,raw,100,10,0,100,40,10,.25);self.assertAlmostEqual(c,1.5*v);self.assertAlmostEqual(m,v)
    def test_treasury_dedup_exhaustion_and_projection(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--scientific-credit-pool','0.5'));a=w.ants[1];b=w.ants[2];before=a.credits
            paid=w.reward(a,.18,'finance_verified_gain','fixture:new-method');self.assertGreater(paid,0);self.assertAlmostEqual(a.credits,before+paid);self.assertEqual(w.reward(a,.18,'finance_verified_gain','fixture:new-method'),0)
            w.reward(b,.15,'finance_simplification','fixture:proof');self.assertAlmostEqual(w.review_credit_pool,0);self.assertEqual(w.reward(a,.12,'finance_coordination','fixture:team'),0)
            with self.assertRaises(ValueError):w.reward(a,.2,'finance_verified_gain','')
            r,_=w.close('interrupted');self.assertTrue(r['audit']['economy']['valid']);self.assertAlmostEqual(sum(r['economy']['credits'].values()),.5)
    def test_opportunity_adjustment_no_fixed_class(self):
        self.assertGreater(competence_scores({'math':5,'audit':10},{'math':100,'audit':100})['math'],competence_scores({'math':5,'audit':10},{'math':100,'audit':100})['audit'])
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];self.assertEqual(s.specialty,'general');s.skill_exposure['create']=6
            for i in range(3):w.synergy.evidence(s,'create',f'fixture:{i}')
            self.assertEqual(s.specialty,'create');self.assertEqual(w.birth(s).specialty,'general');w.close('interrupted')
    def test_hiring_contract_telemetry_no_position_gate(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--synergy-stall','2'));s=w.ants[1];w.finlab._start_project(w,s);s.fin_project['turns']=4
            for h in w.ants.values():h.turns_offered=3
            before=sum(x.credits for x in w.ants.values());w.synergy.invite(s,w.synergy.candidates(s));f=w.frame();self.assertEqual(f['ants'][0]['hire_tick'],f['tick']);self.assertEqual(f['ants'][0]['hire_event'],'invite');self.assertEqual(len(f['synergy']['invitations']),1);self.assertEqual(before,sum(x.credits for x in w.ants.values()));w.close('interrupted')
    def test_explicit_teacher_not_original_author(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);a,b=w.ants[1],w.ants[2];node=a.fin_active;self.assertFalse(w.synergy.mentor_success(b,node,'fixture:no-teaching'));w.synergy.teach_proven.add((a.id,b.id,node));w.synergy.teachers[b.id,node]=a.id;self.assertTrue(w.synergy.mentor_success(b,node,'fixture:useful-application'));self.assertFalse(w.synergy.mentor_success(b,node,'fixture:duplicate'));self.assertEqual(a.skills['mentor'],1);self.assertGreater(w.economy.credits['mentor'],0);w.close('interrupted')
    def test_integrated_treasury_and_independent_reviews(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--scientific-credit-pool','100','--synergy-stall','2'))
            for _ in range(32):w.step()
            r,_=w.close('complete');self.assertTrue(r['audit']['economy']['valid']);self.assertTrue(r['audit']['peer_review']['valid']);self.assertTrue(r['audit']['synergy']['valid']);self.assertGreater(r['finance']['stats']['proposals'],0);self.assertGreater(r['economy']['awards'].get('create',0)+r['economy']['awards'].get('math',0),0)
if __name__=='__main__':unittest.main(verbosity=2)
