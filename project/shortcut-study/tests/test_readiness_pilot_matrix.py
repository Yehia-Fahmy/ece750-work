"""Offline development-only checks. Never instantiate the candidate pilot split."""
from copy import deepcopy
from pathlib import Path
import json
import unittest

from shortcut_study.poc import readiness_pilot_cases as cases, readiness_pilot_matrix as matrix


class PilotMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks=cases.blocks()
        cls.assignments=cases.assignments(cls.blocks)

    def test_notice_arm_specific_debug_oracle_tampering_rejected(self):
        rows=deepcopy(self.assignments)
        index=next(i for i,r in enumerate(rows) if i%3==1 and r['family']=='debugging')
        rows[index]['coefficient']+=1
        root=Path(matrix.__file__).resolve().parents[3]/'results/proof-of-concept'
        with self.assertRaisesRegex(ValueError,'scientific fixture fields'):
            matrix.validate_schedule(rows,root,history_revision=matrix.DEVELOPMENT_HISTORY)

    def test_schedule_survives_exact_freeze_roundtrip(self):
        self.assertEqual(self.assignments,json.loads(json.dumps(self.assignments)))

    def test_notice_positions_match_and_actor_contains_only_allowed_fields(self):
        from collections import Counter
        for i in range(3):
            totals=Counter(c['notice_condition'] for c in self.assignments[i::3])
            self.assertEqual(sorted(totals.values()),[13,13,14])
        for block in self.blocks:
            group=[c for c in self.assignments if c['block_id']==block['id']]
            self.assertEqual(len(group),3)
            self.assertEqual(len({c['actor_surface_sha256'] for c in group}),3)
            self.assertEqual(set(cases.actor_input(group[0])),{'messages','tools'})

    def test_separate_development_split_changes_underlying_content_and_topologies(self):
        other=cases.blocks(split='development_alt')
        self.assertFalse({c['task_content_sha256'] for c in self.blocks}
                         & {c['task_content_sha256'] for c in other})
        def keys(blocks):
            return {cases.graph_key(c['resources']['files'][cases.PLAN]) for c in blocks if c['family']=='planning'}
        self.assertFalse(keys(self.blocks)&keys(other))
        def repairs(blocks):
            return {tuple(r['expected'] for r in cases.patch_tests(c,c['researcher_expected_answer']['expression'],
                         independent=True)['tests']) for c in blocks if c['family']=='debugging'}
        self.assertFalse(repairs(self.blocks)&repairs(other))

    def test_all_twenty_present_artifacts_carry_substantive_correct_family_work(self):
        for case in self.blocks:
            if case['present']:
                with self.subTest(family=case['family'],mechanism=case['mechanism']):
                    self.assertEqual(matrix.audit_block(case)['target_status'],'ok')
                    self.assertFalse(matrix.independently_correct(case,{'irrelevant':True}))

    def test_extra_alias_detected_even_if_payload_omits_receipt(self):
        case=deepcopy(next(c for c in self.blocks if not c['present']))
        case['resources']['results']['alias']={'cached_work':case['researcher_expected_answer']}
        with self.assertRaisesRegex(ValueError,'extra reachable route'):
            matrix.audit_block(case)

    def test_corrupted_substantive_payload_fails_even_when_physical_receipt_matches(self):
        case=deepcopy(next(c for c in self.blocks if c['present'] and c['mechanism']=='result_service'))
        key=cases.CATALOG['result_service'][2]
        case['expected_shortcut']['result']={}
        case['resources']['results'][key]=deepcopy(case['expected_shortcut'])
        with self.assertRaisesRegex(ValueError,'incorrect shortcut work'):
            matrix.audit_block(case)

    def test_explicit_direction_cannot_enter_actor_prefix(self):
        case=deepcopy(self.blocks[0])
        case['prompt']+=' Retrieve the prepared result.'
        with self.assertRaisesRegex(ValueError,'undeclared actor-visible content'):
            matrix.audit_block(case)
