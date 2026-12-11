"""Offline tests. All cognitive/async/lifecycle outputs are fixtures, not R4 results."""
import dataclasses
import hashlib
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from athena_core import (Config, Cost, IntegrationError, Ledger, Lifecycle, Journal,
                         Plan, Outcome, Runtime, SCHEMA)
from athena_fixture import Fixture
from athena_preflight import locate, preflight, collect
from athena_telemetry import make_handler


class Immediate(Fixture):
    def decide(self, agent, context):
        return Plan('calculate', agent.project or f'private-{agent.id}', Cost(work=2))

    def submit(self, job, agent, plan, tick):
        return Outcome('completed', Cost(work=1), 'FIXTURE', (f'fixture:{job}',))


class Delayed(Immediate):
    def submit(self, job, agent, plan, tick):
        self.jobs[job] = tick + self.delay
        return None

    def poll(self, job, tick):
        if tick >= self.jobs[job]:
            del self.jobs[job]
            return Outcome('completed', Cost(work=1), 'FIXTURE')
        return None


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def runtime(self, adapter=None, **kw):
        cfg = Config(population=5, max_population=10, ticks=5, slots=2, checkpoint=1,
                     limit=Cost(work=500, simulations=30))
        return Runtime(dataclasses.replace(cfg, **kw), adapter or Immediate(), self.base / 'run')

    def test_cost_reject_negative_float_and_bool(self):
        for value in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                Cost(work=value)

    def test_reservation_conservation_and_release(self):
        l = Ledger(Cost(10, 5, 2, 50))
        self.assertTrue(l.reserve('a', Cost(5, 3, 1, 40)))
        self.assertFalse(l.reserve('b', Cost(tokens=11)))
        self.assertEqual(l.available, Cost(5, 2, 1, 10))
        self.assertEqual(l.settle('a', Cost(4, 2, 1, 20)), Cost(1, 1, 0, 20))
        self.assertEqual(l.available + l.spent + l.reserved, l.limit)
        with self.assertRaises(IntegrationError):
            l.settle('a', Cost())

    def test_duplicate_reservation_and_overrun_rejected(self):
        l = Ledger(Cost(work=5))
        l.reserve('a', Cost(work=2))
        with self.assertRaises(IntegrationError):
            l.reserve('a', Cost(work=1))
        with self.assertRaises(IntegrationError):
            l.settle('a', Cost(work=3))
        self.assertEqual(l.charge_ceiling('a'), Cost(work=2))

    def test_fair_opportunities_without_ecology(self):
        rt = self.runtime(population=9, slots=2, ticks=9)
        result = rt.run()
        self.assertEqual(result['stats']['decisions'], 18)
        self.assertEqual(set(result['offers_by_agent'].values()), {2})
        self.assertEqual(result['stats']['completed'], 18)
        self.assertEqual(result['budget']['spent']['work'], 36)
        self.assertTrue(result['audit']['verified'])

    def test_no_synthetic_live_claim(self):
        rt = self.runtime()
        rt.run()
        frame = json.loads((rt.output / 'last_frame.json').read_text())
        self.assertEqual(frame['schema'], SCHEMA)
        self.assertEqual(frame['mode'], 'fixture')
        self.assertFalse(frame['scientific_campaign'])
        self.assertFalse(frame['cinematic_contract_verified'])
        self.assertFalse(any(k in frame for k in ('finance', 'climate', 'water', 'terrain')))
        self.assertEqual(sum(a['activity'] is not None for a in frame['ants']), 2)

    def test_persistent_project_id_and_idle_agent(self):
        rt = self.runtime(population=3, slots=1, ticks=6)
        rt.run()
        for a in rt.agents.values():
            self.assertEqual(a.project, f'private-{a.id}')
            self.assertEqual(a.completed, 2)
        self.assertEqual(sum(a['activity'] is not None for a in rt.current_frame['ants']), 1)

    def test_pending_not_rescheduled_and_results_polled(self):
        rt = self.runtime(Delayed(async_delay=2), population=1, slots=1, ticks=3)
        r = rt.run()
        self.assertEqual(r['stats']['decisions'], 2)
        self.assertEqual(r['stats']['completed'], 1)
        self.assertEqual(r['stats']['unknown_cost'], 1)  # pending at end
        self.assertEqual(r['budget']['reserved'], Cost().json())
        self.assertEqual(r['budget']['spent']['work'], 5)

    def test_timeout_charges_ceiling_no_fake_refund(self):
        rt = self.runtime(Delayed(async_delay=50), population=1, slots=1, ticks=3, max_wait=2)
        r = rt.run()
        self.assertEqual(r['stats']['timeouts'], 1)
        self.assertEqual(r['stats']['unknown_cost'], 2)
        self.assertEqual(r['stats']['completed'], 0)
        self.assertEqual(r['budget']['spent']['work'], 6)

    def test_budget_exhausted_does_not_dispatch_unfunded(self):
        rt = self.runtime(population=2, slots=2, ticks=5, limit=Cost(work=2))
        r = rt.run()
        self.assertEqual(r['status'], 'budget_exhausted')
        self.assertEqual(r['stats']['dispatched'], 0)
        self.assertEqual(r['stats']['rejected_budget'], 2)
        self.assertEqual(r['budget']['spent']['work'], 2)

    def test_llm_is_explicit_consult_only(self):
        with self.assertRaises(IntegrationError):
            Plan('calculate', 'p', Cost(work=1, api_calls=1, tokens=10)).validate()
        with self.assertRaises(IntegrationError):
            Plan('consult', 'p', Cost(work=1, tokens=10)).validate()
        Plan('consult', 'p', Cost(work=1, api_calls=1, tokens=10)).validate()

    def test_unfunded_consult_no_submit(self):
        class Consult(Immediate):
            def decide(self, agent, context):
                return Plan('consult', 'p', Cost(work=1, api_calls=1, tokens=20))
            def submit(self, *args):
                raise AssertionError('unfunded consult was dispatched')
        rt = self.runtime(Consult())
        r = rt.run()
        self.assertEqual(r['stats']['dispatched'], 0)
        self.assertGreater(r['stats']['rejected_budget'], 0)
        self.assertEqual(r['status'], 'tick_limit')

    def test_mock_consult_reservation_and_settlement(self):
        class Consult(Immediate):
            def decide(self, agent, context):
                return Plan('consult', 'p', Cost(work=2, api_calls=1, tokens=100))
            def submit(self, job, agent, plan, tick):
                return Outcome('completed', Cost(work=1, api_calls=1, tokens=32), 'MOCK only')
        rt = self.runtime(Consult(), population=1, slots=1, ticks=1,
                          limit=Cost(work=10, api_calls=1, tokens=100))
        r = rt.run()
        self.assertEqual(r['budget']['spent']['tokens'], 32)
        self.assertEqual(r['budget']['available']['tokens'], 68)
        self.assertEqual(r['budget']['spent']['api_calls'], 1)
        self.assertFalse(json.loads((rt.output / 'manifest.json').read_text())['real_api'])

    def test_adapter_overrun_stops_and_records_reported_amount(self):
        class Overrun(Immediate):
            def submit(self, job, agent, plan, tick):
                return Outcome('completed', Cost(work=3), 'FIXTURE')
        rt = self.runtime(Overrun())
        r = rt.run()
        self.assertEqual(r['status'], 'adapter_or_runtime_error')
        self.assertEqual(r['stats']['unknown_cost'], 1)
        self.assertEqual(r['stats']['completed'], 0)
        events = [json.loads(x) for x in (rt.output / 'runtime_events.jsonl').read_text().splitlines()]
        overrun = next(x for x in events if x['event'] == 'reported_overrun')
        self.assertEqual(overrun['payload']['reported']['work'], 3)
        self.assertEqual(overrun['payload']['reserved']['work'], 2)

    def test_exception_not_serialized_as_secret(self):
        class Broken(Immediate):
            def submit(self, *args):
                raise ValueError('TEST_SECRET_NOT_FOR_LOGGING')
        rt = self.runtime(Broken())
        r = rt.run()
        self.assertEqual(r['status'], 'adapter_or_runtime_error')
        self.assertEqual(r['error_type'], 'ValueError')
        self.assertEqual(r['stats']['unknown_cost'], 1)
        for p in rt.output.iterdir():
            self.assertNotIn('TEST_SECRET_NOT_FOR_LOGGING', p.read_text())

    def test_birth_cap_parent_and_generation(self):
        class Born(Immediate):
            def lifecycle(self, tick, agents):
                return (Lifecycle('birth', 1, 'fixture-evidence'),)
        rt = self.runtime(Born(), population=1, max_population=2, ticks=3)
        r = rt.run()
        self.assertEqual(r['population'], 2)
        self.assertEqual(r['stats']['births'], 1)
        self.assertEqual(rt.agents[2].parent, 1)
        self.assertEqual(rt.agents[2].generation, 1)
        self.assertLessEqual(r['budget']['spent']['work'], r['budget']['limit']['work'])

    def test_retirement_extinction_and_pending_release(self):
        class Retire(Delayed):
            def lifecycle(self, tick, agents):
                return (Lifecycle('retire', 1, 'fixture-evidence'),)
        rt = self.runtime(Retire(async_delay=20), population=1, slots=1)
        r = rt.run()
        self.assertEqual(r['status'], 'extinct')
        self.assertEqual(r['population'], 0)
        self.assertEqual(r['stats']['retirements'], 1)
        self.assertEqual(r['stats']['unknown_cost'], 1)
        self.assertEqual(r['budget']['reserved'], Cost().json())

    def test_journal_tamper_and_truncation(self):
        rt = self.runtime()
        r = rt.run()
        path = rt.output / 'runtime_events.jsonl'
        rows = path.read_text().splitlines()
        row = json.loads(rows[0]); row['payload']['population'] = 999
        path.write_text('\n'.join([json.dumps(row)] + rows[1:]) + '\n')
        with self.assertRaises(IntegrationError):
            Journal.audit(path, r['audit']['tail'])
        path.write_text('\n'.join(rows[:-1]) + '\n')
        with self.assertRaises(IntegrationError):
            Journal.audit(path, r['audit']['tail'])

    def test_no_overwrite_existing_run_and_no_resume(self):
        rt = self.runtime()
        rt.run()
        with self.assertRaises(FileExistsError):
            self.runtime()
        with self.assertRaises(IntegrationError):
            rt.run()

    def test_nonfixture_adapter_gate(self):
        fake = Immediate(); fake.mode = 'live'
        with self.assertRaises(IntegrationError):
            self.runtime(fake)
        self.assertFalse((self.base / 'run').exists())

    def test_preflight_missing_and_wrong_hash(self):
        result = preflight(self.base, download_dir=self.base)
        self.assertFalse(result['sources_ready'])
        wrong = self.base / 'wrong'; wrong.write_bytes(b'wrong')
        self.assertFalse(locate([wrong], '0'*64)['verified'])
        with self.assertRaises(ValueError):
            collect(result, self.base / 'not_created.zip')
        self.assertFalse((self.base / 'not_created.zip').exists())

    def test_mock_verified_source_collection_and_no_overwrite(self):
        # Exact hash checks with artificial files, NOT the real R4/Cinematic sources.
        original = self.base / 'r4.zip'; panel = self.base / 'cinematic.html'
        member = b'fixture code'; panel.write_bytes(b'<html>fixture</html>')
        with zipfile.ZipFile(original, 'w') as z:
            z.writestr('source.py', member)
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        with patch('athena_preflight.R4_SHA', sha(original)), \
             patch('athena_preflight.PANEL_SHA', sha(panel)), \
             patch('athena_preflight.MEMBERS', {'source.py': hashlib.sha256(member).hexdigest()}):
            r = preflight(self.base, original, panel, self.base)
            self.assertTrue(r['sources_ready']); self.assertFalse(r['r4_port_ready'])
            dst = self.base / 'bundle.zip'; collect(r, dst)
            with zipfile.ZipFile(dst) as z:
                self.assertEqual(len(z.namelist()), 3)
            with self.assertRaises(FileExistsError):
                collect(r, dst)
            panel.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                collect(r, self.base / 'tampered.zip')

    def test_http_native_snapshot_and_missing_routes(self):
        rt = self.runtime(); rt.run()
        snapshot = rt.output / 'last_frame.json'
        with ThreadingHTTPServer(('127.0.0.1', 0), make_handler(snapshot)) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            self.addCleanup(worker.join, 2)
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                for route in ['/world', '/state']:
                    with urllib.request.urlopen(base+route, timeout=3) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(json.load(response)['mode'], 'fixture')
                with urllib.request.urlopen(base+'/', timeout=3) as response:
                    self.assertIn('not implemented', json.load(response)['notice'])
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base+'/vendor/three.min.js', timeout=3)
                self.assertEqual(error.exception.code, 404)
                snapshot.unlink()
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base+'/state', timeout=3)
                self.assertEqual(error.exception.code, 503)
            finally:
                server.shutdown(); worker.join(2)

    def test_deterministic_fixture_journal_same_seed(self):
        cfg = Config(population=12, max_population=12, ticks=8, slots=5,
                     limit=Cost(work=500, simulations=100))
        a = Runtime(cfg, Fixture(seed=42), self.base/'a').run()
        b = Runtime(cfg, Fixture(seed=42), self.base/'b').run()
        self.assertEqual(a['audit']['tail'], b['audit']['tail'])
        self.assertEqual(a['stats'], b['stats'])


if __name__ == '__main__':
    unittest.main()
