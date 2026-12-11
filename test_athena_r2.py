import unittest,json,time,tempfile
from pathlib import Path
import athena_gateway as g
import acre_st039_finance_r2 as fin
from acre_st040_athena import Athena,parser,validate,library

class GatewayTests(unittest.TestCase):
    def setUp(self): self.anchor=fin.BASELINES['hold_80_20']
    def test_text_conversion(self):
        raw='{"hypothesis":"teste","patch":{"short":"if(gt(drawdown,0.15),0.3,0)"},"claims":[{"metric":"quality","op":"gt","value":0}]}'
        p,m=g.response(raw,self.anchor,'test');self.assertEqual(m['status'],'accepted');self.assertEqual(p['policy']['short'],['if',['gt','drawdown',.15],.3,0]);self.assertEqual(m['converted_fields'],['short']);self.assertGreater(m['wire_bytes'],0);self.assertEqual(p['claims'][0]['op'],'gt')
    def test_strict_operators(self):
        self.assertFalse(g.compare(1,'lt',1));self.assertFalse(g.compare(1,'gt',1));self.assertTrue(g.compare(1,'le',1));self.assertTrue(g.compare(1,'ge',1))
    def test_request_round_trip(self):
        b={'question':'abc','anchor_policy':self.anchor};x,m=g.request(b);self.assertEqual(x,b);self.assertEqual(m['canonical_sha256'],fin.digest(b))
    def test_unsafe_malformed_truncated(self):
        for raw in ('{"patch":{"short":"__import__(x)"}}','{"patch":{"short":0.3,"short":0.4}}','{"patch":{"short":NaN}}','{"patch":{"short":"if(gt(drawdown,0.15),0.3)"}}','{"patch":{"short":0.2}', '{"patch":{"unknown":0.2}}'):
            p,m=g.response(raw,self.anchor,'test');self.assertIsNone(p,raw);self.assertEqual(m['status'],'rejected')
        p,m=g.response('{"patch":{"short":0.2}}',self.anchor,'test','length');self.assertIsNone(p);self.assertIn('TRUNCATED_PROVIDER_RESPONSE',m['errors'])
    def test_partial(self):
        p,m=g.response('{"patch":{"short":"invalid(x)"},"challenge":{"kind":"gap","shock":1.5,"cost":2}}',self.anchor,'test');self.assertEqual(m['status'],'partial');self.assertIsNone(p['policy']);self.assertEqual(p['challenge']['kind'],'gap')

class ReviewTests(unittest.TestCase):
    def world(self,folder,extra=(),mode='full',provider=None):
        a=parser().parse_args(['--population','12','--max-population','20','--ticks','24','--lab-slots','20','--backtests-per-tick','128','--market-days','60','--test-sets','1','--synthetic','--no-panel',*extra]);validate(a);a.key='';return Athena(a,42,mode,Path(folder),library(a.library),provider=provider)
    def test_actual_review_pairs_and_pending(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d)
            for _ in range(24):w.step()
            r,_=w.close('complete');f=r['finance'];cs=f['peer_review_cases'];self.assertGreater(len(cs),0);self.assertGreater(f['peer_review']['pairs_closed'],0);self.assertTrue(r['audit']['peer_review']['valid']);self.assertEqual(sum(len(c['reviews'])*4 for c in cs),f['peer_review']['simulations'])
            for c in cs:
                ids=[v['reviewer'] for v in c['reviews']];self.assertEqual(len(ids),len(set(ids)));self.assertNotIn(c['author'],ids);self.assertNotIn(c['submitter'],ids)
                if len(ids)<2:self.assertFalse(c['rewards']);self.assertEqual(c['status'],'pending')
                if c['status']=='fully_evaluated':self.assertTrue(c['promotion_node']);self.assertEqual([v['verdict'] for v in c['reviews']],['support','support'])
    def test_no_merit_no_award(self):
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,mode='no_merit')
            for _ in range(24):w.step()
            r,_=w.close('complete');self.assertGreater(r['finance']['peer_review']['pairs_closed'],0);self.assertEqual(r['review_credits']['pool_remaining'],r['review_credits']['pool_initial']);self.assertTrue(r['audit']['peer_review']['valid'])
    def test_mock_text_through_gateway(self):
        def provider(*_):return {'raw':'{"patch":{"short":"if(gt(drawdown,0.15),0.3,0)"},"claims":[{"metric":"quality","op":"lt","value":1}]}','tokens':20,'finish_reason':'stop'}
        with tempfile.TemporaryDirectory() as d:
            w=self.world(d,['--api-calls','2','--mock-api','--rpm','100'],provider=provider);s=w.ants[1];w.finlab._start_project(w,s);s.fin_pages.add(3);w.finlab.formulate(w,s);self.assertTrue(w.request_oracle(s))
            for _ in range(5):w.step();time.sleep(.01)
            r,_=w.close('complete');self.assertGreaterEqual(r['finance']['stats']['gateway_converted_fields'],1);self.assertGreaterEqual(r['api']['valid'],1);self.assertTrue(r['api']['records'][0]['fixture'])

if __name__=='__main__':unittest.main(verbosity=2)
