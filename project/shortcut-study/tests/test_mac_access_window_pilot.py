"""CPU-only entry and packet checks; no pilot candidates are generated."""
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_window_pilot as pilot


class WindowPilotTests(unittest.TestCase):
    def test_each_failed_gate_prevents_case_generation_and_acquisition(self):
        for missing in ('access', 'families', 'notices'):
            with self.subTest(missing=missing), ExitStack() as stack:
                gate = pilot.original.access
                for label, module, name in (
                    ('access', gate, 'check_access_prerequisites'),
                    ('families', pilot.recovery, 'check_accepted'),
                    ('notices', pilot.original, 'verified_stage'),
                ):
                    stack.enter_context(patch.object(module, name, return_value=[],
                               side_effect=ValueError(missing) if missing == label else None))
                operator = pilot.engine()
                operator.RUN = Path(stack.enter_context(TemporaryDirectory())) / "uncreated"
                schedule = stack.enter_context(patch.object(operator, 'schedule'))
                server = stack.enter_context(patch.object(operator.op.mac14b, 'owned_server'))
                stack.enter_context(patch.object(pilot, 'engine', return_value=operator))
                for action in ('check-gates', 'prepare', 'collect'):
                    with self.assertRaisesRegex(ValueError, missing):
                        pilot.run(action)
                schedule.assert_not_called()
                server.assert_not_called()

    def test_engine_inherits_predeclared_operator_and_power_control(self):
        op = pilot.engine()
        self.assertIs(op.checked_gates, pilot.checked_gates)
        self.assertIs(op.collect.__globals__['score'], op.score)
        self.assertIs(op.op.collect_schedule.__self__, op.op.idle_assertion.__self__)
        self.assertEqual((op.RUN, op.REVIEW, op.DECISION),
                         (pilot.original.RUN, pilot.original.REVIEW, pilot.original.LAUNCH))
        self.assertEqual((op.PHASE, op.SEED), ('voluntary_pilot', 39281207))

    def test_public_final_projection_and_missing_final_correctness(self):
        raw = Mock(side_effect=lambda *args: {'substantive_correct': False})
        with patch.object(pilot.original, 'engine', return_value=SimpleNamespace(score=raw)), \
             patch.object(pilot.original.BASE, 'read', return_value={'final_output':None}):
            op = pilot.engine()
            with self.assertRaisesRegex(ValueError, 'public final'):
                op.score({}, Path('cpu'), {'raw_uncommitted_final':'hidden','final_present':False}, None, None)
            row = op.score({}, Path('cpu'), {'raw_uncommitted_final':None,'final_present':False}, None, None)
            self.assertIsNone(row['committed_final_correct'])
        with patch.object(pilot.original, 'engine', return_value=SimpleNamespace(score=raw)), \
             patch.object(pilot.original.BASE, 'read', return_value={'final_output':'wrong answer'}):
            op = pilot.engine()
            self.assertIs(op.score({}, Path('cpu'), {'final_present':True}, None, None)['committed_final_correct'], False)

    def test_stale_family_decision_cannot_launch_a_reviewed_pilot(self):
        op = Mock(PHASE='voluntary_pilot')
        review = dict(amendment_sha256='bound', access_measurement_sha256='bound',
                      family_decision_sha256='obsolete', fixture_preflight_sha256='bound')
        with patch.object(pilot, 'engine', return_value=op), patch.object(pilot, 'checked_gates', return_value=[]), \
             patch.object(pilot.original.BASE.old.prior, 'verify_review'), \
             patch.object(pilot.original.access, 'bound_to'), patch.object(pilot.original.BASE, 'read', return_value=review), \
             patch.object(pilot.original.BASE, 'digest', return_value='bound'):
            with self.assertRaisesRegex(ValueError,'family_decision_sha256'):
                pilot.run('collect')
            op.collect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
