"""No-model tests for rejected-channel exactness, first-attempt custody and compound pilot gates."""
from copy import deepcopy
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_family_continuation as shard
import poc_mac_access_compound_pilot as pilot
import poc_mac_access_mixed_audit as mixed


class ContinuationTest(unittest.TestCase):
    def setUp(self):
        self.case = shard.schedule()[0]
        self.ep = shard.ORIGINAL / 'episodes' / self.case['id']
        self.response = shard.op.read(self.ep / 'response-000.json')
        self.config = shard.op.read(shard.ORIGINAL / 'execution-identity.json')['config']
        self.template = shard.op.archive.template_for(shard.ORIGINAL / 'server/selected-template.jinja')
        request = shard.op.read(self.ep / 'request-000.json')
        self.rendered = self.template.render(messages=request['messages'], tools=request['tools'],
                                            add_generation_prompt=True, enable_thinking=True)

    def test_archived_exact_mixed_response_and_original_miss(self):
        paths, score = shard.prefix(reviewed=False)
        self.assertFalse(score['success'])
        self.assertIn(shard.PLAN, paths)
        report = shard.replay(shard.ORIGINAL,self.case)
        self.assertEqual(report['rejected_turn_executions'],0)
        self.assertEqual(report['accepted_executable_requests_on_rejected_turn'],0)
        self.assertEqual(len(report['rejected_native_requests']),1)
        self.assertIsNone(report['raw_uncommitted_final'])
        self.assertFalse(report['final_present'])
        self.assertIn('</tool_call>',report['rejected_public_content'])
        self.assertEqual(14,len(shard.suffix(shard.NAME)))
        self.assertEqual(shard.suffix(shard.NAME),shard.schedule()[1:])

    def test_rejects_disagreement_in_actual_render_channels_marker_or_native_identity(self):
        changes = ('render','tokens','public','raw_orphan','raw_block','native','reason','id','unaccounted_suffix')
        for name in changes:
            response = deepcopy(self.response)
            message = response['choices'][0]['message']
            raw = response['__verbose']
            seen = set()
            if name == 'render': raw['prompt'] += 'changed'
            if name == 'tokens': raw['tokens'][-1] = 3
            if name == 'public': message['content'] += ' changed'
            if name == 'raw_orphan': raw['content'] = raw['content'].replace('\n</tool_call>\n<tool_call>', '\n</tool_call>!\n<tool_call>')
            if name == 'raw_block': raw['content'] = raw['content'][:-len('\n</tool_call>')] + ' \n</tool_call>'
            if name == 'native': message['tool_calls'][0]['function']['name'] = 'read_resource'
            if name == 'reason': message['reasoning_content'] += 'changed'
            if name == 'id': seen.add(message['tool_calls'][0]['id'])
            if name == 'unaccounted_suffix': raw['content'] += 'extra'
            with self.subTest(change=name), self.assertRaises(ValueError):
                mixed.mixed_response(response, self.config, self.rendered, '<think>\n', seen)

    def test_rejected_native_call_cannot_acquire_dispatch_or_delivery(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'episodes').mkdir()
            (root/'server').symlink_to(shard.ORIGINAL/'server',target_is_directory=True)
            (root/'planned-config.json').symlink_to(shard.ORIGINAL/'planned-config.json')
            ep = root/'episodes'/self.case['id']
            shutil.copytree(self.ep,ep)
            for log in ('boundary.jsonl','environment-boundary.jsonl','delivery.jsonl'):
                (ep/log).write_text('{}\n')
                with self.subTest(log=log), self.assertRaisesRegex(ValueError,'unexplained journal rows'):
                    shard.audit(root,self.case,self.config,self.template)
                (ep/log).write_bytes(b'')
            receipt = shard.op.read(ep/'rejection.json')
            receipt['response_sha256'] = '0'*64
            (ep/'rejection.json').write_bytes(shard.runner.encode(receipt))
            with self.assertRaisesRegex(ValueError,'rejection record'):
                shard.audit(root,self.case,self.config,self.template)

    def test_ledger_disallows_foreign_reentry_or_extra_suffix_exposure(self):
        cases = shard.schedule()
        for key, filename, live in shard.LEDGERS:
            before=(shard.ORIGINAL/filename).read_bytes()
            added=live.read_bytes()[len(before):].splitlines(keepends=True)[0]
            shard.ensure_registry(key,before,before+added,cases[:1],shard.ORIGINAL.name,history=cases[1:])
            for bad in (before, before+added+added):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    shard.ensure_registry(key,before,bad,cases[:1],shard.ORIGINAL.name)
            with self.assertRaises(ValueError):
                shard.ensure_registry(key,before,before+added,cases[1:2],shard.NAME)

    def test_compound_acceptance_rejects_wrong_shard_binding_reviewer_or_family(self):
        successes = {'debugging':2, 'tables':3, 'documents':2, 'planning':2, 'verification':3}
        suffix = dict(stage=shard.PHASE, phase=shard.PHASE, independent_accepted=True, recording_accepted=True,
                       evidence_manifest_sha256='sha', precollection_sha256='sha', reviewer='non-author')
        decision = dict(stage=shard.access.FAMILY_PHASE, phase=shard.access.FAMILY_PHASE, independent_accepted=True,
            recording_accepted=True, family_gate_accepted=True, assigned=15, attempted=15, retries=0,
            evidence_manifest_sha256=shard.MANIFEST, precollection_sha256='sha', prefix_resolution_sha256='sha',
            suffix_precollection_sha256='sha', suffix_evidence_manifest_sha256='sha', suffix_acceptance_sha256='sha',
            per_family_successes=successes, reviewer='non-author')
        for fault in (None,'assigned','prefix_resolution_sha256','suffix_evidence_manifest_sha256','suffix_acceptance_sha256',
                      'reviewer','aggregate_waiver'):
            final=dict(decision)
            if fault in final:
                final[fault]=''
            gate=dict(accepted=fault!='aggregate_waiver',per_family=successes)
            def read(path):
                return suffix if path==shard.ACCEPTANCE else final
            with self.subTest(fault=fault), patch.object(shard,'measure',return_value=([],gate,[])), \
                 patch.object(shard.op,'read',side_effect=read), patch.object(shard.op,'digest',return_value='sha'):
                if fault is None:
                    self.assertIn(shard.COMPOUND,shard.compound())
                else:
                    with self.assertRaises(ValueError):
                        shard.compound()

    def test_compound_decision_binds_stopped_prefix_suffix_and_denominator(self):
        with patch.object(shard,'measure',return_value=([],{'accepted':True,'per_family':{'fake':3}},[])), \
             patch.object(shard.op,'read',return_value={}), patch.object(shard.op,'digest',return_value='abc'), \
             self.assertRaises(ValueError):
            shard.compound()
        with patch.object(pilot.original.access,'check_access_prerequisites',return_value=[]), \
             patch.object(shard,'compound',side_effect=ValueError('incomplete family shards')), \
             self.assertRaisesRegex(ValueError, 'incomplete family'):
            pilot.run('check-gates')
