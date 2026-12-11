import tempfile,unittest,time,json
from pathlib import Path
from acre_st040_athena import Athena,parser,validate,library
from athena_synergy import COLORS

class SynergyTests(unittest.TestCase):
    def world(self,d,extra=(),mode='full',provider=None):
        a=parser().parse_args(['--population','8','--max-population','12','--ticks','32','--lab-slots','12','--backtests-per-tick','256','--market-days','45','--test-sets','1','--synthetic','--synergy-stall','2','--credit-grant','.04','--no-panel',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(d),library(a.library),provider=provider)
    def test_birth_white_and_classification_changes(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];self.assertEqual(s.specialty,'general');self.assertEqual(w.synergy.profile(s)['color'],COLORS['general'])
            # Unit fixture for evidence classifier only, not a scientific experiment.
            s.skill_exposure['math']=3
            for i in range(3):self.assertTrue(w.synergy.evidence(s,'math',f'fixture:{i}'))
            self.assertFalse(w.synergy.evidence(s,'math','fixture:1'));self.assertEqual(s.specialty,'math');child=w.birth(s);self.assertEqual(child.specialty,'general');self.assertFalse(child.skills)
            s.skill_exposure['math']=100;w.synergy.classify(s);self.assertEqual(s.specialty,'general');w.close('interrupted')
    def test_autonomous_teams_and_credit_projection(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d)
            for _ in range(32):
                w.step()
                for ids in w.synergy.by_owner.values():self.assertLessEqual(len(ids),2)
                for i in w.synergy.by_helper:self.assertFalse(w.synergy.by_owner.get(i))
                self.assertTrue(all(s.credits>=0 for s in w.ants.values()))
            r,f=w.close('complete');q=r['synergy'];self.assertGreater(q['counts']['invites'],0);self.assertGreater(q['counts']['accepted'],0);self.assertGreater(q['counts']['tasks'],0);self.assertTrue(r['audit']['synergy']['valid']);self.assertTrue(r['audit']['peer_review']['valid']);self.assertEqual(len(f['ants']),sum(f['synergy']['specialties'].values()));self.assertFalse(q['active'])
            for c in r['finance']['peer_review_cases']:
                for v in c['reviews']:self.assertNotIn(v['reviewer'],c['excluded_reviewers'])
    def test_no_teams_control(self):
        for mode,extra in [('solo',()),('full',('--max-helpers','0'))]:
            with tempfile.TemporaryDirectory() as d:
                w=self.world(d,extra,mode)
                for _ in range(12):w.step()
                r,_=w.close('complete');self.assertEqual(r['synergy']['counts'].get('invites',0),0);self.assertGreater(r['finance']['stats']['proposals'],0)
    def test_cap_and_decline_without_transfer(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d);s=w.ants[1];w.finlab._start_project(w,s);s.fin_project['turns']=3
            for h in w.ants.values():h.turns_offered=3
            before=sum(x.credits for x in w.ants.values())
            for _ in range(2):w.synergy.invite(s,w.synergy.candidates(s))
            self.assertFalse(w.synergy.candidates(s));ids=list(w.synergy.by_owner[s.id]);c=w.synergy.contracts[ids[0]];h=w.ants[c['helper']];self.assertFalse(w.synergy.candidates(h));w.synergy.close(c,'declined');self.assertTrue(w.synergy.candidates(s));self.assertEqual(before,sum(x.credits for x in w.ants.values()));w.close('interrupted')
    def test_api_circuit_and_sanitized_error(self):
        def fail(*_):raise RuntimeError('HTTP_401')
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--api-calls','20','--mock-api','--rpm','100'),provider=fail)
            s=w.ants[1];w.finlab._start_project(w,s);s.fin_pages.add(3);w.finlab.formulate(w,s);self.assertTrue(w.request_oracle(s))
            for _ in range(6):w.step();time.sleep(.01)
            r,_=w.close('complete');self.assertEqual(r['api']['calls'],1);self.assertEqual(r['api']['errors'],{'HTTP_401':1});self.assertGreater(r['api']['unknown_reserved_tokens'],0);self.assertEqual(r['api']['tokens'],0);self.assertEqual(r['stats']['api_circuit_open'],1)
    def test_stagger_and_succession(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,('--career-turns','10','--selection-min-turns','2'))
            self.assertGreater(len({s.career_limit for s in w.ants.values()}),1)
            s=w.ants[1];s.turns_offered=s.career_limit;w.reward(s,.2,'finance_verified_gain','fixture:succession');w.evolve();self.assertNotIn(1,w.ants);self.assertTrue(any(x.parent==1 for x in w.ants.values()));w.close('interrupted')
    def test_panel_telemetry_contract(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d)
            for _ in range(12):w.step()
            f=w.frame();self.assertIn('synergy',f);self.assertTrue(all(a['specialty']['color']==COLORS[a['specialty']['type']] for a in f['ants']));w.close('interrupted')

if __name__=='__main__':unittest.main(verbosity=2)
