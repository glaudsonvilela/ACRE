import unittest
from economia.market import Wallet,Market,split,gini

def offer(i,scope='x',u=.8,b=.8,p=1.):
    return dict(brain=i,scope=scope,uncertainty=u,benefit=b,public_value=p,domain='math')

class TestEconomy(unittest.TestCase):
    def test_reward_closed_and_refund(self):
        w=Wallet(3);before=w.state();w.lock([50,50,0]);self.assertEqual(w.settle(True),(0,100));self.assertEqual(w.state(),before)
        w.lock([500,500,0]);self.assertEqual(w.settle(False),(1000,0));w.reward([500,500,0],'clearing_tesouro');self.assertEqual(w.total,40000);self.assertEqual(w.minted,0)
    def test_emission_and_birth(self):
        w=Wallet(10);initial=w.total;w.reward([1000]+[0]*9,'fixo_emissao');self.assertEqual(w.total,initial+200);w.births(3);self.assertEqual(w.total,initial+200);self.assertEqual(len(w.energy),13)
    def test_second_price_and_caps(self):
        m=Market(3,'fixo_tesouro');w,c,p,parts=m.select([offer(0,'a',1,1),offer(1,'b',.5,.5),offer(2,'a',1,1)]);self.assertEqual(w['scope'],'a');self.assertEqual(p,625);self.assertEqual(sum(parts),p);self.assertTrue(all(x<=2500 for x in parts))
    def test_no_self_competition(self):
        m=Market(3,'fixo_tesouro');c=m.candidates([offer(0,'a'),offer(0,'b'),offer(1,'a'),offer(2,'c')]);ids=[i for r in c for i,x in enumerate(r['parts']) if x];self.assertEqual(len(ids),len(set(ids)))
    def test_clear_high_reserve(self):
        m=Market(3,'clearing_tesouro');m.q=.25;w,c,p,parts=m.select([offer(0,'a',.2,.2)],remaining=3);self.assertIsNotNone(w);self.assertLessEqual(p,w['bid']);self.assertLess(m.effective_reserve,m.price)
        m=Market(3,'dinamico_tesouro');m.q=.25;self.assertIsNone(m.select([offer(0,'a',.2,.2)])[0])
    def test_bounded_price_and_outage(self):
        m=Market(3,'dinamico_tesouro');m.update(999,3);self.assertAlmostEqual(m.q,.01125);q=m.q;m.update(999,0);self.assertEqual(m.q,q);m.update(0,3);self.assertAlmostEqual(m.q,q*.9)
    def test_learning_uses_verified_result(self):
        m=Market(3,'clearing_adaptativo');o=offer(0);x=m.bid(o);w=m.select([o])[0];m.observe(w,False,True);self.assertEqual(m.bid(o),x);m.observe(w,False,False);self.assertLess(m.bid(o),x)
    def test_concentration(self):
        m=Market(3,'clearing_tesouro');o=offer(0);w=m.select([o])[0];m.observe(w,True,False);m.observe(w,True,False);self.assertIsNone(m.select([o])[0]);m.begin();self.assertIsNotNone(m.select([o])[0])
    def test_no_reward_without_merit(self):
        w=Wallet(3);before=w.state();self.assertEqual(w.reward([0,0,0],'clearing_tesouro'),[0,0,0]);self.assertEqual(w.state(),before)
    def test_rounding_and_gini(self):
        self.assertEqual(sum(split(101,[1,1,1])),101);self.assertEqual(gini([5,5,5]),0);self.assertGreater(gini([1,1,100]),.5)
if __name__=='__main__':unittest.main()
