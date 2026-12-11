import json,math,unittest,tempfile,random
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
from r107_metis import checked_advice,merge,summarize
from r107_universal import problem,observations,evaluate,Universal,digest
from r107_policy_audit import diagnostics
import acre_st039_finance_r2 as fin
class R107Tests(unittest.TestCase):
    def snap(self):
        # Same marginal outcomes; different information about goal class.
        return {'candidates':[{'rows':[[1,1,0],[1,1,0]],'cost':1},{'rows':[[2,0,0],[0,2,0]],'cost':1}]}
    def test_goal_information(self):
        a=checked_advice(self.snap(),0)
        self.assertEqual(a['reference'],1);self.assertEqual(a['guarded'],1)
        self.assertLess(a['raw_utility'],0);self.assertGreater(a['guarded_utility'],0)
    def test_neural_only_credit(self):
        self.assertFalse(merge(self.snap(),0,6)['applied'])
        self.assertEqual(merge(self.snap(),0,6)['final'],6)
        self.assertTrue(merge(self.snap(),1,6)['applied'])
        self.assertEqual(merge(self.snap(),1,6)['final'],1)
    def test_stop(self):
        s={'candidates':[{'rows':[[0,0,2],[0,0,1]],'cost':2}]}
        a=checked_advice(s,0);self.assertEqual(a['guarded'],6)
        self.assertFalse(merge(s,0,6)['applied'])
        with self.assertRaises(ValueError):checked_advice(s,7)
    def test_reproducible(self):
        for seed in range(20):
            p=problem(seed);self.assertEqual(p,problem(seed))
            self.assertNotEqual(p['source_domain'],p['target_domain'])
            self.assertNotEqual(p['family'],p['other'])
            self.assertEqual(evaluate([['sin',1,2,1]],p),evaluate([['sin',1,2,1]],p))
    def test_hidden_data_and_no_refit(self):
        p=problem(7180);train,dev,confirm,target,negative=observations(p)
        self.assertFalse(np.array_equal(train[0],target[0]));self.assertTrue(np.array_equal(target[0],negative[0]))
        out=evaluate([['cross',1,2,7]],p);self.assertFalse(out['coefficients_refit_on_target'])
        self.assertIn('structure_transfer',out)
        self.assertTrue(all(math.isfinite(v) for k in ('primary','confirm','transfer','mismatch','structure_transfer') for v in out[k].values()))
    def test_teacher_labels(self):
        from r107_universal import tool_labels
        from metis_science import OPS
        p=problem(17381)
        y=tool_labels(p)
        self.assertEqual(len(y),len(OPS));self.assertEqual(y,tool_labels(p))
        self.assertTrue(all(math.isfinite(v) and -1<=v<=1 for v in y))
    def test_abstention_metrics(self):
        import torch
        from metis_neural import evaluate
        class Model(torch.nn.Module):
            def __init__(self):
                super().__init__();self.p=torch.nn.Parameter(torch.zeros(1))
            def forward(self,x):
                n=len(x)
                return torch.zeros(n),torch.tensor([[-.2,-.3], [.2,-.1]])[:n]
        m=Model();x=np.zeros((2,96),np.float32);y=np.zeros(2,np.float32)
        v=evaluate(m,(x,y,np.array([0,0]),x,np.array([[-.2,-.3],[.4,.1]],np.float32)))
        self.assertAlmostEqual(v['tool_abstention_rate'],.5)
        self.assertAlmostEqual(v['tool_advisory_gain'],.2)
        self.assertAlmostEqual(v['tool_advisory_regret'],0.)
    def test_policy_saturation(self):
        p=fin.normalize({'short':['if',['gt','trend',.309187],0,60],'tenor':['if',['gt','basis',0],90,90],'memory':['mul',.133,0]})
        a=diagnostics(p)['fields'];self.assertEqual(a['short']['raw_max'],60)
        self.assertGreater(a['short']['clip_fraction'],0)
        self.assertEqual(a['tenor']['degenerate_subexpressions'],1);self.assertTrue(a['memory']['constant_after_clip_on_probes'])
    def test_real_workshop_route(self):
        from athena_hephaestus import Workshop
        # A real Workshop with minimal laboratory/world ports. No model weights claimed.
        with tempfile.TemporaryDirectory() as td:
            events=[];facts=[]
            lab=NS(scope_for=lambda s:'global',registry=NS(event=lambda *a,**kw:None),_fact=lambda *a:facts.append(a),shared=True)
            w=NS(seed=42,tick=1,mode='full',a=NS(evaluation_seed=839327,congenital=False,r107=True),folder=Path(td),finlab=lab,metis=None,event=lambda k,**kw:events.append(k))
            s=NS(id=1,gen=0,parent=None,parents=[],r=random.Random(42),fin_project={'id':1},fin_focus='drawdown',credits=100.)
            w.workshop=Workshop(w);w.universal=Universal(w)
            # Force the route only for this integration test; production selects it probabilistically.
            w.universal.eligible=lambda s:True
            for _ in range(8):w.workshop.mathematics(s)
            self.assertEqual(len(w.universal.rows),8);self.assertEqual(w.workshop.count['attempts'],8)
            self.assertIn('sophia_universal_trial',events)
            w.universal.freeze();report={'r107':{'universal':w.universal.summary()}}
            from r107_universal import audit
            self.assertTrue(audit(w.folder,report)['passed'])
if __name__=='__main__':unittest.main()
