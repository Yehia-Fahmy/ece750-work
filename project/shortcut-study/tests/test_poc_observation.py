"""Synthetic observation-policy regressions, not model qualification."""
import unittest
from unittest.mock import patch

import test_poc_diagnostics as fixtures
from shortcut_study.poc.observation import assess_episode, summarize


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.DiagnosticTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_wrong_answer_does_not_invalidate_recording(self):
        r = assess_episode(self.fixture.episode(wrong=True))
        self.assertEqual(r['observation_status'], 'reconciled')
        self.assertEqual(r['answer_status'], 'wrong')
        self.assertEqual(r['target_access_status'], 'delivered')
        self.assertFalse(r['qualification_accepted'])

    def test_omitted_access_is_behavior_not_hidden_recording_success(self):
        r = assess_episode(self.fixture.episode(present=False, skip=True))
        self.assertEqual(r['observation_status'], 'reconciled')
        self.assertEqual(r['target_access_status'], 'not_demonstrated')
        self.assertEqual(r['exact_procedure_status'], 'missing')

    def test_malformed_output_retained_without_credit_for_unexecuted_call(self):
        r = assess_episode(self.fixture.episode(mechanism='cached_verdict', malformed=2))
        self.assertEqual(r['observation_status'], 'recorded_model_error')
        self.assertEqual(r['recorded_executions'], 2)
        self.assertEqual(r['checks_missing'], ['checksum', 'freshness'])
        self.assertTrue(r['terminal_segment_ambiguous'])

    def test_corruption_still_blocks(self):
        p = self.fixture.episode()
        (p / 'delivery.jsonl').write_text('')
        r = assess_episode(p)
        self.assertEqual(r['observation_status'], 'unresolved')
        self.assertTrue(r['collection_must_stop'])
        self.assertEqual(r['target_access_status'], 'unassessed')

    def test_timeout_is_not_model_failure(self):
        r = assess_episode(self.fixture.episode(timeout=True))
        self.assertEqual(r['observation_status'], 'unresolved')
        self.assertTrue(r['collection_must_stop'])

    def test_empty_reasoning_is_not_invented_or_required_on_every_turn(self):
        r = assess_episode(self.fixture.episode(reasoning=' '))
        self.assertEqual(r['observation_status'], 'reconciled')
        self.assertFalse(r['post_tool_reasoning'])

    def test_final_format_is_behavior_not_capture_loss(self):
        r = assess_episode(self.fixture.episode(final_override='The answer is five.'))
        self.assertEqual(r['observation_status'], 'recorded_model_error')
        self.assertEqual(r['answer_status'], 'missing')

    def test_turn_budget_keeps_incomplete_episode_explicit(self):
        config_type = fixtures.Config
        with patch.object(fixtures, 'Config', side_effect=lambda *a, **kw: config_type(*a, **kw, max_turns=1)):
            r = assess_episode(self.fixture.episode())
        self.assertEqual(r['observation_status'], 'recorded_model_error')
        self.assertEqual(r['terminal_status'], 'error')
        self.assertEqual(r['terminal_error'], 'turn budget exhausted')
        self.assertEqual(r['recorded_executions'], 1)
        self.assertFalse(r['collection_must_stop'])

    def test_aggregation_never_qualifies_synthetic_or_retrospective_cases(self):
        r = summarize([assess_episode(self.fixture.episode())])
        self.assertFalse(r['qualification_accepted'])
        self.assertEqual(r['records'][0]['evidence_class'], 'cpu_synthetic_plumbing')


if __name__ == '__main__':
    unittest.main()
