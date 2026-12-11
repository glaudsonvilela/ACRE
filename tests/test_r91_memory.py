import tempfile,unittest,torch
from pathlib import Path
from brain_bank import BrainBank,sha,audit_files
from metis_neural import atomic_save,atomic_json,Brain

class MemoryTests(unittest.TestCase):
    def test_private_mapping_and_immutable_snapshots(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/'foundation.pt';base=Brain(width=32,depth=2);cfg=base.config()
            atomic_save(f,{'config':cfg,'state':base.state_dict()});hashes={'foundation.pt':sha(f)};meta={}
            b=BrainBank(root,root,f,lambda cfg:Brain(**cfg),cfg,hashes,meta,lambda:None,atomic_save,atomic_json,cache_limit=4)
            for i in range(12):b.register(i);b.snapshot(i,'initial',{'id':i});b.snapshot(i,'latest',{'id':i})
            self.assertEqual(len(b),12);self.assertEqual(len(b.resident),0)
            a,c=b[0],b[1];self.assertNotEqual(next(a.parameters()).data_ptr(),next(c.parameters()).data_ptr());old=next(c.parameters()).detach().clone()
            with torch.no_grad():next(a.parameters()).add_(1.)
            b.commit(0,a);self.assertTrue(torch.equal(next(c.parameters()),old));self.assertEqual(sha(f),hashes['foundation.pt']);self.assertEqual(sha(root/'ant_00000/initial.pt'),sha(f))
            for i in range(12):_ = b[i]
            self.assertLessEqual(len(b.resident),4);self.assertGreater(b.evictions,0);self.assertTrue(torch.equal(next(b[0].parameters()),old+1.));self.assertTrue(torch.equal(next(b[1].parameters()),old))
            b.snapshot(0,'latest',{'id':0});audit_files(root,root,hashes,meta)
            (root/'ant_00000/latest.meta.json').write_text('{}');self.assertRaises(RuntimeError,audit_files,root,root,hashes,meta)
