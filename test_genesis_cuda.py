import tempfile, unittest, os, json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import torch
import genesis_r102 as original
import genesis_r102_cuda as g
import genesis_cuda_runtime as a
import genesis_joint_cuda as j
import hermes as h
import meduza as m
import daedalus16 as d

class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):torch.set_num_threads(2)
    def test_original_hashes(self):self.assertEqual(g.codes(),original.codes())
    def test_cpu_ranks(self):
        b=g.hm_chunk(0,16,'train');net=m.Meduza();np.testing.assert_array_equal(g.rank_m(net,b),original.rank_m(net,b))
    def test_cpu_generation(self):
        net=d.Brain('4m');c=g.generic_case(2,'train','control');self.assertEqual(g.generate_generic(net,c['ctx'],[11,12]),original.generate_generic(net,c['ctx'],[11,12]))
    def test_cpu_financial_generation(self):
        net=d.Brain('4m');c=d.make_case(0,'train',d.History());self.assertEqual(a.finance_generate(net,c['ctx'],[1,2],[1.,1.]),d.generate_batch(net,c['ctx'],[1,2],[1.,1.]))
    def test_resume_original_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'GENESIS_DEVICE':'cpu'}):
            out=Path(tmp);init=out/'initial.pt';m.atomic_save(init,{'config':m.config(),'state':m.Meduza().state_dict()}); saved=original.m.atomic_save
            def interrupted(path,obj):
                saved(path,obj)
                if Path(path).name=='checkpoint.pt' and obj.get('step')==2:raise KeyboardInterrupt()
            with patch.object(original.m,'atomic_save',side_effect=interrupted):
                with self.assertRaises(KeyboardInterrupt):original.train_hm(out,'meduza',init,16,1,16,4,2)
            ck=out/'meduza/checkpoint.pt';c=torch.load(ck,weights_only=True);self.assertEqual(c['step'],2);self.assertTrue(c['optimizer']['state']);old_spec=c['spec']
            r=g.train_hm(out,'meduza',init,16,1,16,4,2);self.assertEqual(r['completed_epochs'],1);self.assertEqual(r['settings'],old_spec)
            self.assertEqual(json.loads((out/'meduza/runtime_backends.jsonl').read_text().splitlines()[0])['resume_step'],2)
            self.assertEqual(g.train_hm(out,'meduza',init,16,1,16,4,2)['foundation_sha256'],r['foundation_sha256'])
    def test_d_tensors(self):
        b={'X':np.array([[1,2,0]],np.int16),'Y':np.array([[-100,2,-100]],np.int16),'W':np.array([1.],np.float32)};x,y,w=g.d_tensors(b,np.array([0]),torch.device('cpu'));self.assertEqual(x.shape,(1,2));self.assertEqual(w.device.type,'cpu')
    def test_no_silent_fallback(self):
        with patch.dict(os.environ,{'GENESIS_DEVICE':'cuda'}),patch.object(torch.cuda,'is_available',return_value=False):
            with self.assertRaisesRegex(RuntimeError,'CUDA indisponível'):a.device()

if __name__=='__main__':unittest.main()
