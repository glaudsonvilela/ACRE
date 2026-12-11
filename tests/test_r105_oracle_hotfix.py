"""R10.5: regression for symbolic +/- infinity versus strict numeric clip."""
import math, random, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import acre_st039_finance_r2 as fin
import acre_st039_oracle as oracle


def legacy_saturate(lo,hi):
    # Exact formula in Oracle before R10.5 made fin.clip strict.
    return (-1000.,1000.) if math.isnan(lo) or math.isnan(hi) else (min(1000,max(-1000,lo)),min(1000,max(-1000,hi)))


class OracleHotfixTests(unittest.TestCase):
    def test_nested_conditional_comparison_regression(self):
        p={'strike':['if',['gt',['if','monthly',.85,['add','vol',1]],.2],.9,1]}
        h,sem,simple,proof=oracle.identity(p)
        self.assertEqual(len(h),64);self.assertEqual(len(sem),64)
        self.assertEqual(simple['strike'],.9)
        self.assertIn('comparison_true',proof)
        for v in (0.,.1,10000.):
            for m in (0.,1.):
                f={'vol':v,'monthly':m}
                self.assertEqual(fin.compile_expr(p['strike'])(f),fin.compile_expr(simple['strike'])(f))

    def test_symbolic_infinities_and_saturation(self):
        cases=[(['add','vol',1],(1.,1000.)),(['sub','trend','vol'],(-1000.,1000.)),
               (['max','vol',.3],(.3,1000.)),(['min','trend',.7],(-1000.,.7)),
               (['neg','vol'],(-math.inf,0.)),(['abs','trend'],(0.,math.inf)),
               (['if','monthly',['add','vol',1],['sub',0,'vol']],(-1000.,1000.)),
               (['add',['mul',100,100],1],(-999.,1000.))]
        for expr,want in cases:
            with self.subTest(expr=expr):self.assertEqual(oracle.bounds(expr),want)
        self.assertEqual(oracle._saturate_interval(-math.inf,math.inf),(-1000.,1000.))
        self.assertEqual(oracle._saturate_interval(math.inf,math.inf),(1000.,1000.))
        self.assertEqual(oracle._saturate_interval(-math.inf,-math.inf),(-1000.,-1000.))
        self.assertEqual(oracle._saturate_interval(math.nan,math.inf),(-1000.,1000.))
        with self.assertRaises(ValueError):oracle._saturate_interval(2.,1.)

    def test_strict_numeric_guard_preserved(self):
        for x in (math.nan,math.inf,-math.inf):
            with self.assertRaises(ValueError):fin.clip(x,-1000,1000)
            with self.assertRaises(ValueError):oracle.identity({'put':x})
            with self.assertRaises(ValueError):fin.eval_policy(fin.compile_policy(fin.canonical(fin.normalize({'put':['add','vol',1]}))),{'vol':x})
        with self.assertRaises(ValueError):fin.clip(0.,2.,1.)

    def test_registry_claim_and_reuse(self):
        p={'strike':['if',['gt',['if','monthly',.85,['add','vol',1]],.2],.9,1]}
        with tempfile.TemporaryDirectory() as tmp:
            r=oracle.Registry(Path(tmp)/'oracle.db','hotfix-test')
            try:
                a=r.claim('global',p,15,1);self.assertEqual(a['status'],'new')
                r.finish('global',a['semantic'],15,1,'validated','S1',{'fixture':True})
                b=r.claim('global',{'strike':.9},72,2)
                self.assertEqual(b['status'],'validated');self.assertEqual(a['semantic'],b['semantic']);self.assertEqual(b['node'],'S1')
            finally:r.close()

    def test_legacy_identity_compatibility_10000(self):
        rng=random.Random(1052026)
        policies=[]
        for i in range(10000):
            p={rng.choice(fin.FIELDS):fin.expr(rng,rng.randint(1,5))}
            try:policies.append(oracle.canon(oracle.structural(p)))
            except ValueError:continue
        self.assertGreaterEqual(len(policies),9900)
        oracle._identity.cache_clear()
        actual=[oracle._identity(w) for w in policies]
        oracle._identity.cache_clear()
        with patch.object(oracle,'_saturate_interval',legacy_saturate):
            expected=[oracle._identity(w) for w in policies]
        oracle._identity.cache_clear()
        self.assertEqual(actual,expected)
        print(f'\nIDENTITY_COMPATIBILITY: {len(policies)}/{len(policies)} valid random policies match legacy Oracle',flush=True)

    def test_sampled_bounds_contain_real_vm_values(self):
        rng=random.Random(20261209);count=0
        for _ in range(10000):
            expr=fin.expr(rng,rng.randint(1,5))
            try:fin.check_expr(expr)
            except ValueError:continue
            f={}
            for k in fin.FEATURES:
                lo,hi=oracle.DOMAINS.get(k,(-math.inf,math.inf))
                f[k]=rng.uniform(lo if math.isfinite(lo) else -10000,hi if math.isfinite(hi) else 10000)
            a,b=oracle.bounds(expr);val=fin.compile_expr(expr)(f)
            self.assertFalse(math.isnan(a) or math.isnan(b));self.assertLessEqual(a,b)
            self.assertLessEqual(a,val);self.assertLessEqual(val,b);count+=1
        self.assertGreaterEqual(count,9900)
        print(f'\nBOUNDS_STRESS: {count}/{count} legal expressions contain sampled VM value',flush=True)


if __name__=='__main__':unittest.main()
