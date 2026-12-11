import unittest,json
import acre_st039_finance_r2 as fin
from r93_episteme import decode,MISSION,Episteme

class EpistemeTests(unittest.TestCase):
    def setUp(self):self.anchor=fin.normalize(fin.BASELINES['hold_80_20'])
    def test_legacy_identity(self):
        raw=json.dumps({'hypothesis':'Teste','patch':{'short':.25}});out,trace=decode(raw,self.anchor,1);self.assertEqual(raw,out);self.assertTrue(trace['components'][0]['parsed'])
    def test_split_artifacts(self):
        raw=json.dumps({'artifacts':[{'kind':'concept','text':'conceito desconhecido'},{'kind':'formula','field':'short','expression':.2},{'kind':'challenge','challenge':{'kind':'gap','shock':1.3,'cost':2}}]});out,t=decode(raw,self.anchor,2);self.assertEqual(t['raw'],raw);self.assertEqual(len(t['components']),3);self.assertEqual(t['components'][0]['status'],'pending_interpretation');self.assertTrue(t['components'][1]['primary']);self.assertTrue(t['components'][2]['parsed']);self.assertFalse(t['components'][2]['primary']);self.assertEqual(json.loads(out)['patch'],{'short':.2})
    def test_malformed_does_not_salvage(self):
        raw='{"artifacts":[{"kind":"policy","patch":{"short":0.2}}';out,t=decode(raw,self.anchor,3);self.assertEqual(out,raw);self.assertFalse(t['components']);self.assertTrue(t['error'])
    def test_truncated_refused(self):
        raw=json.dumps({'patch':{'short':.2}});out,t=decode(raw,self.anchor,4,'length');self.assertFalse(t['components']);self.assertEqual(t['error'],'truncated')
    def test_unsafe_expression_rejected(self):
        raw=json.dumps({'artifacts':[{'kind':'formula','field':'short','expression':'__import__("os")'}]});_,t=decode(raw,self.anchor,5);self.assertIsNone(t['components'][0]['parsed'])
    def test_duplicate_key_rejected(self):
        _,t=decode('{"patch":{"short":0.1},"patch":{"short":0.2}}',self.anchor,6);self.assertFalse(t['components'])
    def test_nursery_and_age(self):
        from types import SimpleNamespace as N
        w=N(ants={},tick=20,a=N(poverty_floor=.1,poverty_grace=12,max_population=50,birth_spacing=8),r7=N(book=N(minute=1,escrow=lambda i:0)))
        for i in range(1,7):w.ants[i]=N(id=i,credits=100,career_limit=1,turns_offered=999,pending=None)
        w.retire=lambda *x:self.fail('non-poverty retirement')
        e=Episteme(w);e.evolve();self.assertEqual(len(w.ants),6)
    def test_poverty_requires_grace_and_recovery(self):
        from types import SimpleNamespace as N
        w=N(ants={1:N(id=1,credits=0,pending=None)},tick=1,a=N(poverty_floor=.1,poverty_grace=12,max_population=50,birth_spacing=99),r7=N(book=N(minute=0,escrow=lambda i:0)))
        retired=[];w.retire=lambda s,reason:(retired.append(reason),w.ants.pop(s.id));e=Episteme(w);e.evolve();w.tick=14;e.evolve();self.assertFalse(retired);w.r7.book.minute=1;e.evolve();self.assertEqual(retired,['insufficient_energy_persistent'])
