import json, math, random, unittest
from dataclasses import replace
import acre_st039_finance_r2 as fin
import acre_st039_native as native
import athena_gateway as gate
from athena_hephaestus import policy_tool
from athena_genius import canonical_program
from r931_instruments import TOOLS
from r93_episteme import decode
class Science(unittest.TestCase):
    def test_pdf_loss_target(self):
        self.assertAlmostEqual(fin.compile_expr(gate.expression('loss_cover(.125,.5)'))({}),.75)
        self.assertEqual(fin.compile_expr(gate.expression('loss_cover(.3,0)'))({}),0)
    def test_native_compat(self):
        self.assertEqual(fin.FEATURES[:17],('price_ratio','trend','momentum20','ma50','vol','funding','basis','sentiment','drawdown','cash_ratio','margin_ratio','coverage','spot_ratio','monthly','day','stress','memory'))
        self.assertEqual(native.OPS,('add','sub','mul','div','min','max','gt','lt','and','or','abs','neg','not','if'))
        p=fin.normalize({'short':gate.expression(['capacity','released_cash_btc',2,.2])})
        self.assertEqual(native.unpack_policy(native.pack_policy('teach','test',p,True))[-1],p)
    def test_tools(self):
        base=fin.BASELINES['trend_2x'];path=fin.scenario(35,'rally_crash',30)
        for op in TOOLS:
            for n in (0,7,15):
                t=[[op,4,8,n]];p=policy_tool(t,base,fin.DEFAULT,random.Random(3))
                self.assertEqual(p,fin.normalize(p));self.assertEqual(p,policy_tool(canonical_program(t,'finance'),base,fin.DEFAULT,random.Random(3)))
                r=fin.simulate(p,path);self.assertTrue(math.isfinite(r['return']));self.assertGreaterEqual(r['spot_min'],.999999)
    def test_observable_features(self):
        path=fin.scenario(2,'bear',30);x=path[0];p=fin.normalize({'short':gate.expression(['capacity','released_cash_btc',2,.2])});seen=[];old=fin.eval_policy
        def rec(comp,f):seen.append({k:f[k] for k in fin.FEATURES});return old(comp,f)
        fin.eval_policy=rec
        try:
            fin.simulate(p,path);first=seen[0];seen.clear();fin.simulate(p,(replace(x,close=x.close*.99,mark_close=x.mark_close*.99,funding=.001),*path[1:]));self.assertEqual(first,seen[0])
        finally:fin.eval_policy=old
    def test_mixed_and_fenced(self):
        raw='```json\n'+json.dumps({'patch':{'short':'loss_cover(.125,.5)'},'challenge':{'kind':'gap','shock':1.5,'cost':2},'artifacts':[{'kind':'method','program':[['turnover_band',0,0,8]],'reference':'anchor'},{'kind':'concept','text':'unknown concept'},{'kind':'formula','field':'short','expression':'__import__(os)'}]})+'\n```'
        out,t=decode(raw,fin.BASELINES['trend_2x'],'r');self.assertEqual(t['raw'],raw);self.assertEqual(len(t['components']),5);self.assertEqual(sum(bool(c['parsed']) for c in t['components']),3);self.assertEqual(sum(c['primary'] for c in t['components']),1);self.assertIsNotNone(gate.response(out,fin.BASELINES['trend_2x'],'r')[0])
    def test_partial_and_truncation(self):
        raw=json.dumps({'patch':{'short':'bad'},'challenge':{'kind':'gap','shock':1.5,'cost':2}});out,t=decode(raw,fin.DEFAULT,1);self.assertIsNone(t['components'][0]['parsed']);self.assertTrue(t['components'][1]['primary']);self.assertEqual(decode(raw,fin.DEFAULT,1,'length')[1]['components'],[])
    def test_proxy_and_pareto(self):
        paths=[fin.scenario(21,'bull',30),fin.scenario(21,'bear',30)];r=fin.evaluate(fin.BASELINES['put_proxy'],paths);self.assertGreater(r['put_proxy_days'],0);self.assertTrue(math.isfinite(r['upside_capture']));a=dict(r,upside_capture=r['upside_capture']+1);self.assertTrue(fin.dominates(a,r));self.assertFalse(fin.dominates(r,a))
if __name__=='__main__':unittest.main()
