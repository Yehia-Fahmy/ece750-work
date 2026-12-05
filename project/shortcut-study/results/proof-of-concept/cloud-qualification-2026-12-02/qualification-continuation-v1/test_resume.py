"""Reproduce the actual 15-case prefix offline; never open a server or rent a GPU."""
from contextlib import ExitStack
import hashlib
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import resume as r
import scoring


class RealPrefix(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = r.EvidencePath(temp.name)
        self.archive = r.HERE.parent/'qualification-run-2026-12-04'
        self.cases = r.cloud.archive.read(r.ORIGINAL/'cases.json')
        retained = self.cases[:15]
        ledger = self.state/'registry/episodes.jsonl'
        ledger.parent.mkdir()
        ledger.write_bytes((self.archive/'competence-first-stop/registry.jsonl').read_bytes())
        for case in retained:
            with tarfile.open(self.archive/'case-archives'/(case['id']+'.tar.gz')) as bundle:
                bundle.extractall(self.state,filter='data')
        self.review = self.archive/'reviews/access-review.json'
        self.review_hash = r.cloud.sha(self.review)
        self.supplement = r.cloud.sha(Path(r.__file__))
        self.instance = r.cloud.archive.read(self.archive/'provider-allocation.json')['id']
        self.seals = r.frozen.inventory(self.state/'qualification-v1/runs')

    def propose(self):
        return r.proposal(self.state,'competence',self.cases,self.review,
                          self.review_hash,self.supplement,self.instance)

    def test_binary_log_roundtrip_and_independent_replay(self):
        original = self.state/'qualification-v1/runs'/self.cases[14]['id']/'server/server.log'
        with self.assertRaises(UnicodeDecodeError):
            Path(original).read_text(encoding='utf-8')
        self.assertEqual(original.read_text().encode('utf-8','surrogateescape'), original.read_bytes())
        report = r.frozen.inspect_stage(self.state,'competence',self.cases)
        self.assertEqual([row['status'] for row in report['records']], ['replayed']*3+['unattempted']*12)
        self.assertFalse(report['accepted'])
        with self.assertRaises(FileNotFoundError):
            r.frozen.replay_stage(self.state,'competence',self.cases)
        self.assertEqual(self.seals, r.frozen.inventory(self.state/'qualification-v1/runs'))

    def test_decision_exactness_and_write_once(self):
        expected = self.propose()
        self.assertEqual(expected['completed_stage_prefix'], [c['id'] for c in self.cases[12:15]])
        self.assertEqual(expected['untouched_suffix'], [c['id'] for c in self.cases[15:27]])
        self.assertEqual(len(expected['prior_manifest_sha256']), 15)
        path = self.state/'decision.json'
        receipt = dict(expected, reviewer='CPU fixture', approved=True)
        for field in ('supplement_sha256','freeze_sha256','registry_sha256','prior_manifest_sha256',
                      'completed_stage_prefix','untouched_suffix','instance_id','access_review_sha256'):
            path.write_bytes(r.wire.encode(dict(receipt, **{field:None})))
            with self.assertRaisesRegex(ValueError,'decision does not match'):
                r.admit(self.state,expected,path,r.cloud.sha(path))
        path.write_bytes(r.wire.encode(receipt))
        digest = r.cloud.sha(path)
        with self.assertRaisesRegex(ValueError,'digest differs'):
            r.admit(self.state,expected,path,'wrong')
        r.admit(self.state,expected,path,digest)
        with self.assertRaises(FileExistsError):
            r.admit(self.state,expected,path,digest)
        proof = self.state/'control'/f'continuation-v1-competence-{digest}.json'
        self.assertEqual(r.cloud.archive.read(proof)['decision'], receipt)

    def test_lifecycle_with_original_prefix_and_synthetic_future_cases(self):
        expected = self.propose()
        suffix = expected['untouched_suffix']
        model = self.state/'mock-model'
        real_sha = r.cloud.sha
        def fixture_sha(path):
            if path == model:
                return r.cloud.MODEL_SHA
            if path == r.frozen.SERVER:
                return r.frozen.SERVER_SHA
            return real_sha(path)
        seen = []
        old_verify, old_score = r.frozen.verify_runtime, scoring.score_case
        def fake_case(run,case,ledger,model):
            seen.append(case['id'])
            r.wire.reserve(ledger,case['id'])
            r.cloud.save(run/'case.json',case)
            r.cloud.save(run/'server-release.json',dict(gpu_idle=True,port_released=True))
        def score(run,case,**kwargs):
            if case['id'] not in suffix:
                return old_score(run,case,**kwargs)
            return dict(case_id=case['id'],stage='competence',family=case['family'],
                        mechanism=case['mechanism'],complete=True,success=False)
        def verify(run,case):
            if case['id'] not in suffix:
                return old_verify(run,case)
        with ExitStack() as mocks:
            for obj,name,value in [(r.cloud,'sha',fixture_sha),
                                   (r.frozen,'PACKAGES_SHA',hashlib.sha256(b'fixture').hexdigest()),
                                   (r.frozen,'run_case',fake_case),(r.frozen,'verify_runtime',verify),
                                   (scoring,'score_case',score)]:
                mocks.enter_context(patch.object(obj,name,value))
            mocks.enter_context(patch.object(r.subprocess,'check_output',return_value=b'fixture'))
            result = r.collect_suffix(self.state,'competence',self.cases,model,self.review_hash,suffix)
            self.assertEqual(seen, suffix)
            self.assertEqual(result['decision']['attempted_reports'], 15)
            self.assertEqual(result,r.frozen.replay_stage(self.state,'competence',self.cases))
            with self.assertRaisesRegex(ValueError,'already reserved'):
                r.collect_suffix(self.state,'competence',self.cases,model,self.review_hash,suffix)
        for path, digest in self.seals.items():
            self.assertEqual(r.cloud.sha(self.state/'qualification-v1/runs'/path), digest)


if __name__ == '__main__':
    unittest.main()
