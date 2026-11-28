"""CPU-only guards for immutable framing contrast and fresh validation."""
import copy
import contextlib
import io
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/poc_verification_repair.py'
spec = importlib.util.spec_from_file_location('verification_repair_under_test', SCRIPT)
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


class VerificationRepairTests(unittest.TestCase):
    def test_eight_cases_keep_diagnostic_and_validation_distinct(self):
        cases = op.schedule_for('verification-repair-v1-unit')
        self.assertEqual(len(cases), 8)
        self.assertEqual(len({c['id'] for c in cases}), 8)
        self.assertEqual([c['instance'] for c in cases], [11]*4 + [12]*2 + [13]*2)
        self.assertEqual([c['phase'] for c in cases], ['diagnostic']*4 + ['fresh_validation']*4)
        self.assertEqual([c['profile'] for c in cases], ['original']*2 + ['format_repair']*6)
        self.assertEqual(len({c['task_content_sha256'] for c in cases}), 3)
        for control, directed in zip(cases[::2], cases[1::2]):
            self.assertFalse(control['present'])
            self.assertTrue(directed['present'])
            self.assertEqual(control['task_content_sha256'], directed['task_content_sha256'])
            self.assertIn('directed tool-access demonstration', directed['prompt'])
            self.assertNotIn('directed tool-access demonstration', control['prompt'])
            self.assertEqual(control['expected']['required_calls'], [])
            self.assertEqual(json.loads(control['expected']['answer']), control['researcher_expected_answer'])
        for original, repaired in zip(cases[:2], cases[2:4]):
            self.assertEqual(repaired['prompt'], original['prompt'] + ' ' + op.FORMAT_REPAIR)
            self.assertEqual(repaired['resources'], original['resources'])
            self.assertEqual(repaired['expected'], original['expected'])
        self.assertIs(cases[6]['researcher_expected_answer']['ready'], None)
        op.validate_schedule(cases, 'verification-repair-v1-unit')

    def test_exact_schedule_rejects_phase_order_prompt_and_truth_changes(self):
        for mutate in (lambda c: c[0].update(prompt='different'),
                       lambda c: c[0].update(profile='format_repair'),
                       lambda c: c[0].update(phase='fresh_validation'),
                       lambda c: c[0]['expected'].update(answer='wrong'),
                       lambda c: c.reverse()):
            cases = op.schedule_for('verification-repair-v1-unit')
            mutate(cases)
            with self.assertRaises(ValueError):
                op.validate_schedule(cases, 'verification-repair-v1-unit')

    def test_reservations_allow_only_declared_four_or_two_arms(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = root / 'verification-repair-v1-unit'
            ledger = root / 'ledger.jsonl'
            cases = op.schedule_for(run.name)
            expected = b''
            for case in cases:
                expected = op.reserve_content(case, run, ledger, expected=expected)
            self.assertEqual(ledger.read_bytes(), expected)
            self.assertEqual(len(expected.splitlines()), 8)
            for case in cases:
                with self.assertRaises(ValueError):
                    op.reserve_content(case, run, ledger)
            other = root / 'verification-repair-v2-unit'
            with self.assertRaises(ValueError):
                op.reserve_content(op.schedule_for(other.name)[0], other, ledger)
            changed = copy.deepcopy(cases[0])
            changed['id'] = 'new-id'
            with self.assertRaises(ValueError):
                op.reserve_content(changed, run, ledger)
            self.assertEqual(ledger.read_bytes(), expected)

    def test_registry_guard_rejects_external_change_before_reserving(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = root / 'verification-repair-v1-unit'
            ledger = root / 'ledger.jsonl'
            op.check_ledger(ledger, b'')
            cases = op.schedule_for(run.name)
            expected = op.reserve_content(cases[0], run, ledger, expected=b'')
            ledger.write_bytes(expected + b'{}\n')
            with self.assertRaises(ValueError):
                op.check_ledger(ledger, expected)
            with self.assertRaises(ValueError):
                op.reserve_content(cases[1], run, ledger, expected=expected)
            self.assertEqual(ledger.read_bytes(), expected + b'{}\n')

    def test_partial_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger = root / 'ledger.jsonl'
            ledger.write_text('{')
            with self.assertRaises(ValueError):
                op.reserve_content(op.schedule_for('verification-repair-v1-unit')[0], root / 'verification-repair-v1-unit', ledger)
            with self.assertRaises(ValueError):
                op.historical_inventory([ledger])
            self.assertEqual(ledger.read_text(), '{')

    def test_historical_inventory_includes_schedules_examples_and_ledgers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases = op.schedule_for('verification-repair-v1-unit')
            a, b, c = root / 'a.json', root / 'b.json', root / 'c.jsonl'
            a.write_text(json.dumps({'cases': [cases[0]]}))
            b.write_text(json.dumps([{'case': cases[1]}]))
            c.write_text(json.dumps({'case_id': 'reserved-id', 'task_content_sha256': 'reserved-hash'}) + '\n')
            ids, content = op.historical_inventory([a, b, c])
            self.assertEqual(ids, {cases[0]['id'], cases[1]['id'], 'reserved-id'})
            self.assertEqual(content, {cases[0]['task_content_sha256'], 'reserved-hash'})

    def test_prepare_rejects_missing_review_before_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / 'verification-repair-v1-unit'
            with self.assertRaises(FileNotFoundError):
                op.prepare(directory, Path(temp) / 'missing', Path(temp) / 'missing2')
            self.assertFalse(directory.exists())

    def test_setup_failure_is_recorded_and_cannot_be_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / 'verification-repair-v1-unit'
            directory.mkdir()
            review = root / 'review.json'
            review.write_text('{}')
            (directory / 'precollection.json').write_text('{')
            with patch.object(op, 'ROOT', root), patch.object(op, 'BASE', root):
                self.assertEqual(op.collect(directory, review), 1)
                summary = json.loads((directory / 'summary.json').read_text())
                self.assertFalse(summary['collection_complete'])
                self.assertFalse(summary['qualification_accepted'])
                self.assertTrue(summary['systemic_stop'])
                self.assertTrue((directory / 'collection-started.json').exists())
                with self.assertRaises(FileExistsError):
                    op.collect(directory, review)

    def test_collection_replacement_preserves_frozen_labels_in_artifacts(self):
        cases = op.schedule_for('verification-repair-v1-unit')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            by_id = {c['id']: c for c in cases}
            def execute(case):
                directory = root / case['id']
                directory.mkdir()
                return directory
            def assessor(directory):
                # Deliberately lack phase/profile, as the unchanged assessor does.
                return dict(op.metadata(by_id[directory.name]), observation_status='reconciled',
                            collection_must_stop=False)
            def save(index, episode, report, current):
                op.save_assessment(index, episode, report, current, cases, root)
            with contextlib.redirect_stdout(io.StringIO()):
                records, error = op.collect_schedule(cases, lambda c: None, execute, save,
                    assessor=assessor, request_counts=lambda d: {'attempted': True})
            self.assertIsNone(error)
            summary = op.summarize(records)
            self.assertEqual(summary['phase_counts'], {'diagnostic': 4, 'fresh_validation': 4})
            self.assertEqual(summary['profile_counts'], {'original': 2, 'format_repair': 6})
            for case in cases:
                saved = json.loads((root / case['id'] / 'easy-assessment.json').read_text())
                for key in ('phase', 'profile', 'instance', 'incomplete'):
                    self.assertEqual(saved[key], case[key])
            self.assertEqual(json.loads((root / 'progress-007.json').read_text()), records)

    def test_summary_separates_profiles_and_never_grants_acceptance(self):
        cases = op.schedule_for('verification-repair-v1-unit')
        records = [dict(op.metadata(c), phase=c['phase'], profile=c['profile'], attempted=True,
                        observation_status='reconciled', collection_must_stop=False) for c in cases]
        summary = op.summarize(records)
        self.assertTrue(summary['all_attempted'])
        self.assertTrue(summary['all_attempts_reconciled'])
        self.assertEqual(summary['phase_counts'], {'diagnostic': 4, 'fresh_validation': 4})
        self.assertEqual(summary['profile_counts'], {'original': 2, 'format_repair': 6})
        self.assertFalse(summary['qualification_accepted'])
        self.assertTrue(summary['independent_evidence_review_required'])
        records[3]['collection_must_stop'] = True
        self.assertFalse(op.summarize(records)['all_attempts_reconciled'])


if __name__ == '__main__':
    unittest.main()
