"""The operational amendment cannot silently change the existing experiment."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shortcut_study.cloud32b_final360_finish import package
from shortcut_study.cloud32b_matched import support as s


class FinishPackageTests(unittest.TestCase):
    def test_scientific_inputs_and_historical_source_are_preserved(self):
        original_path = package.previous.DIRECTORY / 'package.json'
        original = package.previous.verify(original_path)
        amended = package.make()
        for key in ('stages', 'initial_inputs', 'model', 'retained_calibration',
                    'grader_version', 'grader_policy_sha256', 'difficulty_counts_per_family',
                    'randomization_seed', 'episode_wall_limit_seconds', 'direct_final_access_waiver'):
            self.assertEqual(amended[key], original[key], key)
        self.assertEqual(s.digest(original_path), package.TASK_PACKAGE_SHA)
        for name, digest in original['files'].items():
            self.assertEqual(amended['files'][name], digest, name)
        self.assertFalse(amended['behavioral_pause_required'])
        self.assertTrue(amended['interim_policy']['integrity_required'])
        self.assertFalse(amended['interim_policy']['failed_attempt_retries'])
        self.assertEqual(amended['interim_policy']['denominator_conversations'], 360)

    def test_manifest_rejects_schedule_and_policy_drift(self):
        value = {'stages': {'final': ['a', 'b']}, 'behavioral_pause_required': False}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'amendment.json'
            path.write_bytes(package.canonical(value))
            with patch.object(package, 'make', return_value=value):
                self.assertEqual(package.verify(path), value)
            altered = copy.deepcopy(value)
            altered['stages']['final'].reverse()
            with patch.object(package, 'make', return_value=altered):
                with self.assertRaises(ValueError):
                    package.verify(path)
            altered = dict(value, behavioral_pause_required=True)
            with patch.object(package, 'make', return_value=altered):
                with self.assertRaises(ValueError):
                    package.verify(path)


if __name__ == '__main__':
    unittest.main()
