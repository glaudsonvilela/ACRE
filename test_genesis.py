import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
import genesis_r102 as g
import genesis_joint as j
import hermes as h
import meduza as m
import daedalus16 as d

class GenesisTests(unittest.TestCase):
    def test_splits(self):
        self.assertFalse(set(g.FAMILIES['train']) & set(g.FAMILIES['benchmark']))
        self.assertEqual(len(set(g.SEEDS.values())),3)
        self.assertEqual(g.snapshot(0,'train'),g.snapshot(0,'train'))
        for split in ('train','validation','benchmark'):
            a=g.hm_chunk(0,8,split)
            self.assertEqual(a['X'].shape,(8,4,h.DIM))
            self.assertTrue(np.isfinite(a['U']).all())
            self.assertTrue(np.all((a['A']<4)|(a['A']==m.STOP)))
    def test_exact_utility(self):
        a=g.hm_chunk(0,12,'benchmark')
        self.assertAlmostEqual(g.choice_metrics(a,a['U'].argmax(1))['mean_regret'],0.)
    def test_wire(self):
        r=g.audit_wire(20)
        self.assertEqual(r['roundtrip_exact'],20)
        self.assertEqual(r['distinct_packets'],20)
    def test_program(self):
        self.assertEqual(g.apply_generic([['substitute',2,15,0]],[0]*6,[8]*6),[0,0,15,0,0,0])
        with self.assertRaises(ValueError):g.apply_generic([['exec',0,0,0]],[0]*6,[8]*6)
        with self.assertRaises(ValueError):g.apply_generic([['substitute',0,16,0]],[0]*6,[8]*6)
    def test_generic_cases(self):
        for domain in g.DOMAINS[1:]:
            c=g.generic_case(7,'train',domain);r=g.generic_case(7,'benchmark',domain)
            self.assertNotEqual(c['seed'],r['seed'])
            self.assertNotEqual(c['family'],r['family'])
            q,key=g.generic_score(c,c['a'],'dev',True)
            self.assertTrue(np.isfinite(q));self.assertEqual(len(key),64)
            self.assertLessEqual(len(c['ctx'])+17,d.CTX)
    def test_joint_context(self):
        c=j.joint_case(1,'train');a=j.observed_context(c,m.STOP);hidden=copy.copy(c);hidden['truth']=(c['truth']+1)%6
        self.assertEqual(a['ctx'],j.observed_context(hidden,m.STOP)['ctx'])
        measurement={'x':c['xq'][0],'y':c['predictions'][0][c['truth']]/10}
        b=j.observed_context(c,0,measurement=measurement)
        self.assertNotEqual(a['ctx'],b['ctx'])
        with self.assertRaises(ValueError):j.observed_context(c,0)
    def test_bank_config_guard(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);g.specfile(p,{'a':1});g.specfile(p,{'a':1})
            with self.assertRaises(ValueError):g.specfile(p,{'a':2})
    def test_parameter_counts(self):
        self.assertEqual(sum(x.numel() for x in h.Net().parameters()),12290)
        self.assertEqual(m.Meduza().count(),2230336)
        self.assertEqual(d.Brain('16m').count(),15901696)

if __name__=='__main__':unittest.main()
