"""Fail-closed tests of interruption custody and lower-bound competence."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_window_recovery as recovery


class WindowRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.cases = recovery.prior.schedule()
        self.scores = [dict(case_id=c['id'], family=c['family'], success=i != 0)
                       for i, c in enumerate(self.cases)]
        self.scores[5].update(success=None, observation_status=recovery.STATUS, credited_success=False)

    def test_lower_bound_keeps_unknown_and_never_credits_it(self):
        metrics = recovery.report(self.scores)
        self.assertTrue(metrics['accepted'])
        self.assertEqual(metrics['per_family']['verification'], 2)
        self.assertEqual(metrics['possible_per_family']['verification'], 3)
        self.assertEqual(metrics['unknown_case_ids'], [self.cases[5]['id']])
        self.scores[4]['success'] = False
        metrics = recovery.report(self.scores)
        self.assertFalse(metrics['accepted'])
        self.assertTrue(metrics['possibly_accepted'])

    def test_forged_recovered_final_duplicate_or_discarded_case_is_refused(self):
        for change in ({'success': True}, {'observation_status': 'reconciled'}, {'credited_success': True}):
            modified = [s.copy() for s in self.scores]
            modified[5].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.report(modified)
        with self.assertRaises(ValueError):
            recovery.report(self.scores[:6] + self.scores[7:])
        self.scores[7] = self.scores[6]
        with self.assertRaises(ValueError):
            recovery.report(self.scores)

    def test_exact_five_exposures_and_snapshot_custody(self):
        recovery.check_interrupted_shape()
        recovery.interrupted_ledgers(recovery.INVENTORY)
        self.assertEqual(recovery.suffix(recovery.NAME), self.cases[6:])
        self.assertEqual(len(recovery.suffix(recovery.NAME)), 9)
        with self.assertRaises(ValueError):
            recovery.suffix(recovery.prior.NAME)
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for _, filename, _ in recovery.prior.LEDGERS:
                lines = (recovery.INVENTORY / filename).read_bytes().splitlines(keepends=True)
                (dest / filename).write_bytes(b''.join(lines[:-1]))
            with self.assertRaises(ValueError):
                recovery.interrupted_ledgers(dest)

    def test_late_host_observation_checks_owner_and_lock(self):
        recovery.host_check()
        actual = recovery.op.read(recovery.HOST)
        read = recovery.op.read
        for field, replacement in [('shared_lock_acquired', False), ('port', 12345),
                                   ('tracked_pids', dict(actual['tracked_pids'], guardian=1))]:
            host = dict(actual)
            host[field] = replacement
            with patch.object(recovery.op, 'read', side_effect=lambda p: host if p == recovery.HOST else read(p)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    recovery.host_check()

    def test_partial_bytes_do_not_create_a_normal_completion_or_release(self):
        inventory = recovery.op.read(recovery.MANIFEST)
        self.assertEqual(inventory, recovery.inventory_of(recovery.INTERRUPTED))
        prefix = 'episodes/' + self.cases[5]['id'] + '/'
        self.assertIn(prefix + 'request-004.json', inventory)
        self.assertNotIn(prefix + 'response-004.json', inventory)
        self.assertNotIn('power-guard/release.json', inventory)
        self.assertNotIn('summary.json', inventory)

    def test_independent_gate_requires_guaranteed_success(self):
        self.scores[4]['success'] = False
        measured = [], recovery.report(self.scores), self.scores
        with patch.object(recovery, 'measure', return_value=measured), patch.object(recovery.op, 'read',
                       return_value={'reviewer':'independent','family_gate_accepted':True}):
            with self.assertRaises(ValueError):
                recovery.check_accepted()


if __name__ == '__main__':
    unittest.main()
