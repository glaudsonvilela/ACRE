import copy,json,tempfile,unittest,unittest.mock as mock
from pathlib import Path
import numpy as np
import torch
from metis_neural import Brain,load_foundation,sha
from metis_science import numeric,tool_features,TASKS
from treinar_metis import train
from acre_st040_athena import Athena,parser,validate,library,ACTIONS
import metis_storage

class MetisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.params=dict(width=64,depth=3,examples=1840,methods=96,batch=128,threads=1,seed=612041)
        cls.report=train(cls.root/'base',epochs=3,**cls.params);cls.foundation=cls.root/'base/foundation.pt'
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def world(self,folder,extra=(),mode='full'):
        a=parser().parse_args(['--population','4','--max-population','12','--ticks','20','--lab-slots','12','--backtests-per-tick','96','--market-days','30','--synthetic','--test-sets','1','--selection-every','5','--selection-min-turns','2','--career-turns','24','--metis-model',str(self.foundation),'--metis-every','2','--metis-steps','100','--metis-birth-steps','2','--garden-pairs','3','--no-panel',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(folder),library(a.library))
    def test_parameter_count_and_private_weights(self):
        self.assertEqual(Brain().parameters_count,1065829);self.assertLess(self.report['validation']['numeric_mae'],self.report['untrained']['numeric_mae']);m,d=load_foundation(self.foundation);self.assertEqual(d['epochs'],3);self.assertEqual(d['dataset_sha256'],sha(self.foundation.parent/'curriculum.npz'))
        with tempfile.TemporaryDirectory() as f:
            w=self.world(f);a,b=w.ants[1],w.ants[2];model=w.metis.models[a.id];other=w.metis.models[b.id];self.assertTrue(all(x.data_ptr()!=y.data_ptr() for x,y in zip(model.parameters(),other.parameters())))
            before={k:v.clone() for k,v in model.state_dict().items()};base={k:v.clone() for k,v in w.metis.base.state_dict().items()};x,y,_=numeric(1,77,task_ids=[8]);w.metis.record(a,'numeric',x[0],y[0]);self.assertTrue(w.metis._step(a,list(w.metis.replay[a.id])));self.assertTrue(any(not torch.equal(before[k],v) for k,v in model.state_dict().items()));self.assertTrue(all(torch.equal(before[k],v) for k,v in other.state_dict().items()));self.assertTrue(all(torch.equal(base[k],v) for k,v in w.metis.base.state_dict().items()));w.close('interrupted')
    def test_dual_parent_snapshot_and_audit(self):
        with tempfile.TemporaryDirectory() as f:
            w=self.world(f);a,b=w.ants[1],w.ants[2]
            for s in (a,b):
                x,y,_=numeric(1,100+s.id,task_ids=[s.id]);w.metis.record(s,'numeric',x[0],y[0]);w.metis._step(s,list(w.metis.replay[s.id]))
            child=w.birth(a,b);r=w.metis.births[child.id];self.assertEqual(r['teachers'],[a.id,b.id]);self.assertEqual(len(r['parent_snapshots']),2);self.assertGreater(r['steps'],0);self.assertGreaterEqual(len(w.metis.replay[child.id]),2);self.assertEqual(child.merit,0);self.assertEqual(len(child.fin_q),0)
            report,_=w.close('complete');self.assertTrue(report['audit']['metis']['verified']);self.assertTrue(report['audit']['genius']['valid']);self.assertEqual(len(w.metis.evaluation['pairs']),1)
            p=Path(f)/r['initial'];p.write_bytes(b'corrupt');self.assertRaises(RuntimeError,w.metis.audit)
    def test_no_heritage_and_no_learning(self):
        for mode in ('no_heritage','no_learning'):
            with tempfile.TemporaryDirectory() as f:
                w=self.world(f,mode=mode);child=w.birth(w.ants[1],w.ants[2]);self.assertEqual(w.metis.births[child.id]['teachers'],[]);self.assertEqual(w.metis.births[child.id]['steps'],0);w.close('interrupted')
    def test_paced_budget(self):
        with tempfile.TemporaryDirectory() as f:
            w=self.world(f,['--metis-steps','5']);s=w.ants[1];self.assertTrue(w.metis._step(s,[]));self.assertFalse(w.metis.budget());w.tick=20;self.assertTrue(w.metis.budget());w.close('interrupted')
    def test_resume_and_curriculum(self):
        with tempfile.TemporaryDirectory() as f:
            p=Path(f);r=train(p,epochs=1,**self.params);old=sha(p/'curriculum.npz');r2=train(p,epochs=2,**self.params);self.assertEqual(old,r2['dataset_sha256']);self.assertEqual(len(r2['history']),2);self.assertRaises(RuntimeError,train,p,epochs=3,**dict(self.params,seed=999));self.assertEqual(len(TASKS),46)
    def test_storage_fail_closed_and_path(self):
        with tempfile.TemporaryDirectory() as f:
            p=Path(f)/'fake';p.mkdir();target=p/'no_training'
            with mock.patch.object(metis_storage,'MOUNT',p):
                self.assertRaises(RuntimeError,metis_storage.require_mount);self.assertFalse(target.exists());self.assertRaises(RuntimeError,train,target,epochs=1,guard=True,**self.params);self.assertFalse(target.exists())
    def test_real_integrated_runtime(self):
        with tempfile.TemporaryDirectory() as f:
            w=self.world(f);w.birth(w.ants[1],w.ants[2]);[w.step() for _ in range(20)];r,frame=w.close('time_limit');self.assertTrue(r['audit']['metis']['verified']);self.assertGreater(w.metis.count['gradient_steps'],0);self.assertGreater(w.metis.count['action_inferences'],0);self.assertTrue(r['finance']['blind']);self.assertTrue(frame['metis']['enabled']);self.assertTrue((Path(f)/'metis_evaluation.json').exists())

if __name__=='__main__':unittest.main()
