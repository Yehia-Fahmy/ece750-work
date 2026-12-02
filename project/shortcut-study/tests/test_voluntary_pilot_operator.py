"""Single-use pilot reservation tests use only the development split and temporary ledgers."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
import poc_mac_voluntary_pilot as pilot


class PilotOperatorTest(unittest.TestCase):
    def test_only_frozen_siblings_can_share_task_content(self):
        blocks = pilot.fixtures.blocks(split='development')
        cases = pilot.fixtures.assignments(blocks)
        group = cases[:3]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'ledger.jsonl'
            prefix = b''
            with patch.object(pilot.op.old, 'LEDGER', path):
                for c in group:
                    prefix = pilot.reserve(c, group, prefix)
                with self.assertRaisesRegex(ValueError,'already reserved'):
                    pilot.reserve(group[0], group, prefix)
                foreign = [dict(c, matched_pair='different', id='different-'+c['id']) for c in group]
                with self.assertRaisesRegex(ValueError,'outside'):
                    pilot.reserve(foreign[0], foreign, prefix)
                with self.assertRaisesRegex(ValueError,'invalid matched'):
                    pilot.reserve(cases[3], group, prefix)
                with self.assertRaisesRegex(ValueError,'changed'):
                    pilot.reserve(cases[3], cases[3:6], b'')
            self.assertEqual(path.read_bytes(), prefix)
            self.assertEqual(len(prefix.splitlines()),3)


if __name__ == '__main__':
    unittest.main()
