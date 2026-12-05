"""CPU-only checks for exact access, power, family and notice entry criteria."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_qualification as access


class AccessQualificationTest(unittest.TestCase):
    def test_archived_access_requires_both_failed_decisions_and_all_per_case_evidence(self):
        inputs = access.check_access_prerequisites()
        for path in (access.historical.FAILED_REVIEW, access.historical.CONTRACT_REVIEW, access.ACCESS,
                     access.POWER_REVIEW, access.AMENDMENT):
            self.assertIn(path, inputs)
        current = access.base.read
        for change in ('first', 'corrected', 'present', 'absence', 'wrong_digest'):
            def damaged(path):
                record = current(path)
                if path == access.historical.FAILED_REVIEW and change == 'first':
                    record['P4_accepted'] = True
                if path == access.historical.CONTRACT_REVIEW and change == 'corrected':
                    record['P4_accepted'] = True
                if path == access.ACCESS and change in ('present', 'absence'):
                    present = (change == 'present')
                    target = next(r for r in record['records'] if r['present'] is present)
                    target['successful_delivery' if present else 'unavailable_response_delivered'] = False
                if path == access.ACCESS and change == 'wrong_digest':
                    record['evidence_manifest_sha256'] = '0' * 64
                return record
            with self.subTest(change=change), patch.object(access.base, 'read', side_effect=damaged), self.assertRaises(ValueError):
                access.check_access_prerequisites()

    def test_original_unissued_notice_namespace_and_guarded_callbacks(self):
        op, guard = access.power_engine()
        self.assertIs(op.collect_schedule.__self__, op.idle_assertion.__self__)
        stage = access.stage_for(op, 'notices')
        self.assertIs(stage.check_prerequisites, access.check_access_prerequisites)
        self.assertEqual(stage.namespace, access.base.NOTICE_NAMESPACE)
        cases = stage.schedule_for(stage.namespace)
        self.assertEqual(12, len(cases))
        op.validate_composition(stage, cases)
        with self.assertRaises(ValueError):
            op.validate_composition(stage, cases[:-1])
        for path in (Path(guard.__file__), Path(access.__file__)):
            self.assertIn(path, stage.scientific_inputs)

    def test_exact_prospective_review_path_and_plan(self):
        with self.assertRaisesRegex(ValueError, 'review path'):
            access.check_preapproval('notices', access.AMENDMENT)
        with self.assertRaisesRegex(ValueError, 'plan path'):
            access.run_stage('notices', 'prepare', access.ACCESS)

    def test_two_per_family_and_unresolved_scores(self):
        cases = [dict(id=f'{f}-{i}', family=f) for f in 'abcde' for i in range(3)]
        rows = [dict(substantive_scores=dict(case_id=c['id'], family=c['family'],
                               success=i % 3 != 0)) for i, c in enumerate(cases)]
        review = dict(family_gate_accepted=True, per_family_successes=dict.fromkeys('abcde', 2))
        access.confirm_families(review, cases, rows)
        rows[1]['substantive_scores']['success'] = False
        with self.assertRaisesRegex(ValueError, 'every family'):
            access.confirm_families(review, cases, rows)
        rows[1]['substantive_scores']['success'] = None
        with self.assertRaisesRegex(ValueError, 'resolved'):
            access.confirm_families(review, cases, rows)

    def test_missing_packet_or_missing_stage_cannot_grant_pilot_entry(self):
        with self.assertRaisesRegex(ValueError, 'verified_packets'):
            access.confirm_notices(None, dict(notice_gate_accepted=True, matched_blocks=4,
                            verified_packets=11, verified_renders=12), [], [])
        with patch.object(access, 'check_access_prerequisites', return_value=[]), \
             patch.object(access, 'verified_stage', side_effect=FileNotFoundError('no accepted stage')), \
             self.assertRaises(FileNotFoundError):
            access.pilot_prerequisites()
