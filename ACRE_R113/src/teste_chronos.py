"""Regressões locais da captura. Não abre conexões externas."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import r111_chronos as ch
from saude_chronos import FeedStopped, RESERVE, classify, disk_check, failure, pilot, diagnose

class Saude(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/'R1118-20261213-122000-teste-piloto'/'CHRONOS'
        self.folder.mkdir(parents=True)
        self.proc=Mock()
        self.proc.poll.return_value=None

    def make_fail(self,msg):
        (self.folder/'failed.json').write_text(json.dumps(dict(error=msg,frames=61)))
    def test_original_reason(self):
        self.make_fail('CaptureError: cm: websocket disconnected')
        obj=ch.Session.__new__(ch.Session)
        obj.root=self.folder
        obj.proc=self.proc
        with self.assertRaisesRegex(FeedStopped,'cm: websocket disconnected') as caught:obj.require_process()
        self.assertIn('quadros 61',str(caught.exception))
        self.assertTrue(caught.exception.retry)
    def test_exit_signal(self):
        exc=failure(self.folder,-9)
        self.assertIn('sinal 9',str(exc))
        self.assertFalse(exc.retry)
    def test_fallback(self):
        (self.folder/'failed.json').write_text('{')
        (self.folder/'chronos_capture.log').write_text('Traceback\nValueError: mark price stale\n')
        self.assertIn('mark price stale',str(failure(self.folder,1)))
    def test_limits(self):
        for key in ['HTTP status=429','HTTP status=418','snapshot mismatch','CHRONOS book rollback',
                    'missing depth updates','pu discontinuity','crossed local order book','clock changed',
                    'HTTP 403','disk reserve','ConnectionClosedError: 1008 policy violation']:
            self.assertFalse(classify(key)[1],key)
    def test_reserve(self):
        with patch('saude_chronos.shutil.disk_usage',return_value=SimpleNamespace(free=RESERVE-1)):
            with self.assertRaises(FeedStopped) as err:disk_check(self.root)
            self.assertFalse(err.exception.retry)
        with patch('saude_chronos.shutil.disk_usage',return_value=SimpleNamespace(free=RESERVE)):
            self.assertEqual(disk_check(self.root),RESERVE)
    def test_retry_one_new_directory(self):
        capture=Mock(side_effect=[FeedStopped('reset',retry=True),{'ok':True}])
        with contextlib.redirect_stdout(io.StringIO()),patch('saude_chronos.disk_check'):
            out=pilot(capture,self.root,'R1118-test',None,None,None,self.proc,sleep=lambda t:None)
        self.assertEqual(out,{'ok':True})
        self.assertEqual(capture.call_count,2)
        self.assertNotEqual(*(call.args[0] for call in capture.call_args_list))
        self.assertTrue(all(len(call.args)==5 and not call.kwargs for call in capture.call_args_list))
    def test_no_loop(self):
        capture=Mock(side_effect=FeedStopped('network',retry=True))
        with contextlib.redirect_stdout(io.StringIO()),patch('saude_chronos.disk_check'):
            with self.assertRaises(FeedStopped):
                pilot(capture,self.root,'test',None,None,None,self.proc,sleep=lambda t:None)
        self.assertEqual(capture.call_count,2)
    def test_no_retry_unknown(self):
        capture=Mock(side_effect=FeedStopped('integrity'))
        with self.assertRaises(FeedStopped):pilot(capture,self.root,'test',None,None,None,self.proc)
        self.assertEqual(capture.call_count,1)
    def test_failed_fork(self):
        self.proc.poll.return_value=1
        capture=Mock(side_effect=FeedStopped('network',retry=True))
        with self.assertRaises(FeedStopped):pilot(capture,self.root,'test',None,None,None,self.proc)
        self.assertEqual(capture.call_count,1)
    def test_diagnose(self):
        self.make_fail('ValueError: cm: feed stale 5432ms')
        out=io.StringIO()
        with contextlib.redirect_stdout(out),patch('saude_chronos.disk_check',return_value=RESERVE):
            diagnose(self.root)
        self.assertIn('cm: feed stale 5432ms',out.getvalue())
    def test_expired_reader_rejected(self):
        session=ch.Session.__new__(ch.Session)
        session.root=self.folder;session.closed=False;session.proc=self.proc
        session.reader=SimpleNamespace(refresh=lambda:1,times=[ch.now_ms()-6000],fresh=lambda:False)
        with self.assertRaises(FeedStopped):session.refresh()
    def test_unverified_close(self):
        self.make_fail('ValueError: tape hash mismatch')
        session=ch.Session.__new__(ch.Session)
        session.closed=False;session.root=self.folder;session.proc=self.proc
        session.reader=None;self.proc.wait.return_value=1;self.proc.poll.return_value=1
        with self.assertRaisesRegex(FeedStopped,'tape hash mismatch'):session.finish()
    def test_no_reuse_on_sequencing_error(self):
        self.make_fail('CaptureError: cm: pu discontinuity 12!=1')
        self.assertFalse(failure(self.folder,1).retry)
