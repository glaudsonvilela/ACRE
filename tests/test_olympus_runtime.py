import copy,json,random,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
import torch
import acre_st039_finance_r2 as fin
import hermes,meduza
from acre_st040_athena import Athena,parser,library
from olympus_runtime import Creative,HASHES,PARAMS,verify_weights,load_daedalus,output_budget,supplemental_context
from r93_episteme import decode
from r10_discovery import Discovery

class OlympusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):torch.set_num_threads(2)

    def test_all_exact_weights_load(self):
        import daedalus16 as d
        for arm in HASHES:
            p=verify_weights(arm);h=hermes.load(p['hermes']);m,_=meduza.load(p['meduza']);net=load_daedalus(p['daedalus'])
            self.assertEqual(sum(x.numel() for x in h.parameters()),PARAMS['hermes'])
            self.assertEqual(m.count(),PARAMS['meduza'])
            self.assertEqual(net.count(),PARAMS['daedalus'])
            self.assertTrue(all(not x.requires_grad for x in net.parameters()))
            a=fin.BASELINES['hold_80_20'];b=fin.BASELINES['put_proxy'];metrics=fin.evaluate(a,[fin.scenario(123,'bear',30)])
            with torch.inference_mode():
                program=d.generate(net,d.context('drawdown','combine',a,b,metrics,[]),442)
            self.assertTrue(program)
            self.assertNotEqual(HASHES['candidate']['daedalus'],HASHES['baseline']['daedalus'])

    def test_output_and_long_response(self):
        self.assertEqual(output_budget('a'*4096,500000),131072)
        self.assertEqual(output_budget('a'*4096,10000),4880)
        self.assertEqual(output_budget('a'*4096,1000),0)
        raw=json.dumps({'hypothesis':'mock','patch':{'short':.19},'scientific_analysis':'unverified '*5000})
        out,t=decode(raw,fin.DEFAULT,1,expanded=True)
        self.assertTrue(t['components'][0]['parsed']);self.assertEqual(t['raw'],raw)
        self.assertEqual(t['components'][1]['status'],'unverified_analysis')
        self.assertEqual(json.loads(out)['patch'],{'short':.19})
        self.assertFalse(decode(raw,fin.DEFAULT,1)[1]['components'])
        self.assertEqual(decode(raw,fin.DEFAULT,1,'length',expanded=True)[1]['error'],'truncated')

    def test_real_lab_creative_hook(self):
        # Diagnostic only: no NEAT/METIS, no external API; actual R10 laboratory and DAEDALUS weights.
        with tempfile.TemporaryDirectory() as td:
            a=parser().parse_args(['--population','6','--max-population','6','--ticks','12','--lab-slots','6',
                '--backtests-per-tick','256','--market-days','30','--synthetic','--test-sets','1',
                '--exploration-prob','1','--olympus-arm','candidate','--daedalus-per-tick','4','--no-panel'])
            a.key='';w=Athena(a,42,'full',Path(td),library(a.library))
            try:
                s=w.ants[1];w.finlab._start_project(w,s)
                anchor=s.fin_project['anchor'];donor=next(i for i in sorted(s.fin_known) if i!=anchor)
                for tick in range(1,5):
                    w.tick=tick
                    for _ in range(4):
                        w.daedalus.propose(s,anchor,donor,'recombine')
                    if w.daedalus.count['new_measured']:break
                self.assertGreater(w.daedalus.count['programs_generated'],0)
                self.assertGreater(w.daedalus.count['new_measured'],0)
                self.assertTrue(any(n['origin']=='daedalus' and n.get('method_id') for n in w.finlab.nodes.values()))
                # Scope-filtered, measured-development context from actual lab.
                a.api_calls=4;a.token_budget=5000000
                w.api_quota=lambda:(4,1000000,5)
                extra,meta=supplemental_context(w,s,{'question':{'node':anchor}},'base')
                self.assertGreater(meta['rows'],0);self.assertIn('measured_development',extra)
                self.assertNotIn('reserved_outcomes',extra)
                self.assertEqual(meta['sha256'],__import__('hashlib').sha256(extra.split(') ',1)[1].encode()).hexdigest())
            finally:
                # No synthetic result is published as an Olympus campaign.
                w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close()

    def test_session_limit_opt_in(self):
        d=Discovery.__new__(Discovery);d.w=NS(a=NS(olympus_arm='candidate',api_calls=96))
        self.assertEqual(d.session_limit(),96);d.w.a.olympus_arm=None;self.assertEqual(d.session_limit(),3)
if __name__=='__main__':unittest.main()
