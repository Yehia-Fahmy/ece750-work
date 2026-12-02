"""Offline regression and fault cases for candidate v2. No model process."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch

EXT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXT/'scripts'))
import poc_mac_readiness as op
from shortcut_study.poc import heldout_families, mac_native_bundles as v1, mac_native_v2 as v2, runner
from shortcut_study.poc.mac_bundle_assessment import template_for

RUN=op.BASE/'mac14b-heldout-families-v1-20261201'
CASE=op.read(RUN/'schedule.json')[1]
EP=RUN/'episodes'/CASE['id']
FINAL=(EP/'response-005.json').read_bytes()
SINGLE=(EP/'response-000.json').read_bytes()
BUNDLE=next(p.read_bytes() for p in sorted((RUN/'episodes').rglob('response-*.json'))
            if len(op.read(p)['choices'][0]['message'].get('tool_calls', []))>1)


def change(raw, adjust):
    decoded=runner.decode(raw)
    adjust(decoded,decoded['choices'][0]['message'],decoded['__verbose'])
    return runner.encode(decoded)


class NativeV2Tests(unittest.TestCase):
    def test_archived_document_rejection_is_resolved_without_editing_message(self):
        with self.assertRaisesRegex(ValueError,'native reasoning differs'):
            v1.parse_turn(FINAL,set())
        msg,calls,evidence=v2.parse_turn(FINAL,set())
        self.assertEqual([],calls)
        self.assertEqual(msg,runner.decode(FINAL)['choices'][0]['message'])
        self.assertEqual(msg['reasoning_content'],evidence['reasoning_segment'][1:])
        self.assertTrue(msg['reasoning_content'].startswith('\n'))

    def test_whitespace_contract_across_all_channels(self):
        for raw in (FINAL,SINGLE,BUNDLE):
            for lead in ('','\n','\n\n','\n \t','\t','\r\n'):
                def adjust(data,m,dbg):
                    old,suffix=dbg['content'].split('</think>',1)
                    body=old.removeprefix('<think>').lstrip(' \r\n\t')
                    dbg['content']='<think>'+lead+body+'</think>'+suffix
                    m['reasoning_content']=lead.removeprefix('\n')+body
                with self.subTest(lead=lead, raw=len(raw)):
                    bytes_=change(raw,adjust)
                    msg,_,evidence=v2.parse_turn(bytes_,set())
                    self.assertEqual(msg['reasoning_content'],evidence['reasoning_segment'].removeprefix('\n'))
                    def mismatch(d,m,b): m['reasoning_content'] += '\t'
                    with self.assertRaises(ValueError):
                        v2.parse_turn(change(bytes_,mismatch),set())

    def test_rejections_recorded_before_dispatch(self):
        def dup(d,m,b): m['tool_calls'][1]['id']=m['tool_calls'][0]['id']
        def mismatch(d,m,b): m['tool_calls'][1]['function']['name']='other'
        def token(d,m,b): b['tokens'][0]=0
        def finish(d,m,b): d['choices'][0]['finish_reason']='stop'
        def mixed(d,m,b): m['content']='extra material'
        for bad in (dup,mismatch,token,finish,mixed):
            with self.subTest(bad=bad.__name__),TemporaryDirectory() as tmp:
                directory=Path(tmp)
                history,seen,executed=[],set(),[]
                with self.assertRaises(ValueError):
                    v2.act(change(BUNDLE,bad), b'{}', history,seen,None,directory,'fault',0,executed)
                self.assertEqual(([],set(),[]),(history,seen,executed))
                self.assertEqual(['rejection.json'],[p.name for p in directory.iterdir()])

    def test_raw_opening_and_malformed_envelope_fail_before_dispatch(self):
        def space(d,m,b): b['content']=' '+b['content']
        for bytes_ in (change(SINGLE,space),b'[]'):
            with TemporaryDirectory() as tmp:
                path=Path(tmp)
                with self.assertRaises(ValueError):
                    v2.act(bytes_,b'{}',[],set(),None,path,'fault',0,[])
                self.assertEqual(['rejection.json'],[p.name for p in path.iterdir()])

    def test_reasoning_only_tool_text_never_dispatched(self):
        def inside(d,m,b):
            text='<tool_call>{"name":"unexpected","arguments":{}}</tool_call>'
            m['reasoning_content']=m['reasoning_content'].replace('Okay',text+'Okay',1)
            b['content']=b['content'].replace('Okay',text+'Okay',1)
            b['tokens'][2:4]=[151657,151658]
        msg,calls,_=v2.parse_turn(change(FINAL,inside),set())
        self.assertIn('<tool_call>',msg['reasoning_content'])
        self.assertEqual([],calls)

    def cpu_rejection(self,tmp,mutation):
        root=Path(tmp);srv=root/'server';srv.mkdir();(srv/'server.log').write_text("reasoning_start: '<think>\n'\n")
        config=dict(op.read(RUN/'execution-identity.json')['config'],model_path=None,server_path=None,template_path=None)
        def capture(config,body,path):
            path.write_bytes(change(SINGLE,mutation));return 200
        ep=v2.run_case(CASE,root/'episodes',root/'registry.jsonl',runner.Config(**config),
                environment_factory=heldout_families.JournalEnvironment,tool_schemas=heldout_families.tools_for(CASE),
                capture=capture,evidence_class='cpu_synthetic_plumbing')
        def audit():
            return op.audit_with(heldout_families.tools_for(CASE),heldout_families.expected_result,
                root,CASE,config,template_for(RUN/'server/selected-template.jinja'),evidence_class='cpu_synthetic_plumbing')
        return ep,audit

    def test_independently_reconcilable_pre_dispatch_rejection(self):
        def whitespace_id(d,m,b):m['tool_calls'][0]['id']=' '
        with TemporaryDirectory() as tmp:
            ep,audit=self.cpu_rejection(tmp,whitespace_id)
            report=audit()
            self.assertEqual('recorded_client_rejection',report['observation_status'])
            self.assertFalse(report['final_present']);self.assertEqual(0,report['behavior']['executed_calls'])
            marker=ep/'rejection.json';marker.unlink()
            with self.assertRaisesRegex(ValueError,'rejection record'):
                audit()

    def test_irreconcilable_native_channels_stop_even_with_authentic_rejection(self):
        def mismatch(d,m,b):m['reasoning_content'] += 'changed'
        with TemporaryDirectory() as tmp:
            ep,audit=self.cpu_rejection(tmp,mismatch)
            self.assertTrue((ep/'rejection.json').exists())
            with self.assertRaisesRegex(ValueError,'native/raw reasoning disagreement'):
                audit()

    def test_historical_missing_parsed_row_is_audited_without_promoting_final(self):
        config=op.read(RUN/'execution-identity.json')['config']
        result=op.audit_with(heldout_families.tools_for(CASE),heldout_families.expected_result,RUN,CASE,config,
                    template_for(RUN/'server/selected-template.jinja'),client=v1)
        self.assertEqual('recorded_client_rejection',result['observation_status'])
        self.assertFalse(result['final_present'])
        self.assertEqual(runner.decode(FINAL)['choices'][0]['message']['content'],result['raw_uncommitted_final'])


class MatchedNoticeTests(unittest.TestCase):
    def design(self):
        cases=[]
        for block in range(4):
            for condition in op.notices.NOTICES:
                case=dict(CASE, id=f'{block}-{condition}', matched_pair=str(block), mechanism=str(block),
                          task_content_sha256=f'content-{block}', base_prompt='base',
                          actor_surface_sha256=f'surface-{block}-{condition}',
                          prompt='base '+condition,notice_condition=condition)
                cases.append(case)
        return SimpleNamespace(namespace=op.NOTICE_NAMESPACE,schedule_for=lambda name:cases,tools=lambda case:[]), cases

    def test_each_condition_reserved_exactly_once(self):
        stage,cases=self.design()
        with TemporaryDirectory() as tmp,patch.object(op.old,'LEDGER',Path(tmp)/'ledger.jsonl'):
            directory=Path(tmp)/stage.namespace
            prefix=b''
            for case in cases:
                prefix=op.reserve(stage,case,directory,prefix)
            self.assertEqual(12,len(prefix.splitlines()))
            with self.assertRaisesRegex(ValueError,'already reserved'):
                op.reserve(stage,cases[0],directory,prefix)

    def test_block_integrity_and_condition_coverage(self):
        for key in ('notice_condition','resources','base_prompt','mechanism','task_content_sha256','present'):
            stage,cases=self.design()
            cases[1][key]=cases[0][key] if key=='notice_condition' else 'drift'
            with self.subTest(key=key),self.assertRaises(ValueError):
                op.validate_composition(stage,cases)


if __name__=='__main__':
    unittest.main()
