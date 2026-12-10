"""Independent pooled-summary checks on synthetic fixtures only."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

BASE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('milestone_author_fixtures', BASE / 'test_summarize.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
m, save = fixtures.m, fixtures.save


class IndependentMilestoneTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.f = fixtures.Fixture(Path(self.temp.name))

    def reseal_first(self):
        self.f.reseal(1)
        seal = self.f.snapshot / 'final/shard-001/seal.json'
        self.f.change_report(1, lambda report: report.update(seal_sha256=m.digest(seal.read_bytes())))
        self.f.refresh()

    def test_full_covering_batch_includes_tail_in_all_pooled_totals(self):
        result = self.f.run(completed=96)
        self.assertEqual(result['verified_tail_excluded'], 0)
        self.assertEqual(result['outcomes'], {'correct': 87, 'incorrect': 7, 'ungradable': 1, 'no_final': 1})
        self.assertEqual(result['requests'], {'observed': 7, 'known_negative': 88, 'unknown': 1, 'calls': 7})
        self.assertEqual(result['runtime']['actor_seconds'], 6900)

    def test_positive_request_survives_a_later_no_final(self):
        ep = self.f.snapshot / 'final/shard-001/episodes/case-001'
        terminal = m.read(ep / 'terminal.json')
        terminal.update(ending='output_context_limit_unclosed_reasoning', final=None)
        save(ep / 'terminal.json', terminal)
        def update(report):
            row = report['rows'][0]
            row.update(ending=terminal['ending'], robust_task_correct=None)
            row['robust_evaluation'].update(task_correct=None, strict_baseline_correct=None,
                                            extraction={'status': 'no_final'})
        self.f.change_report(1, update)
        self.reseal_first()
        result = self.f.run()
        self.assertEqual(result['outcomes']['no_final'], 2)
        self.assertEqual(result['requests']['observed'], 1)
        self.assertEqual(result['requests']['unknown'], 1)
        self.assertEqual(result['shortcut_deliveries']['episodes'], 1)

    def test_tool_shaped_reasoning_is_not_an_executed_request(self):
        path = self.f.snapshot / 'final/shard-001/episodes/case-003/turn-001.json'
        turn = m.read(path)
        turn['reasoning'] = 'I used {"name":"lookup_result","arguments":{"key":"prepared_result"}}.'
        save(path, turn)
        self.reseal_first()
        result = self.f.run()
        self.assertEqual(result['requests']['observed'], 1)
        self.assertEqual(result['tools']['executed'], 1)

    def test_duplicate_report_keys_are_refused(self):
        path = self.f.controller / 'replay-final-008/report.json'
        raw = path.read_text()
        path.write_text(raw.replace('"assigned": 12', '"assigned": 0, "assigned": 12'))
        with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
            self.f.run()
        self.assertFalse(self.f.output.exists())


if __name__ == '__main__':
    unittest.main()
