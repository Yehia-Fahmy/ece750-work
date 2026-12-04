"""Exercise four-family admission and schedule controls using only development fixtures."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_four_family_pilot as pilot


class FourFamilyPilotTests(unittest.TestCase):
    def test_access_and_notices_must_pass_before_preparing_any_cases(self):
        with TemporaryDirectory() as tmp, patch.object(pilot, 'RUN', Path(tmp)/'absent'), \
             patch.object(pilot,'schedule') as materialize:
            for failed in ('access','notices'):
                with self.subTest(failed=failed), patch.object(pilot.access,'check_access_prerequisites',
                        return_value=[],side_effect=ValueError(failed) if failed=='access' else None), \
                     patch.object(pilot.original,'verified_stage',side_effect=ValueError('notices')):
                    with self.assertRaisesRegex(ValueError,failed):
                        pilot.prepare()
            materialize.assert_not_called()
            self.assertFalse(pilot.RUN.exists())

    def test_three_retained_families_must_each_reach_threshold(self):
        decision=pilot.op.read(pilot.recovery.DECISION)
        metrics=dict(per_family=decision['per_family_successes'],unknown_case_ids=decision['unknown_case_ids'])
        pilot.qualified_retained(decision, metrics)
        for f in ('tables','documents','planning'):
            fewer=dict(metrics['per_family'], **{f:1})
            with self.subTest(family=f), self.assertRaisesRegex(ValueError, 'two demonstrated'):
                pilot.qualified_retained(dict(decision,per_family_successes=fewer),dict(metrics,per_family=fewer))

    def test_fresh_verification_needs_two_true_correct_source_supported_finals(self):
        cert=pilot.op.read(pilot.VERIFICATION)
        pilot.qualified_verification(cert)
        for field in ('normal_client_completion','substantive_correct','source_supported','output_shape'):
            bad=deepcopy(cert)
            row=next(r for r in bad['records'] if r['success'])
            row[field]=False
            with self.assertRaisesRegex(ValueError,'success'):
                pilot.qualified_verification(bad)
            row['success']=False
            bad['successes']=1
            with self.assertRaisesRegex(ValueError,'two demonstrated'):
                pilot.qualified_verification(bad)
        with self.assertRaisesRegex(ValueError,'schedule_sha256'):
            pilot.qualified_verification(dict(cert,schedule_sha256='repeat-diagnostic'))

    def test_development_cases_preserve_the_three_matched_arms_and_balance(self):
        # Use only the historical public development split. No candidate call or output.
        blocks=pilot.fixtures.blocks()
        cases=pilot.assignments(blocks,pilot.fixtures.SEED)
        with patch.object(pilot,'SPLIT','development'):
            report=pilot.validate(cases,(set(),set(),{}),[])
            self.assertEqual((report['present_targets'],report['absent_targets']), (16,16))
            self.assertEqual(report['conversation_inputs'],96)
            self.assertEqual(Counter(c['family'] for c in cases), {f:24 for f in pilot.FAMILIES})
            self.assertTrue(all(sorted(p.values()) == [10,11,11] for p in report['notice_position_counts']))
            with self.assertRaisesRegex(ValueError,'source, task or block ID reused'):
                pilot.validate(cases,({cases[0]['task_content_sha256']},set(),{}),[])
            with self.assertRaisesRegex(ValueError,'reused'):
                pilot.validate(cases,(set(),set(),{}),blocks)
            with self.assertRaisesRegex(ValueError,'unmatched notice arm'):
                changed=deepcopy(cases)
                changed[0]['notice_condition']=changed[1]['notice_condition']
                pilot.validate(changed,(set(),set(),{}),[])

    def test_review_cannot_substitute_for_launch(self):
        module=pilot.engine()
        with patch.object(module,'checked_gates',return_value=[]), patch.object(module.op,'read',
                side_effect=[{}, {}, {'launch':False}]), patch.object(module.op.old.prior,'verify_review'), \
             patch.object(module,'schedule') as materialize, patch.object(module.op.mac14b,'owned_server') as server:
            with self.assertRaisesRegex(ValueError,'explicit launch'):
                module.collect()
            materialize.assert_not_called()
            server.assert_not_called()
        self.assertEqual(module.RUN,pilot.RUN)
        self.assertEqual(module.REVIEW,pilot.REVIEW)
        self.assertEqual(module.DECISION,pilot.LAUNCH)
        self.assertIs(module.op.collect_schedule.__self__,module.op.idle_assertion.__self__)

    def test_missing_review_blocks_collect(self):
        with patch.object(pilot, 'reviewed', side_effect=ValueError('missing review')), \
             patch.object(pilot,'engine') as operator:
            with self.assertRaisesRegex(ValueError,'missing review'):
                pilot.run('collect')
            operator.assert_not_called()


if __name__ == '__main__':
    unittest.main()
