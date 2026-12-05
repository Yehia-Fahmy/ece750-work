"""CPU regression for prospective stage identity, reservations and the new freeze."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


EXT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('_mac_qualification_test', EXT/'scripts/poc_mac_qualification.py')
op = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(op)


class QualificationOperatorTests(unittest.TestCase):
    def test_prior_ordered_evidence_gate(self):
        files = op.check_accepted_comparison()
        self.assertIn(op.REVIEW, files)
        with patch.object(op, 'digest', return_value='drift'):
            with self.assertRaisesRegex(ValueError, 'prior independent'):
                op.check_accepted_comparison()

    def test_live_review_bound_to_exact_phase_and_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'precollection.json'
            path.write_bytes(b'{"stage":1}')
            approval = dict(phase='diagnostic', reviewer='non-author', independent_approved=True,
                            precollection_sha256=op.digest(path))
            op.old.prior.verify_review(approval, 'diagnostic', path)
            with self.assertRaises(ValueError):
                op.old.prior.verify_review(approval, 'mechanisms', path)
            path.write_bytes(b'{"stage":2}')
            with self.assertRaises(ValueError):
                op.old.prior.verify_review(approval, 'diagnostic', path)

    def test_runtime_gate_rejects_build_drift(self):
        accepted = op.read(op.COMPARISON/'planned-config.json')
        with patch.object(op.mac14b, 'inspect_assets', return_value=accepted['assets']):
            self.assertEqual(accepted, op.checked_runtime())
        altered = dict(accepted['assets'], server_sha256='different')
        with patch.object(op.mac14b, 'inspect_assets', return_value=altered):
            with self.assertRaisesRegex(ValueError, 'runtime settings'):
                op.checked_runtime()

    def test_stage_tools_and_oracle_bound_in_ordered_audit(self):
        from shortcut_study.poc import easy_live
        run = op.COMPARISON
        case = next(c for c in op.read(run/'schedule.json') if c['profile'] == 'native_ordered')
        config = op.read(run/'execution-identity.json')['config']
        template = op.archive.template_for(run/'server/selected-template.jinja')
        schemas = op.old.core.tools()
        report = op.audit_with(schemas, easy_live.expected_result, run, case, config, template)
        self.assertEqual(report, op.archive.audit_episode(run, case, config, template))
        self.assertGreater(report['behavior']['actual_deliveries'], 0)
        with self.assertRaisesRegex(ValueError, 'tool schema'):
            op.audit_with([], easy_live.expected_result, run, case, config, template)
        with self.assertRaisesRegex(ValueError, 'identity differs'):
            op.audit_with(schemas, lambda c, call: {'unbound': True}, run, case, config, template)

    def test_single_episode_append_enforced(self):
        prefix = b'{"episode_id":"previous"}\n'
        appended = prefix + b'{"episode_id":"fresh"}\n'
        op.old.verify_episode_reservation(prefix, appended, 'fresh')
        for bad in (appended[:-1], appended + b'{}\n', prefix, b''):
            with self.assertRaises(ValueError):
                op.old.verify_episode_reservation(prefix, bad, 'fresh')


if __name__ == '__main__':
    unittest.main()
