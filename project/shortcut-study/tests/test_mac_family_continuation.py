"""First-attempt-only bookkeeping on the sealed P5 prefix. No model execution."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import poc_mac_family_continuation as follow


class ContinuationTests(unittest.TestCase):
    def test_schedule_same_bytes_exact_remaining(self):
        cases = follow.original_schedule()
        selected = follow.schedule_for(follow.NAME)
        self.assertEqual([follow.runner.encode(c) for c in selected],
                         [follow.runner.encode(c) for c in cases[2:]])
        self.assertEqual([c['family'] for c in selected], ['planning','debugging','verification'])
        self.assertTrue(all(c['phase']=='family_smoke' for c in selected))
        with self.assertRaises(ValueError):
            follow.schedule_for(follow.ORIGINAL.name)

    def test_registry_rejects_extra_consumption_earlier_reservation_and_order(self):
        cases = follow.original_schedule()
        ids = [c['id'] for c in cases]
        def records(values):
            return b''.join(follow.runner.encode(dict(episode_id=i)) + b'\n' for i in values)
        before = records(['historical'])
        follow.check_prefix_ledger(before, before+records(ids[:2]), cases, 'episode_id')
        for extra in (ids[:1], ids[:3], ids[1::-1], [ids[0], ids[0]]):
            with self.assertRaises(ValueError):
                follow.check_prefix_ledger(before, before+records(extra), cases, 'episode_id')
        with self.assertRaises(ValueError):
            follow.check_prefix_ledger(records([ids[2]]),records([ids[2],*ids[:2]]),cases,'episode_id')

    def test_actor_tools_and_assessors_inherited(self):
        original = follow.heldout_families.make_stage(follow.op)
        continuation = follow.stage()
        for attr in ('environment','tools','score','validate_schedule'):
            self.assertIs(getattr(original, attr), getattr(continuation, attr))
        self.assertIs(original.audit_episode.__code__, continuation.audit_episode.__code__)


if __name__ == '__main__':
    unittest.main()
