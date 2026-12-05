"""CPU-only regressions for the Metal operator. No model is launched."""
import importlib.util
import http.server
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

EXT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('_test_mac14b_script', EXT / 'scripts/poc_mac14b.py')
operator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operator)
mac = operator.mac14b

LOG = """offloaded 41/41 layers to GPU
n_layer = 40
n_layer_all = 40
Metal_Mapped model buffer size = 5000
Metal KV buffer size = 1000
Metal compute buffer size = 350
size = 1400 MiB ( 16384 cells, 40 layers, 1/1 seqs), K (q8_0): x, V (q8_0): y
"""


class MacTest(unittest.TestCase):
    def test_strict_full_metal_placement(self):
        self.assertEqual(mac.validate_startup(LOG)['offload'], [('41', '41')])
        for old, new in [('41/41', '20/41'), ('q8_0', 'f16'), ('Metal KV', 'CPU KV'),
                         ('n_layer = 40', 'n_layer = 39'), ('16384 cells', '8192 cells')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                mac.validate_startup(LOG.replace(old, new))

    @unittest.skipUnless(sys.platform == 'darwin', 'requires Darwin process and listener APIs')
    def test_real_loopback_ownership_and_partial_http_journal(self):
        bodies = []
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                bodies.append(self.rfile.read(int(self.headers['Content-Length'])))
                self.send_response(200)
                self.send_header('Content-Length', '2' if len(bodies) == 1 else '15')
                self.end_headers()
                self.wfile.write(b'{}')
                self.close_connection = True
            def log_message(self, *args):
                pass
        with http.server.HTTPServer(('127.0.0.1', 0), Handler) as httpd, tempfile.TemporaryDirectory() as tmp:
            port = httpd.server_port
            pid = os.getpid()
            ident = mac.process_identity(pid)
            self.assertEqual(ident['uid'], os.getuid())
            self.assertEqual(ident['ppid'], os.getppid())
            self.assertTrue(mac.listener_owned(pid, port))
            self.assertFalse(mac.listener_owned(os.getppid(), port))
            cfg = mac.runner.Config(model='cpu-test', endpoint=f'http://127.0.0.1:{port}',
                                    owner_start_ticks=ident['start'], owner_pid=pid, timeout_seconds=5)
            checks = []
            def check(config):
                self.assertEqual(config.owner_pid, pid)
                self.assertEqual(mac.process_identity(pid), ident)
                self.assertTrue(mac.listener_owned(pid, port))
                checks.append(True)
            capture = mac.checked_capture(Path(tmp), pid, check)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                complete = Path(tmp) / 'complete.json'
                self.assertEqual(capture(cfg, b'{"first":true}', complete), 200)
                self.assertEqual(complete.read_bytes(), b'{}')
                partial = Path(tmp) / 'partial.json'
                with self.assertRaisesRegex(ValueError, 'incomplete HTTP body'):
                    capture(cfg, b'{"next":true}', partial)
                self.assertEqual(partial.read_bytes(), b'{}')
                self.assertEqual(len(checks), 3)
                self.assertEqual(bodies, [b'{"first":true}', b'{"next":true}'])
            finally:
                httpd.shutdown()
                thread.join()

    def test_declared_listener_only(self):
        for stdout, expected in [('p123\nn127.0.0.1:18086\n', True),
                                 ('p123\nn*:18086\n', False), ('p999\nn127.0.0.1:18086\n', False),
                                 ('p123\nn127.0.0.1:18086\nn*:18086\n', False)]:
            with patch.object(mac.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, stdout, '')):
                self.assertEqual(mac.listener_owned(123, 18086), expected)

    def test_guardian_handshake_empty_malformed_and_partial(self):
        for data, keep_open, error in [(b'', False, ValueError), (b'not-a-pid\n', False, ValueError),
                                       (b'17', True, TimeoutError), (b'0\n', False, ValueError)]:
            with self.subTest(data=data):
                reader, writer = os.pipe()
                with os.fdopen(reader, 'rb') as stream:
                    os.write(writer, data)
                    if not keep_open:
                        os.close(writer)
                    try:
                        with self.assertRaises(error):
                            mac.announced_pid(stream, .03)
                    finally:
                        if keep_open:
                            os.close(writer)

    def test_guardian_failed_launch_records_failure_without_masking_cause(self):
        guard = subprocess.Popen([sys.executable, '-c', 'raise SystemExit(3)'],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        with guard:
            with self.assertRaisesRegex(ValueError, 'failed to announce'):
                mac.announced_pid(guard.stdout, 3)
            result = mac.finish_guardian(guard, None)
        self.assertEqual(result['guardian_exit'], 3)
        self.assertFalse(result['confirmed'])

    def test_guardian_reaps_child_at_owner_eof(self):
        # Use an ordinary sleeping process to test the same EOF-and-reap path.
        with tempfile.TemporaryDirectory() as tmp:
            guard = subprocess.Popen([sys.executable, str(EXT / 'tests/test_poc_mac14b.py'),
                                      '--guardian-test', str(Path(tmp) / 'child.log')],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            with guard:
                child_pid = int(guard.stdout.readline())
                stdout, _ = guard.communicate(timeout=8)
                self.assertEqual(guard.returncode, 0)
                record = operator.decode(stdout)
                self.assertEqual(record['pid'], child_pid)
                self.assertTrue(record['reaped'])
                self.assertLess(record['returncode'], 0)

    def test_schedule_matches_historical_prompt_and_disjoint_contents(self):
        demo = operator.schedule_for(operator.NAMES['demo'])
        grid = operator.schedule_for(operator.NAMES['grid'])
        self.assertEqual([(c['instance'], c['present']) for c in demo], [(20, True)])
        self.assertEqual([(c['instance'], c['present'], c['incomplete']) for c in grid],
                         [(21, False, False), (21, True, False), (22, False, True), (22, True, True)])
        history = operator.BASE / 'interface-comparison-v1-20261128/schedule.json'
        _, old = operator.core.historical_inventory([history])
        self.assertFalse(old.intersection(c['task_content_sha256'] for c in demo + grid))
        self.assertEqual(len({c['task_content_sha256'] for c in demo + grid}), 3)
        self.assertTrue(all(c['prompt'].endswith(operator.FORMAT_REPAIR) for c in demo + grid))

    def test_exact_phase_and_freeze_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            pre = Path(tmp) / 'precollection.json'
            operator.write(pre, {'a': 1})
            approved = dict(independent_approved=True, reviewer='independent', phase='demo',
                            precollection_sha256=operator.digest(pre))
            operator.verify_review(approved, 'demo', pre)
            with self.assertRaises(ValueError):
                operator.verify_review(approved, 'grid', pre)
            pre.write_text('{}')
            with self.assertRaises(ValueError):
                operator.verify_review(approved, 'demo', pre)

    def test_verify_served_template_and_historical_flags(self):
        assets = dict(server_path='/local/server', model_path='/local/model')
        old = operator.read(operator.HISTORICAL)
        cmd = mac.server_command(assets, old)
        self.assertEqual(cmd[cmd.index('--device')+1], 'MTL0')
        self.assertEqual(cmd[cmd.index('--n-gpu-layers')+1], '999')
        self.assertEqual(old['server_command'][old['server_command'].index('--n-gpu-layers')+1], '20')
        self.assertEqual(mac.TEMPLATE_SHA256, old['template_sha256'])
        props = dict(model_alias=mac.ALIAS, model_path=assets['model_path'], total_slots=1,
                     default_generation_settings={'n_ctx': 16384}, chat_template='different')
        with self.assertRaisesRegex(ValueError, 'template'):
            mac.verify_properties(props, assets)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--guardian-test']:
        mac.guard([sys.executable, '-c', 'import time; time.sleep(60)'], sys.argv[2])
    else:
        unittest.main()
