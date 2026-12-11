import unittest, math, copy, random, tempfile, json
from pathlib import Path
import numpy as np
import torch
import r109_cerberos as c
import r109_metis_g3_runtime as g
import r109_metis_g2_runtime as l

def examples(n,author,guard=False,hold=False,y=.8,source='sophia'):
    out=[];j=0
    while len(out)<n:
        h=l.keyhash('fixture',author,guard,hold,j);j+=1
        if c.held(h)!=hold or (not hold and c.replay_guard(h)!=guard):continue
        p=[['cross',1,2,0]];r={'context':h,'program':p,'key':l.keyhash(h,p),'h':[.1]*128,'sig':[0.]*12,'expert':[0.,0.,0.],'probe':[y,y],'reference':'linear_mse','metrics':[{'mse':1-y,'linear_mse':1.} for _ in range(2)],'y':y,'author':author,'tick':j,'source':source,'split':'development','scope':'global'};r['digest']=l.keyhash(r);c.validate_row(r);out.append(r)
    return out

class CerberosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):torch.set_num_threads(2)
    def test_verified_checkpoints(self):
        m,identity=g.load_verified(Path(__file__).resolve().parent)
        self.assertFalse(identity['benchmark_gate']);self.assertEqual(len(m.history),7);self.assertEqual(len(m.ensemble),3);self.assertEqual(g.tensor_sha(m.q),identity['q_tensor'])
    def test_route_adapts_no_expert_erased(self):
        data=examples(12,1)
        for r in data:r['expert']=[.8,-.8,-.8]
        w=c.route(data,np.zeros(12),'not-source');self.assertGreater(w[0],c.PRIOR[0]);self.assertTrue((w>0).all());self.assertAlmostEqual(float(w.sum()),1.);self.assertTrue(np.allclose(c.route([],np.zeros(12),'new'),c.PRIOR))
        data=[data[0]];self.assertTrue(np.allclose(c.route(data,np.zeros(12),data[0]['context']),c.PRIOR))
    def test_social_training_and_matched_controls(self):
        a=c.Learner()
        for r in examples(10,1)+examples(4,1,True):c.insert(a.own,r)
        for r in examples(10,2)+examples(4,2,True):c.insert(a.peer,r)
        before=c.state(a.social);s=a.update_social();self.assertIsNotNone(s);self.assertTrue(s['accepted']);self.assertNotEqual(before,c.state(a.social));self.assertIsNone(a.update_social())
        paired=a.update();self.assertIsNotNone(paired);self.assertEqual(len(paired['train_a']),len(paired['train_c']));self.assertEqual(paired['steps_each'],3);self.assertTrue(paired['peer_rows']>0);self.assertIsNone(a.update())
        self.assertTrue(set(paired['train_a'])<=set(a.own));self.assertTrue(set(paired['train_c'])&set(a.peer));self.assertFalse(set(paired['train_c'])&set(paired['guard']))
    def test_peer_only_update_and_heldout_exclusion(self):
        a=c.Learner()
        for r in examples(10,2)+examples(4,2,True)+examples(5,2,hold=True):c.insert(a.peer,r)
        self.assertIsNone(a.update());s=a.update_social();self.assertIsNotNone(s);self.assertTrue(s['accepted']);self.assertTrue(all(not c.held(a.peer[k]['context']) for k in s['train']+s['guard']))
        self.assertEqual(sum(x.numel() for x in a.social.parameters()),c.SOCIAL_PARAMS)
    def test_paired_memory_isolation(self):
        a=c.Learner();h=torch.zeros(128);e=np.zeros(3);sig=np.zeros(12);ctx=l.keyhash('fresh');x=a.predict(h,e,sig,ctx)
        for r in examples(4,2):c.insert(a.peer,r)
        y=a.predict(h,e,sig,ctx);self.assertEqual(x['A'],y['A']);self.assertEqual(x['C'],y['C']);self.assertGreater(y['B'],y['A']);self.assertGreater(y['D'],y['C'])
    def test_replay_bound_and_negative_examples(self):
        bank={}
        for r in examples(20,1)+examples(2,2,y=-.8,source='hephaestus'):c.insert(bank,r,8)
        self.assertEqual(len(bank),8);self.assertTrue(any(r['y']<0 for r in bank.values()));self.assertFalse(c.insert(bank,next(iter(bank.values())),8))
    def test_tamper_rejected(self):
        r=examples(1,1)[0];r['probe'][0]=.2
        with self.assertRaises(ValueError):c.validate_row(r)
        r=examples(1,1)[0];r['split']='reserved';r['digest']=l.keyhash({k:v for k,v in r.items() if k!='digest'})
        with self.assertRaises(ValueError):c.validate_row(r)
    def test_two_parent_distillation(self):
        child=c.Learner();parents=[c.Residual(),c.Residual()];before=[c.state(x) for x in parents]
        for r in examples(10,1)+examples(4,1,True):c.insert(child.own,r)
        for r in examples(10,2)+examples(4,2,True):c.insert(child.peer,r)
        rec=child.update_social(parents);self.assertEqual(rec['teachers'],2);self.assertEqual(len(rec['parent_mae']),2);self.assertEqual(before,[c.state(x) for x in parents])
    def test_all_negative_exploration_preserved(self):
        p=g.g.exploration_distribution([-1.,-.4,-.2],[.3,.4,.1],np.eye(3,12),[True]*3);self.assertTrue((p>0).all());self.assertAlmostEqual(float(p.sum()),1.)

if __name__=='__main__':unittest.main()
