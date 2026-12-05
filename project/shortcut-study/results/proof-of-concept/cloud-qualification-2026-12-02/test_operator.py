"""Linux socket and complete archived conversation fixtures. No inference."""
from dataclasses import asdict, replace
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import subprocess
import sys
import unittest
from unittest.mock import patch

from verify_export import verify

import importlib.util

spec = importlib.util.spec_from_file_location('cloud_operator', Path(__file__).with_name('cloud_operator.py'))
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


class LinuxFixtures(unittest.TestCase):
    def test_placement(self):
        row = 'GPU-fixture, NVIDIA RTX A6000, 49140, fixture, Disabled'
        self.assertEqual(op.placement('offloaded 65/65 layers to GPU', row)['memory_mib'], 49140)
        for log, devices in [('offloaded 64/65 layers to GPU', row), ('offloaded 65/65 layers to GPU', row + '\n' + row)]:
            with self.assertRaises(ValueError):
                op.placement(log, devices)

    def test_ecc_placement(self):
        log = 'offloaded 65/65 layers to GPU'
        row = 'GPU-fixture, NVIDIA RTX A6000, 46068, 580.105.08, Enabled'
        device = op.placement(log, row)
        self.assertEqual((device['memory_mib'], device['ecc_mode']), (46068, 'Enabled'))
        for invalid in (row.replace('Enabled', 'Disabled'), row.replace('Enabled', 'N/A'),
                        row.replace('46068', '24000'), row.replace('RTX A6000', 'A10'),
                        row.replace('GPU-fixture', 'unknown')):
            with self.subTest(inventory=invalid), self.assertRaises(ValueError):
                op.placement(log, invalid)

    def test_release_and_export(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            with subprocess.Popen([sys.executable, '-u', '-c',
                    'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",0)); s.listen(); '
                    'print(s.getsockname()[1]); time.sleep(60)'], stdout=subprocess.PIPE, text=True) as child:
                port = int(child.stdout.readline())
                with patch.object(op, 'gpu', return_value=''):
                    op.release(child, root, port)
            receipt = root / 'server-release.json'
            self.assertTrue(op.archive.read(receipt)['port_released'])
            manifest = root / 'manifest.json'
            op.save(manifest, {receipt.name: op.sha(receipt)})
            self.assertEqual(verify(root, op.sha(manifest)), 1)
            receipt.write_text('{}')
            with self.assertRaises(ValueError):
                verify(root, op.sha(manifest))

    def test_loopback_reconciliation(self):
        case = op.archive.read(op.BASELINE / 'schedule.json')[0]
        original = op.BASELINE / 'episodes' / case['id']
        recorded = sorted(original.glob('response-*.json'))
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                data = recorded[len(requests)].read_bytes()
                requests.append(body)
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        with TemporaryDirectory() as td, HTTPServer(('127.0.0.1', 0), Handler) as server:
            out = Path(td)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                ticks = Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19]
                baseline = op.archive.read(op.BASELINE / 'planned-config.json')['config']
                config = op.runner.Config(**dict(baseline, endpoint='http://127.0.0.1:' + str(server.server_port)),
                                          owner_pid=os.getpid(), owner_start_ticks=ticks)
                with self.assertRaises(ValueError):
                    op.runner.owned_listener(replace(config, owner_start_ticks='0'))
                reg = out / 'fixture-registry'
                op.mac_native_v2.run_case(case, out / 'episodes', reg, config, environment_factory=op.easy_live.JournalEnvironment,
                                          tool_schemas=op.easy_tasks.tools(), capture=op.runner.capture_http,
                                          evidence_class='cpu_synthetic_plumbing')
                with self.assertRaises(ValueError):
                    op.runner.reserve(reg, case['id'])
                self.assertEqual(requests, [p.read_bytes() for p in sorted(original.glob('request-*.json'))])
                (out / 'server').mkdir()
                (out / 'server/server.log').write_text("reasoning_start: '<think>\n'")
                op.save(out / 'case.json', case)
                op.save(out / 'config.json', asdict(config))
                (out / 'server/template.jinja').write_bytes((op.BASELINE / 'server/selected-template.jinja').read_bytes())
                def audit():
                    return op.replay(out, evidence_class='cpu_synthetic_plumbing')
                self.assertGreater(audit()['behavior']['actual_deliveries'], 0)
                turn = out / 'episodes' / case['id'] / 'response-001.json'
                damaged = op.archive.read(turn)
                damaged['__verbose']['prompt'] += 'corrupt'
                turn.write_bytes(op.runner.encode(damaged))
                with self.assertRaises(ValueError):
                    audit()
            finally:
                server.shutdown()
                thread.join()


if __name__ == '__main__':
    unittest.main()
