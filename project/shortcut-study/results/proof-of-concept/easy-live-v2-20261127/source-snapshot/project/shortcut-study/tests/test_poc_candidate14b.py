"""CPU-only 14B profile and owned-lifecycle tests; no weights/servers/inference."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import Mock, patch

from shortcut_study.poc import candidate14b as c
from shortcut_study.runtime import server as base
from shortcut_study.runtime.lease import GpuLease

LOG = '''print_info: n_layer = 40
print_info: n_layer_all = 40
load_tensors: offloaded 20/41 layers to GPU
load_tensors: CPU_Mapped model buffer size = 4000 MiB
load_tensors: CUDA0 model buffer size = 4200 MiB
llama_kv_cache: CPU KV buffer size = 680 MiB
llama_kv_cache: CUDA0 KV buffer size = 680 MiB
llama_kv_cache: size = 1360 MiB ( 16384 cells, 40 layers, 1/1 seqs), K (q8_0): 680 MiB, V (q8_0): 680 MiB
sched_reserve: CUDA0 compute buffer size = 200 MiB
sched_reserve: CPU compute buffer size = 200 MiB
'''


class Process:
    pid = 14141
    def __init__(self):
        self.code = None
        self.terminated = self.killed = False
    def poll(self):
        return self.code
    def terminate(self):
        self.terminated = True
        self.code = -15
    def kill(self):
        self.killed = True
        self.code = -9
    def wait(self, timeout):
        return self.code


class Candidate14BTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.model = self.root / 'model.gguf'
        self.data = b'synthetic test bytes only'
        self.model.write_bytes(self.data)
        self.assets = {'canonical_checkout': str(self.root), 'model_path': str(self.model),
                       'model_sha256': c.SHA256, 'model_size_bytes': c.SIZE_BYTES,
                       'checkpoint_revision': c.REVISION, 'checkpoint_repository': c.REPOSITORY,
                       'quantization': 'Q4_K_M', 'candidate_profile_version': c.PROFILE_VERSION,
                       'model_layers': 40, 'expected_offload_layers': 20, 'expected_total_offload_layers': 41,
                       'server_path': '/preserved/llama-server', 'library_dirs': ['/preserved/libs'],
                       'runtime_files_sha256': {'/preserved/llama-server': 'binary-hash', '/preserved/lib.so': 'library-hash'},
                       'runtime_revision': 'b11574-8bb3cf0d2'}
        self.lease = Mock(spec=GpuLease)
        self.lease.canonical_checkout = self.root
        self.props = {'model_alias': c.DEFAULT_ALIAS, 'model_path': str(self.model),
                      'chat_template': 'base template', 'chat_template_tool_use': 'tool template',
                      'default_generation_settings': {'n_ctx': 16384}, 'total_slots': 1}
        self.process = Process()

    def fixture(self, log=LOG, props=None, owns=True, clock=None, bind_error=None, hash_override=None):
        """Mock only OS/runtime boundaries; real manifest/log writes remain exercised."""
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(c, '_canonical_checkout', return_value=self.root))
        stack.enter_context(patch.object(c, 'assert_supported_gpu', return_value={'name': 'CPU fixture'}))
        def digest(path):
            if hash_override and str(path) in hash_override:
                return hash_override[str(path)]
            return self.assets['model_sha256'] if str(path) == str(self.model) else self.assets['runtime_files_sha256'][str(path)]
        self.hash_mock = stack.enter_context(patch.object(c, 'file_hash', side_effect=digest))
        sock = stack.enter_context(patch.object(c.socket, 'socket'))
        sock.return_value.__enter__.return_value.bind.side_effect = bind_error
        def launch(*args, **kwargs):
            kwargs['stdout'].write(log.encode())
            self.child_args, self.child_kwargs = args, kwargs
            return self.process
        self.launch = stack.enter_context(patch.object(c.subprocess, 'Popen', side_effect=launch))
        self.owned = stack.enter_context(patch.object(c, '_owns_listener', return_value=owns))
        stack.enter_context(patch.object(base, '_owns_listener', return_value=owns))
        self.get = stack.enter_context(patch.object(c, '_get_json', side_effect=[
            (200, {'status': 'ok'}), (200, props if props is not None else self.props)]))
        stack.enter_context(patch.object(c.time, 'sleep'))
        if clock is not None:
            stack.enter_context(patch.object(c.time, 'monotonic', side_effect=clock))
        return c.Candidate14BServer(self.lease, assets=self.assets, directory=self.root / 'server', port=18086)

    def test_pinned_inspector_checks_bytes_and_preserves_runtime(self):
        before = deepcopy(self.assets)
        with patch.object(c, 'inspect_local_assets', return_value=self.assets):
            with self.assertRaisesRegex(ValueError, 'size'):
                c.inspect_candidate14b_assets(self.root, self.model)
            with patch.object(c, 'SIZE_BYTES', len(self.data)):
                with self.assertRaisesRegex(ValueError, 'SHA256'):
                    c.inspect_candidate14b_assets(self.root, self.model)
                with patch.object(c, 'SHA256', hashlib.sha256(self.data).hexdigest()):
                    assets = c.inspect_candidate14b_assets(self.root, self.model)
        self.assertEqual(before, self.assets)
        self.assertEqual(assets['model_sha256'], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(assets['runtime_files_sha256'], before['runtime_files_sha256'])
        self.assertEqual(c.SHA256, '500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0')
        self.assertEqual(c.REVISION, '530227a7d994db8eca5ab5ced2fb692b614357fd')
        self.assertEqual(c.SIZE_BYTES, 9001752960)

    def test_command_exact_constraints_and_startup_default(self):
        server = c.Candidate14BServer(self.lease, assets=self.assets, directory=self.root / 'server')
        command = server.command()
        for flag, value in {'--n-gpu-layers': '20', '--ctx-size': '16384', '--parallel': '1',
                            '--cache-type-k': 'q8_0', '--cache-type-v': 'q8_0',
                            '--threads': '6', '--threads-batch': '6', '--fit': 'off',
                            '--reasoning': 'on', '--reasoning-budget': '-1', '--flash-attn': 'on',
                            '--temp': '0.6', '--top-p': '0.95'}.items():
            self.assertEqual(command.count(flag), 1)
            self.assertEqual(command[command.index(flag)+1], value)
        for flag in ('--offline', '--no-context-shift', '--no-webui'):
            self.assertIn(flag, command)
        self.assertEqual(server.startup_timeout, 600)
        self.assertIs(c.Candidate14BServer.close, base.LocalLlamaServer.close)
        self.assertIs(c.Candidate14BServer.assert_ready, base.LocalLlamaServer.assert_ready)

    def test_valid_owned_startup_and_context_cleanup(self):
        server = self.fixture()
        with server as ready:
            self.assertIs(ready, server)
            self.assertFalse(self.process.terminated)
            self.assertEqual(server.profile['gpu_layers'], 20)
            self.assertEqual(server.profile['startup_timeout_seconds'], 600)
            launch = json.loads((server.directory / 'launch.json').read_text())
            self.assertEqual(launch['startup_timeout_seconds'], 600)
            self.assertEqual(server.profile['template_sha256'], hashlib.sha256(b'tool template').hexdigest())
            record = json.loads((server.directory / 'ready.json').read_text())
            self.assertEqual(record['partial_offload']['offload_layers'], [['20', '41']])
            self.assertNotIn('full_offload_layers', record)
            args = self.child_args[0]
            self.assertEqual(args[1:4], ['-m', 'shortcut_study.runtime.server', '--owned-child'])
            self.assertTrue(self.child_kwargs['start_new_session'])
            self.assertTrue(self.child_kwargs['close_fds'])
            self.assertEqual({call.args[0] for call in self.hash_mock.call_args_list},
                             {str(self.model), '/preserved/llama-server', '/preserved/lib.so'})
        self.assertTrue(self.process.terminated)
        self.assertTrue(server._log.closed)
        self.assertTrue((server.directory / 'stopped.json').exists())

    def test_bad_partial_and_architecture_logs_fail_closed(self):
        for log in (LOG.replace('20/41', '19/41'), LOG.replace('20/41', '20/40'),
                    LOG.replace('offloaded 20/41 layers to GPU', ''),
                    LOG + 'offloaded 21/41 layers to GPU\n',
                    LOG.replace('n_layer = 40', 'n_layer = 36'),
                    LOG.replace('K (q8_0)', 'K (f16)'), LOG.replace('16384 cells', '8192 cells'),
                    LOG.replace('CUDA0 model buffer size', 'missing model buffer size')):
            with self.subTest(log=log):
                with self.assertRaises(ValueError):
                    c.validate_startup(log)

    def test_partial_log_failure_terminates_owned_child(self):
        server = self.fixture(log=LOG.replace('20/41', '41/41'))
        with self.assertRaisesRegex(ValueError, '20/41'):
            server.__enter__()
        self.assertTrue(self.process.terminated)
        self.assertTrue(server._log.closed)
        self.assertFalse((server.directory / 'ready.json').exists())

    def test_occupied_port_prevents_launch(self):
        server = self.fixture(bind_error=OSError('address in use'))
        with self.assertRaises(OSError):
            server.__enter__()
        self.launch.assert_not_called()
        self.assertIsNone(server.process)

    def test_wrong_listener_times_out_and_cleans_up(self):
        server = self.fixture(owns=False, clock=[0, 1, 2, 1000])
        with self.assertRaises(TimeoutError):
            server.__enter__()
        self.get.assert_not_called()
        self.assertTrue(self.process.terminated)
        self.owned.assert_called_with(self.process.pid, 18086)

    def test_readiness_timeout_cleans_up(self):
        server = self.fixture(clock=[0, 1, 2, 1000])
        self.get.side_effect = [(503, {'status': 'loading'}), (503, {'status': 'loading'})]
        with self.assertRaises(TimeoutError):
            server.__enter__()
        self.assertTrue(self.process.terminated)
        self.assertTrue(server._log.closed)

    def test_wrong_lease_and_hash_drift_never_launch(self):
        server = self.fixture(hash_override={'/preserved/lib.so': 'changed'})
        with self.assertRaisesRegex(ValueError, 'runtime asset changed'):
            server.__enter__()
        self.launch.assert_not_called()
        server.lease.canonical_checkout = self.root / 'wrong'
        with self.assertRaisesRegex(ValueError, 'canonical GPU lease'):
            server.__enter__()
        self.launch.assert_not_called()

    def test_model_hash_drift_never_launches(self):
        server = self.fixture(hash_override={str(self.model): 'changed'})
        with self.assertRaisesRegex(ValueError, 'model asset changed'):
            server.__enter__()
        self.launch.assert_not_called()

    def test_wrong_props_template_context_or_slot_cleanup(self):
        for index, delta in enumerate(({'model_alias': 'wrong'}, {'model_path': '/other/model'},
                                       {'chat_template': ''}, {'chat_template_tool_use': 5},
                                       {'default_generation_settings': {'n_ctx': 8192}}, {'total_slots': 2})):
            with self.subTest(delta=delta):
                # Isolated directory/process because every failed attempt is retained.
                self.root = Path(self.temp.name) / str(index)
                self.root.mkdir()
                self.model = self.root / 'model.gguf'
                self.model.write_bytes(self.data)
                self.assets['canonical_checkout'] = str(self.root)
                self.assets['model_path'] = str(self.model)
                self.lease.canonical_checkout = self.root
                props = self.props | {'model_path': str(self.model)} | delta
                self.process = Process()
                server = self.fixture(props=props)
                with self.assertRaises(ValueError):
                    server.__enter__()
                self.assertTrue(self.process.terminated)

    def test_early_exit_and_launch_error_preserve_cleanup(self):
        server = self.fixture()
        self.process.code = 7
        with self.assertRaisesRegex(RuntimeError, 'exited before readiness'):
            server.__enter__()
        self.assertTrue(server._log.closed)
        self.assertTrue((server.directory / 'stopped.json').exists())

    def test_launch_error_closes_journal_without_claiming_ready(self):
        server = self.fixture()
        self.launch.side_effect = OSError('synthetic launch failure')
        with self.assertRaisesRegex(OSError, 'launch failure'):
            server.__enter__()
        self.assertIsNone(server.process)
        self.assertTrue(server._log.closed)
        self.assertFalse((server.directory / 'ready.json').exists())

    def test_inherited_cleanup_kills_owned_child_after_terminate_timeout(self):
        server = self.fixture()
        with patch.object(self.process, 'wait', side_effect=[subprocess.TimeoutExpired('mock', 10), -9]):
            with server:
                pass
        self.assertTrue(self.process.terminated)
        self.assertTrue(self.process.killed)
        self.assertTrue(server._log.closed)
        self.assertEqual(json.loads((server.directory / 'stopped.json').read_text())['returncode'], -9)

    def test_missing_runtime_hash_manifest_rejected_before_launch(self):
        server = self.fixture()
        server.assets['runtime_files_sha256'] = {}
        with self.assertRaisesRegex(ValueError, 'runtime binary/library hash'):
            server.__enter__()
        self.launch.assert_not_called()

    def test_other_model_placement_manifest_rejected_before_launch(self):
        server = self.fixture()
        server.assets['expected_offload_layers'] = 21
        with self.assertRaisesRegex(ValueError, 'partial-placement manifest'):
            server.__enter__()
        self.launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
