import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import torch
import r106_chaos as c
from r106_telos import DIGEST
from test_r106 import fixture
class R107FullWorldTests(unittest.TestCase):
    def test_actual_lab_integration(self):
        from acre_st040_athena import Athena,parser,library
        torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);bank=fixture(p/'bank.npz');model=c.Catalog(bank=bank,allow_fixture=True)
            a=parser().parse_args(['--r104','--r105','--r106','--r107','--episteme','--discovery','--agora-full','--agora-arm','E','--population','6','--max-population','6','--initial-credits','100','--credit-cap','200','--credit-grant','0','--ticks','12','--lab-slots','6','--backtests-per-tick','256','--synthetic','--market-days','30','--test-sets','1','--olympus-arm','candidate','--api-calls','0','--mock-api','--project-turns','3','--no-panel']);a.key='';a.r104_prior=c.ROOT/'r105_prior_projects.json';a.r104_prior_limit=8
            with patch('r106_chaos.Catalog',return_value=model):w=Athena(a,42,'full',p,library(a.library))
            try:
                for _ in range(8):w.step()
                self.assertGreater(w.logos.neural_catalog.used,0);self.assertTrue(any('neural_topic' in b for b in w.logos.branches));self.assertGreater(len(w.logos.docs),0)
                s=next(s for s in w.ants.values() if s.fin_project)
                self.assertIsNotNone(w.universal)
                # Actual selected math_bench route; forcing the path in this test only.
                w.universal.eligible=lambda s:True
                for _ in range(3):w.workshop.mathematics(s)
                self.assertGreaterEqual(len(w.universal.rows),3)
                # A real laboratory insertion and registry/codec integration, forced only in this diagnostic.
                from r108_logistikos import finance_bridge
                w.a.exploration_prob=1.
                before=w.finlab.seq;orig_choose=w.choose;orig_fin=w.workshop.finance
                def choose(agent,choices,pri,context,project):
                    return 'instrument' if 'instrument' in choices else orig_choose(agent,choices,pri,context,project)
                def force(agent):
                    result=finance_bridge(w,agent)
                    return result if result is not None else orig_fin(agent)
                with patch.object(w,'choose',side_effect=choose),patch.object(w.workshop,'finance',side_effect=force),patch.object(w.episteme,'consume',return_value=None):
                    for _ in range(3):
                        w.step()
                        if w.finlab.count['logistikos_bridge_measured']:break
                s=next(s for s in w.ants.values() if s.fin_project)
                self.assertGreater(w.finlab.count['logistikos_bridge_composed'],0)
                self.assertGreater(w.finlab.seq,before);self.assertGreater(w.finlab.count['logistikos_bridge_measured'],0)
                self.assertTrue(any(n['origin']=='logistikos_transfer' for n in w.finlab.nodes.values()))
                self.assertEqual(s.fin_project['telos']['contract_sha256'],DIGEST)
                self.assertTrue(any(x[0]=='telos_contract' for x in w.finlab.genius_fact_index.values()))
                q={'question':'Test a superior protective mechanism','node':s.fin_project['anchor'],'lens':s.fin_project['goal'],'page':next(iter(w.finlab.pages)),'diagnostics':{},'project':s.fin_project}
                req={'id':s.id,'ref':9999,'level':3,'question':q}
                prompt=w.oracle_prompt(req);self.assertIn('TELOS SCIENTIFIC CONTRACT',prompt);self.assertIn(DIGEST,prompt);self.assertEqual(req['telos_sha256'],DIGEST);self.assertIn('neural_retrieval_hints',prompt)
                w.close('interrupted');r=json.loads((p/'report.json').read_text());self.assertTrue(r['audit']['r107']['passed']);self.assertGreaterEqual(r['audit']['r107']['trials'],3);self.assertTrue(r['audit']['r106']['passed']);self.assertTrue(r['r106']['chaos']['fixture']);self.assertEqual(r['r106']['chaos']['pair_parameters_used'],0)
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close();w.logos.close()

if __name__=='__main__':unittest.main()
