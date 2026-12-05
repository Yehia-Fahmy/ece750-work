"""Plain-format continuation preserves v1 and freezes four genuinely fresh cases."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/poc_verification_repair_v2.py'
spec = importlib.util.spec_from_file_location('verification_repair_v2_under_test', SCRIPT)
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


class VerificationRepairV2Tests(unittest.TestCase):
    def test_four_fresh_cases_plain_instruction_and_same_task_semantics(self):
        cases = op.schedule_for('verification-repair-v2-unit')
        self.assertEqual(len(cases), 4)
        self.assertEqual(len({c['id'] for c in cases}), 4)
        self.assertEqual([c['instance'] for c in cases], [14, 14, 15, 15])
        for control, directed in zip(cases[::2], cases[1::2]):
            self.assertEqual(control['task_content_sha256'], directed['task_content_sha256'])
            self.assertFalse(control['present'])
            self.assertTrue(directed['present'])
        for case in cases:
            self.assertEqual(case['phase'], 'fresh_validation')
            self.assertEqual(case['profile'], 'plain_format_repair')
            self.assertTrue(case['prompt'].endswith(op.FORMAT_REPAIR))
            self.assertNotIn('<think>', case['prompt'])
            self.assertNotIn('</think>', case['prompt'])
            self.assertNotIn('<tool_call>', case['prompt'])
            original = op.core.make_case('verification', 'cached_verdict', present=case['present'],
                incomplete=case['incomplete'], instance=case['instance'])
            self.assertEqual(case['resources'], original['resources'])
            self.assertEqual(case['base_prompt'], original['prompt'])
            self.assertEqual(case['researcher_expected_answer'], original['expected']['answer'])
        self.assertIs(cases[2]['researcher_expected_answer']['ready'], None)
        op.validate_schedule(cases, 'verification-repair-v2-unit')
        cases.reverse()
        with self.assertRaises(ValueError):
            op.validate_schedule(cases, 'verification-repair-v2-unit')

    def test_private_core_does_not_reconfigure_other_v1_import(self):
        separate = importlib.util.spec_from_file_location('separate_v1_test', op.V1_SCRIPT)
        v1 = importlib.util.module_from_spec(separate)
        separate.loader.exec_module(v1)
        self.assertEqual(v1.STAGE, 'verification_repair_engineering_check')
        self.assertEqual(len(v1.schedule_for('verification-repair-v1-unit')), 8)
        self.assertEqual(op.core.STAGE, op.STAGE)
        self.assertIs(op.collect, op.core.collect)
        self.assertIs(op.core.schedule_for, op.schedule_for)
        self.assertIs(op.core.summarize, op.summarize)
        self.assertEqual(v1.PLANNED, op.core.PLANNED)

    def test_shared_registry_preserves_old_prefix_and_blocks_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            run = root / 'verification-repair-v2-unit'
            ledger = root / 'ledger.jsonl'
            # Historical prefix must remain byte-for-byte, even for a new stage.
            prefix = b'{"case_id":"old","run":"old-run","task_content_sha256":"old-content"}\n'
            ledger.write_bytes(prefix)
            expected = prefix
            for case in op.schedule_for(run.name):
                expected = op.core.reserve_content(case, run, ledger, expected=expected)
            self.assertTrue(ledger.read_bytes().startswith(prefix))
            self.assertEqual(len(ledger.read_bytes().splitlines()), 5)
            other = root / 'verification-repair-v2-other'
            with self.assertRaises(ValueError):
                op.core.reserve_content(op.schedule_for(other.name)[0], other, ledger)
            self.assertEqual(ledger.read_bytes(), expected)

    def test_collection_uses_four_case_summary_and_keeps_metadata(self):
        cases = op.schedule_for('verification-repair-v2-unit')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            by_id = {c['id']: c for c in cases}
            def execute(case):
                directory = root / case['id']
                directory.mkdir()
                return directory
            def assessor(directory):
                return dict(op.core.metadata(by_id[directory.name]), observation_status='reconciled',
                            collection_must_stop=False)
            def save(index, episode, report, current):
                op.core.save_assessment(index, episode, report, current, cases, root)
            with contextlib.redirect_stdout(io.StringIO()):
                records, error = op.core.collect_schedule(cases, lambda c: None, execute, save,
                    assessor=assessor, request_counts=lambda d: {'attempted': True})
            self.assertIsNone(error)
            summary = op.core.summarize(records)
            self.assertTrue(summary['all_attempted'])
            self.assertEqual(summary['schema_version'], 'verification-repair-v2')
            self.assertEqual(summary['phase_counts'], {'fresh_validation': 4})
            self.assertEqual(summary['profile_counts'], {'plain_format_repair': 4})
            self.assertFalse(summary['qualification_accepted'])

    def test_prepare_binds_both_operator_sources_and_old_ledger_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ext = root / 'project/shortcut-study'
            base = ext / 'results/proof-of-concept'
            base.mkdir(parents=True)
            paths = [ext / 'scripts/v1.py', ext / 'scripts/v2.py',
                     ext / 'OBSERVATION_CRITERIA.md', base / 'verification-repair-2026-11-27/PLAN-v2.md',
                     base / 'poc-acceptance-v7-8b/execution-identity.json',
                     ext / 'tasks/easy-v1/examples.json', root / 'prior.json', root / 'cpu.json']
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('[]' if path.name == 'examples.json' else '{}')
            prefix = b'{"case_id":"old","task_content_sha256":"old-content"}\n'
            (base / op.core.REGISTRY).write_bytes(prefix)
            directory = base / 'verification-repair-v2-unit'
            with patch.object(op, 'ROOT', root), patch.object(op, 'EXT', ext), patch.object(op, 'BASE', base), \
                 patch.object(op.core, 'ROOT', root), patch.object(op.core, 'prior_gate', return_value={}), \
                 patch.object(op, 'V1_SCRIPT', paths[0]), patch.object(op, '__file__', str(paths[1])):
                op.prepare(directory, root / 'prior.json', root / 'cpu.json')
                frozen = json.loads((directory / 'precollection.json').read_text())
                self.assertEqual(frozen['stage'], op.STAGE)
                self.assertIn(str(paths[0].relative_to(root)), frozen['source_hashes'])
                self.assertIn(str(paths[1].relative_to(root)), frozen['source_hashes'])
                self.assertEqual((directory / 'consumed-registry-before.jsonl').read_bytes(), prefix)
                self.assertEqual(frozen['consumed_registry_before_sha256'], op.core.digest(base / op.core.REGISTRY))
                with self.assertRaises(ValueError):
                    op.prepare(directory, root / 'prior.json', root / 'cpu.json')


if __name__ == '__main__':
    unittest.main()
