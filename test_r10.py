import copy,json,random,tempfile,types,unittest
from pathlib import Path
import torch
import acre_st039_finance_r2 as fin
import acre_st039_oracle as oracle
import atlas_r10 as atlas
import r10_discovery as disc
import daedalus_r10 as dae
from r10_instruments import compile_instrument
from r93_episteme import decode
from athena_hephaestus import validate_program
class R10(unittest.TestCase):
    def test_atlas(self):
        r=atlas.inventory();self.assertEqual(r['base']['rows'],1826);self.assertEqual(r['data_status']['options_quotes'],'missing')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'btc.csv';p.write_bytes(atlas.BASE.read_bytes()+b'\n');p.with_suffix('.manifest.json').write_bytes(atlas.BASE.with_suffix('.manifest.json').read_bytes());self.assertRaises(ValueError,atlas.checked,p)
    def test_instrument(self):
        s={'kind':'instrument','name':'cap','parameters':['$x','$limit'],'expression':['min','$x','$limit'],'field':'short','arguments':[.6,.3]};p=compile_instrument(s,fin.DEFAULT);self.assertAlmostEqual(fin.compile_expr(p['short'])({}),.3)
        for bad in (['exec','$x','$limit'],['min','$x','$missing'],['min','$x',.3]):
            self.assertRaises(ValueError,compile_instrument,dict(s,expression=bad),fin.DEFAULT)
        raw=json.dumps({'artifacts':[s,{'kind':'concept','text':'preserve uncertainty'}]});out,t=decode(raw,fin.DEFAULT,1);self.assertTrue(t['components'][0]['parsed']);self.assertEqual(t['components'][1]['status'],'pending_interpretation')
    def test_session_and_ideas(self):
        with tempfile.TemporaryDirectory() as td:
            p=fin.normalize(dict(fin.DEFAULT,short=.15));m=fin.evaluate(p,[fin.scenario(123,'bear',30),fin.scenario(124,'bull',30)]);ref=fin.normalize(fin.DEFAULT);sem=oracle.identity(p)[1];node={'id':'S1','author':1,'train':m,'semantic_hash':sem,'policy':p,'tick':1,'parents':['B'],'hypothesis':'test','delta':.1};n2=dict(node,id='B',author=0,policy=ref,semantic_hash=oracle.identity(ref)[1]);l=types.SimpleNamespace(nodes={'S1':node,'B':n2},scope_for=lambda s:'global',scope_by_node={'S1':'global','B':'baseline'},shared=True,context='development',qualified={'S1'},pareto=['S1'],reference='B',challenges={});w=types.SimpleNamespace(folder=Path(td),finlab=l,tick=1,episteme=types.SimpleNamespace(traces=[]),event=lambda *a,**kw:None);s=types.SimpleNamespace(id=1,fin_known={'S1','B'},r=random.Random(2));d=disc.Discovery(w);d.record(s,p,['B'],'local','test',node='S1');q=d.prepare_question(s,{'key':'old','expected_value':1});self.assertEqual(q['research']['round'],1);req={'ref':1,'id':1,'question':q};self.assertTrue(d.offer_valid(q));d.on_sent(req);self.assertFalse(d.offer_valid(q));self.assertNotIn('research',d.prepare_question(s,{}));d.on_answer(req,{'valid':True});self.assertNotIn('research',d.prepare_question(s,{}));w.episteme.traces.append({'ref':1,'raw_sha256':'x','components':[{'kind':'policy','index':0,'status':'executed_or_reused','node':'S1','simulations':2,'source':{'patch':{'short':.15}}}]});q2=d.prepare_question(s,{});self.assertEqual(q2['research']['round'],2);self.assertTrue(d.offer_valid(q2));ctx=d.context({'question':q2});self.assertEqual(ctx['previous_outcomes'][0]['components'][0]['observed_development'],disc.metrics(node));d.close();f=Path(td)/'r10_ideas.jsonl';self.assertEqual(disc.audit_ideas(f)['events'],1);r=json.loads(f.read_text());r['body']['author']=999;f.write_text(json.dumps(r)+'\n');self.assertRaises(AssertionError,disc.audit_ideas,f)
    def test_decoder(self):
        torch.set_num_threads(2);torch.manual_seed(9);m=dae.Brain().eval();self.assertEqual(m.count(),4054176);x=torch.tensor([[1,4,5,6]]);y=x.clone();y[0,3]=7
        with torch.no_grad():torch.testing.assert_close(m(x)[:,:3],m(y)[:,:3])
        goal,p,b,paths,base=dae.synth_case(778);prog=dae.generate(m,dae.context(goal,p,base),18);self.assertEqual(prog,validate_program(prog,'finance'))
if __name__=='__main__':unittest.main()
