import unittest,tempfile,json
from pathlib import Path
from athena_agora_r7 import Book,audit_book,ac,fund
class FiscalIntegration(unittest.TestCase):
    def test_conservation_and_marginal_tax(self):
        with tempfile.TemporaryDirectory() as p:
            path=Path(p)/'ledger';b=Book(10,'D',path)
            for i in range(1,11):b.birth(i,True)
            b.begin_minute(0);b.transfer(1,2,3000);r=b.close_period(300,300);self.assertEqual(r['collected'],200);self.assertEqual([b.accounts[fund(f)] for f in ('research','birth','access','emergency')],[80,60,40,20]);self.assertEqual(b.loss[1],3000)
            b.lock([(2,100),(3,50)]);b.settle(True);b.transfer(2,1,1000);r=b.close_period(600,600);self.assertEqual(b.loss[1],2000);self.assertEqual(r['collected'],0);b.birth(11,False);b.retire(11);b.check();b.close();r=audit_book(path);self.assertTrue(r['passed']);self.assertEqual(r['total_cents'],133333)
            rows=path.read_text().splitlines();x=json.loads(rows[-1]);x['result']['returned']+=1;rows[-1]=json.dumps(x);path.write_text('\n'.join(rows));self.assertRaises(AssertionError,audit_book,path)
    def test_no_emission_liquidity_and_escrow(self):
        for arm in 'ABCD':
            b=Book(3,arm)
            for i in range(1,4):b.birth(i,True)
            b.debit(1,4000);b.begin_minute(1);self.assertEqual(b.extra>0,arm in 'CD');p=b.reward(1,5000);self.assertLessEqual(p['amount'],5000);b.lock([(2,100)]);self.assertRaises(AssertionError,b.close_period,300,300);b.settle(False);self.assertEqual(b.paid[2],100);b.close_period(300,300);b.check()
if __name__=='__main__':unittest.main()
