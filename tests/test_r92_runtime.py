import unittest,tempfile,threading,json,sqlite3
from pathlib import Path
import torch
from brain_bank import BrainBank,sha,audit_files
from metis_neural import Brain,atomic_save,atomic_json,Metis
from athena_core import Journal
from acre_st039_oracle import Registry
from collections import OrderedDict,Counter
from types import SimpleNamespace
from r92_runtime import cache_plan
class R92Tests(unittest.TestCase):
    def test_async_isolation_and_durability(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/'foundation.pt';base=Brain(width=32,depth=2);cfg=base.config();atomic_save(f,{'config':cfg,'state':base.state_dict()});hashes={'foundation.pt':sha(f)};meta={};go=threading.Event();started=threading.Event()
            def slow(path,obj):
                started.set();assert go.wait(5);atomic_save(path,obj)
            b=BrainBank(root,root,f,lambda c:Brain(**c),cfg,hashes,meta,lambda:None,slow,atomic_json,cache_limit=4,async_write=True,max_pending=2)
            try:
                for i in range(5):b.register(i);b.snapshot(i,'initial',{})
                a=b[0];old=next(a.parameters()).detach().clone();other=b[1];self.assertTrue(torch.equal(next(other.parameters()),old))
                with torch.no_grad():next(a.parameters()).add_(1)
                b.commit(0,a);self.assertTrue(started.wait(3));self.assertEqual(b.summary()['pending_writes'],1);self.assertIs(b[0],a)
                with torch.no_grad():next(a.parameters()).add_(2)
                self.assertTrue(torch.equal(next(other.parameters()),old));go.set();b.flush()
                saved=torch.load(b.paths[0],weights_only=True)['state'];self.assertTrue(torch.equal(saved['entry.weight'],old+1))
                expected=next(a.parameters()).detach().clone();b.commit(0,a);b.snapshot(0,'latest',{});self.assertTrue(torch.equal(torch.load(b.paths[0],weights_only=True)['state']['entry.weight'],expected));self.assertEqual(sha(root/'ant_00000/initial.pt'),sha(f));self.assertLessEqual(b.queue_peak,2)
                for i in range(5):_=b[i]
                b.flush();audit_files(root,root,hashes,meta);self.assertTrue(torch.equal(next(b[0].parameters()),expected));self.assertTrue(torch.equal(next(b[1].parameters()),old))
            finally:go.set();b.close()
    def test_writer_failure_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);f=r/'f.pt';a=Brain(width=16,depth=2);atomic_save(f,{'config':a.config(),'state':a.state_dict()});h={'f.pt':sha(f)}
            def fail(*args):raise OSError('fixture write failure')
            b=BrainBank(r,r,f,lambda c:Brain(**c),a.config(),h,{},lambda:None,fail,atomic_json,async_write=True)
            b.register(1);b.commit(1,b[1]);self.assertRaises(OSError,b.flush);self.assertEqual(b.commits,0);self.assertNotIn('ant_00001/current.pt',h);self.assertRaises(OSError,b.close)
    def test_batched_registry_keeps_prior_operations_on_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            r=Registry(Path(d)/'x.db','ctx');r.enable_batching(8);r.event('one');r._begin();r._event('discard');r._rollback();r.event('two');self.assertEqual(r.head()['seq'],2);r.flush();self.assertEqual(r.transactions,1)
            with sqlite3.connect(r.path) as c:self.assertEqual([json.loads(x[0])['kind'] for x in c.execute('select event from chain order by seq')],['one','two'])
            r.close()
    def test_buffered_journal_replays_same_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=Journal(p/'a.jsonl');b=Journal(p/'b.jsonl',buffered=True)
            for j in range(1000):self.assertEqual(a.append(j//100,'test',id=j),b.append(j//100,'test',id=j))
            a.close();b.close();self.assertEqual((p/'a.jsonl').read_bytes(),(p/'b.jsonl').read_bytes());Journal.audit(p/'b.jsonl',b.tail);self.assertLess(b.flushes,10)
    def test_scheduler_bounded_fair(self):
        m=Metis.__new__(Metis);m.async_engine=True;m.bank=None;m.a=SimpleNamespace(metis_per_tick=2,metis_tick_seconds=5);m.w=SimpleNamespace(tick=32,ants={i:SimpleNamespace(id=i) for i in range(100)},event=lambda *a,**k:None);m.train_queue=OrderedDict((i,32) for i in range(100));m.count=Counter();m.r=__import__('numpy').random.default_rng(42);m.replay={i:[('action',None,1.,0)] for i in range(100)};m.train_tick_seconds=0.;m.max_train_tick_seconds=0.;m.max_online_per_tick=0;m.budget=lambda:True;served=[];m._step=lambda a,x:served.append(a.id) or True
        for i in range(50):m.w.tick=32+i;m.train_tick()
        self.assertEqual(served,list(range(100)));self.assertEqual(m.max_online_per_tick,2);self.assertFalse(m.train_queue)
    def test_cache_bounds(self):
        a,b=cache_plan(120,8*1024**3);self.assertGreaterEqual(a,100);self.assertGreaterEqual(b,100);a,b=cache_plan(120,2*1024**3);self.assertEqual((a,b),(16,32))
    def test_heartbeat_is_not_fabricated_frame(self):
        from acre_st040_athena import View
        v=View();v.phase('Treino',32,1,2);s=json.loads(v.status_bytes());self.assertEqual(s['tick'],32);self.assertIsNone(s['frame_age_seconds']);self.assertEqual(v.frame_bytes,b'null')
if __name__=='__main__':unittest.main()
