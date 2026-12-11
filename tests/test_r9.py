import json, tempfile, unittest, random, types
from pathlib import Path
import torch
from athena_agora_r7 import Book,audit_book,ac,fund
from r9_plasticity import Replay,acceptable,Plasticity
from r9_metis import R8Brain
import meduza as m

class R9Tests(unittest.TestCase):
    def test_closed_economy_100(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'ledger.jsonl';b=Book(100,'E',p)
            for i in range(1,101):b.birth(i,True)
            self.assertEqual(b.initial,1333333);b.begin_minute(0)
            # Pressure on liquidity, high wallet index for JSON replay.
            for i in range(1,101):b.debit(i,9800)
            before=b.liquidity();b.accrue(12,1000);b.accrue(99,2000);b.begin_minute(1)
            self.assertGreater(b.liquidity(),before);self.assertGreater(b.circulated[99],0)
            self.assertTrue(all(b.balance(i)>=500 for i in b.live))
            b.lock([(99,100)]);b.settle(False);r=b.close_period(300,300)
            self.assertIn('idle_collected',r);self.assertGreater(sum(b.idle_paid.values()),0)
            b.birth(101,False);b.retire(33);b.begin_minute(2);b.check();b.close()
            out=audit_book(p);self.assertEqual(out['total_cents'],1333333);self.assertTrue(out['passed'])
    def test_replay_priority_and_retention(self):
        r=Replay();rows=m.data(946801,80,True)
        for i,x in enumerate(rows):r.add(x,i/100,'own' if i%2 else 'peer:5')
        n=len(r.rows);r.add(rows[0],9,'own');self.assertEqual(len(r.rows),n)
        tr,va=r.split();self.assertTrue(tr and va);self.assertFalse({m.digest(x[0]) for x in tr}&{m.digest(x[0]) for x in va});self.assertEqual(len(r.rows_for(42,12)),12)
        a={'optimal_utility_rate':.95,'mean_regret':.04};b={'optimal_utility_rate':.94,'mean_regret':.039}
        self.assertTrue(acceptable(a,b,a,b));self.assertFalse(acceptable(a,b,a,a));self.assertFalse(acceptable(a,{'optimal_utility_rate':.8,'mean_regret':.08},a,b))
    def test_r8_interface(self):
        t=R8Brain();self.assertEqual(t.parameters_count,9307239);x=torch.zeros(2,96)
        with torch.no_grad():a=t(x);b=t(torch.zeros(2,160));self.assertEqual(len(a),5);self.assertTrue(all(torch.equal(c,d) for c,d in zip(a,b)))
    def test_meduza_private_learning(self):
        # Separate synthetic diagnostic; not a claim of improved finance or inheritance.
        torch.manual_seed(81);torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);path=folder/'source.pt';model=m.Meduza();m.atomic_save(path,dict(config=m.config(),state=model.state_dict(),epoch=1));del model
            events=[];w=types.SimpleNamespace(folder=folder,a=types.SimpleNamespace(meduza_model=path,hermes_model=Path(__file__).parent/'weights/hermes.pt',meduza_steps=10,meduza_every=1,metis_storage_guard=False),seed=42,tick=1,event=lambda k,**kw:events.append((k,kw)),r7=types.SimpleNamespace(scene=lambda *a,**kw:None),ants={})
            p=Plasticity(w);a=types.SimpleNamespace(id=1,parents=[],gen=0);b=types.SimpleNamespace(id=2,parents=[],gen=0);p.birth(a,[]);p.birth(b,[]);w.ants={1:a,2:b}
            other=m.state_hash(p.models[2]);initial=m.state_hash(p.models[1]);rows=m.data(946802,80,True)
            for i,x in enumerate(rows):p.replay[1].add(x,1.,'own' if i%2 else 'peer:2')
            self.assertTrue(p.train_one(1));self.assertEqual(p.count['plasticity_attempts'],1);self.assertEqual(p.count['gradient_steps'],2);self.assertEqual(m.state_hash(p.models[2]),other)
            if not p.count['plasticity_accepted']:self.assertEqual(m.state_hash(p.models[1]),initial)
            p.bus.publish(1,[2],rows[0],m.choose(p.models[1],rows[0]),m.label(rows[0]));p.messages.write(m.canon(p.bus.log[-1])+'\n');p.receive(2);self.assertEqual(p.count['deliveries'],1)
            c=types.SimpleNamespace(id=3,parents=[1,2],gen=1);p.birth(c,[a,b]);self.assertEqual(p.count['inheritance_attempts'],1);self.assertEqual(len(p.genomes[3]['parent_snapshots']),2);p.checkpoint();self.assertTrue(p.audit()['passed'])
if __name__=='__main__':unittest.main()
