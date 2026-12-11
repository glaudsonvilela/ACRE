import json,random,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np
import torch
import r109_metis_g3_runtime as g
from metis_v2 import CortexQuant
from athena_hephaestus import task,math_score
ROOT=Path(__file__).resolve().parent

class G3RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2);cls.m,cls.identity=g.load_verified(ROOT)
    def test_real_checkpoint_bundle(self):
        self.assertFalse(self.identity['benchmark_gate']);self.assertEqual(self.m.counts()['total'],1093132);self.assertEqual(len(self.m.history),7);self.assertEqual(len(self.m.ensemble),3)
        self.assertEqual(g.tensor_sha(self.m.q),self.identity['q_tensor'])
    def test_paired_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            with torch.random.fork_rng(devices=[]):torch.manual_seed(123);base=CortexQuant().eval().requires_grad_(False)
            ident=dict(self.identity,body_tensor=g.tensor_sha(base),fixture=True)
            w=NS(folder=Path(td),tick=0,metis=NS(base=base,guiding=True,online=True,transfer=True),a=NS(credit_cap=200),event=lambda *a,**k:None)
            rt=g.Generalist(w,self.m,ident);s=NS(id=1,r=random.Random(9),credits=100);rt.birth(s,[])
            snap={'domain':0,'budget':5,'candidates':[{'experiment':0,'cost':1,'rows':[[2,0,0],[0,2,0]]},{'experiment':1,'cost':1,'rows':[[2,2,0]]}]}
            ad=rt.question(s,snap,6);self.assertEqual(len(rt.shadow_questions),1);self.assertIn('g2_medium_warm',rt.shadow_questions[0]['choices'])
            for j in range(6):
                w.tick=j;x,y=task(300+j,'interaction');p,_=rt.recommend(s,x[:32],y[:32],[['cross',1,2,0]],[]);rt.observe(s,p,math_score(p,300+j,'interaction'),math_score(p,600+j,'interaction'))
            child=NS(id=2,r=random.Random(8),credits=100);rt.birth(child,[s]);self.assertEqual(len(rt.mem[child.id].rows),len(rt.mem[s.id].rows));self.assertEqual(rt.count['tool_executed'],6);self.assertEqual(len(rt.shadow_tools),6)
            self.assertTrue(all('g1_medium' in r['absolute_error_selected'] for r in rt.shadow_tools));self.assertTrue(g.audit_runtime(w.folder,rt.summary())['passed'])
            self.assertEqual(g.tensor_sha(self.m.q),self.identity['q_tensor'])
    def test_no_veto_distribution(self):
        p=g.g.exploration_distribution([-1.,-2.,-3.],[0.,.1,.2],np.eye(3,12),[True]*3)
        self.assertAlmostEqual(float(p.sum()),1.);self.assertTrue((p>0).all())
    def test_prior(self):
        import acre_st039_finance_r2 as f
        p=json.loads((ROOT/'g3_prior_r108.json').read_text());self.assertEqual(f.digest(p['body']),p['sha256']);self.assertEqual(len(p['body']['unassigned_prior']),35)
    def test_live_configuration_blocked_without_preflight(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises((ValueError,OSError)):g.live_gate(ROOT,Path(td),NS())
if __name__=='__main__':unittest.main()
