"""Testes locais da virada de funding sem relógio externo ou conexão."""
import gzip
import json
import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from colonia import Colony, make_policy
from funding import TAG, paused, guarded, TRANSITION_MS, pause_counts
from r111_chronos import frame_check
from r111_paper import fixture, digest, validate_tape, validate_frame
from r111_wallet import WalletBook
from r1115_execution import replay, RULES
from r111_ws_capture import VenueFeed
from saude_chronos import classify, funding_diagnosis

BASE_MS = 1_800_000_000_000


def tape_1s(n=85):
    tape = fixture(n)
    for i, f in enumerate(tape['frames']):
        now = f['available'] = BASE_MS + i * 1000
        for market, q in f['quotes'].items():
            q.update(source='binance-public-websocket', event_time=now-100,
                     depth_received=now, requested=now-100, received=now, trade_count=i,
                     buy_volume='0', sell_volume='0')
            if market != 'spot':
                q['mark_time'] = now
    return tape


class Funding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tape_1s()

    def setUp(self):
        self.tape = deepcopy(self.t)
        self.spec = self.tape['specs']
        self.frames = self.tape['frames']
        self.book = WalletBook('carry')

    def due(self, market='um', begin=10, end=14, zero=False):
        anchor = self.frames[begin]['available']
        for i in range(end):
            q = self.frames[i]['quotes'][market]
            q['next_funding'] = anchor
            if i >= begin:
                q[TAG] = anchor
                if zero:
                    q['next_funding'] = 0
        return anchor

    def check(self, i):
        frame_check(self.frames[i], self.spec, self.frames[i-1] if i else None)

    def job(self, m='um', hold=6, start=5):
        p = make_policy(m,'1',hold)
        return dict(policy=p,policy_hash=digest(p),rules=RULES,rules_hash=digest([self.spec,RULES]),
                    start=start,end=start+1+hold,decision_available=self.frames[start]['available'],
                    settlement='terminal/1',wallet_start=self.book.start(1,m,start))

    def test_equal_then_delayed_then_future(self):
        self.due()
        self.due('cm',11,16,True)
        for i in range(len(self.frames)):
            self.check(i)
        self.assertEqual(pause_counts(self.frames),{'USD-M':4,'COIN-M':5})
        self.assertFalse(paused(self.frames[14],'um'))
        self.assertTrue(paused(self.frames[14],'cm'))
        self.assertFalse(paused(self.frames[11],'spot'))
        self.tape['commitment'] = digest({k:v for k,v in self.tape.items() if k!='commitment'})
        validate_tape(self.tape)

    def test_producer_preserves_T_and_offset(self):
        feed=VenueFeed('um',None,123)
        feed.book.snapshot(dict(lastUpdateId=1,bids=[['10','1']],asks=[['11','1']]))
        for i, due in ((0,1),(1,1),(2,0),(3,20000)):
            now=BASE_MS+i+123
            raw=BASE_MS+due if due else 0
            feed._consume(('mark',dict(p='10.5',r='0.0001',E=BASE_MS+i,T=raw),now))
            with patch('r111_ws_capture.now_ms',return_value=now):
                q=feed.frame()
            self.assertEqual(q['next_funding'],raw+123 if raw else 0)
            self.assertEqual(q.get(TAG),BASE_MS+124 if i in (1,2) else None)

    def test_unknown_or_malformed_deadline(self):
        f=self.frames[0]
        for bad in (0,-1,None,True,'1800000000000',f['available']):
            f['quotes']['um']['next_funding']=bad
            with self.assertRaisesRegex(ValueError,'funding time'):
                self.check(0)
        feed=VenueFeed('cm',None)
        with self.assertRaisesRegex(ValueError,'funding time'):
            feed._consume(('mark',dict(p='10',r='0',E=BASE_MS),BASE_MS))

    def test_retroactive_or_spurious_transition(self):
        self.due()
        for change in ({'next_funding':BASE_MS+9900},{TAG:BASE_MS+1},{TAG:None}):
            f=deepcopy(self.frames[10])
            f['quotes']['um'].update(change)
            with self.assertRaisesRegex(ValueError,'funding time'):
                frame_check(f,self.spec,self.frames[9])
        self.frames[10]['quotes']['um'].pop(TAG)
        with self.assertRaisesRegex(ValueError,'funding time'):
            self.check(10)
        self.frames[9]['quotes']['spot'][TAG]=BASE_MS
        with self.assertRaisesRegex(ValueError,'funding time'):
            self.check(9)

    def test_deadline_not_renewed(self):
        self.due('cm',10,74,True)
        last = 10+TRANSITION_MS//1000
        for k in range(last+1):
            self.check(k)
        with self.assertRaisesRegex(ValueError,'fora da janela'):
            self.check(last+1)

    def test_does_not_mask_stale_mark_or_corrupt_rate(self):
        self.due()
        for field,value in [('mark_time',BASE_MS-10001),('funding','NaN'),('funding','0.11')]:
            f=deepcopy(self.frames[10])
            f['quotes']['um'][field]=value
            with self.assertRaises(ValueError):
                validate_frame(f,self.spec,self.frames[9])

    def test_zero_outside_transition(self):
        self.frames[8]['quotes']['cm']['next_funding']=0
        with self.assertRaisesRegex(ValueError,'fora da janela'):
            self.check(8)

    def test_no_spurious_recovery(self):
        self.due()
        self.frames[14]['quotes']['um']['mark_time']=BASE_MS+9000
        with self.assertRaisesRegex(ValueError,'sem confirmação'):
            self.check(14)

    def test_no_cash_or_reward_for_blocked_entry(self):
        for m in ('um','cm'):
            self.due(m,21,23)
            j=self.job(m,hold=9)
            r=replay(self.spec,self.frames,j)
            self.assertTrue(guarded(r))
            self.assertEqual(r['state'],'cancelled')
            self.assertFalse(r['fills'] or r['teaching_eligible'])
            state=self.book.settle(1,j,r)
            self.assertFalse(state['frozen'])
            self.assertEqual(Decimal(state['balance']),Decimal(j['wallet_start']['balance']))
            self.assertEqual(Decimal(r['account']['funding']),0)

    def test_surprise_before_entry(self):
        j=self.job()
        self.frames[6]['quotes']['um']['next_funding']=self.frames[6]['available']+9000
        r=replay(self.spec,self.frames,j)
        self.assertEqual(r['settled_at'],6)
        self.assertTrue(guarded(r))
        self.assertFalse(r['fills'])

    def test_open_exposure_is_not_forgiven(self):
        j=self.job()
        self.frames[7]['quotes']['um']['next_funding']=self.frames[7]['available']+1000
        r=replay(self.spec,self.frames,j)
        self.assertFalse(r['valid'])
        self.assertTrue(r['fills'])
        self.assertIn('funding crossing',r['reason'])
        self.assertTrue(self.book.settle(1,j,r)['frozen'])

    def test_spot_unchanged_and_derivative_restart(self):
        job=self.job('spot',start=11)
        original=replay(self.spec,self.frames,job)
        self.due()
        self.assertEqual(original,replay(self.spec,self.frames,job))
        self.assertEqual(original['state'],'closed')
        r=replay(self.spec,self.frames,self.job('um',start=14))
        self.assertEqual(r['state'],'closed')
        self.assertEqual(Decimal(r['account']['funding']),0)

    def test_pause_only_affected_market(self):
        self.due()
        with tempfile.TemporaryDirectory() as tmp:
            e=Colony(tmp,self.spec,self.frames,'teste',pop=24,limit=0,arm='base')
            e.step(10,0)
            self.assertTrue(all(a.turns==int(a.market!='um') for a in e.agents.values()))
            e.step(14,20)
            self.assertTrue(all(a.turns==1 for a in e.agents.values() if a.market=='um'))
            e.close(31)

    def test_both_sides_of_pair_must_fit(self):
        self.due('um',40,41)
        with tempfile.TemporaryDirectory() as tmp:
            e=Colony(tmp,self.spec,self.frames,'teste',pop=24,limit=0,arm='base')
            e.advance(5)
            a=next(a for a in e.agents.values() if a.market=='um')
            a.policy=make_policy('um','1',40)
            with patch.object(a.rng,'randint',return_value=8):
                self.assertFalse(e.propose(a,'optimize',{}))
            self.assertFalse(e.pending)
            self.assertEqual(e.c['deferred_funding_um'],1)
            e.close(5)

    def test_old_journal_read_only(self):
        self.due()
        self.assertEqual(classify('ValueError: funding time | T=1429318'),('FUNDING',False))
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            path=d/'tape.um.events.jsonl.gz.rejected'
            with gzip.open(path,'wt') as g:
                for f in self.frames[:11]:
                    q=dict(f['quotes']['um'])
                    q.pop(TAG,None)
                    g.write(json.dumps(dict(kind='sample',market='um',event=q))+'\n')
            before=path.read_bytes()
            line=funding_diagnosis(d,10)[0]
            self.assertIn('USD-M',line)
            self.assertIn('0 ms',line)
            self.assertEqual(before,path.read_bytes())
            path.write_bytes(before[:25])
            self.assertIn('sem amostra',funding_diagnosis(d,10)[0])
