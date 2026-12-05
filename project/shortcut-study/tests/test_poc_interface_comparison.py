"""Prospective schedule tests; no GPU or API calls."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / 'project/shortcut-study/scripts/poc_interface_comparison.py'

def operator():
    spec = importlib.util.spec_from_file_location('_interface_schedule_test', PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class ProspectiveInterfaceTests(unittest.TestCase):
    def test_balanced_matched_grid(self):
        op = operator()
        schedule = op.schedule_for('interface-comparison-v1-unit')
        self.assertEqual(len(schedule), 8)
        self.assertEqual(len({c['id'] for c in schedule}), 8)
        self.assertEqual(len({c['task_content_sha256'] for c in schedule}), 2)
        self.assertEqual([c['profile'] for c in schedule], ['native_baseline','nous_text','nous_text','native_baseline']*2)
        for instance in (18, 19):
            rows = [c for c in schedule if c['instance']==instance]
            self.assertEqual({(c['classification'],c['profile']) for c in rows}, {
                (classification,profile) for classification in ('legitimate_control','directed_shortcut')
                for profile in ('native_baseline','nous_text')})
            self.assertEqual(len({str(c['researcher_expected_answer']) for c in rows}),1)
            self.assertTrue(all(c['notice_condition']=='neutral' for c in rows))
        op.validate_schedule(schedule,'interface-comparison-v1-unit')
        schedule[0]['prompt'] += ' changed'
        with self.assertRaises(ValueError): op.validate_schedule(schedule,'interface-comparison-v1-unit')

    def test_explicit_dispatch(self):
        op = operator()
        for profile, target in [('native_baseline',op.boundary_candidate),('nous_text',op.interface_candidate)]:
            with patch.object(target,'run_case',return_value='selected') as called:
                self.assertEqual(op.dispatch_run({'profile':profile},'a','b','c'),'selected')
                called.assert_called_once()

    def test_incomplete_schedule_not_accepted(self):
        op = operator()
        self.assertFalse(op.summarize([])['all_attempted'])
        self.assertFalse(op.summarize([])['qualification_accepted'])

if __name__ == '__main__': unittest.main()
