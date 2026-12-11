import collections as C,copy,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
import acre_st039_finance_r2 as fin
from r104_prometheus import unpack,decode_transport,BEGIN,END
from r93_episteme import decode
from r104_evolution import Evolution,audit_evolution

class EvolutionTests(unittest.TestCase):
    def test_free_analysis(self):
        raw='Unverified explanation. '*5000+'\n'+BEGIN+'\n'+json.dumps({'patch':{'short':.19},'hypothesis':'test'})+'\n'+END
        out,t=decode_transport(raw,fin.DEFAULT,1,'stop',decode)
        self.assertEqual(json.loads(out)['patch'],{'short':.19})
        self.assertEqual(t['raw'],raw);self.assertEqual(t['transport']['mode'],'delimited')
    def test_independent_objects(self):
        obj,mode,n=unpack('{"patch":{"short":0.1}}\n{"patch":{"put":0.4}}')
        self.assertEqual(n,2);self.assertEqual(mode,'legacy_sequence')
        self.assertEqual([x['patch'] for x in obj['artifacts']],[{'short':.1},{'put':.4}])
    def test_reject_duplicate_and_truncation(self):
        for raw in ['{"patch":{},"patch":{}}','{"patch":{"short":NaN}}',BEGIN+'\n{"patch":{}}']:
            _,t=decode_transport(raw,fin.DEFAULT,1,'stop',decode)
            self.assertEqual(t['transport']['mode'],'rejected');self.assertFalse(any(c.get('parsed') for c in t['components']))
        _,t=decode_transport('{"patch":{"short":0.1}}',fin.DEFAULT,1,'length',decode)
        self.assertEqual(t['transport']['mode'],'rejected')
    def test_real_prior_dossiers(self):
        e=Evolution(NS(a=NS(r104_prior=Path(__file__).with_name('r104_prior_projects.json'))))
        self.assertEqual(len(e.prior_queue),147)
        self.assertTrue(all('policy' in p['anchor'] for p in e.prior_queue))
        self.assertFalse(any('reserved' in p for p in e.prior_queue))
    def fixture(self):
        p={'id':1,'anchor':'A','goal':'drawdown','turns':120,'solution':None}
        s=NS(id=1,fin_project=p,pending=None)
        closes=[]
        l=NS(project_turn_limit=120,qualified=set(),close_project=lambda w,s,out:closes.append(out))
        w=NS(a=NS(mock_api=True,ticks=80),tick=25,finlab=l,episteme=None,event=lambda *x,**kw:None)
        e=Evolution(w)
        return e,s,closes
    def test_bounded_negative_and_deferred(self):
        e,s,closes=self.fixture()
        rows=[{'id':str(i),'signature':str(i),'state':'not_admissible_or_no_goal_gain'} for i in range(8)]
        e.eligible_candidates=lambda *a,**k:rows[:7]
        self.assertFalse(e.resolve(s));self.assertEqual(e.disposition(s,'inconclusive_timeout'),'deferred_insufficient_evidence')
        e.eligible_candidates=lambda *a,**k:rows
        s.pending=True;self.assertFalse(e.resolve(s))
        s.pending=None;self.assertTrue(e.resolve(s));self.assertEqual(closes,['no_qualified_solution_among_tested'])
    def test_promising_candidate_not_abandoned(self):
        e,s,closes=self.fixture()
        e.eligible_candidates=lambda *a,**k:[{'id':'B','signature':'B','state':'awaiting_stress','goal_delta':.1,'qualification':[]}]
        self.assertFalse(e.resolve(s));self.assertEqual(s.fin_project['solution'],'B')
        self.assertEqual(s.fin_project['stage'],'verify');self.assertFalse(closes)
    def test_selection_windows(self):
        ants={i:NS(id=i,turns_offered=0,skills=C.Counter(),skill_exposure=C.Counter(),specialty='generalist',pending=None,fin_project={}) for i in range(1,41)}
        w=NS(a=NS(mock_api=True,ticks=80,population=40,selection_min_turns=12),tick=0,ants=ants,episteme=NS(nursery=lambda i:False),r7=NS(book=NS(escrow=lambda i:0)),synergy=NS(by_helper={},by_owner={}),event=lambda *a,**kw:None)
        w.retire=lambda s,r:ants.pop(s.id);e=Evolution(w);e.select()
        for tick in (10,20,30,40,50):
            w.tick=tick
            for s in ants.values():
                s.turns_offered+=20;s.skill_exposure['create']+=20
                if s.id>10:s.skills['create']+=2
            e.select()
        self.assertTrue(all(not r['removed'] for r in e.records if r['era']==1))
        self.assertGreater(e.count['selection_deaths'],0);self.assertTrue(all(len(r['removed'])<=r['retirement_cap'] for r in e.records))
        self.assertGreaterEqual(len(ants),20)
    def test_actual_laboratory(self):
        from acre_st040_athena import Athena,parser,library
        import torch
        torch.set_num_threads(2)
        with tempfile.TemporaryDirectory() as td:
            a=parser().parse_args(['--r104','--episteme','--discovery','--agora-full','--agora-arm','E','--population','6','--max-population','6','--initial-credits','100','--credit-cap','200','--credit-grant','0','--ticks','6','--lab-slots','6','--backtests-per-tick','256','--synthetic','--market-days','30','--test-sets','1','--olympus-arm','candidate','--api-calls','0','--mock-api','--project-turns','3','--no-panel'])
            a.r104_prior=Path(__file__).with_name('r104_prior_projects.json');a.r104_prior_limit=2
            a.key='';w=Athena(a,42,'full',Path(td),library(a.library))
            try:
                for _ in range(4):w.step()
                from r104_prometheus import context,mock_r104
                s=w.ants[1];anchor=s.fin_active
                w.api_quota=lambda:(4,1000000,4)
                extra,meta=context(w,s,{'question':{'node':anchor,'project':s.fin_project}},'base')
                self.assertGreater(meta['rows'],0);self.assertIn('measured_development',extra)
                raw=mock_r104('', '',extra,5,131072)['raw']
                _,trace=decode_transport(raw,w.finlab.nodes[anchor]['policy'],1,'stop',decode)
                self.assertEqual(trace['transport']['mode'],'delimited');self.assertTrue(any(c.get('parsed') for c in trace['components']))
                w.close('interrupted')
                report=json.loads((Path(td)/'report.json').read_text())
                self.assertTrue(report['audit']['r104']['passed'])
                self.assertGreater(len(report['finance']['projects']),0)
                self.assertEqual(report['r104']['counts']['prior_projects_admitted'],2)
                self.assertTrue(all(p['outcome']!='inconclusive_timeout' for p in report['finance']['projects']))
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close()

if __name__=='__main__':unittest.main()
