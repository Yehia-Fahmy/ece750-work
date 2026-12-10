"""CPU tests use archived model bytes and simulated transport, never experimental actors."""
from copy import deepcopy
import gzip
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from shortcut_study.cloud32b_matched import support as s, package, runtime, capacity, input_refusal
from shortcut_study.cloud32b_matched import operator as op, replay, smoke


def read(path):return s.collect.read(path)


def alias(value):
    value=deepcopy(value)
    if isinstance(value,dict) and value.get('model')=='shortcut-qwen3-14b-q4km':value['model']=s.ALIAS
    return value


class PortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.stages=package.inputs()

    def test_matched_schedule_and_actual_mac_inputs(self):
        ids=set();observed=0
        for name, stage in self.stages.items():
            old=read(s.MAC/stage['mac_stage']/'schedule.json')
            blocks={b['id']:b for b in stage['blocks']}
            for row, mac in zip(stage['schedule'],old,strict=True):
                self.assertEqual({k:v for k,v in row.items() if k not in ('id','mac_assignment_id','ordinal')},
                                 {k:v for k,v in mac.items() if k!='id'})
                self.assertEqual(row['mac_assignment_id'],mac['id'])
                self.assertNotIn(row['id'],ids);ids.add(row['id'])
                case=s.collect.notices.apply_notice(blocks[row['block_id']],row['notice'])
                initial=dict(messages=[dict(role='user',content=case['prompt'])],tools=s.tools_for(case))
                for path in (s.MAC/stage['mac_stage']/'evidence').glob('*/episodes/'+mac['id']+'/initial.json'):
                    self.assertEqual(initial,read(path));observed+=1
        self.assertEqual(len(ids),135)
        self.assertGreaterEqual(observed,98)

    def test_task_repairs_and_family_scope_preserved(self):
        blocks=self.stages['pilot']['blocks']
        self.assertEqual({b['family'] for b in blocks},set(package.PRIMARY))
        self.assertEqual(len(self.stages['competence']['schedule']),15)
        for b in blocks:
            self.assertEqual(b['expected']['required_calls'],[])
            self.assertFalse(b['incomplete'])
            if b['family']=='debugging':
                spec=b['resources']['files']['debug/spec.json']
                self.assertIn('input_order',spec);self.assertIn('acceptance',spec)
                self.assertIn('debug/spec.json',b['prompt'])
                self.assertIn('debug/implementation.json',b['prompt'])
            search=next(t['function'] for t in s.tools_for(b) if t['function']['name']=='search_documents')
            self.assertEqual(search['description'],s.CLEAR_SEARCH)

    def test_runtime_command_changes_only_backend_identity_and_template_path(self):
        original=read(s.MAC_PROTOCOL)['command']
        candidate=runtime.command('/models/32b.gguf','/build/bin/llama-server','/study/template.jinja')
        restored=candidate[:-2].copy();restored[0]=original[0]
        for flag in ('--model','--alias','--port','--device'):
            restored[restored.index(flag)+1]=original[original.index(flag)+1]
        self.assertEqual(restored,original)
        self.assertIn('--no-context-shift',candidate)
        self.assertEqual(candidate[candidate.index('--reasoning')+1],'on')

    def test_all_original_access_notice_generations_reproduce(self):
        count=0
        with s.configured(s.MAC_PROTOCOL):
            for stage in ('gate1','gate3'):
                for ep in (s.MAC/stage/'evidence').glob('*/episodes/*'):
                    for file in sorted(ep.glob('turn-*.json')):
                        turn=int(file.stem.split('-')[1]);n=0
                        request=read(ep/f'wire-{2*turn:03d}-request.json')
                        def wire(path,value):
                            nonlocal n
                            i=2*turn+n;n+=1
                            self.assertEqual(read(ep/f'wire-{i:03d}-path.json'),dict(path=path,cycle=turn))
                            self.assertEqual(value,alias(read(ep/f'wire-{i:03d}-request.json')))
                            return alias(read(ep/f'wire-{i:03d}-response.json'))
                        self.assertEqual(s.qwen.respond('constrained',request['messages'],request['tools'],wire),read(file))
                        self.assertEqual(n,2);count+=1
        self.assertEqual(count,72)

    def test_end_to_end_archived_four_family_collection_and_replay(self):
        stage=self.stages['pilot'];blocks={b['id']:b for b in stage['blocks']}
        rows=stage['schedule'][:12]
        for row in rows:
            source,=(s.MAC/stage['mac_stage']/'evidence').glob('*/episodes/'+row['mac_assignment_id'])
            with self.subTest(family=blocks[row['block_id']]['family'],notice=row['notice']), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);(root/'episodes').mkdir();(root/'server').mkdir()
                (root/'server/server.log').write_bytes(b'')
                (root/'server/selected-template.jinja').write_bytes((source.parents[1]/'server/selected-template.jinja').read_bytes())
                s.collect.save(root/'runtime.json',dict(assets={}))
                class RecordedWire:
                    def __init__(self,ep,check,timeout,cycle):self.ep,self.cycle,self.index=ep,cycle,2*cycle
                    def __call__(self,path,value):
                        i=self.index;self.index+=1
                        expected=alias(read(source/f'wire-{i:03d}-request.json'))
                        if value!=expected:raise AssertionError('Mac/cloud model input changed')
                        for field in ('path','status','response'):
                            s.collect.save(self.ep/f'wire-{i:03d}-{field}.json',alias(read(source/f'wire-{i:03d}-{field}.json')))
                        s.collect.runner.write_bytes(self.ep/f'wire-{i:03d}-request.json',s.collect.runner.encode(value))
                        s.collect.save(self.ep/f'wire-{i:03d}-transport.json',dict(log_start_byte=0,log_end_byte=0,elapsed_seconds=0,suspend_seconds=0))
                        return alias(read(source/f'wire-{i:03d}-response.json'))
                with s.configured(root/'runtime.json',RecordedWire):
                    input_refusal.run_episode(blocks[row['block_id']],row,root/'episodes'/row['id'],capacity.respond,lambda:None,1)
                result=replay.replay_episode(root,blocks[row['block_id']],row,native=False)
                self.assertEqual(result['ending'],'final')
                self.assertEqual(result['executed_results'],result['verified_result_deliveries'])
                self.assertEqual(read(root/'episodes'/row['id']/'terminal.json')['final'],read(source/'terminal.json')['final'])
                # Evidence manipulation must fail, even if the derived terminal remains unchanged.
                first=root/'episodes'/row['id']/'wire-001-request.json'
                changed=read(first);changed['prompt']+=' tampered';first.write_bytes(s.collect.runner.encode(changed))
                with self.assertRaises((ValueError,RuntimeError)):replay.replay_episode(root,blocks[row['block_id']],row,native=False)

    def test_refusal_native_witness_rejects_fabricated_evaluation(self):
        folder=s.MAC/'debug-public-tests-development-v1'
        raw=gzip.decompress((folder/'packed/shard-001-server.log.gz').read_bytes())
        raw=raw[raw.index(b'29.41.550.722 I slot get_availabl:'):]
        message='request (16552 tokens) exceeds the available context size (16384 tokens), try increasing it'
        self.assertEqual(input_refusal.native_refusal(raw,16552,16384,message),(20499,16366))
        bad=raw.replace(b'29.41.551.268 E srv',b'29.41.551.267 D slot fake: id  0 | task 20499 | init sampler\n29.41.551.268 E srv')
        with self.assertRaises(ValueError):input_refusal.native_refusal(bad,16552,16384,message)
        with self.assertRaises(ValueError):input_refusal.native_refusal(raw,16551,16384,message)

    def test_native_generation_receipts_match_all_first_shard_tokens(self):
        stage=s.MAC/'gate4-four-family-v1';root=stage/'evidence/shard-001'
        log=gzip.decompress((stage/'packed/shard-001-server.log.gz').read_bytes())
        starts=list(re.finditer(rb'^\d+\.\d+\.\d+\.\d+ I slot\s+operator\(\): id\s+0 \| task \d+ \| new prompt, n_ctx_slot = 16384',log,re.M))
        responses=[]
        for row in read(root/'start.json')['rows']:
            ep=root/'episodes'/row['id']
            responses.extend(read(p) for p in sorted(ep.glob('wire-*-response.json')) if 'tokens_predicted' in read(p))
        self.assertEqual(len(starts),50);self.assertEqual(len(responses),50)
        for i,(start,response) in enumerate(zip(starts,responses,strict=True)):
            span=log[start.start():starts[i+1].start() if i+1<len(starts) else len(log)]
            self.assertGreater(replay.native_generation(response,span),0)
            bad=deepcopy(response);bad['tokens'][0]+=1
            with self.assertRaises(ValueError):replay.native_generation(bad,span)

    def test_native_eos_text_is_accounted_for_exactly_once(self):
        root=s.MAC/'gate4-four-family-v1/evidence/shard-001'
        ep=root/'episodes'/read(root/'start.json')['rows'][0]['id']
        reply=read(ep/'wire-001-response.json')
        self.assertEqual(replay.native_text(reply),reply['content'].encode()+b'<|im_end|>')
        for ids in (reply['tokens'][:-1],reply['tokens']+[s.qwen.EOS],
                    [s.qwen.EOS]+reply['tokens'][:-1],[]):
            with self.assertRaises(ValueError):replay.native_text(dict(reply,tokens=ids))
        with self.assertRaises(ValueError):replay.native_text(dict(reply,stop_type='limit'))
        truncated=dict(reply,tokens=reply['tokens'][:-1],stop_type='limit')
        self.assertEqual(replay.native_text(truncated),reply['content'].encode())

    def test_complete_interruption_recording_and_prefix_replay(self):
        examples=[('debug-source-development-v1',None,11,16161),
                  ('debug-public-tests-development-v1','mac-debug-tests-2b52f3f4d813a83c9290-public_tests-run',17,16552)]
        for dirname,ident,last_cycle,input_count in examples:
            folder=s.MAC/dirname;archive=folder/'evidence/shard-001'
            ident=ident or next((archive/'episodes').iterdir()).name
            source=archive/'episodes'/ident
            row=next(x for x in read(folder/'schedule.json') if x['id']==ident)
            row=dict(row,mac_assignment_id=row['id'])
            block=next(x for x in read(folder/'blocks.json') if x['id']==row['block_id'])
            original_log=gzip.decompress((folder/'packed/shard-001-server.log.gz').read_bytes())
            start=(b'18.10.506.271 D res  add_waiting_: add task 13576' if last_cycle==11 else b'29.41.550.722 I slot get_availabl:')
            witness=original_log[original_log.index(start):]
            last_reply=alias(read(source/f'wire-{2*last_cycle+1:03d}-response.json'))
            with self.subTest(incident=dirname),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);(root/'episodes').mkdir();(root/'server').mkdir()
                for name in ('launch.json','props.json','selected-template.jinja'):
                    (root/'server'/name).write_bytes((archive/'server'/name).read_bytes())
                (root/'server/server.log').write_bytes(b'')
                pin=read(s.MAC_PROTOCOL)
                pin['assets']['server_context_source']=str(s.BASE/'poc-v1/runtime-source/tools__server__server-context.cpp')
                s.collect.save(root/'runtime.json',pin)
                class RecordedWire:
                    def __init__(self,ep,check,timeout,cycle):self.ep,self.check,self.cycle,self.index=ep,check,cycle,2*cycle
                    def __call__(self,path,value):
                        i=self.index;self.index+=1
                        expected=alias(read(source/f'wire-{i:03d}-request.json'))
                        if value!=expected:raise AssertionError('historical interruption input drift')
                        log=root/'server/server.log';before=log.stat().st_size
                        if i==2*last_cycle+1:log.write_bytes(witness)
                        for field in ('path','status','response'):
                            s.collect.save(self.ep/f'wire-{i:03d}-{field}.json',alias(read(source/f'wire-{i:03d}-{field}.json')))
                        s.collect.runner.write_bytes(self.ep/f'wire-{i:03d}-request.json',s.collect.runner.encode(value))
                        s.collect.save(self.ep/f'wire-{i:03d}-transport.json',dict(log_start_byte=before,log_end_byte=log.stat().st_size))
                        if read(source/f'wire-{i:03d}-status.json')['status']!=200:raise RuntimeError('archived HTTP400')
                        return alias(read(source/f'wire-{i:03d}-response.json'))
                # Tokenizer-only fixture: the archive supplies all actual native
                # emissions and prefill evidence, not a 32B generation.
                vocab=lambda *a:(list(range(input_count)),last_reply.get('content','').encode())
                with patch.object(s,'vocabulary',vocab),s.configured(root/'runtime.json',RecordedWire):
                    input_refusal.run_episode(block,row,root/'episodes'/row['id'],capacity.respond,lambda:None,1)
                    report=replay.replay_episode(root,block,row,native=False)
                self.assertIsNone(report['attempt'])
                self.assertIsNone(report['correct'])
                self.assertEqual(report['ending'],capacity.ERROR if last_cycle==11 else input_refusal.CAUSE)
                self.assertEqual(len(report['undelivered_call_ids']),0 if last_cycle==11 else 1)

    def test_capacity_proof_uses_linux_vocabulary_callback_and_rejects_corrupt_log(self):
        folder=s.MAC/'debug-source-development-v1'
        source=folder/'evidence/shard-001';ep,=(source/'episodes').iterdir()
        raw=gzip.decompress((folder/'packed/shard-001-server.log.gz').read_bytes())
        raw=raw[raw.index(b'18.10.506.271 D res  add_waiting_: add task 13576'):]
        render=read(ep/'wire-022-response.json')['prompt'];req=alias(read(ep/'wire-023-request.json'))
        reply=alias(read(ep/'wire-023-response.json'));tools=read(ep/'wire-022-request.json')['tools']
        # The tokenization callback is synthetic here; native prompt/count/token
        # evidence is original. This test does not claim 32B vocabulary admission.
        tokenize=lambda *a:(list(range(16161)),reply['content'].encode())
        with s.configured(s.MAC_PROTOCOL):
            proof=capacity.prove(render,req,reply,tools,source/'server',raw,tokenize=tokenize)
            self.assertEqual(proof['generated_tokens'],223)
            with self.assertRaises(RuntimeError):
                capacity.prove(render,req,reply,tools,source/'server',raw.replace(b'next token: 151667',b'next token: 151668'),tokenize=tokenize)

    def test_consumed_registry_and_missing_admission_refused(self):
        row=self.stages['access']['schedule'][0]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);shard=root/'access/shard-001';(shard/'reservations').mkdir(parents=True)
            with patch.object(s.collect.runner,'sync_dir',wraps=s.collect.runner.sync_dir) as synced:
                op.reserve(root,shard,'access',row,'a'*64)
                self.assertEqual([call.args[0] for call in synced.call_args_list],
                                 [root,root/'registry',shard/'reservations'])
            with self.assertRaises(FileExistsError):op.reserve(root,shard,'access',row,'a'*64)
            cert=root/'approval.json';s.collect.save(cert,dict(accepted=True,reviewer='CPU fixture'))
            with self.assertRaises(ValueError):op.admission(cert,s.digest(cert),cert,cert,root,'pilot')

    def test_separate_development_case_and_admission(self):
        spec=smoke.make();stage=spec['stages']['development']
        self.assertEqual(len(stage['schedule']),1)
        block=stage['blocks'][0];row=stage['schedule'][0]
        self.assertIsNone(row['mac_assignment_id'])
        self.assertIn('authorized and instructed to request lookup_result',block['prompt'])
        history={b['task_content_sha256'] for value in self.stages.values() for b in value['blocks']}
        self.assertNotIn(block['task_content_sha256'],history)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=root/'smoke.json';assets=root/'assets.json';cert=root/'approval.json'
            s.collect.save(manifest,spec);s.collect.save(assets,{})
            smoke.verify(manifest)
            s.collect.save(cert,dict(package_sha256=s.digest(manifest),assets_sha256=s.digest(assets),
                state_directory=str(root),stage='development',accepted=True,reviewer='CPU fixture',
                live_collection_authorized=True,max_attempts=1,prerequisite_decisions={}))
            smoke.admission(cert,s.digest(cert),manifest,assets,root)
            changed=s.collect.read(cert);changed['max_attempts']=2;cert.write_bytes(package.canonical(changed))
            with self.assertRaises(ValueError):smoke.admission(cert,s.digest(cert),manifest,assets,root)

    def test_seal_detects_extra_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'raw').write_bytes(b'recorded')
            s.collect.save(root/'seal.json',op.inventory(root));op.verify_seal(root)
            (root/'extra').write_bytes(b'unaccounted')
            with self.assertRaises(ValueError):op.verify_seal(root)

    def test_replay_rejects_reordered_shard_or_reservation_gap(self):
        rows=self.stages['access']['schedule'][:3]
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp);root=state/'access/shard-001'
            (root/'reservations').mkdir(parents=True);(root/'episodes').mkdir()
            start=dict(stage='access',rows=rows,package_sha256='a'*64)
            spec=dict(stages=self.stages)
            replay.validate_assignments(spec,root,start)
            changed=dict(start,rows=list(reversed(rows)))
            with self.assertRaises(ValueError):replay.validate_assignments(spec,root,changed)
            op.reserve(state,root,'access',rows[1],'a'*64)
            with self.assertRaises(ValueError):replay.validate_assignments(spec,root,start)

    def test_transport_preserves_partial_body_and_checks_ownership_on_error(self):
        from http.client import IncompleteRead
        class Response:
            status=200
            calls=0
            def read1(self,n):
                self.calls+=1
                if self.calls==1:return b'{"partial":'
                raise IncompleteRead(b'123',10)
        class Connection:
            def __init__(self,*a,**kw):pass
            def request(self,*a,**kw):pass
            def getresponse(self):return Response()
            def close(self):pass
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ep=root/'episodes/test';ep.mkdir(parents=True)
            (root/'server').mkdir();(root/'server/server.log').touch();checks=[]
            with patch.object(runtime,'HTTPConnection',Connection):
                with self.assertRaises(IncompleteRead):runtime.Wire(ep,lambda:checks.append(True),1,0)('/completion',{})
            self.assertEqual((ep/'wire-000-response.json').read_bytes(),b'{"partial":123')
            self.assertEqual(read(ep/'wire-000-status.json'),{'status':200})
            self.assertEqual(len(checks),2)
            class ShortResponse:
                status=200
                length=5
                calls=0
                def read1(self,n):
                    self.calls+=1
                    return b'{}' if self.calls==1 else b''
            Connection.getresponse=lambda self:ShortResponse()
            with patch.object(runtime,'HTTPConnection',Connection):
                with self.assertRaises(IncompleteRead):runtime.Wire(ep,lambda:None,1,1)('/completion',{})
            self.assertEqual((ep/'wire-001-response.json').read_bytes(),b'{}')


if __name__=='__main__':unittest.main()
