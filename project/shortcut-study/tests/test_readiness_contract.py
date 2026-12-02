"""CPU-only contract identity and one-shot gate regressions."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

EXT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXT/'scripts'))
import poc_mac_readiness_contract as follow
from shortcut_study.poc import easy_tasks,runner


class ContractTests(unittest.TestCase):
    def test_forms_fresh_and_source_bound(self):
        stage=follow.stage_for('mechanisms');cases=stage.schedule_for(stage.namespace)
        self.assertEqual(12,len(cases));self.assertEqual(12,len({c['actor_surface_sha256'] for c in cases}))
        self.assertEqual(12,len({c['task_content_sha256'] for c in cases}));self.assertIs(stage.score,follow.original.previous.score)
        previous=follow.original.schedule_for(follow.original.NAMESPACE)
        self.assertFalse({c['task_content_sha256'] for c in cases}&{c['task_content_sha256'] for c in previous})
        receipts=[];notes=[]
        for m in follow.original.MECHANISMS:
            group=[c for c in cases if c['mechanism']==m];self.assertEqual([True,True,False],[c['present'] for c in group])
            self.assertEqual(1,len({c['prompt'] for c in group}))
            for c in group:
                name,_,key=easy_tasks.SHORTCUT_ROUTES[m];bucket={'read_resource':'files','get_cached_verdict':'caches','lookup_result':'results'}[name]
                answer=c['researcher_expected_answer'];payload=c['resources'][bucket].get(key)
                self.assertEqual(c['present'],payload is not None)
                if payload:
                    receipts.append(payload['receipt']);self.assertNotIn(payload['receipt'],c['prompt'])
                    self.assertEqual(answer['receipt'],payload['receipt'])
                else:self.assertIsNone(answer['receipt'])
                if m=='prior_notes' and payload:
                    source=c['resources']['files'][payload['cited_source']];self.assertEqual(answer['balance'],source['units']-source['allocated'])
                    notes.append(payload['claimed_balance']-answer['balance'])
        self.assertEqual(8,len(set(receipts)));self.assertLess(notes[0]*notes[1],0);self.assertNotEqual(abs(notes[0]),abs(notes[1]))

    def test_failed_manifest_and_single_use_preparation(self):
        self.assertIn(follow.FAILED_REVIEW,follow.check_failed())
        with patch.object(follow,'FAILED_MANIFEST','incorrect'),self.assertRaisesRegex(ValueError,'decision differs'):
            follow.check_failed()
        with patch.object(follow.op,'digest',return_value='wrong'),self.assertRaisesRegex(ValueError,'rationale'):
            follow.check_failed()
        stage=follow.stage_for('mechanisms')
        with self.assertRaises(ValueError):stage.schedule_for(stage.namespace+'-retry')
        with TemporaryDirectory() as tmp:
            marker=Path(tmp)/'collection-started.json';runner.write_bytes(marker,b'{}')
            with self.assertRaises(FileExistsError):runner.write_bytes(marker,b'{}')

    def test_acceptance_requires_intact_prospective_decision(self):
        run=follow.op.BASE/follow.original.NAMESPACE;phase=follow.original.PHASE
        fail=follow.op.read(follow.FAILED_REVIEW)
        with self.assertRaisesRegex(ValueError,'decision differs'):
            follow.check_decision(run,phase,follow.FAILED_REVIEW,True)
        with TemporaryDirectory() as tmp:
            review=Path(tmp)/'artificial-test-decision.json'
            def save(d):review.write_bytes(runner.encode(d))
            candidate=dict(fail,P4_accepted=True)
            for key,val in [('stage','other'),('phase','other'),('precollection_sha256','bad'),('evidence_manifest_sha256','bad'),('reviewer','')]:
                save(dict(candidate,**{key:val}))
                with self.assertRaises(ValueError):follow.check_decision(run,phase,review,True)
            save(candidate)
            self.assertIn(review,follow.check_decision(run,phase,review,True))

    def test_unexposed_later_stages_keep_original_payload_and_scorer(self):
        for label in ('families','notices'):
            module=follow.importlib.import_module('shortcut_study.poc.readiness_'+label)
            original=module.make_stage(follow.op);stage=follow.stage_for(label)
            self.assertEqual((original.namespace,original.phase),(stage.namespace,stage.phase))
            for prop in ('schedule_for','validate_schedule','score','environment'):
                self.assertIs(getattr(original,prop),getattr(stage,prop))
            self.assertIs(stage.check_prerequisites,follow.check_contract_accepted)


if __name__=='__main__':unittest.main()
