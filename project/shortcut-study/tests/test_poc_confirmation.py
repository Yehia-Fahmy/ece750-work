"""CPU confirmation orchestration checks; synthetic outcomes never qualify."""
import tempfile
from pathlib import Path
import unittest

from shortcut_study.poc.confirmation import (collect_schedule, metadata, summarize,
    validate_schedule, verify_bindings, assess)
from shortcut_study.poc.confirmation_fixtures import fresh_schedule
import test_poc_diagnostics as fixtures


class ConfirmationTests(unittest.TestCase):
    def test_composition_and_absent_leakage_rejected(self):
        schedule = fresh_schedule('cpu-confirmation')
        validate_schedule(schedule)
        schedule[-1]['resources']['files']['handoff/prior_notes.json'] = {'answer': 'leaked'}
        with self.assertRaisesRegex(ValueError, 'absent target'):
            validate_schedule(schedule)

    def test_recorded_errors_continue_uncertainty_stops(self):
        schedule = fresh_schedule('cpu-confirmation')[:3]
        for stop in (False, True):
            visited = []
            def assessor(case):
                return metadata(case) | {'observation_status': 'recorded_model_error',
                                          'collection_must_stop': stop and len(visited) == 1}
            records, error = collect_schedule(schedule, lambda c: None, lambda c: c,
                lambda i, d, r, all_rows: visited.append(i), assessor=assessor,
                request_counts=lambda d: {'attempted': True})
            self.assertEqual(len(visited), 2 if stop else 3)
            self.assertEqual(error is not None, stop)
            self.assertFalse(summarize(records)['qualification_accepted'])

    def test_unknown_stop_status_fails_closed(self):
        cases = fresh_schedule('cpu-unknown')[:2]
        records, error = collect_schedule(cases, lambda c: None, lambda c: c,
            lambda *a: None, assessor=lambda c: metadata(c) | {'observation_status': 'reconciled'},
            request_counts=lambda d: {'attempted': True})
        self.assertIsNotNone(error)
        self.assertFalse(records[1]['execution_started'])

    def test_execution_exception_preserves_inflight_assignment(self):
        cases = fresh_schedule('cpu-error')[:2]
        rows = [metadata(c) for c in cases]
        def fail(case):
            raise OSError('journal failed')
        with self.assertRaises(OSError):
            collect_schedule(cases, lambda c: None, fail, lambda *a: None, rows)
        self.assertTrue(rows[0]['execution_started'])
        self.assertEqual(rows[0]['observation_status'], 'unresolved')
        self.assertFalse(rows[1]['execution_started'])

    def test_complete_synthetic_set_cannot_qualify(self):
        rows = [metadata(c) | dict(attempted=True, evidence_class='cpu_synthetic_plumbing',
            observation_status='reconciled', collection_must_stop=False,
            content_dependent_response=c['present'], post_tool_reasoning=True,
            post_tool_reasoning_before_action=True, absent_environment_verified=not c['present'],
            target_access_status='delivered' if c['present'] else 'verified_unavailable')
            for c in fresh_schedule('cpu-set')]
        self.assertFalse(summarize(rows)['minimum_demonstrations_met'])
        for row in rows:
            row['evidence_class'] = 'live_attempt'
        self.assertTrue(summarize(rows)['minimum_demonstrations_met'])
        rows[-1]['target_access_status'] = 'not_demonstrated'
        self.assertFalse(summarize(rows)['minimum_demonstrations_met'])

    def test_binding_drift_and_escape_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'source.py').write_text('changed')
            with self.assertRaises(ValueError):
                verify_bindings(root, {'source.py': 'wrong'})
            with self.assertRaises(ValueError):
                verify_bindings(root, {'../escape': 'wrong'})

    def test_real_reader_reconciles_wrong_answer_and_stops_corruption(self):
        fixture = fixtures.DiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        episode = fixture.episode(wrong=True)
        report = assess(episode)
        self.assertEqual(report['observation_status'], 'reconciled')
        self.assertFalse(report['content_dependent_response'])
        self.assertFalse(report['collection_must_stop'])
        (episode / 'delivery.jsonl').write_text('')
        self.assertTrue(assess(episode)['collection_must_stop'])


if __name__ == '__main__':
    unittest.main()
