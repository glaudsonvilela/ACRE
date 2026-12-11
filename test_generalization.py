import itertools,json,random,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
import torch
import metis_generalization as g
from metis_heads import Heads
from r109_metis_g2_runtime import Generalist,Private,fit_private,error,split,keyhash,audit_runtime,load_verified,live_gate
from metis_v2 import CortexQuant

class G2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):torch.set_num_threads(2)
    def test_joint_information(self):
        _,x,y=g.q_input([[1,1],[1,1]],1,3);_,z,t=g.q_input([[2,0],[0,2]],1,3)
        self.assertAlmostEqual(float(y[0]),0);self.assertAlmostEqual(float(t[0]),1/3,places=6);self.assertFalse(np.array_equal(x,z))
    def test_permutation(self):
        a=np.array([[1,0,3],[0,2,0],[1,1,0]])
        x,z,y=g.q_input(a.tolist(),1,3)
        for r in itertools.permutations(range(3)):
            for c in itertools.permutations(range(3)):
                xx,zz,yy=g.q_input(a[list(r)][:,list(c)].tolist(),1,3);np.testing.assert_array_equal(x,xx);np.testing.assert_array_equal(z,zz);np.testing.assert_array_equal(y,yy)
    def test_bad_joint(self):
        for a in ([[1.5,1],[1,0]],[[1,-1],[1,1]],[[float('nan'),1],[1,0]]):
            with self.assertRaises(ValueError):g.q_input(a,1,3)
    def test_typed_vm_equivalence(self):
        import r109_modular as vm, r109_science as science
        rng=np.random.default_rng(5);x=rng.uniform(-2,2,(12,3))
        for k in g.KINDS:
            for j in range(8):
                p=g.typed(rng,k);dag=g.graph(p);f=vm.compile_dag(dag);actual=[]
                for row in x:
                    ctx=dict(zip(g.FIELDS,map(float,row)));feature=g.FIELDS[p['a']];u=float(row[p['a']])
                    if k=='derivative':v=science.calculus(dag,feature,ctx)['value']
                    elif k=='integral':v=science.calculus(dag,feature,ctx,interval=(u-.5,u+.5))['value']
                    else:v=f(ctx)
                    actual.append(v)
                np.testing.assert_allclose(g.column(p,x),actual,atol=2e-10,rtol=1e-8)
    def test_proposal_without_hidden_family(self):
        rng=np.random.default_rng(8);x=rng.normal(size=(40,3));y=x[:,0]*x[:,1]+x[:,2]
        from athena_hephaestus import validate_program
        p=g.observed_proposals(x,y,2);self.assertEqual(len(p),2)
        for q in p:validate_program(q,'math')
        self.assertEqual(p[0][0][0],'cross')
    def test_observations_features(self):
        r=np.random.default_rng(6);x,y,probes,ctx,_=g.problem(r);p=[['cross',1,2,0]];c,folds,_=g.context_and_folds(x,y,ctx);a,z,old,op=g.tool_input(x,y,p,c,folds)
        self.assertEqual(z.shape,(128,));self.assertTrue(np.isfinite(z).all());np.testing.assert_array_equal(z[:114],old[:114]);self.assertTrue(np.any(z[114:]!=0))
        # Independent probe targets are not arguments to the encoder.
        changed=[(u,v+1000) for u,v in probes];a2,z2,_,_=g.tool_input(x,y,p,c,folds);np.testing.assert_array_equal(z,z2)
    def test_tool_group_and_ood(self):
        rng=np.random.default_rng(17)
        for ood in (False,True):
            rows,f=g.tool_group(rng,6,ood,False,True);self.assertEqual(len(rows),6);self.assertEqual(sum(r[-1]<0 for r in rows),1);self.assertTrue(any(r[-1]>=9 for r in rows));self.assertTrue(all(np.isfinite(r[3]).all() for r in rows))
            if ood:self.assertIn(f,g.NEW_OOD)
    def test_negative_scores_no_veto(self):
        n=12000;r=random.Random(77);c=[0]*3;branches=0
        for _ in range(n):
            i,b=g.select_program([-1,-2,-3],r);c[i]+=1;branches+=b=='free_exploration'
        self.assertGreater(c[1],0);self.assertGreater(c[2],0);self.assertLess(abs(branches/n-.30),.015)
        self.assertEqual(g.select_program([-1],random.Random(2))[0],0)
    def test_grouped_gradients(self):
        for k,dim in [('q',64),('tool',128)]:
            m=Heads('medium');h=torch.randn(4,6,1344);z=torch.rand(4,6,dim);y=torch.rand(4,6,2);loss=g.grouped_loss(getattr(m,k),h,z,y,k);loss.backward();self.assertTrue(torch.isfinite(loss));self.assertTrue(any(v.grad is not None and v.grad.abs().sum()>0 for v in getattr(m,k).parameters()))
    def test_private_update_and_distill(self):
        rng=np.random.default_rng(19);m=Private();pa=Private();pb=Private();rows=[]
        for j in range(24):rows.append((keyhash(j),np.ones(128,np.float32).tolist(),0.,.15))
        train=[r for r in rows if split(r[0])=='train'];guard=[r for r in rows if split(r[0])=='guard'];before=error(m,'tool',guard);trial,result=fit_private(m,'tool',train,guard,[pa,pb]);self.assertTrue(result['accepted']);self.assertEqual(len(result['parent_mae_same_guard']),2);self.assertLess(error(trial,'tool',guard),before);self.assertEqual(error(m,'tool',guard),before);self.assertEqual(sum(v.numel() for v in m.parameters()),258)
    def test_guard_rejects_harm(self):
        m=Private();a=[(keyhash(i),[1.]*128,0.,.2) for i in range(5)];b=[(keyhash(i+100),[1.]*128,0.,-.2) for i in range(3)];trial,result=fit_private(m,'tool',a,b);self.assertFalse(result['accepted']);self.assertIs(trial,m)
    def test_runtime_observed_and_audit(self):
        import meduza
        from athena_hephaestus import math_score
        with tempfile.TemporaryDirectory() as td:
            ev=[];w=NS(folder=Path(td),metis=NS(base=CortexQuant().eval().requires_grad_(False),online=True,guiding=True,transfer=True),a=NS(credit_cap=200),event=lambda *a,**k:ev.append((a,k)));m=Heads('medium').eval().requires_grad_(False);rt=Generalist(w,m,{'fixture':True});s=NS(id=1,r=random.Random(9),credits=100);rt.birth(s,[])
            snapshot={'domain':0,'budget':5,'candidates':[{'experiment':0,'cost':1,'rows':[[2,0,0],[0,2,0]]},{'experiment':1,'cost':1,'rows':[[2,2,0]]}]};ad=rt.question(s,snapshot,meduza.STOP);self.assertIn(ad['final'],[0,meduza.STOP]);rng=np.random.default_rng(4);from athena_hephaestus import task
            for j in range(4):
                x,y=task(300+j,'interaction');p,parents=rt.recommend(s,x[:32],y[:32],[['cross',1,2,0]],[]);rt.observe(s,p,math_score(p,300+j,'interaction'),math_score(p,600+j,'interaction'))
            s2=NS(id=2,r=random.Random(8),credits=100);rt.birth(s2,[s]);self.assertNotEqual(rt.private[1].q.weight.data_ptr(),rt.private[2].q.weight.data_ptr());self.assertEqual(rt.count['tool_decisions'],4);self.assertEqual(rt.count['tool_executed'],4);self.assertTrue(audit_runtime(w.folder,rt.summary())['passed'])
    def test_live_is_blocked(self):
        with self.assertRaises(RuntimeError):live_gate(Path('/tmp'),Path('/tmp'))
    def test_diagnostic_candidate_cannot_activate(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);settings={'profile':'diagnostic'};sel={};(p/'experiment.json').write_text(json.dumps(settings));(p/'selection.json').write_text(json.dumps(sel));(p/'report.json').write_text(json.dumps({'settings':settings,'selection':sel}))
            with self.assertRaises(ValueError):load_verified(p)
    def test_olympus_gate_interface(self):
        import inspect,verify_olympus
        self.assertIn('r105',inspect.signature(verify_olympus.check).parameters);self.assertIn('r107',inspect.signature(verify_olympus.check).parameters)

if __name__=='__main__':unittest.main(verbosity=2)
