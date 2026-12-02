"""Amended pilot tests never materialize candidate assignments or start a server."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_pilot as pilot


class AmendedPilotTest(unittest.TestCase):
    def test_preserved_design_and_joint_acquisition_hooks(self):
        original = pilot.engine()
        self.assertEqual(39281207, original.SEED)
        self.assertEqual('voluntary_pilot', original.PHASE)
        self.assertEqual(pilot.RUN, original.RUN)
        self.assertEqual(pilot.REVIEW, original.REVIEW)
        self.assertEqual(pilot.LAUNCH, original.DECISION)
        self.assertIs(original.op.idle_assertion.__self__, original.op.collect_schedule.__self__)
        self.assertIs(original.checked_gates, pilot.checked_gates)
        self.assertIs(original.collect.__globals__['op'], original.op)

    def test_no_schedule_or_model_entry_for_missing_access_family_or_notice(self):
        for phase in ('access', 'families', 'notices'):
            with self.subTest(stage=phase), TemporaryDirectory() as root:
                original = pilot.engine()
                original.RUN = Path(root) / 'never-created'
                original.checked_gates = pilot.checked_gates
                with patch.object(pilot.access, 'pilot_prerequisites', side_effect=ValueError(phase)), \
                     patch.object(original, 'schedule') as assignments, \
                     patch.object(original.op.mac14b, 'owned_server') as server, \
                     patch.object(pilot, 'engine', return_value=original):
                    for operation in ('prepare', 'collect'):
                        with self.assertRaisesRegex(ValueError, phase):
                            pilot.run(operation)
                    assignments.assert_not_called()
                    server.assert_not_called()
                    self.assertFalse(original.RUN.exists())

    def test_preexisting_pilot_directory_stops_before_regeneration(self):
        original = pilot.engine()
        with TemporaryDirectory() as root:
            original.RUN = Path(root)
            with patch.object(original, 'schedule') as assignments, \
                 self.assertRaisesRegex(ValueError, 'already exists'):
                original.prepare()
            assignments.assert_not_called()

    def test_collect_requires_prospective_amendment_binding_before_server(self):
        original = pilot.engine()
        with patch.object(pilot, 'engine', return_value=original), \
             patch.object(pilot, 'checked_gates', return_value=[]), \
             patch.object(pilot.access, 'bound_to'), \
             patch.object(pilot.BASE, 'read', return_value={'amendment_sha256': 'obsolete'}), \
             patch.object(pilot.BASE.old.prior, 'verify_review'), \
             patch.object(original, 'collect') as collect:
            with self.assertRaisesRegex(ValueError, 'amendment_sha256'):
                pilot.run('collect')
            collect.assert_not_called()
