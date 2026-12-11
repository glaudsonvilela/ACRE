import unittest
from economia.fiscal_v3 import FiscalWallet, FiscalMarket, replay, tax_amount
from economia.market import Market
class FiscalTests(unittest.TestCase):
    def test_marginal(self):
        self.assertEqual(tax_amount(12000,10000),2600)
        self.assertEqual(tax_amount(500,10000),0)
        self.assertEqual(tax_amount(1500,10000),50)
        self.assertEqual(tax_amount(3000,10000),200)
        self.assertEqual(tax_amount(6000,10000),800)
    def test_loss_and_refund(self):
        w=FiscalWallet(10);w.lock([1000]+[0]*9);w.settle(True);self.assertEqual(w.costs[0],0)
        w.lock([1000]+[0]*9);w.settle(False);t=w.close_period();self.assertEqual(t['collected'],0);self.assertEqual(w.loss[0],1000)
        w.reward([5000]+[0]*9);previous=w.loss[0];r=w.close_period();self.assertEqual(r['entries'][0]['gain'],max(0,r['entries'][0]['rewards']-previous))
    def test_base(self):
        a=Market(10,'clearing_adaptativo',True).wallet;b=FiscalWallet(10,'A',True)
        for j in range(8):
            parts=[min(x//4,500) for x in a.energy];a.lock(parts);b.lock(parts);a.settle(False);b.settle(False)
            merit=[j*100]*10;self.assertEqual(a.reward(merit,'clearing_adaptativo'),b.reward(merit));b.close_period();self.assertEqual(a.energy,b.energy);self.assertEqual(a.treasury,b.treasury)
    def test_replay_and_funds(self):
        events=[];w=FiscalWallet(3,'D',False,lambda k,p,s:events.append(dict(kind=k,params=p,state=s)))
        for _ in range(3):
            for j in range(8):w.reward([10000,0,0])
            w.close_period()
        w.births(1);self.assertEqual(replay(events),w.state());self.assertEqual(w.total,w.initial);self.assertGreater(sum(w.tax_paid),0)
        events[-1]['state']['treasury']+=1
        with self.assertRaises(AssertionError):replay(events)
    def test_no_merit(self):
        w=FiscalWallet(10);old=w.state();self.assertEqual(w.reward([0]*10),[0]*10);self.assertEqual(old,w.state())
    def test_zero_supply_q(self):
        m=FiscalMarket(10);q=m.q;m.update(10,0);self.assertEqual(q,m.q)
    def test_escrow_prevents_close(self):
        w=FiscalWallet(3);w.lock([10,0,0]);self.assertRaises(AssertionError,w.close_period)
if __name__=='__main__':unittest.main()
