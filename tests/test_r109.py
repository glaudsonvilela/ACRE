import copy,math,random,tempfile,unittest
from pathlib import Path
import acre_st039_finance_r2 as f
import acre_st039_native as native
import acre_st039_oracle as oracle
import r109_modular as d
import r109_science as r
import r108_logistikos as bridge

class ModularTests(unittest.TestCase):
    def test_old_vm_parity(self):
        rng=random.Random(109);n=0
        for _ in range(1000):
            x=f.expr(rng,3);f.check_expr(x);a=f.compile_expr(x);b=f.compile_expr(d.lower(x))
            env={k:rng.uniform(-100,100) for k in f.FEATURES}
            self.assertEqual(a(env),b(env));n+=1
        self.assertEqual(n,1000)
        path=f.scenario(109,'bear',40)
        for p in f.BASELINES.values():
            q={k:d.lower(v) for k,v in p.items()}
            self.assertEqual(f.simulate(p,path),f.simulate(q,path))
    def test_lazy_invalid_untaken(self):
        b=d.Builder();n=b.node;yes=n('const',1);value=n('const',.4);bad=n('feature','trend');p=b.finish(n('if',yes,value,bad))
        self.assertEqual(f.compile_expr(p)({}),.4)
        p=b.finish(n('if',n('const',0),value,bad))
        with self.assertRaises(ValueError):f.compile_expr(p)({'trend':math.nan})
    def test_cyclic_and_bounds(self):
        cases=[{'dag':1,'nodes':[['add',0,0]],'root':0},{'dag':1,'nodes':[['const',math.nan]],'root':0},{'dag':1,'nodes':[['feature','future_close']],'root':0},{'dag':1,'nodes':[['const',1],['const',2]],'root':0},{'dag':1,'nodes':[['const',1],['vec',0,0]],'root':1}]
        for case in cases:
            with self.assertRaises(ValueError):d.analyze(case)
        b=d.Builder();n=b.node;v=n('feature','trend')
        for _ in range(64):v=n('neg',v)
        with self.assertRaises(ValueError):b.finish(v)
    def test_sharing_and_wire(self):
        b=d.Builder();n=b.node;x=n('feature','trend');y=n('mul',x,x)
        for _ in range(20):y=n('add',y,y)
        p=f.normalize({'short':b.finish(y)});self.assertLess(f.modular.analyze(p['short'])['nodes'],30)
        self.assertEqual(native.unpack_policy(native.pack_policy('teach','T',p,True))[3],p)
        self.assertEqual(oracle.identity(p),oracle.identity(copy.deepcopy(p)))
        self.assertFalse(bridge.legacy_compatible(p))
        self.assertEqual(oracle.bounds(p['short']),(-math.inf,math.inf))
    def test_matrix_and_type(self):
        b=d.Builder();n=b.node;c=lambda x:n('const',x);v=n('vec',c(2),c(3));w=n('vec',c(1),c(2));row=n('vec',c(0),c(4));p=b.finish(n('get',n('matvec',n('mat',w,row),v),c(1)))
        self.assertEqual(f.compile_expr(p)({}),12)
        with self.assertRaises(ValueError):b.finish(n('add',v,c(1)))
    def test_memory_simultaneous_and_reset(self):
        b=d.Builder();n=b.node;c=lambda x:n('const',x);zero=c(0);a=n('feature','state0');z=n('feature','state1');b.state={'state0':n('add',a,c(.25)),'state1':a};mem=b.finish(z)
        read=d.Builder();out=read.finish(read.node('feature','state1'));p=f.normalize({'memory':mem,'put':out})
        comp=f.compile_policy(f.canonical(p));prev={'state0':.5,'state1':.1};val,updates=comp['memory'].evaluate(prev,True)
        self.assertEqual(val,.1);self.assertEqual(updates,{'state0':.75,'state1':.5})
        path=f.scenario(12,'bear',30);self.assertEqual(f.simulate(p,path),f.simulate(p,path));self.assertGreater(f.simulate(p,path)['put_mean'],0)
        with self.assertRaises(ValueError):f.normalize({'short':mem})
    def test_vector_memory_generation(self):
        for i in range(12):
            for maker in (r.experimental_memory,r.experimental_vector):
                p=maker(f.BASELINES['put_proxy'],random.Random(i));self.assertFalse(bridge.legacy_compatible(p));f.simulate(p,f.scenario(i,'gap',12))
    def test_calculus(self):
        p=d.lower(['mul','trend','trend']);ctx={'trend':.5}
        self.assertAlmostEqual(r.calculus(p,'trend',ctx)['value'],1.,places=8)
        self.assertAlmostEqual(r.calculus(p,'trend',ctx,interval=(0,1))['value'],1/3,delta=.001)
    def test_pareto_and_credit(self):
        base=f.evaluate(f.BASELINES['put_proxy'],[f.scenario(1,'bear',30)])
        m=dict(base,return_mean=base['return_mean']+.05,drawdown_worst=base['drawdown_worst']+.02,quality=-99.)
        a={'author':1,'origin':'baseline','policy':f.BASELINES['put_proxy'],'train':base,'admissible':True,'parents':[]}
        p=dict(a['policy'],put=.55);b={'author':2,'origin':'invention','policy':p,'train':m,'admissible':True,'parents':['a']}
        c={'author':3,'origin':'synergy','policy':p,'train':m,'admissible':True,'parents':['a','b']}
        nodes={'a':a,'b':b,'c':c}
        self.assertGreater(r.scientific_gain(m,base),0);self.assertEqual(r.optimize_grid([('a',base),('b',m)],{'return_mean':1},{})['selected'],'b')
        self.assertEqual(r.memory_order(nodes,['a','b'],'return')[0],'b');self.assertTrue(r.portfolio(nodes,['b'],'a',2)[0]);self.assertEqual(r.proven_contribution(nodes,'c','a',[{'passed':True,'goal_delta':.02}],'return')['contributor'],2)
        self.assertIsNone(r.proven_contribution(nodes,'c','a',[{'passed':False,'goal_delta':.02}],'return'))
    def test_joint_curriculum_collision(self):
        from r109_metis_curriculum import example
        s={'domain':0,'budget':2,'candidates':[{'experiment':0,'cost':1,'rows':[[1,1,0],[1,1,0]]},{'experiment':1,'cost':1,'rows':[[2,0,0],[0,2,0]]}]}
        z=example(s);self.assertEqual(z['labels'][0]['marginal_entropy_bits'],z['labels'][1]['marginal_entropy_bits']);self.assertEqual(z['labels'][0]['goal_ig_bits'],0);self.assertEqual(z['labels'][1]['goal_ig_bits'],1);self.assertEqual(z['action_label'],1)

if __name__=='__main__':unittest.main()
