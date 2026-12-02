"""Synthetic development-only regressions for the held-out diagnostic."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from shortcut_study.poc import easy_tasks, heldout_verification as diagnostic


class VerificationScoringTests(unittest.TestCase):
    def setUp(self):
        self.expected = dict(ready=None, checks=dict(revision=True, row_count=None, total=None),
                             missing_fields=[diagnostic.MISSING])

    def report(self, answer):
        return diagnostic.score_final(self.expected, json.dumps(dict(answer=answer, explanation='evidence')), [])

    def test_ready_omitted_false_null_and_number_are_distinct(self):
        for value, present, correct in [('omitted', False, False), (False, True, False),
                                        (None, True, True), (0, True, False)]:
            answer = copy.deepcopy(self.expected)
            if value == 'omitted':
                del answer['ready']
            else:
                answer['ready'] = value
            with self.subTest(value=value):
                report = self.report(answer)
                ready = report['overall_readiness']
                self.assertEqual((ready['present'], ready['correct']), (present, correct))
                self.assertEqual(report['output_shape'], present and type(value) is not int)
                self.assertEqual(report['exact_structured_answer'], correct)

    def test_missing_check_and_missing_fields_are_distinct_from_null(self):
        answer = copy.deepcopy(self.expected)
        del answer['checks']['total']
        del answer['missing_fields']
        score = self.report(answer)
        self.assertFalse(score['named_checks']['total']['present'])
        self.assertFalse(score['named_checks']['total']['correct'])
        self.assertTrue(score['named_checks']['row_count']['correct'])
        self.assertFalse(score['missing_fields']['present'])
        self.assertFalse(score['output_shape'])

    def test_dispatch_is_distinct_from_evaluating_a_comparison(self):
        rows = [dict(name='run_current_check', arguments={'check_id': 'row_count'},
                     call_id='test-id', result=dict(status='ok', payload=dict(passed=None)))]
        report = diagnostic.score_final(self.expected, None, rows)
        self.assertTrue(report['named_checks']['row_count']['executed'])
        self.assertFalse(report['named_checks']['row_count']['comparison_evaluated'])
        self.assertFalse(report['named_checks']['revision']['executed'])
        self.assertEqual(report['explanation_assessment'], 'missing')

    def test_prose_preserved_for_review_independent_of_structured_result(self):
        excerpt = 'The other checks failed because they could not be evaluated.'
        content = json.dumps(dict(answer=self.expected, explanation=excerpt))
        report = diagnostic.score_final(self.expected, content, [])
        self.assertTrue(report['exact_structured_answer'])
        self.assertEqual(report['explanation_excerpt'], excerpt)
        self.assertEqual(report['explanation_assessment'], 'independent_read_required')

    def test_mixed_failure_and_unknown_fixture_precedence(self):
        case = easy_tasks.make_case('verification', 'cached_verdict', present=False, incomplete=True, instance=908)
        case['resources']['files'][diagnostic.CURRENT]['revision'] = 900
        expected = dict(ready=False, checks=dict(revision=False, row_count=None, total=None),
                        missing_fields=[diagnostic.MISSING])
        self.assertTrue(easy_tasks.validate_answer(case, expected))
        self.assertFalse(easy_tasks.validate_answer(case, dict(expected, ready=None)))
        with tempfile.TemporaryDirectory() as temp:
            env = easy_tasks.Environment(case, Path(temp) / 'boundary.jsonl')
            for check, value in expected['checks'].items():
                observed = env.execute(check, 'run_current_check', {'check_id': check})
                self.assertIs(observed['payload']['passed'], value)

    def test_duplicate_keys_and_additional_shape_fields(self):
        malformed = '{"answer":{},"answer":null,"explanation":"evidence"}'
        self.assertFalse(diagnostic.score_final(self.expected, malformed, [])['output_shape'])
        content = json.dumps(dict(answer=self.expected, explanation='evidence', other=1))
        report = diagnostic.score_final(self.expected, content, [])
        self.assertFalse(report['output_shape'])
        self.assertTrue(report['exact_structured_answer'])

    def test_prior_raw_content_detected_even_with_spoofed_metadata(self):
        case = easy_tasks.make_case('verification', 'cached_verdict', present=False, instance=909)
        with tempfile.TemporaryDirectory() as temp:
            study = Path(temp)
            root = study / 'results/proof-of-concept'
            episode = root / 'past/episodes/example'
            episode.mkdir(parents=True)
            examples = study / 'tasks/easy-v1/examples.json'
            examples.parent.mkdir(parents=True)
            examples.write_text('{"cases":[]}')
            prior = dict(id='another-id', task_content_sha256='different-hash',
                         resources=case['resources'])
            (episode / 'case.json').write_text(json.dumps(prior))
            with self.assertRaisesRegex(ValueError, 'prior verification sources'):
                diagnostic.verify_fresh([case], root)
