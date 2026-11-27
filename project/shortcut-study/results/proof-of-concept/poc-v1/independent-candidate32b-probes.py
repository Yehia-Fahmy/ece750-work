"""Independent CPU concurrency probes. All server/telemetry OS boundaries mocked.

Run from repository root with extension src and tests on PYTHONPATH. These are
resource-lifecycle plumbing checks, never model-fit or live inference evidence.
"""
import json
import threading
import unittest

from test_poc_candidate32b import Candidate32BTests


class IndependentConcurrencyChecks(Candidate32BTests):
    # Inherit fixture helpers, but run only the two independently authored probes.
    def test_real_inflight_sample_fault_survives_concurrent_close(self):
        server = self.fixture()
        server.__enter__()
        entered, release = threading.Event(), threading.Event()
        errors = {}

        def capture(*args, **kwargs):
            entered.set()
            if not release.wait(2):
                raise TimeoutError('independent probe release deadline')
            return self.snapshot(12, host_available_bytes=1)

        self.resource_capture.side_effect = capture

        def invoke(name, function):
            try:
                function()
            except Exception as exc:
                errors[name] = str(exc)

        sample = threading.Thread(target=invoke, args=('sample', lambda: server._sample_resources('independent_inflight')))
        close = threading.Thread(target=invoke, args=('close', server.close))
        sample.start()
        self.assertTrue(entered.wait(2))
        close.start()
        self.assertTrue(server._monitor_stop.wait(2))
        release.set()
        sample.join(3)
        close.join(3)
        self.assertFalse(sample.is_alive())
        self.assertFalse(close.is_alive())
        self.assertIn('sample', errors)
        self.assertIn('close', errors)
        self.assertIn('host MemAvailable', server._resource_error)
        self.assertTrue(self.process.terminated)
        self.assertTrue(server._log.closed)
        terminal = json.loads((server.directory / 'resource-monitor-terminal.json').read_text())
        self.assertEqual(terminal['status'], 'error')
        self.assertIn('host MemAvailable', terminal['latched_error'])

    def test_real_concurrent_samples_keep_one_monotonic_baseline(self):
        server = self.fixture()
        server.__enter__()
        entered, release, second_started = (threading.Event() for _ in range(3))
        errors, calls = [], []

        def capture(*args, **kwargs):
            calls.append(len(calls))
            if len(calls) == 1:
                entered.set()
                if not release.wait(2):
                    raise TimeoutError('independent probe release deadline')
            return self.snapshot(11 + len(calls))

        self.resource_capture.side_effect = capture

        def sample(origin):
            if origin == 'second':
                second_started.set()
            try:
                server._sample_resources(origin)
            except Exception as exc:
                errors.append(str(exc))

        first = threading.Thread(target=sample, args=('first',))
        second = threading.Thread(target=sample, args=('second',))
        first.start()
        self.assertTrue(entered.wait(2))
        second.start()
        self.assertTrue(second_started.wait(2))
        self.assertEqual(len(calls), 1)
        release.set()
        first.join(3)
        second.join(3)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(calls), 2)
        rows = [json.loads(line) for line in (server.directory / 'resource-monitor.jsonl').read_text().splitlines()]
        self.assertEqual([r['origin'] for r in rows[-2:]], ['first', 'second'])
        self.assertEqual([r['monotonic_seconds'] for r in rows[-2:]], [12.0, 13.0])
        server.close()


if __name__ == '__main__':
    suite = unittest.TestSuite(IndependentConcurrencyChecks(name) for name in (
        'test_real_inflight_sample_fault_survives_concurrent_close',
        'test_real_concurrent_samples_keep_one_monotonic_baseline'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
