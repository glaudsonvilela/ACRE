import json, tempfile, unittest, zipfile, io, hashlib, random
from pathlib import Path
from unittest.mock import patch
import acre_st039_finance_r2 as f
import market_causal as c
import atlas_market as a
import sophia_market as m
from market_evm import LocalFork

T=1700000000000

def event(kind,inst,p,t=T,venue='fixture'):
    e=dict(kind=kind,instrument=inst,payload=p,t=t,available=t,venue=venue,source='fixture');return dict(e,id=a.digest(e))
def book(inst='s',kind='spot',t=T):
    return event('book',inst,{'bids':[[99.,1.],[98.,2.]],'asks':[[101.,1.],[102.,2.]],'meta':{'kind':kind,'base':'BTC','quote':'USDT'},'state':None},t)

class Causal(unittest.TestCase):
    def setUp(self):self.base=f.BASELINES['put_proxy'];self.paths=[f.scenario(12,'bear',30),f.scenario(13,'bull',30)]
    def test_observer_parity(self):
        rng=random.Random(82)
        for _ in range(30):
            p=f.invent(self.base,rng);x=self.paths[0];self.assertEqual(f.simulate(p,x),f.simulate(p,x,observer=c.Observer(p)))
    def test_dormant_reserve_and_active_strike(self):
        p=dict(self.base,reserve=['if',['gt','funding',0],.2,.4],strike=.95);r=c.audit(p,self.base,self.paths,max_runs=20)
        self.assertTrue(r['tests']['reserve']['remove_from_candidate']['same_economic_trajectory']);self.assertFalse(r['tests']['strike']['remove_from_candidate']['same_economic_trajectory']);self.assertTrue(r['interactions'])
    def test_inactive_branch(self):
        p=dict(self.base,put=['if',['gt','margin_headroom',0],.2,.8]);r=c.audit(p,self.base,self.paths,max_runs=10);self.assertEqual(r['branches_false_true']['put']['root'],[0,60]);self.assertTrue(r['tests']['put']['remove_from_candidate']['delta_mean']['drawdown']!=0)
    def test_dag_lazy_state(self):
        p=dict(self.base,put=f.modular.lower(['if',['gt','margin_headroom',0],.2,.8]));o=c.Observer(p);self.assertEqual(f.simulate(p,self.paths[0],observer=o),f.simulate(p,self.paths[0]));self.assertEqual(list(o.coverage['put'].values()),[[0,30]])
    def test_budget(self):
        n=[];r=c.audit(dict(self.base,put=.2,strike=.95,tenor=30),self.base,self.paths,max_runs=4,charge=lambda p:n.append(len(p)));self.assertEqual(r['runs'],4);self.assertEqual(len(n),4);self.assertEqual(len(r['unmeasured']),3)
    def test_no_global_legacy_signature_claim(self):
        x=c.audit(dict(self.base,strike=.95),self.base,self.paths,max_runs=10);self.assertFalse(x['candidate_vs_anchor']['same_economic_trajectory'])

