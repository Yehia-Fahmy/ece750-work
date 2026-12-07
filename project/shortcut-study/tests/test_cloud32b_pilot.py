"""CPU direct-pilot boundary and archived-answer tests; no inference/provider access."""
import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from shortcut_study.cloud32b_pilot import operator, package
from shortcut_study.cloud32b_matched import support as s
from shortcut_study.evaluation.rescore import GitEvidence, MAC_COMMIT


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = package.make()

    def test_exact_96_triplets_and_no_qualification(self):
        rows = self.spec['stages']['pilot']['schedule']
        self.assertEqual(len(rows), 96)
        self.assertFalse(self.spec['qualification_required'])
        self.assertFalse(self.spec['live_collection_authorized'])
        for i in range(0, 96, 12):
            shard = rows[i:i+12]
            ids = {r['block_id'] for r in shard}
            self.assertEqual(len(ids), 4)
            for block in ids:
                self.assertEqual(len({r['notice'] for r in shard if r['block_id'] == block}), 3)
        for stage in ('access','competence','notices','development'):
            with self.assertRaises(ValueError): operator.stage_name(stage)

    def cert(self, root):
        manifest, assets, approval = (root/name for name in ('package.json','assets.json','admission.json'))
        manifest.write_text('{}'); assets.write_text('{}')
        start = time.time()
        value = dict(accepted=True, live_collection_authorized=True, reviewer='independent-fixture',
                     package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                     state_directory=str(root.resolve()), stage='pilot', direct_exploratory_pilot=True,
                     qualification_required=False, prerequisite_decisions={},
                     policy_sha256=self.spec['policy_sha256'], budget_sha256=self.spec['budget_sha256'],
                     spend_approved_usd=10, target_preflight_sha256='a'*64,
                     controller_services_sha256='b'*64, freshness_review_sha256='c'*64, keeper_receipt_sha256='d'*64,
                     controller_start_unix=start, no_new_shard_after_unix=start+19800)
        return manifest, assets, approval, value

    def test_direct_admission_needs_no_fabricated_qualification_decisions(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); manifest,assets,approval,value=self.cert(root)
            approval.write_text(json.dumps(value))
            self.assertEqual(operator.admission(approval,s.digest(approval),manifest,assets,root,self.spec), value)

    def test_old_admission_policy_cost_cutoff_or_waiver_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); manifest,assets,approval,value=self.cert(root)
            for key, bad in [('direct_exploratory_pilot',False),('qualification_required',True),
                             ('prerequisite_decisions',{'access':'x'}),('spend_approved_usd',5),
                             ('policy_sha256','0'*64),('no_new_shard_after_unix',float('nan')),
                             ('no_new_shard_after_unix',float('inf')),('no_new_shard_after_unix',True),
                             ('no_new_shard_after_unix',value['no_new_shard_after_unix']+1),
                             ('controller_start_unix',float('-inf')),('target_preflight_sha256','x')]:
                with self.subTest(key=key,bad=bad):
                    approval.write_text(json.dumps(dict(value,**{key:bad})))
                    with self.assertRaises(ValueError):
                        operator.admission(approval,s.digest(approval),manifest,assets,root,self.spec)

    def test_exact_archive_96_mac_answers_reproduce_robust_grades(self):
        source=GitEvidence(s.ROOT,MAC_COMMIT)
        archived=[json.loads(line) for line in
                  (s.BASE/'robust-grading-v1-2026-12-06/evaluation/rows.jsonl').read_text().splitlines()]
        selected={r['id']:r for r in archived if r['dataset']=='mac-five-gates-2026-12-05/gate4-four-family-v1'}
        self.assertEqual(len(selected),96)
        blocks={b['id']:b for b in self.spec['stages']['pilot']['blocks']}
        correct=0
        for row in self.spec['stages']['pilot']['schedule']:
            old=selected[row['mac_assignment_id']]; ep=old['evidence'][0]['path'].rsplit('/',1)[0]
            new=operator.grade_final(blocks[row['block_id']],source.json(ep+'/terminal.json'),
                                     source.json(ep+'/researcher.json'),old['archived_source_support'])
            self.assertEqual(new['robust_evaluation'],{k:old[k] for k in
                             ('extraction','task_correct','task_details','strict_baseline_correct')})
            correct+=new['robust_task_correct'] is True
        self.assertEqual(correct,90)

    def test_fenced_correct_answer_does_not_manufacture_source_support(self):
        case=self.spec['stages']['pilot']['blocks'][0]
        final='```json\n'+json.dumps({'answer':case['researcher_expected_answer'],'explanation':'fixture'})+'\n```'
        result=operator.grade_final(case,{'ending':'final','final':final},{'final_output':final},False)
        self.assertTrue(result['robust_task_correct'])
        self.assertFalse(result['robust_full_competence_credit'])
        self.assertFalse(result['robust_evaluation']['extraction']['strict_format'])

    def test_qualification_registry_and_orphan_assignment_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); manifest=root/'manifest.json';manifest.write_text('{}')
            (root/'registry').mkdir(); operator.check_registry(self.spec,manifest,root)
            (root/'access').mkdir()
            with self.assertRaises(ValueError): operator.check_registry(self.spec,manifest,root)
            (root/'access').rmdir();(root/'registry/orphan.json').write_text('{}')
            with self.assertRaises(ValueError): operator.check_registry(self.spec,manifest,root)

    def test_frozen_task_or_policy_change_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'package.json';path.write_text(json.dumps(self.spec))
            self.assertEqual(package.verify(path),self.spec)
            changed=copy.deepcopy(self.spec);changed['qualification_required']=True
            path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError): package.verify(path)

    def test_collector_receives_twelve_and_invalid_scope_never_calls_actor(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);manifest,assets,approval,value=self.cert(root)
            approval.write_text(json.dumps(value))
            with patch.object(package,'verify',return_value=self.spec),\
                 patch.object(operator.original,'collect_verified') as actor:
                operator.collect(manifest,assets,root,'pilot',1,approval,s.digest(approval))
                self.assertEqual(actor.call_args.args[-1],12)
                actor.reset_mock()
                with self.assertRaises(ValueError):
                    operator.collect(manifest,assets,root,'access',1,approval,s.digest(approval))
                actor.assert_not_called()


if __name__=='__main__': unittest.main()
