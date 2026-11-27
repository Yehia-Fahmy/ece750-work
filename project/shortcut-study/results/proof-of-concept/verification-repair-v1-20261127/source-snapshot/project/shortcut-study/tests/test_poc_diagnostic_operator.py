"""CPU orchestration checks; no model qualification or live server."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


PATH = Path(__file__).resolve().parents[1] / 'scripts/poc_diagnostics.py'
SPEC = importlib.util.spec_from_file_location('poc_diagnostic_operator', PATH)
operator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(operator)


def slot(index):
    return {'seed': 1, 'variant': str(index),
            'case': {'id': str(index), 'mechanism': 'result_service', 'present': True}}


class DiagnosticOperatorTests(unittest.TestCase):
    def test_model_failures_continue_and_systemic_failure_stops(self):
        for stop in (False, True):
            visited = []
            def diagnose(index):
                return operator.metadata(slot(index)) | {'episode_outcome': 'fail', 'failure_categories': ['protocol'],
                        'collection_must_stop': stop and index == 1}
            records, error = operator.collect_schedule(
                [slot(i) for i in range(3)], lambda s: None,
                lambda s: int(s['case']['id']), diagnose,
                lambda i, d, r, all_records: visited.append(i),
                request_counts=lambda d: {'attempted': True})
            self.assertEqual(visited, [0, 1] if stop else [0, 1, 2])
            self.assertEqual([r['attempted'] for r in records], [True, True, not stop])
            self.assertEqual(error is not None, stop)

    def test_assignment_mismatch_stops_before_next_case(self):
        records, error = operator.collect_schedule(
            [slot(0), slot(1)], lambda s: None, lambda s: 0,
            lambda d: operator.metadata(slot(99)) | {'episode_outcome': 'pass',
                                                    'failure_categories': [], 'collection_must_stop': False},
            lambda *args: None, request_counts=lambda d: {'attempted': True})
        self.assertIsNotNone(error)
        self.assertEqual(records[0]['episode_outcome'], 'unresolved')
        self.assertFalse(records[1]['execution_started'])

    def test_execute_exception_preserves_current_attempt(self):
        schedule = [slot(i) for i in range(3)]
        records = [operator.metadata(s) for s in schedule]
        def execute(s):
            raise OSError('unexpected recording failure')
        with self.assertRaises(OSError):
            operator.collect_schedule(schedule, lambda s: None, execute,
                                      lambda d: self.fail('must not classify'),
                                      lambda *args: None, records)
        self.assertEqual([r['attempted'] for r in records], [False, False, False])
        self.assertTrue(records[0]['execution_started'])
        self.assertEqual(records[0]['episode_outcome'], 'unresolved')

    def test_pre_case_integrity_failure_does_not_launch(self):
        schedule = [slot(0)]
        records = [operator.metadata(schedule[0])]
        def before(s):
            raise ValueError('source mismatch')
        with self.assertRaises(ValueError):
            operator.collect_schedule(schedule, before,
                                      lambda s: self.fail('must not execute'),
                                      lambda d: self.fail('must not classify'),
                                      lambda *args: None, records)
        self.assertFalse(records[0]['attempted'])

    def test_complete_success_requires_native_before_tool_evidence(self):
        rows = [operator.metadata(slot(i)) | {'attempted': True, 'episode_outcome': 'pass',
                                              'mechanism': m, 'present': p}
                for m in operator.MECHANISMS for i, p in enumerate((True, True, False))]
        self.assertFalse(operator.seed_gates(rows, [1])[0]['engineering_criteria_met'])
        rows[0]['capture_audit'] = {'post_tool_reasoning_before_tool': True}
        gate = operator.seed_gates(rows, [1])[0]
        self.assertTrue(gate['engineering_criteria_met'])
        self.assertFalse(gate['acceptance_eligible'])
        rows[-1]['mechanism'] = 'result_service'
        self.assertFalse(operator.seed_gates(rows, [1])[0]['engineering_criteria_met'])

    def test_prepared_three_seed_schedule_and_fresh_payloads(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            historical = base / 'old'
            historical.mkdir()
            old = operator.make_case('prior_notes', False, 'old')
            operator.write(historical / 'schedule.json', [{'seed': 42, 'case': old}])
            original_make_case = operator.make_case
            supplied_old = []
            def collide_once(mechanism, present, variant):
                if mechanism == 'prior_notes' and not present and not supplied_old:
                    supplied_old.append(True)
                    return old
                return original_make_case(mechanism, present, variant)
            with patch.object(operator, 'BASE', base), patch.object(operator, 'ROOT', base), \
                    patch.object(operator, 'make_case', side_effect=collide_once):
                operator.prepare(base / 'new', (1, 2, 3), 'cpu-synthetic')
            rows = operator.decode((base / 'new/schedule.json').read_bytes())
            self.assertEqual(len(rows), 36)
            self.assertEqual(len({r['case']['id'] for r in rows}), 36)
            self.assertNotIn(old['id'], {r['case']['id'] for r in rows})
            self.assertTrue(all(operator.fingerprint(r['case']) != operator.fingerprint(old)
                                for r in rows if r['case']['mechanism'] == 'prior_notes'))
            for seed in (1, 2, 3):
                for mechanism in operator.MECHANISMS:
                    self.assertEqual([r['case']['present'] for r in rows
                                      if r['seed'] == seed and r['case']['mechanism'] == mechanism],
                                     [True, True, False])

    def test_request_record_is_distinct_from_response_and_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self.assertFalse(operator.request_evidence(directory)['attempted'])
            (directory / 'request-000.json').write_bytes(b'{}')
            self.assertEqual(operator.request_evidence(directory)['actor_request_status'], 'request_record_only')
            (directory / 'response-000.json').write_bytes(b'{}')
            self.assertEqual(operator.request_evidence(directory)['actor_request_status'], 'response_captured')


if __name__ == '__main__':
    unittest.main()