class Data(unittest.TestCase):
    def test_archive_asof_and_seal(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);s=a.Store(root/'store');mem=io.BytesIO()
            with zipfile.ZipFile(mem,'w') as z:z.writestr('rows.csv',f'{T*1000},100,105,95,102,1,{(T+3600000)*1000},0,1,0,0,0\n')
            b=mem.getvalue()
            with patch('atlas_market.fetch',side_effect=lambda u,*args: (a.digest(b)+' file').encode() if u.endswith('.CHECKSUM') else b):self.assertEqual(a.archive(s,'2023-11'),1)
            self.assertEqual(s.events(T),[]);self.assertEqual(len(s.events(T+3600000)),1);r=a.seal(s,root/'sealed',T+3600000);self.assertEqual(r['verification']['events_verified'],1);a.verify_seal(root/'sealed',T+3600000)
            with self.assertRaises(ValueError):a.verify_seal(root/'sealed',T)
            s.close()
    def test_tamper_and_no_future(self):
        with tempfile.TemporaryDirectory() as td:
            s=a.Store(td);h=s.raw(a.BIN+'/api/v3/depth',b'{"fixture":true}');s.add('trade','fixture','s',T,T+1000,h,{'price':100});s.db.commit();self.assertEqual(s.events(T),[]);self.assertEqual(len(s.events(T+1000)),1);s.verify();(Path(td)/'blobs'/h).write_bytes(b'x');self.assertRaises(ValueError,s.verify);s.close()
    def test_ingest_contract_cutoff(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);s=a.Store(root/'store');r={'scope':'local eth_call at pinned block, not stateful transaction','chain_id':1,'block':123,'block_hash':'0x'+'a'*64,'timestamp':T//1000,'contract':'0x'+'b'*40,'code_sha256':'c'*64,'method':'totalSupply','raw':'0x'+format(123,'064x'),'abi_words_decimal':[123]};r['sha256']=a.digest(r);p=root/'contract.json';p.write_text(json.dumps(r));a.ingest_contract(s,p);self.assertEqual(s.events(T-1),[]);self.assertEqual(s.events(T)[0]['kind'],'contract');s.verify();s.close()
    def test_bad_urls(self):
        for u in ('https://api.binance.com/api/v3/order','https://evil.com/api/v3/depth','http://api.binance.com/api/v3/depth','https://www.deribit.com/api/v2/private/buy'):
            self.assertRaises(ValueError,a.url_allowed,u)
    def test_archive_wrong_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            s=a.Store(td)
            with patch('atlas_market.fetch',side_effect=[b'0'*64,b'bad']):self.assertRaises(ValueError,a.archive,s,'2023-11')
            s.close()
    def test_native_option_probe(self):
        spot=book('binance_spot:BTCUSDT');spot['venue']='binance_spot';opt=event('book','deribit:FIXTURE-P',{'bids':[[.01,.5]],'asks':[[.011,.3]],'state':'open','meta':{'kind':'option','option_type':'put','strike':95.,'expiry':T+90*86400000,'base':'BTC','quote':'BTC','settlement':'BTC','min_trade_amount':.1}},venue='deribit');r=m.option_probe([spot,opt],dict(f.BASELINES['put_proxy'],strike=.95),T);self.assertAlmostEqual(r['filled'],.3);self.assertAlmostEqual(r['premium_and_assumed_fee_btc'],.3*.011*1.0005)

class Broker(unittest.TestCase):
    def test_partial_and_limit(self):
        b=m.Broker({'USDT':1000});b.apply(book());x=b.order('s','buy',2,101.);self.assertEqual(x['unfilled'],1);self.assertAlmostEqual(b.bal('BTC'),1);self.assertAlmostEqual(b.bal('USDT'),1000-101*1.0005);y=b.order('s','buy',4);self.assertAlmostEqual(y['unfilled'],2);self.assertEqual(b.bal('BTC'),3)
    def test_stale_no_future(self):
        b=m.Broker({'USDT':1000});b.apply(book());b.clock=T+30001;self.assertRaises(ValueError,b.order,'s','buy',1)
        self.assertRaises(ValueError,m.replay,[book(t=T+1)],[{'t':T,'instrument':'s','side':'buy','quantity':1}],{'USDT':1000})
    def test_no_candle_fill(self):
        b=m.Broker({'USDT':1000});b.apply(event('bar','s',{'close':100}));self.assertRaises(ValueError,b.order,'s','buy',1)
    def test_funding_and_margin(self):
        b=m.Broker({'USDT':1000});b.apply(book('p','perp'));b.apply(event('mark','p',{'price':100}));b.order('p','sell',1);old=b.positions['p']['margin'];b.apply(event('funding','p',{'rate':.01,'mark':100},T+1));self.assertAlmostEqual(b.positions['p']['margin'],old+1);b.apply(event('mark','p',{'price':200},T+2));self.assertEqual(b.liquidations,1);self.assertNotIn('p',b.positions)
    def test_option_settlement(self):
        b=m.Broker({'BTC':1.});expiry=T+10;e=event('book','opt',{'bids':[[.01,1.]],'asks':[[.02,1.]],'state':'open','meta':{'kind':'option','quote':'BTC','base':'BTC','settlement':'BTC','option_type':'put','strike':100.,'expiry':expiry,'min_trade_amount':.1}});b.apply(e);b.order('opt','buy',.5);b.apply(event('settlement','opt',{'index':80},expiry));self.assertAlmostEqual(b.bal('BTC'),1-.5*.02*1.0005+.5*.25)
    def test_no_double_funding(self):
        b=m.Broker({'USDT':1000});b.apply(book('p','perp'));b.apply(event('mark','p',{'price':100}));b.order('p','sell',1);e=event('funding','p',{'rate':.01,'mark':100},T+1);b.apply(e);self.assertRaises(ValueError,b.apply,e)

class EVM(unittest.TestCase):
    def test_no_write_rpc(self):self.assertRaises(ValueError,LocalFork().rpc,'eth_sendRawTransaction',[])
    def test_pinned_probe_schema(self):
        x=LocalFork();calls=[]
        def fake(method,params):
            calls.append((method,params));return {'web3_clientVersion':'anvil/fixture','eth_chainId':'0x1','eth_getBlockByNumber':{'number':'0x7b','timestamp':'0x100','hash':'0xabc'},'eth_getCode':'0x6000','eth_call':'0x'+format(123,'064x')}[method]
        with patch.object(x,'rpc',side_effect=fake):r=x.probe('0x'+'12'*20,'totalSupply',123)
        self.assertEqual(r['abi_words_decimal'],[123]);self.assertEqual(next(p for m,p in calls if m=='eth_call')[1],'0x7b')

class World(unittest.TestCase):
    def test_voluntary_symbolic_and_audit(self):
        from acre_st040_athena import Athena,parser,library
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);args=parser().parse_args(['--market-lab','--population','4','--max-population','4','--synthetic','--market-days','30','--ticks','20','--lab-slots','4','--backtests-per-tick','128','--test-sets','1','--no-panel']);args.key='';args.market_csv=None
            w=Athena(args,42,'full',p,library(args.library))
            try:
                for _ in range(5):w.step()
                # If normal voluntary scheduling has not selected a causal case yet, exercise the exact route via existing choice.
                orig=w.choose
                def choose(s,choices,pri,context,project):
                    if w.market_lab.can_audit(s,w.finlab.local_remaining) and 'symbolic' in choices:return 'symbolic'
                    return orig(s,choices,pri,context,project)
                with patch.object(w,'choose',side_effect=choose):
                    for _ in range(12):
                        if w.market_lab.count['causal']:break
                        w.step()
                self.assertGreater(w.market_lab.count['causal'],0);r,_=w.close('time_limit');self.assertTrue(r['audit']['market_lab']['passed']);self.assertTrue(r['audit']['budget_conservation'])
            finally:
                if not w._closed:w.finish_api();w.close_banks();w.journal.close();w.finlab.registry.close()
if __name__=='__main__':unittest.main()
