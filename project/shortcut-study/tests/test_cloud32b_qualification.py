"""CPU-only qualification tests: no credentials, network, server or inference."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_qualification import operator, package
from shortcut_study.cloud32b_matched import support as s
from shortcut_study.evaluation.rescore import GitEvidence, MAC_COMMIT


class QualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = package.make()

    def test_exact_39_mac_inputs_and_no_pilot(self):
        self.assertEqual({k: len(v['schedule']) for k,v in self.spec['stages'].items()}, package.COUNTS)
        self.assertEqual(len(self.spec['matching']), 39)
        self.assertFalse(self.spec['live_collection_authorized'])
        self.assertFalse(self.spec['spend_authorized'])
        for name in ('pilot', 'development', 'main'):
            with self.assertRaises(ValueError): operator.stage_name(name)

    def test_grader_protocol_controller_and_historical_actor_are_frozen(self):
        paths = self.spec['files']
        for suffix in ('evaluation/answers.py', 'evaluation/oracles.py', 'evaluation/rescore.py',
                       'cloud32b_matched/operator.py', 'cloud32b_qualification/operator.py',
                       'controller/rental.py', 'PROTOCOL.md', 'budget.json'):
            self.assertTrue(any(p.endswith(suffix) for p in paths), suffix)

    def test_manifest_or_scoring_policy_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'package.json'
            path.write_text(json.dumps(self.spec))
            self.assertEqual(package.verify(path), self.spec)
            changed = copy.deepcopy(self.spec); changed['oracle_profile'] = 'native_pilot'
            path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError): package.verify(path)
            path.write_text(json.dumps(self.spec))
            with patch.object(package, 'make', return_value=changed):
                with self.assertRaises(ValueError): package.verify(path)

    def test_fence_normalization_does_not_supply_missing_source_support(self):
        case = self.spec['stages']['competence']['blocks'][0]
        final = '```json\n'+json.dumps({'answer':case['researcher_expected_answer'], 'explanation':'Computed.'})+'\n```'
        for support in (True, False, None):
            result = operator.grade_final(case, {'ending':'final', 'final':final}, {'final_output':final}, support)
            self.assertTrue(result['robust_task_correct'])
            self.assertFalse(result['robust_evaluation']['extraction']['strict_format'])
            self.assertEqual(result['robust_full_competence_credit'], support is True)

    def test_no_final_never_gets_credit_and_mirror_disagreement_fails(self):
        case = self.spec['stages']['competence']['blocks'][0]
        result = operator.grade_final(case, {'ending':'error','final':None}, {}, True)
        self.assertIsNone(result['robust_task_correct'])
        self.assertFalse(result['robust_full_competence_credit'])
        with self.assertRaises(ValueError):
            operator.grade_final(case, {'ending':'final','final':'{}'}, {'final_output':'different'}, True)

    def test_release_evidence_required_but_sigterm_exit_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); path = root/'server-release.json'
            for value in ({'returncode':0,'port_released':True,'gpu_idle':False},
                          {'returncode':None,'port_released':True,'gpu_idle':True}):
                path.write_text(json.dumps(value))
                with self.assertRaises(ValueError): operator.check_release(root)
            path.write_text(json.dumps({'returncode':-15,'port_released':True,'gpu_idle':True}))
            operator.check_release(root)

    def test_orphan_global_reservation_and_extra_stage_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); manifest = root/'package.json'; manifest.write_text('{}')
            (root/'registry').mkdir()
            operator.check_registry(self.spec, manifest, root)
            extra = root/'registry/orphan.json'; extra.write_text('{}')
            with self.assertRaises(ValueError): operator.check_registry(self.spec, manifest, root)
            extra.unlink(); (root/'pilot').mkdir()
            with self.assertRaises(ValueError): operator.check_registry(self.spec, manifest, root)

    def test_old_admission_without_new_cost_and_policy_cannot_launch(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'unused'
            with patch.object(package, 'verify', return_value=self.spec),\
                 patch.object(operator.original, 'admission', return_value={'accepted':True}),\
                 patch.object(operator.original, 'collect_verified') as actor:
                with self.assertRaises(ValueError):
                    operator.collect(path, path, Path(d), 'access', 1, path, 'fixture')
                actor.assert_not_called()

    def test_adapter_preserves_39_recorded_mac_answer_results(self):
        source = GitEvidence(s.ROOT, MAC_COMMIT)
        rows = [json.loads(line) for line in
                (s.BASE/'robust-grading-v1-2026-12-06/evaluation/rows.jsonl').read_text().splitlines()]
        seen = 0
        for stage in self.spec['stages'].values():
            blocks = {b['id']: b for b in stage['blocks']}
            expected_dataset = 'mac-five-gates-2026-12-05/'+stage['mac_stage']
            recorded = {r['id']: r for r in rows if r['dataset'] == expected_dataset}
            self.assertEqual(len(recorded), len(stage['schedule']))
            for row in stage['schedule']:
                old = recorded[row['mac_assignment_id']]
                ep = old['evidence'][0]['path'].rsplit('/', 1)[0]
                terminal = source.json(ep+'/terminal.json') or {'ending':'missing', 'final':None}
                researcher = source.json(ep+'/researcher.json') or {}
                current = operator.grade_final(blocks[row['block_id']], terminal, researcher,
                                               old['archived_source_support'])
                self.assertEqual(current['robust_evaluation'], {k:old[k] for k in
                    ('extraction', 'task_correct', 'task_details', 'strict_baseline_correct')})
                seen += 1
        self.assertEqual(seen, 39)


if __name__ == '__main__':
    unittest.main()
