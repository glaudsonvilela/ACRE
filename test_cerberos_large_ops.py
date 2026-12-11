import copy, json, tempfile, unittest, random
from collections import Counter
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import numpy as np
import torch
import r109_cerberos as c
from cerberos_ops import contribution_payload, cache_bounds, cleanup_error, resources, durable_json
from athena_core import Journal
from acre_st039_oracle import Registry
from athena_agora_r7 import AgoraFull
from test_cerberos import examples

class LargeOps(unittest.TestCase):
    def test_large_count_zero_init_and_hidden_updates(self):
        torch.set_num_threads(2);m=c.Residual();self.assertEqual(sum(p.numel() for p in m.parameters()),63985)
        self.assertTrue(torch.equal(m(torch.ones(2,128)),torch.zeros(2)))
        rows=examples(10,1);t=c.train_trial(m,rows)
        self.assertFalse(torch.equal(m.layers[0].weight,t.layers[0].weight))
        self.assertFalse(torch.equal(m.layers[-1].weight,t.layers[-1].weight));self.assertTrue(torch.equal(m(torch.ones(2,128)),torch.zeros(2)))
    def test_exact_content_addressed_roundtrip_and_tamper(self):
        m=c.train_trial(c.Residual(),examples(10,1));x=torch.randn(13,128)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);ref=c.state(m,p);self.assertEqual(c.state(m,p),ref);self.assertEqual(len(list(p.glob('*.bin'))),1)
            self.assertTrue(torch.equal(c.restore_state(ref,p)(x),m(x)))
            f=p/(ref['sha256']+'.bin');self.assertEqual(f.stat().st_size,63985*4);raw=bytearray(f.read_bytes());raw[1]^=1;f.write_bytes(raw)
            with self.assertRaises(ValueError):c.restore_state(ref,p)
    def test_linear_shadow_and_large_paired_control(self):
        l=c.Learner()
        for r in examples(10,1)+examples(4,1,True):c.insert(l.own,r)
        for r in examples(10,2)+examples(4,2,True):c.insert(l.peer,r)
        rec=l.update_social();self.assertIn('linear129',rec);self.assertTrue(rec['accepted']);self.assertEqual(c.state(l.linear129)['parameters'],129)
        paired=l.update();self.assertEqual(len(paired['train_a']),len(paired['train_c']));self.assertEqual(c.state(l.a)['parameters'],63985);self.assertEqual(c.state(l.c)['parameters'],63985)
    def test_vectorized_nearest_equivalence(self):
        rng=np.random.default_rng(42);rows=[{'sig':rng.normal(size=12).tolist(),'key':str(i),'context':'same' if i%11==0 else 'other'} for i in range(512)]
        for sig in rng.normal(size=(20,12)):
            old=sorted([r for r in rows if r['context']!='same'],key=lambda r:(float(np.linalg.norm(np.asarray(r['sig'])-sig)),r['key']))[:12]
            self.assertEqual(c.closest(rows,sig,'same'),old)
    def test_no_temporal_scarcity_or_pacing(self):
        a=NS(mock_api=False,minutes=75,evaluation_reserve=.2,rpm=4);ag=object.__new__(AgoraFull);ag.w=NS(a=a);ag.closing=False
        for sec in (0,1799,1800,2399,2400,2699,2700,3539,3540,3599):self.assertEqual(ag.cap(sec),4)
        self.assertEqual(ag.cap(3600),0);ag.closing=True;self.assertEqual(ag.cap(0),0)
        from acre_st040_athena import Athena,parser
        args=parser().parse_args(['--no-api-pacing','--api-calls','96','--token-budget','5000000','--minutes','75']);w=NS(a=args,tick=0,api_started_at=__import__('time').monotonic())
        self.assertEqual(Athena.api_quota(w),(96,5000000,5))
    def test_event_envelopes_and_repeated_close(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);r=Registry(p/'db.sqlite','global_context');j=Journal(p/'journal.jsonl')
            r.event('outer',kind='inner',context='payload_context',scope='global');j.append(12,'outer',tick=7,event='inner',kind='inner')
            row=json.loads(r.db.execute('SELECT event FROM chain').fetchone()[0]);self.assertEqual(row['kind'],'outer');self.assertEqual(row['context'],'global_context');self.assertEqual(row['payload_reserved'],{'kind':'inner','context':'payload_context'})
            jr=json.loads((p/'journal.jsonl').read_text());self.assertEqual(jr['tick'],12);self.assertEqual(jr['payload']['tick'],7)
            r.close();r.close();j.close();j.close()
    def test_exact_retro_route_and_idempotency(self):
        from acre_st040_athena import Lab
        import acre_st039_finance_r2 as f
        p=f.BASELINES['put_proxy'];q=dict(p,put=.55)
        nodes={'a':{'author':1,'origin':'baseline','policy':p,'train':{'signature':'a'},'parents':[],'semantic_hash':'a'},'b':{'author':2,'origin':'invention','policy':q,'train':{'signature':'b'},'parents':['a'],'semantic_hash':'b'},'c':{'author':3,'origin':'synergy','policy':q,'train':{'signature':'c'},'parents':['a','b'],'semantic_hash':'c'}}
        s=NS(id=3,fin_project={'solution':'c','anchor':'a','goal':'return','evidence':0,'experiments':0,'evidence_refs':[],'negative_tests':0})
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);reg=Registry(root/'reg.sqlite','ctx');j=Journal(root/'journal.jsonl');keys=set()
            def award(who,share,kind,key,*a):
                k=(who.id,kind,key)
                if k in keys:return 0.
                keys.add(k);return share
            l=NS(nodes=nodes,scope_for=lambda s:'global',qualifications={},qualification_specs=[{'seed':1}],qual_paths={0:[1,2]},_remaining=lambda:10,count=Counter(),_goal_delta=lambda *a:.02,feasible=lambda m:True,registry=reg,_fact=Mock(),note=Mock(),_mark=Mock(),qualified=set(),baselines={'put':'a'},review_cases={})
            w=NS(tick=157,ants={1:NS(id=1),2:NS(id=2),3:s},mode='full',economy=NS(keys=keys),reward=award,event=lambda typ,**kw:j.append(157,typ,**kw),synergy=NS(evidence=Mock(),mentor_success=Mock()))
            with patch('acre_st039_finance_r2.simulate',return_value={}),patch('acre_st039_finance_r2.aggregate',return_value={'liquidations':0}),patch('r108_logistikos.qualifies_tradeoff',return_value=True):
                self.assertEqual(Lab._qualify(l,w,s),.35);self.assertEqual(Lab._qualify(l,w,s),0.)
            rows=[json.loads(raw) for raw, in reg.db.execute('SELECT event FROM chain')];events=[v for v in rows if v['kind']=='retro_contribution'];self.assertEqual(len(events),1);self.assertEqual(events[0]['scope'],'global');self.assertIn('one field differs',events[0]['evidence_scope']);self.assertEqual(l.count['retro_contributions'],1);self.assertEqual(sum(k[1]=='finance_retro_contribution' for k in keys),1);reg.close();j.close()
    def test_cleanup_failure_preserves_other_closures(self):
        with tempfile.TemporaryDirectory() as td:
            m=Mock(side_effect=RuntimeError('injected failure'));w=NS(_closed=False,_cleanup_done=False,folder=Path(td),recovery_snapshot=Mock(),finish_api=m,metis_g2=NS(checkpoint=Mock()),flush_runtime=Mock(),close_banks=Mock(),r7=NS(close=Mock()),logos=NS(close=Mock()),journal=NS(close=Mock()),finlab=NS(registry=NS(close=Mock())))
            cleanup_error(w);cleanup_error(w);m.assert_called_once();w.finlab.registry.close.assert_called_once();w.journal.close.assert_called_once();self.assertIn('injected failure',(w.folder/'cleanup_errors.txt').read_text());self.assertTrue(w._closed)
    def test_resource_telemetry_and_durable_write(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);r=resources(p);self.assertGreater(r['disk_free'],0);self.assertGreater(r['process_rss'],0);durable_json(p/'r.json',r);self.assertEqual(json.loads((p/'r.json').read_text()),r)
        self.assertEqual(cache_bounds((100,100)),(24,32));self.assertEqual(cache_bounds((8,16)),(8,16))

if __name__=='__main__':unittest.main()
