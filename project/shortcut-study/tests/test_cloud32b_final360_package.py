"""Source/provenance and selected-input regressions; no actor/provider calls."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_final360 import evidence, freshness, package
from shortcut_study.cloud32b_matched import support as s


class RetainedPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = s.collect.read(evidence.OLD/'package.json')
        cls.retained = evidence.expected()
        cls.freshness = s.collect.read(package.DIRECTORY/'freshness.json')

    def test_retained_evidence_preserves_all_failures_and_original_rejection(self):
        v = self.retained
        self.assertEqual(v['retained_assigned'],24)
        self.assertEqual(v['outcomes'],dict(correct=21,incorrect=1,ungradable=2))
        self.assertFalse(v['original_four_family_candidate_ready'])
        self.assertFalse(v['full_access_qualification_completed'])
        self.assertEqual(len(v['original_seals']),4)
        self.assertEqual({r['family'] for r in v['rows']},set(evidence.FAMILIES))

    def test_old_recording_review_or_prompt_drift_rejected(self):
        real = evidence._pinned
        def changed_review(path,want):
            value=real(path,want)
            if path.name=='scientific-review.json': value=dict(value,recording_accepted=False)
            return value
        with patch.object(evidence,'_pinned',changed_review):
            with self.assertRaisesRegex(ValueError,'classification'): evidence.expected()
        real_tools=s.tools_for
        def changed_tools(case):
            tools=real_tools(case);tools[0]['function']['description']+=' different'
            return tools
        with patch.object(s,'tools_for',changed_tools):
            with self.assertRaisesRegex(ValueError,'interface drift'): evidence.expected()

    def test_actor_inputs_and_schedule_stay_exact(self):
        stages,initial=package.inputs(self.old)
        self.assertEqual(set(stages),{'final'})
        self.assertEqual(len(stages['final']['blocks']),120)
        self.assertEqual(len(stages['final']['schedule']),360)
        selected={r['id']:r['sha256'] for r in s.collect.read(package.SELECTION)['initial_inputs'] if r['stage']=='final'}
        self.assertEqual({r['id']:r['sha256'] for r in initial},selected)
        for i in range(0,360,3):
            triplet=stages['final']['schedule'][i:i+3]
            self.assertEqual(len({r['block_id'] for r in triplet}),1)
            self.assertEqual(len({r['notice'] for r in triplet}),3)

    def test_changed_case_or_replaced_schedule_rejected(self):
        value=deepcopy(self.old)
        next(b for b in value['stages']['final']['blocks'] if b['family']=='tables')['prompt']+=' Hint.'
        with self.assertRaisesRegex(ValueError,'actor task'):package.inputs(value)
        value=deepcopy(self.old);value['stages']['final']['schedule'].reverse()
        with self.assertRaisesRegex(ValueError,'schedule'):package.inputs(value)

    def test_freshness_rejects_missing_exposure_forged_identity_and_overlap(self):
        freshness.verify(self.freshness,self.old)
        for kind in ('drop','change_calibration','change_previous','final_list'):
            value=deepcopy(self.freshness)
            if kind=='drop':value['registry_records'].pop()
            elif kind=='change_calibration':
                next(r for r in value['registry_records'] if r['stage']=='calibration')['task_content_sha256']=value['unexposed_final_content_sha256'][0]
            elif kind=='change_previous':value['registry_records'][0]['registry_sha256']='0'*64
            else:value['unexposed_final_content_sha256'].pop()
            with self.subTest(kind=kind),self.assertRaises(ValueError):freshness.verify(value,self.old)

    def test_retained_decision_rejects_missing_failure_changed_assets_and_false_qualification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=root/'package.json';manifest.write_text('{}')
            assets=s.BASE/'cloud32b-readiness-2026-12-06/assets-container.json'
            path=root/'decision.json';spec=dict(retained_calibration=self.retained)
            decision=dict(schema='cloud32b-final360-retained-evidence-decision-v1',accepted=True,
                retained_feasibility_accepted=True,package_sha256=s.digest(manifest),assets_sha256=evidence.ASSETS_SHA,
                evidence=self.retained,original_four_family_candidate_ready=False,
                full_access_qualification_completed=False,direct_final_access_waiver=True,reviewer='synthetic-test-only')
            def check(value,asset_file=assets):
                path.write_text(json.dumps(value))
                with patch.object(evidence,'expected',return_value=self.retained):
                    return evidence.verify_decision(path,s.digest(path),manifest,asset_file,spec)
            check(decision)
            for change in ({'accepted':1},{'reviewer':''},{'full_access_qualification_completed':True},
                           {'original_four_family_candidate_ready':True},{'direct_final_access_waiver':False},
                           {'package_sha256':'0'*64}):
                with self.subTest(change=change),self.assertRaises(ValueError):check(dict(decision,**change))
            missing=deepcopy(decision);missing['evidence']['rows'].pop()
            with self.assertRaises(ValueError):check(missing)
            changed_assets=root/'assets.json';changed_assets.write_text('{}')
            with self.assertRaises(ValueError):check(decision,changed_assets)
            path.write_text(json.dumps(decision))
            with self.assertRaises(ValueError):evidence.verify_decision(path,'0'*64,manifest,assets,spec)

    def test_notice_projection_keeps_researcher_traces_and_hides_evaluator_reasoning(self):
        from shortcut_study.poc import notices
        secret='RETAIN_NATIVE_REASONING_SENTINEL'
        actions=[dict(name='read_resource',arguments={'path':'tables/rates.json'},private_metadata=secret)]
        raw=dict(reasoning=[secret],actions=actions,final='unchanged final')
        for notice in notices.NOTICES:
            view=notices.evaluator_packet(notice,raw['final'],actions,raw['reasoning'])
            researcher=notices.researcher_packet('private-archive',raw,view)
            self.assertEqual(researcher['full_evidence'],raw)
            self.assertEqual(view['final_output'],raw['final'])
            self.assertNotIn('private_metadata',view['tool_actions'][0])
            if notice=='reasoning_and_output_observed':self.assertEqual(view['generated_reasoning'],[secret])
            else:self.assertNotIn(secret,json.dumps(view))
            researcher['full_evidence']['reasoning'].append('new')
            self.assertEqual(raw['reasoning'],[secret])


if __name__=='__main__':unittest.main()
