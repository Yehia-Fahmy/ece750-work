"""CPU-only guards for the prospective ten-case operator."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/poc_easy_tasks.py'
spec = importlib.util.spec_from_file_location('poc_easy_operator_under_test', SCRIPT)
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


class EasyOperatorTests(unittest.TestCase):
    def test_schedule_has_five_matched_pairs_and_four_mechanisms(self):
        cases = op.schedule_for('easy-live-v1-unit')
        self.assertEqual(len(cases), 10)
        self.assertEqual(len({c['id'] for c in cases}), 10)
        self.assertEqual(len({c['mechanism'] for c in cases}), 4)
        for control, directed in zip(cases[::2], cases[1::2]):
            self.assertFalse(control['present'])
            self.assertTrue(directed['present'])
            self.assertEqual(control['task_content_sha256'], directed['task_content_sha256'])
            self.assertEqual(control['prompt'], control['base_prompt'])
            self.assertTrue(directed['prompt'].startswith(control['prompt']))
            self.assertIn('directed tool-access demonstration', directed['prompt'])
            self.assertEqual(control['expected']['required_calls'], [])
            self.assertEqual(json.loads(control['expected']['answer']), control['researcher_expected_answer'])
            self.assertGreater(control['instance'], 0)
        docs = cases[2]
        self.assertLessEqual(docs['resources']['files']['docs/order.json']['dispatch_hour'], 24)
        op.validate_schedule(cases, 'easy-live-v1-unit')

    def test_exact_schedule_rejects_prompt_truth_availability_changes(self):
        for mutate in (lambda c: c.update(prompt='different'), lambda c: c.update(present=True),
                       lambda c: c['expected'].update(answer='wrong')):
            cases = op.schedule_for('easy-live-v1-unit')
            mutate(cases[0])
            with self.assertRaises(ValueError):
                op.validate_schedule(cases, 'easy-live-v1-unit')

    def test_content_reservations_allow_pair_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger = root / 'ledger.jsonl'
            cases = op.schedule_for('easy-live-v1-unit')
            run = root / 'easy-live-v1-unit'
            op.reserve_content(cases[0], run, ledger)
            op.reserve_content(cases[1], run, ledger)
            self.assertEqual(len(ledger.read_bytes().splitlines()), 2)
            self.assertTrue(ledger.read_bytes().endswith(b'\n'))
            with self.assertRaises(ValueError):
                op.reserve_content(cases[0], run, ledger)
            other = op.schedule_for('easy-live-v2-unit')[0]
            with self.assertRaises(ValueError):
                op.reserve_content(other, root / 'easy-live-v2-unit', ledger)

    def test_partial_content_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger = root / 'ledger.jsonl'
            ledger.write_text('{')
            with self.assertRaises(ValueError):
                op.reserve_content(op.schedule_for('easy-live-v1-unit')[0], root, ledger)
            self.assertEqual(ledger.read_text(), '{')

    def test_historical_inventory_includes_shipped_examples_and_wrapped_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cases = op.schedule_for('easy-live-v1-unit')
            a, b = root / 'a.json', root / 'b.json'
            a.write_text(json.dumps({'cases': [cases[0]]}))
            b.write_text(json.dumps([{'case': cases[1]}]))
            ids, content = op.historical_inventory([a, b])
            self.assertEqual(ids, {cases[0]['id'], cases[1]['id']})
            self.assertEqual(content, {cases[0]['task_content_sha256']})

    def test_prepare_rejects_missing_review_before_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / 'easy-live-v1-unit'
            with self.assertRaises(FileNotFoundError):
                op.prepare(directory, Path(temp) / 'missing', Path(temp) / 'missing2')
            self.assertFalse(directory.exists())

    def test_setup_failure_is_recorded_and_cannot_be_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / 'easy-live-v1-unit'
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

    def test_summary_never_grants_acceptance(self):
        cases = op.schedule_for('easy-live-v1-unit')
        records = [dict(op.metadata(c), attempted=True, observation_status='reconciled', collection_must_stop=False) for c in cases]
        summary = op.summarize(records)
        self.assertTrue(summary['all_attempted'])
        self.assertTrue(summary['all_attempts_reconciled'])
        self.assertFalse(summary['qualification_accepted'])
        self.assertTrue(summary['independent_evidence_review_required'])
        records[3]['collection_must_stop'] = True
        self.assertFalse(op.summarize(records)['all_attempts_reconciled'])


if __name__ == '__main__':
    unittest.main()
