import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import torch
import r106_chaos as c
from r106_telos import DIGEST
from test_r106 import fixture
class SophiaMarketFullWorldDiagnostic(unittest.TestCase):
    def test_actual_lab_integration(self):
        from acre_st040_athena import Athena,parser,library
        torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);bank=fixture(p/'bank.npz');model=c.Catalog(bank=bank,allow_fixture=True)
            a=parser().parse_args(['--market-lab','--r104','--r105','--r106','--r107','--episteme','--discovery','--agora-full','--agora-arm','E','--population','6','--max-population','6','--initial-credits','100','--credit-cap','200','--credit-grant','0','--ticks','12','--lab-slots','6','--backtests-per-tick','256','--synthetic','--market-days','30','--test-sets','1','--olympus-arm','candidate','--api-calls','0','--mock-api','--project-turns','3','--no-panel']);a.key='';a.r104_prior=c.ROOT/'r105_prior_projects.json';a.r104_prior_limit=8
            from metis_v2 import CortexQuant
            from metis_neural import sha
            from r109_metis_g3_runtime import load_verified,tensor_sha
            from r9_metis import R8Brain
            torch.manual_seed(42);base=CortexQuant();foundation=p/'fixture_r8.pt';torch.save({'version':'metis-v2-r8/1','epoch':1,'config':base.cfg,'state':base.state_dict(),'settings':{'seed':42}},foundation);del base
            a.metis_model=foundation;a.metis_g2_run=p;a.metis_steps=0;a.metis_birth_steps=0;a.metis_threads=2;a.meduza_model=c.ROOT/'olympus_weights/candidate/meduza.pt';a.hermes_model=c.ROOT/'olympus_weights/candidate/hermes.pt';a.meduza_steps=0
            heads,identity=load_verified(Path(__file__).resolve().parent);fixture_base=R8Brain(**torch.load(foundation,map_location='cpu',weights_only=True)['config']);fixture_base.load_state_dict(torch.load(foundation,map_location='cpu',weights_only=True)['state']);identity=dict(identity,body_tensor=tensor_sha(fixture_base),fixture=True);del fixture_base
            with patch('r106_chaos.Catalog',return_value=model),patch('r109_metis_curriculum.FOUNDATION_SHA256',sha(foundation)),patch('r109_metis_g3_runtime.load_verified',return_value=(heads,identity)):w=Athena(a,42,'full',p,library(a.library))
            try:
                for _ in range(8):w.step()
                self.assertGreater(w.logos.neural_catalog.used,0);self.assertTrue(any('neural_topic' in b for b in w.logos.branches));self.assertGreater(len(w.logos.docs),0)
                s=next(s for s in w.ants.values() if s.fin_project)
                self.assertIsNotNone(w.universal)
                # Actual selected math_bench route; forcing the path in this test only.
                w.universal.eligible=lambda s:True
                for i in range(36):w.workshop.mathematics(list(w.ants.values())[i%len(w.ants)])
                self.assertGreaterEqual(len(w.universal.rows),3);self.assertGreaterEqual(w.metis_g2.count['tool_executed'],3)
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
                # Exercise the voluntary existing symbolic action with a real candidate; never use reserve.
                def causal_choice(agent,choices,pri,context,project):
                    if 'symbolic' in choices and w.market_lab.can_audit(agent,w.finlab.local_remaining):return 'symbolic'
                    return orig_choose(agent,choices,pri,context,project)
                with patch.object(w,'choose',side_effect=causal_choice):
                    for _ in range(8):
                        if w.market_lab.count['causal']:break
                        w.step()
                self.assertGreater(w.market_lab.count['causal'],0)
                w.close('time_limit');r=json.loads((p/'report.json').read_text());self.assertTrue(r['audit']['market_lab']['passed']);self.assertTrue(r['audit']['metis_g2']['passed']);self.assertTrue(r['audit']['metis_g2']['cerberos']);self.assertGreater(r['metis_g2']['cerberos']['counts'].get('peer_receipts',0),0);self.assertGreater(r['metis_g2']['cerberos']['garden_fits'],0);self.assertGreater(r['metis_g2']['cerberos']['counts'].get('active_updates',0),0);self.assertTrue(r['audit']['metis_g2']['experimental']);self.assertFalse(r['metis_g2']['benchmark_gate']);self.assertGreater(r['metis_g2']['shadow_counts']['tools'],0);self.assertGreater(r['metis_g2']['counts']['tool_executed'],0);self.assertTrue(r['audit']['r107']['passed']);self.assertGreaterEqual(r['audit']['r107']['trials'],3);self.assertTrue(r['audit']['r106']['passed']);self.assertTrue(r['r106']['chaos']['fixture']);self.assertEqual(r['r106']['chaos']['pair_parameters_used'],0)
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close();w.logos.close()

if __name__=='__main__':unittest.main()
