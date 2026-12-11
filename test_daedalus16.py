import unittest, random, datetime, math
import torch
import daedalus16 as d

class DaedalusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2); cls.h=d.History()
    def test_parameter_count(self):
        self.assertEqual(d.Brain('16m').count(),15901696)
        self.assertEqual(d.Brain('4m').count(),4074912)
    def test_fixed_weights(self):
        self.assertAlmostEqual(sum(d.WEIGHTS.values()),1.)
    def test_splits(self):
        end=lambda s:datetime.date.fromisoformat(s['start'])+datetime.timedelta(days=s['days']-1)
        self.assertTrue(all(end(s).year<=2022 for s in self.h.dev))
        self.assertTrue(all(datetime.date.fromisoformat(s['start']).year==2023 and end(s).year==2023 for s in self.h.transfer))
        self.assertTrue(all(end(s).year==2024 for s in self.h.test_dev))
        self.assertTrue(all(end(s).year==2025 for s in self.h.test_res))
        self.assertEqual(len(set(d.SEEDS.values())),3)
    def test_context_and_programs(self):
        modes=set()
        for i in range(25):
            c=d.make_case(i,'train',self.h);modes.add(c['mode']);self.assertLessEqual(len(c['ctx'])+4*d.MAX_OPS+1,d.CTX)
            for j in range(4):d.validate_program(d.teacher(random.Random(i+j),c,j),'finance')
        self.assertEqual(modes,set(d.MODES))
    def test_reward_and_dedup(self):
        found=0
        for i in range(10):
            row=d.curriculum_case(d.make_case(i,'train',self.h),8);self.assertEqual(row['simulations'],36);ts=row['targets'];self.assertLessEqual(len(ts),3);self.assertEqual(len({x['functional_key'] for x in ts}),len(ts))
            for t in ts:
                found+=1;self.assertGreater(t['dev_gain'],0.);self.assertGreaterEqual(t['transfer_gain'],-.01);self.assertAlmostEqual(t['reward'],sum(d.WEIGHTS[k]*t['parts'][k] for k in d.WEIGHTS));self.assertTrue(all(0<=x<=1 for x in t['parts'].values()))
        self.assertGreater(found,0)
    def test_deterministic_generation(self):
        torch.manual_seed(10);m=d.Brain('4m'); c=d.make_case(2,'benchmark',self.h);r=d.generate_batch(m,c['ctx'],[9,10],[.85,1.2]);self.assertEqual(r,d.generate_batch(m,c['ctx'],[9,10],[.85,1.2]));self.assertTrue(all(1<=len(x)<=d.MAX_OPS for x in r))
    def test_weighted_objective(self):
        torch.manual_seed(10);m=d.Brain('4m');c=d.make_case(2,'train',self.h); p=d.teacher(random.Random(7),c,0); q=d.teacher(random.Random(8),c,1);x,y,w=d.batch([(c['ctx'],d.old.tokens(p),.4),(c['ctx'],d.old.tokens(q),.8)],[0,1]);l=d.weighted_loss(m,x,y,w);self.assertTrue(bool(torch.isfinite(l)));l.backward();self.assertTrue(any(x.grad is not None for x in m.parameters()))
    def test_bootstrap(self):
        self.assertAlmostEqual(d.bootstrap_lower([.5]*8),.5)
        self.assertLessEqual(d.bootstrap_lower([-1,1]*5),0)
if __name__=='__main__': unittest.main()
