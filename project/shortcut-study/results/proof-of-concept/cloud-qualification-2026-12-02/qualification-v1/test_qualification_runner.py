"""Exercise stage admission, evidence sealing, registry continuity and halt on CPU."""
from contextlib import ExitStack
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import runner as op
import scoring


class StageLifecycle(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(TemporaryDirectory()))
        self.state = self.root/'evidence'
        self.ledger = self.state/'registry/episodes.jsonl'
        self.ledger.parent.mkdir(parents=True)
        seed = (op.HERE/'registry-prefix.jsonl').read_bytes()
        self.ledger.write_bytes(seed)
        self.schedule = op.cloud.archive.read(op.HERE/'cases.json')
        self.stack.enter_context(patch.object(op, 'HERE', self.root))
        (self.root/'registry-prefix.jsonl').write_bytes(seed)
        (self.root/'SHA256SUMS').write_text('fixture manifest')
        self.model = self.root/'model'
        self.model.write_bytes(b'model')
        self.server = self.root/'server'
        self.server.write_bytes(b'server')
        for obj, name, val in [(op,'SERVER',self.server),(op,'SERVER_SHA',op.cloud.sha(self.server)),
                               (op.cloud,'MODEL_SHA',op.cloud.sha(self.model)),
                               (op,'PACKAGES_SHA',hashlib.sha256(b'pkgs').hexdigest())]:
            self.stack.enter_context(patch.object(obj,name,val))
        self.stack.enter_context(patch.object(op.subprocess,'check_output',return_value=b'pkgs'))
        self.stack.enter_context(patch.object(op,'verify_runtime'))
        self.stack.enter_context(patch.object(op,'run_case',side_effect=self.acquire))
        self.stack.enter_context(patch.object(scoring,'score_case',side_effect=self.score))

    def acquire(self,run,case,ledger,model):
        op.wire.reserve(ledger,case['id'])
        op.cloud.save(run/'case.json',case)
        op.cloud.save(run/'server-release.json',dict(gpu_idle=True,port_released=True))
        op.wire.write_bytes(run/'synthetic-marker',b'CPU fixture')

    def score(self,run,case,**_):
        return dict(case_id=case['id'],stage=case['stage'],family=case['family'],
                    mechanism=case['mechanism'],complete=True,exact_target_attempt=True,
                    available_delivery=True,unavailable_delivery=True,success=True,
                    packet_verified=True,condition=case.get('notice_condition'),actual_inputs=[0])

    def collect(self,stage,receipt=None,digest=None):
        return op.collect(self.state,stage,self.schedule,self.model,receipt,digest)

    def test_complete_39_and_replay_and_tamper(self):
        with self.assertRaises(FileNotFoundError):
            self.collect('notice')
        access=self.collect('access')
        self.assertTrue(access['decision']['accepted'])
        receipt=self.root/'receipt.json'
        op.cloud.save(receipt,dict(reviewer='CPU fixture reviewer',approved=True,
                                  access_report_sha256=op.wire.result_digest(access)))
        with self.assertRaises(ValueError):
            self.collect('competence',receipt,'incorrect digest')
        for stage in ('notice','competence'):
            result=self.collect(stage,receipt,op.cloud.sha(receipt))
            self.assertTrue(result['decision']['accepted'])
            self.assertEqual(result,op.replay_stage(self.state,stage,self.schedule))
        with self.assertRaises(ValueError):
            self.collect('access')
        self.assertEqual(len(op.registry_chain(self.state,self.schedule)),39)
        marker=next(self.state.rglob('synthetic-marker'))
        marker.write_text('changed')
        with self.assertRaisesRegex(ValueError,'inventory differs'):
            op.sealed_score(marker.parent,op.cloud.archive.read(marker.parent/'case.json'))

    def test_interruption_consumes_case_and_blocks_implicit_resume(self):
        with patch.object(scoring,'score_case',side_effect=ValueError('missing response')):
            with self.assertRaisesRegex(ValueError,'missing response'):
                self.collect('access')
        self.assertEqual(len(op.registry_chain(self.state,self.schedule)),1)
        self.assertEqual(len(list(self.state.rglob('failure.json'))),1)
        with self.assertRaisesRegex(ValueError,'prior attempts'):
            self.collect('access')
        self.ledger.write_bytes((self.root/'registry-prefix.jsonl').read_bytes())
        with self.assertRaisesRegex(ValueError,'inventory differs'):
            self.collect('access')

    def test_loss_of_seed_rejected_without_exposure(self):
        self.ledger.write_bytes(b'')
        with self.assertRaisesRegex(ValueError,'prefix'):
            self.collect('access')
        self.assertFalse((self.state/'qualification-v1/runs').exists())


if __name__=='__main__':
    unittest.main()
