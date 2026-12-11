"""Offline tests: actual trained head; fixture embeddings ONLY in isolated test."""
import json,math,random,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np,torch
import r106_chaos as c
from r106_telos import CONTRACT,DIGEST,brief

def fixture(path):
    m,t,names=c.load_config();meta={k:m[k] for k in ('candidate_sha256','topic_map_sha256','base_revision','adapter_revision','artifact_sha256')};meta.update(fixture=True,goal_keys=list(c.GOALS),goal_texts=list(c.GOALS.values()),topic_names=names)
    rng=np.random.default_rng(42);e=c.normalize(rng.normal(size=(len(c.GOALS)+len(names),768)));np.savez_compressed(path,embeddings=e,metadata=np.asarray(json.dumps(meta)));return path

class R106Tests(unittest.TestCase):
    def test_head_exact(self):
        a,b=c.load_head();state={**{'project.'+k:v for k,v in a.state_dict().items()},**{'topic.'+k:v for k,v in b.state_dict().items()}}
        with np.load(c.ROOT/'r106_candidate.npz',allow_pickle=False) as f:
            for k,v in state.items():self.assertTrue(np.array_equal(v.numpy(),f[k]))
        self.assertEqual(sum(x.numel() for x in state.values()),251823);self.assertFalse(any(k.startswith('pair.') for k in state));self.assertFalse(any(p.requires_grad for p in list(a.parameters())+list(b.parameters())))
    def test_flat_ties_not_fake_order(self):
        p,m=c.calibrated(([1]*100,[0]*100),.5);self.assertTrue(np.allclose(p,.01));self.assertAlmostEqual(m['entropy'],1.);self.assertEqual(m['component_tv'],0.)
    def test_gene_moves_mass(self):
        a=np.linspace(0,1,879);b=-a
        probs=[c.calibrated((a,b),g)[0][:24].sum() for g in (0.,.25,.5,.75,1.)]
        self.assertEqual(probs,sorted(probs));self.assertLess(probs[0],.01);self.assertGreater(probs[-1],.95)
        p,m=c.calibrated((a,b),.5);self.assertLess(m['effective_support'],100);self.assertAlmostEqual(float(p.sum()),1.)
    def test_numeric_edges(self):
        for v in (float('nan'),float('inf'),-float('inf')):
            with self.assertRaises(ValueError):c.calibrated(([v,1],[0,1]),.2)
            with self.assertRaises(ValueError):c.calibrated(([0,1],[0,1]),v)
        p,m=c.calibrated(([1],[2]),1.);self.assertEqual(m['entropy'],0);self.assertEqual(float(p[0]),1)
        p,m=c.calibrated(([-1e300,1e300],[1e300,-1e300]),.5);self.assertAlmostEqual(float(p.sum()),1.)
    def test_fixture_gate(self):
        with tempfile.TemporaryDirectory() as td:
            p=fixture(Path(td)/'bank.npz')
            with self.assertRaisesRegex(ValueError,'diagnostic bank'):c.Catalog(bank=p)
            x=c.Catalog(bank=p,allow_fixture=True);a=x.select('drawdown',.1,random.Random(42));b=x.select('return',.9,random.Random(43),[a['topic_name']]);self.assertNotEqual(a['topic_name'],b['topic_name']);self.assertEqual(x.summary()['selections'],2);self.assertEqual(x.summary()['pair_parameters_used'],0)
    def test_telos_brief_no_reserved(self):
        from types import SimpleNamespace as NS
        l=NS(nodes={'S1':{'train':{'return_mean':.1,'liquidations':0},'reserved':{'SECRET':1}}},baselines={'put_proxy':'S1'})
        x=brief(l,{'goal':'drawdown','anchor':'S1'});self.assertNotIn('SECRET',json.dumps(x));self.assertEqual(x['contract_sha256'],DIGEST);self.assertEqual(x['references']['put_proxy']['development']['return_mean'],.1)
    def test_actual_lab_integration(self):
        from acre_st040_athena import Athena,parser,library
        torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);bank=fixture(p/'bank.npz');model=c.Catalog(bank=bank,allow_fixture=True)
            a=parser().parse_args(['--r104','--r105','--r106','--episteme','--discovery','--agora-full','--agora-arm','E','--population','6','--max-population','6','--initial-credits','100','--credit-cap','200','--credit-grant','0','--ticks','12','--lab-slots','6','--backtests-per-tick','256','--synthetic','--market-days','30','--test-sets','1','--olympus-arm','candidate','--api-calls','0','--mock-api','--project-turns','3','--no-panel']);a.key='';a.r104_prior=c.ROOT/'r105_prior_projects.json';a.r104_prior_limit=8
            with patch('r106_chaos.Catalog',return_value=model):w=Athena(a,42,'full',p,library(a.library))
            try:
                for _ in range(8):w.step()
                self.assertGreater(w.logos.neural_catalog.used,0);self.assertTrue(any('neural_topic' in b for b in w.logos.branches));self.assertGreater(len(w.logos.docs),0)
                s=next(s for s in w.ants.values() if s.fin_project);self.assertEqual(s.fin_project['telos']['contract_sha256'],DIGEST)
                self.assertTrue(any(x[0]=='telos_contract' for x in w.finlab.genius_fact_index.values()))
                q={'question':'Test a superior protective mechanism','node':s.fin_project['anchor'],'lens':s.fin_project['goal'],'page':next(iter(w.finlab.pages)),'diagnostics':{},'project':s.fin_project}
                req={'id':s.id,'ref':9999,'level':3,'question':q}
                prompt=w.oracle_prompt(req);self.assertIn('TELOS SCIENTIFIC CONTRACT',prompt);self.assertIn(DIGEST,prompt);self.assertEqual(req['telos_sha256'],DIGEST);self.assertIn('neural_retrieval_hints',prompt)
                w.close('interrupted');r=json.loads((p/'report.json').read_text());self.assertTrue(r['audit']['r106']['passed']);self.assertTrue(r['r106']['chaos']['fixture']);self.assertEqual(r['r106']['chaos']['pair_parameters_used'],0)
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close();w.logos.close()
if __name__=='__main__':unittest.main()
