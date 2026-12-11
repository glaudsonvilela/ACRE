import json,math,random,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
import acre_st039_finance_r2 as fin
from r105_logos_chaos import distribution,mixture,gene,eligible_date,date_parts,normalize_record,Evolution105,LogosChaos,fixture
from r93_episteme import decode

class LogosChaosTests(unittest.TestCase):
    def test_stable_entropy(self):
        for scores in ([1e300,-1e300,0.],[1.,1.,1.],[0.],[-10.,-2.,10.]):
            for t in (.00001,.05,.22,1.,100.):
                p,h=distribution(scores,t)
                self.assertAlmostEqual(sum(p),1.,places=12);self.assertTrue(all(x>0 and math.isfinite(x) for x in p));self.assertTrue(0<=h<=1)
        self.assertAlmostEqual(distribution([2.,2.],1.)[1],1.)
        self.assertEqual(distribution([3.],1.)[1],0.)
    def test_nonfinite_not_hidden(self):
        for x in (float('nan'),float('inf'),float('-inf')):
            with self.assertRaises(ValueError):fin.clip(x,0.,1.)
            with self.assertRaises(ValueError):distribution([0.,x],1.)
            with self.assertRaises(ValueError):distribution([0.,1.],x)
        with self.assertRaises(ValueError):fin.clip(.5,1.,0.)
    def test_gene_not_uniform_temperature(self):
        masses=[]
        for g in (0.,.05,.25,.5,.75,.95,1.):
            p,h=mixture([1.,0.],[0.,1.],g);masses.append(p[1]);self.assertTrue(0<=h<=1);self.assertAlmostEqual(sum(p),1.)
        self.assertEqual(masses,sorted(masses));self.assertLess(masses[0],.1);self.assertGreater(masses[-1],.9)
    def test_inherited_gene(self):
        for i in range(100):
            self.assertTrue(.05<=gene([.05,.95],random.Random(i))<=.95)
            self.assertEqual(gene([.2,.8],random.Random(i)),gene([.2,.8],random.Random(i)))
    def test_temporal_gate(self):
        self.assertEqual(date_parts([2020]),'2020-12-31');self.assertIsNone(date_parts([2020,2,30]));self.assertFalse(eligible_date('2021-01-01'));self.assertFalse(eligible_date(None))
        row={'title':['Title'],'DOI':'10.0/one','issued':{'date-parts':[[2020]]},'abstract':'<jats:p>Evidence</jats:p>'}
        self.assertEqual(normalize_record('crossref',row)['abstract_excerpt'],'Evidence')
        row['published-online']={'date-parts':[[2021,1,1]]};self.assertIsNone(normalize_record('crossref',row))
        a={'id':'https://openalex.org/W1','title':'test','publication_date':'2020-01-01','abstract_inverted_index':{'two':[1],'one':[0]}}
        self.assertEqual(normalize_record('openalex',a)['abstract_excerpt'],'one two');a['is_retracted']=True;self.assertIsNone(normalize_record('openalex',a))
    def test_preserve_hypotheses_and_scope(self):
        with tempfile.TemporaryDirectory() as td:
            w=NS(a=NS(mock_api=True),folder=Path(td),tick=0,finlab=NS(scope_for=lambda s:'local',shared=False));l=LogosChaos(w);s=NS(id=1)
            try:
                raw='An unexpected connection: use hysteresis from control theory.'
                converted,t=l.decode(s,raw,fin.DEFAULT,1,'stop',decode);t['project_id']=1;l.archive(s,t)
                self.assertFalse(any(c.get('parsed') for c in t['components']));self.assertTrue(l.ideas);self.assertTrue(all(x['status']=='unverified_hypothesis' for x in l.ideas.values()))
                n=len(l.ideas);l.archive(s,t);self.assertEqual(len(l.ideas),n)
                _,t2=l.decode(s,'{"patch":{"short":0.2}}',fin.DEFAULT,2,'length',decode);self.assertFalse(any(c.get('parsed') for c in t2['components']))
                l.instruments['X']={'scope':'other','author':1,'template':{'field':'put'}}
                obj={'artifacts':[{'kind':'instrument_ref','id':'X','arguments':{}}]};self.assertEqual(l.expand(obj,s),obj)
            finally:l.close()
    def test_selection_no_death(self):
        events=[];w=NS(a=NS(mock_api=True,ticks=100,r104_prior=None),tick=0,ants={i:NS(id=i) for i in range(100)},event=lambda *a,**kw:events.append(kw))
        e=Evolution105(w)
        for i in range(101):w.tick=i;e.select()
        self.assertEqual(len(w.ants),100);self.assertEqual([x['era'] for x in events],[2,3,4]);self.assertEqual(e.count['selection_deaths'],0)
    def test_actual_laboratory(self):
        from acre_st040_athena import Athena,parser,library
        import torch
        torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            a=parser().parse_args(['--r104','--r105','--episteme','--discovery','--agora-full','--agora-arm','E','--population','6','--max-population','6','--initial-credits','100','--credit-cap','200','--credit-grant','0','--ticks','12','--lab-slots','6','--backtests-per-tick','256','--synthetic','--market-days','30','--test-sets','1','--olympus-arm','candidate','--api-calls','0','--mock-api','--project-turns','3','--no-panel'])
            a.key='';a.r104_prior=Path(__file__).with_name('r105_prior_projects.json');a.r104_prior_limit=8
            w=Athena(a,42,'full',Path(td),library(a.library))
            try:
                for _ in range(8):w.step()
                self.assertGreater(len(w.logos.branches),0);self.assertGreater(len(w.logos.docs),0)
                s=next(s for s in w.ants.values() if s.fin_project);req={'id':s.id,'ref':77,'question':{'node':s.fin_project['anchor'],'project':s.fin_project}}
                _,t=w.episteme.interpret(req,'A speculative connection to nonlinear feedback with uncertain evidence.','stop')
                self.assertTrue(w.logos.ideas);self.assertIn('unverified_ideas',w.logos.context(s,req))
                w.close('interrupted');report=json.loads((Path(td)/'report.json').read_text());self.assertTrue(report['audit']['r105']['passed']);self.assertEqual(report['r105']['counts'].get('network_attempts',0),0)
                self.assertEqual(report['r104']['counts'].get('selection_deaths',0),0)
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close();w.logos.close()
if __name__=='__main__':unittest.main()
