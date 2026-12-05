"""Exercise stage admission, evidence sealing, registry continuity and halt on CPU."""
from contextlib import ExitStack
import hashlib
import json
import socket
import sys
import subprocess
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

    def test_read_only_prefix_after_partial_second_case(self):
        first, second = self.schedule[:2]
        def interrupted(run, case, ledger, model):
            self.acquire(run, case, ledger, model)
            ep = run/'episodes'/case['id']
            ep.mkdir(parents=True)
            op.cloud.save(ep/'identity.json', {'kind':'synthetic'})
            if case == second:
                op.wire.write_bytes(ep/'request-000.json', b'{}')
                raise RuntimeError('simulated interruption')
        with patch.object(op,'run_case',side_effect=interrupted):
            with self.assertRaisesRegex(RuntimeError,'simulated interruption'):
                self.collect('access')
        before = op.inventory(self.state)
        with patch.object(scoring,'score_prefix',create=True,return_value={'correct':None}) as partial:
            report = op.inspect_stage(self.state, 'access', self.schedule)
        self.assertEqual(op.inventory(self.state), before)
        self.assertEqual([r['status'] for r in report['records']],
                         ['replayed', 'partial'] + ['unattempted']*10)
        self.assertIsNone(report['records'][1]['prefix']['correct'])
        partial.assert_called_once()
        self.assertFalse(report['accepted'])
        self.assertFalse(report['continuation_authorized'])
        run=self.state/'qualification-v1/runs'/second['id']
        (run/'failure.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'inventory differs'):
            op.inspect_stage(self.state, 'access', self.schedule)
        with self.assertRaisesRegex(ValueError,'prior attempts'):
            self.collect('access')

    def test_only_complete_owner_checked_transport_is_trusted(self):
        ep=self.root/'episode'
        ep.mkdir()
        for i in range(2):
            (ep/f'request-{i:03}.json').write_text('{}')
            (ep/f'response-{i:03}.json').write_text('{}')
        path=self.root/'transport.jsonl'
        row=dict(response='response-000.json',http_status=200,owned_after=True,suspend_seconds=0)
        first=op.wire.encode(row)+b'\n'
        last=dict(row,response='response-001.json')
        path.write_bytes(first+op.wire.encode(last)+b'\n')
        self.assertEqual(op.transport_prefix(path,ep,partial=False),2)
        for tail in (b'', b'{', *(op.wire.encode(dict(last,**bad))+b'\n' for bad in
                               [dict(http_status=500),dict(suspend_seconds=2),dict(owned_after=False)])):
            path.write_bytes(first+tail)
            self.assertEqual(op.transport_prefix(path,ep,partial=True),1)
            with self.assertRaises(ValueError):
                op.transport_prefix(path,ep,partial=False)

    def test_loss_of_seed_rejected_without_exposure(self):
        self.ledger.write_bytes(b'')
        with self.assertRaisesRegex(ValueError,'prefix'):
            self.collect('access')
        self.assertFalse((self.state/'qualification-v1/runs').exists())


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux /proc ownership and CLOCK_BOOTTIME')
class OwnedLoopback(unittest.TestCase):
    def test_parent_owned_server_capture_and_guard(self):
        with TemporaryDirectory() as td, ExitStack() as stack:
            root = Path(td)
            run = root/'run'
            run.mkdir()
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            stack.enter_context(patch.object(op.cloud, 'PORT', port))
            template = (op.cloud.BASELINE/'server/selected-template.jinja').read_text()
            model = root/'model'
            props = root/'props.json'
            props.write_text(json.dumps(dict(model_alias=op.cloud.ALIAS, model_path=str(model),
                             total_slots=1, default_generation_settings=dict(n_ctx=16384),
                             chat_template=template)))
            script = root/'loopback.py'
            script.write_text("""from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import sys
class Handler(BaseHTTPRequestHandler):
    def reply(self, body):
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        self.reply(Path(sys.argv[2]).read_bytes())
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.reply(b'cpu-only loopback')
print('offloaded 65/65 layers to GPU', flush=True)
HTTPServer(('127.0.0.1', int(sys.argv[1])),Handler).serve_forever()
""")
            _, baseline = op.server_command(model)
            command = [sys.executable,'-u',str(script),str(port),str(props)]
            stack.enter_context(patch.object(op,'server_command',return_value=(command,baseline)))
            proc_ref = []
            real_popen = subprocess.Popen
            def start(*args,**kwargs):
                proc = real_popen(*args,**kwargs)
                proc_ref.append(proc)
                return proc
            stack.enter_context(patch.object(op.subprocess,'Popen',side_effect=start))
            changed = False
            def gpu(query,fields):
                if query == 'gpu':
                    return 'GPU-test, NVIDIA RTX A6000, 46068, 580.105.08, Enabled'
                if not proc_ref or proc_ref[0].poll() is not None:
                    return ''
                return (str(proc_ref[0].pid)+', GPU-other' if changed else str(proc_ref[0].pid)+', GPU-test')
            stack.enter_context(patch.object(op.cloud,'gpu',side_effect=gpu))
            def dispatch(case, out, ledger, config, *, capture, **_):
                nonlocal changed
                target = run/'response-000.json'
                self.assertEqual(capture(config,b'{}',target),200)
                self.assertEqual(target.read_bytes(),b'cpu-only loopback')
                real_capture=op.wire.capture_http
                def lose_owner_after_body(*args):
                    nonlocal changed
                    status=real_capture(*args)
                    changed=True
                    return status
                with patch.object(op.wire,'capture_http',side_effect=lose_owner_after_body):
                    with self.assertRaisesRegex(ValueError,'ownership changed'):
                        capture(config,b'{}',run/'response-001.json')
                records=op.cloud.archive.lines(run/'transport.jsonl')
                self.assertTrue(records[0]['owned_after'])
                self.assertEqual(records[1]['http_status'],200)
                self.assertFalse(records[1]['owned_after'])
                with self.assertRaisesRegex(ValueError,'ownership changed'):
                    capture(config,b'{}',run/'forbidden')
                self.assertFalse((run/'forbidden').exists())
            stack.enter_context(patch.object(op.mac_native_v2,'run_case',side_effect=dispatch))
            op.run_case(run,{'id':'fixture'},root/'ledger',model)
            self.assertEqual(op.cloud.archive.read(run/'device.json')['memory_mib'],46068)
            self.assertEqual(op.cloud.archive.lines(run/'transport.jsonl')[0]['http_status'],200)
            self.assertTrue(op.cloud.archive.read(run/'server-release.json')['port_released'])


if __name__=='__main__':
    unittest.main()
