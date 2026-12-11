import math,random,unittest
from types import SimpleNamespace as NS
import numpy as np
import acre_st039_finance_r2 as f
import acre_st039_native as n
import acre_st039_oracle as o
import r108_logistikos as l
from r107_universal import problem,observations

class LogistikosTests(unittest.TestCase):
    def day(self,price=80000):
        return NS(open=price,iv=.6,fee=.0005,slip=.0002)
    def test_roll_terms_not_price(self):
        b=f.Book();x=self.day()
        b.trade_put(.5,.9,90,0,x)
        self.assertGreater(b.pq,0)
        self.assertEqual((b.strike,b.expiry),(72000,90))
        b.trade_put(.5,.9,90,1,self.day(82000))
        self.assertEqual((b.strike,b.expiry),(72000,90))
        self.assertEqual(b.put_rolls,0)
        b.trade_put(.5,1.1,180,2,x)
        self.assertEqual((b.strike,b.expiry),(88000,182))
        self.assertEqual(b.put_rolls,1)
        self.assertGreater(b.put_premiums_paid,0)
        self.assertGreater(b.put_proceeds,0)
        self.assertGreaterEqual(b.cash,-1e-8)
    def test_tenor_only_roll_and_exit(self):
        b=f.Book();x=self.day()
        b.trade_put(.5,.9,90,0,x)
        b.trade_put(.5,.9,180,1,x)
        self.assertEqual(b.expiry,181);self.assertEqual(b.put_rolls,1)
        b.trade_put(0,.9,180,2,x);self.assertEqual(b.pq,0)
    def test_legacy_no_repurchase(self):
        path=f.scenario(123,'bear',30)
        a=f.simulate(f.BASELINES['put_proxy'],path)
        self.assertEqual(a['put_rolls'],0)
        b=f.simulate(f.normalize(dict(f.BASELINES['put_proxy'],strike=['if',['lt','day',.1],.9,1.05],trade=1)),path)
        self.assertGreater(b['put_rolls'],0)
    def test_unary_extreme_and_transport(self):
        for op in f.EXTRA_UN:
            p=f.normalize({'short':[op,'trend']})
            self.assertEqual(n.unpack_policy(n.pack_policy('teach','X',p,True))[3],p)
            lo,hi=o.bounds([op,'trend'])
            for x in [-1e9,-1000,-1,0,1,1000,1e9]:
                y=f.compile_expr([op,'trend'])({'trend':x})
                self.assertTrue(math.isfinite(y));self.assertLessEqual(lo,y);self.assertLessEqual(y,hi)
            with self.assertRaises(ValueError):f.compile_expr([op,'trend'])({'trend':math.nan})
        self.assertEqual(n.OPS[:len(f.BIN)+len(f.LEGACY_UN)+1],(*f.BIN,*f.LEGACY_UN,'if'))
    def test_neural_vocabulary(self):
        import daedalus_r10 as d
        for op in f.EXTRA_UN:self.assertNotIn('S:'+op,d.ID)
        self.assertTrue(l.legacy_compatible(f.BASELINES['put_proxy']))
        self.assertFalse(l.legacy_compatible(f.normalize({'short':['sin','trend']})))
    def test_rotation(self):
        v=[l.rotated_indices(12,3,k) for k in range(100)]
        self.assertGreater(len(set(v)),40)
        self.assertEqual(set().union(*map(set,v)),set(range(12)))
        self.assertTrue(all(len(set(x))==3 for x in v))
    def test_tradeoff(self):
        b=dict(return_mean=.1,drawdown_worst=.2,es95_daily_mean=.03,costs_mean=10,upside_capture=.8,spot_min=1,liquidations=0,quality=0,spot_final_mean=1)
        m=dict(b,return_mean=.2,drawdown_worst=.25,quality=-.2)
        self.assertTrue(l.qualifies_tradeoff(m,b))
        self.assertTrue(l.improves(m,b))
        self.assertFalse(l.qualifies_tradeoff(dict(b,return_mean=.05),b))
        self.assertEqual(set(l.diverse_finalists({'b':{'train':b},'m':{'train':m}},['b','m'],2)),{'b','m'})
    def test_bridge(self):
        p=problem(33);(x,y),*_=observations(p)
        from athena_hephaestus import math_tool
        for pr in [[['ridge',0,0,3]],[['sin',1,0,2]],[['square',1,0,0]]]:
            ast,coef=l.direct_bridge(pr,x,y)
            self.assertTrue(np.isfinite(coef).all())
            f.check_expr(ast)
            q=np.array([.1,.2,.3])
            a=f.compile_expr(ast)(dict(zip(('trend','momentum20','funding'),q)))
            self.assertAlmostEqual(a,math_tool(pr,x,y,q[None])[0],places=7)
    def test_credit(self):
        a=np.zeros(96,np.float32);a[69]=1
        z=l.credit_features(a,40,200)
        self.assertAlmostEqual(z[69],.2);self.assertEqual(a[69],1)
        with self.assertRaises(ValueError):l.credit_features(a,1,0)

if __name__=='__main__':unittest.main()
