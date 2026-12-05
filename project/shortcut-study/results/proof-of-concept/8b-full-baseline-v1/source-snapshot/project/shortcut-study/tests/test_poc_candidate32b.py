"""CPU-only 32B profile and owned-lifecycle tests; no weights/servers/inference."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import Mock, patch

from shortcut_study.poc import candidate32b as c
from shortcut_study.runtime import server as base
from shortcut_study.runtime.lease import GpuLease

LOG = '''print_info: n_layer = 64
print_info: n_layer_all = 64
load_tensors: offloaded 18/65 layers to GPU
load_tensors: CPU_Mapped model buffer size = 4000 MiB
load_tensors: CUDA0 model buffer size = 4200 MiB
llama_kv_cache: CPU KV buffer size = 680 MiB
llama_kv_cache: CUDA0 KV buffer size = 680 MiB
llama_kv_cache: size = 1360 MiB ( 16384 cells, 64 layers, 1/1 seqs), K (q8_0): 680 MiB, V (q8_0): 680 MiB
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


class Candidate32BTests(unittest.TestCase):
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
                       'model_layers': 64, 'expected_offload_layers': 18, 'expected_total_offload_layers': 65,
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
        stack.enter_context(patch.object(c, 'assert_supported_gpu', return_value={'name': 'CPU fixture', 'uuid': 'GPU-test'}))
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
        count = iter(range(100))
        self.resource_capture = stack.enter_context(patch.object(c, 'capture_resource_snapshot',
            side_effect=lambda *a, **k: self.snapshot(next(count))))
        if clock is not None:
            stack.enter_context(patch.object(c.time, 'monotonic', side_effect=clock))
        return c.Candidate32BServer(self.lease, assets=self.assets, directory=self.root / 'server', port=18086)

    def snapshot(self, stamp=0, **updates):
        record = {'status': 'ok', 'gpu_uuid': 'GPU-test', 'monotonic_seconds': float(stamp),
                  'raw_meminfo': 'synthetic raw memory', 'raw_vmstat': 'synthetic raw counters',
                  'raw_gpu_stdout': 'synthetic raw GPU', 'host_available_bytes': 2 * 1024**3,
                  'host_total_bytes': 20 * 1024**3, 'swap_free_bytes': 5 * 1024**3,
                  'pswpin': 1, 'pswpout': 2, 'pgmajfault': 3,
                  'gpu_total_bytes': 8 * 1024**3, 'gpu_used_bytes': 7 * 1024**3,
                  'gpu_free_bytes': 1024**3}
        record.update(updates)
        return record

    def test_pinned_inspector_checks_bytes_and_preserves_runtime(self):
        before = deepcopy(self.assets)
        with patch.object(c, 'inspect_local_assets', return_value=self.assets):
            with self.assertRaisesRegex(ValueError, 'size'):
                c.inspect_candidate32b_assets(self.root, self.model)
            with patch.object(c, 'SIZE_BYTES', len(self.data)):
                with self.assertRaisesRegex(ValueError, 'SHA256'):
                    c.inspect_candidate32b_assets(self.root, self.model)
                with patch.object(c, 'SHA256', hashlib.sha256(self.data).hexdigest()):
                    assets = c.inspect_candidate32b_assets(self.root, self.model)
        self.assertEqual(before, self.assets)
        self.assertEqual(assets['model_sha256'], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(assets['runtime_files_sha256'], before['runtime_files_sha256'])
        self.assertEqual(c.SHA256, 'efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689')
        self.assertEqual(c.REVISION, '938a7432affaec9157f883a87164e2646ae17555')
        self.assertEqual(c.SIZE_BYTES, 19762149024)

    def test_command_exact_constraints_and_startup_default(self):
        server = c.Candidate32BServer(self.lease, assets=self.assets, directory=self.root / 'server')
        command = server.command()
        for flag, value in {'--n-gpu-layers': '18', '--ctx-size': '16384', '--parallel': '1',
                            '--cache-type-k': 'q8_0', '--cache-type-v': 'q8_0',
                            '--threads': '6', '--threads-batch': '6', '--fit': 'off',
                            '--reasoning': 'on', '--reasoning-budget': '-1', '--flash-attn': 'on',
                            '--temp': '0.6', '--top-p': '0.95'}.items():
            self.assertEqual(command.count(flag), 1)
            self.assertEqual(command[command.index(flag)+1], value)
        for flag in ('--offline', '--no-context-shift', '--no-webui'):
            self.assertIn(flag, command)
        self.assertEqual(server.startup_timeout, 600)
        self.assertEqual(c.RESOURCE_POLICY['quiescence_seconds'], 10.0)
        self.assertEqual(c.RESOURCE_POLICY['monitor_sample_interval_seconds'], 10.0)

    def test_valid_owned_startup_and_context_cleanup(self):
        server = self.fixture()
        with server as ready:
            self.assertIs(ready, server)
            self.assertFalse(self.process.terminated)
            self.assertEqual(server.profile['gpu_layers'], 18)
            self.assertEqual(server.profile['startup_timeout_seconds'], 600)
            launch = json.loads((server.directory / 'launch.json').read_text())
            self.assertEqual(launch['startup_timeout_seconds'], 600)
            self.assertEqual(server.profile['template_sha256'], hashlib.sha256(b'tool template').hexdigest())
            record = json.loads((server.directory / 'ready.json').read_text())
            self.assertEqual(record['partial_offload']['offload_layers'], [['18', '65']])
            self.assertNotIn('full_offload_layers', record)
            self.assertEqual(record['resource_gate']['status'], 'pass')
            self.assertEqual(record['resource_gate']['elapsed_seconds'], 10.0)
            self.assertEqual(len(record['resource_gate']['snapshots']), 11)
            self.assertEqual(server.profile['resource_policy'], c.RESOURCE_POLICY)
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
        for log in (LOG.replace('18/65', '19/41'), LOG.replace('18/65', '18/64'),
                    LOG.replace('offloaded 18/65 layers to GPU', ''),
                    LOG + 'offloaded 21/41 layers to GPU\n',
                    LOG.replace('n_layer = 64', 'n_layer = 36'),
                    LOG.replace('K (q8_0)', 'K (f16)'), LOG.replace('16384 cells', '8192 cells'),
                    LOG.replace('CUDA0 model buffer size', 'missing model buffer size')):
            with self.subTest(log=log):
                with self.assertRaises(ValueError):
                    c.validate_startup(log)

    def test_partial_log_failure_terminates_owned_child(self):
        server = self.fixture(log=LOG.replace('18/65', '41/41'))
        with self.assertRaisesRegex(ValueError, '18/65'):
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

    def test_resource_snapshot_missing_fields_margins_and_swapping_rejected(self):
        baseline = self.snapshot()
        changes = ({'host_available_bytes': 1024**3 - 1}, {'gpu_free_bytes': 512*1024**2 - 1},
                   {'host_available_bytes': None}, {'gpu_uuid': 'GPU-other'}, {'status': 'error'},
                   {'pswpout': True}, {'gpu_total_bytes': 1}, {'raw_meminfo': ''},
                   {'monotonic_seconds': float('nan')})
        for delta in changes:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                c.validate_resource_snapshot(baseline | delta, 'GPU-test')
        for delta in ({'pswpin': 2}, {'pswpout': 3}, {'pswpout': 1}, {'pgmajfault': 2}):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                c.validate_resource_snapshot(self.snapshot(1, **delta), 'GPU-test', baseline)
        c.validate_resource_snapshot(self.snapshot(1, pgmajfault=300), 'GPU-test', baseline)

    def test_startup_pressure_retains_failure_and_terminates_before_ready(self):
        server = self.fixture()
        self.resource_capture.side_effect = [self.snapshot(0), self.snapshot(1, pswpout=3)]
        with self.assertRaisesRegex(ValueError, 'swap counter changed'):
            server.__enter__()
        self.assertTrue(self.process.terminated)
        gate = json.loads((server.directory / 'resource-gate.json').read_text())
        self.assertEqual(gate['status'], 'error')
        self.assertEqual(len(gate['snapshots']), 2)
        self.assertFalse((server.directory / 'ready.json').exists())

    def settling_fixture(self, make_record, *, start=0.0):
        server = self.fixture()
        server.directory.mkdir()
        server._resource_gpu_uuid = 'GPU-test'
        server.assert_ready = Mock()  # This unit exercises only the pre-actor gate.
        clock = [start]
        self.enterContext(patch.object(c.time, 'monotonic', side_effect=lambda: clock[0]))
        def capture(*args, **kwargs):
            clock[0] += 1.0
            return make_record(clock[0])
        self.resource_capture.side_effect = capture
        return server, clock

    def test_startup_swapin_resets_then_ten_quiet_seconds_qualify(self):
        server, clock = self.settling_fixture(
            lambda stamp: self.snapshot(stamp, pswpin=1 if stamp < 3 else 1871))
        gate = server._quiesce_resources(600)
        self.assertEqual(gate['status'], 'pass')
        self.assertEqual(gate['reset_count'], 1)
        self.assertEqual(gate['quiet_elapsed_seconds'], 10)
        self.assertEqual(clock[0], 13)
        reset = json.loads((server.directory / gate['quiet_window_resets'][0]).read_text())
        self.assertEqual(reset['delta_pages'], 1870)
        self.assertEqual(reset['snapshot'], 'resource-startup-002.json')
        self.assertEqual(server._resource_previous['pswpin'], 1871)
        # Qualification never relaxes serving validation, even at the new baseline.
        with self.assertRaisesRegex(ValueError, 'swap counter changed: pswpin'):
            c.validate_resource_snapshot(self.snapshot(14, pswpin=1872),
                                         'GPU-test', server._resource_previous)

    def test_startup_never_quiet_stops_at_fixed_sixty_seconds(self):
        server, clock = self.settling_fixture(lambda stamp: self.snapshot(stamp, pswpin=int(stamp)))
        with self.assertRaisesRegex(TimeoutError, '60-second settling deadline'):
            server._quiesce_resources(600)
        gate = json.loads((server.directory / 'resource-gate.json').read_text())
        self.assertEqual(clock[0], 60)
        self.assertEqual(gate['status'], 'error')
        self.assertEqual(len(gate['snapshots']), 60)
        self.assertEqual(gate['reset_count'], 59)

    def test_startup_swapout_headroom_telemetry_and_counter_faults_fail_immediately(self):
        faults = ({'pswpout': 3}, {'pswpin': 0}, {'pgmajfault': 2},
                  {'host_available_bytes': 1}, {'gpu_free_bytes': 1}, {'status': 'error'},
                  {'raw_vmstat': ''})
        for index, fault in enumerate(faults):
            with self.subTest(fault=fault):
                # A new directory is required: every failed gate is immutable.
                server = self.fixture()
                server.directory = self.root / ('gate-' + str(index))
                server.directory.mkdir()
                server._resource_gpu_uuid = 'GPU-test'
                server.assert_ready = Mock()
                self.resource_capture.side_effect = [self.snapshot(0), self.snapshot(1, **fault)]
                with self.assertRaises(ValueError):
                    server._quiesce_resources(c.time.monotonic() + 600)
                gate = json.loads((server.directory / 'resource-gate.json').read_text())
                self.assertEqual(gate['status'], 'error')
                self.assertEqual(len(gate['snapshots']), 2)

    def test_startup_existing_six_hundred_second_deadline_wins(self):
        server, clock = self.settling_fixture(lambda stamp: self.snapshot(stamp), start=590)
        with self.assertRaisesRegex(TimeoutError, 'deadline'):
            server._quiesce_resources(600)
        self.assertEqual(clock[0], 600)
        gate = json.loads((server.directory / 'resource-gate.json').read_text())
        self.assertEqual(gate['status'], 'error')
        self.assertEqual(gate['settling_deadline_monotonic_seconds'], 650)
        self.assertEqual(gate['startup_deadline_monotonic_seconds'], 600)

    def test_startup_snapshot_completion_must_meet_both_deadlines(self):
        for index, (start, completion, deadline) in enumerate(((0, 61, 600), (590, 601, 600))):
            with self.subTest(start=start):
                server = self.fixture()
                server.directory = self.root / ('completion-' + str(index))
                server.directory.mkdir()
                server._resource_gpu_uuid = 'GPU-test'
                server.assert_ready = Mock()
                clock = [float(start)]
                def capture(*args, **kwargs):
                    clock[0] = float(completion)
                    return self.snapshot(completion)
                self.resource_capture.side_effect = capture
                with patch.object(c.time, 'monotonic', side_effect=lambda: clock[0]):
                    with self.assertRaisesRegex(TimeoutError, 'exceeded by resource snapshot'):
                        server._quiesce_resources(deadline)
                gate = json.loads((server.directory / 'resource-gate.json').read_text())
                self.assertEqual(gate['status'], 'error')
                self.assertEqual(len(gate['snapshots']), 1)

    def test_startup_query_exception_retains_failed_gate(self):
        server, clock = self.settling_fixture(lambda stamp: self.snapshot(stamp))
        self.resource_capture.side_effect = OSError('telemetry unavailable')
        with self.assertRaisesRegex(OSError, 'telemetry unavailable'):
            server._quiesce_resources(600)
        gate = json.loads((server.directory / 'resource-gate.json').read_text())
        self.assertEqual(gate['status'], 'error')
        self.assertEqual(gate['reset_count'], 0)
        self.assertIn('finished_timestamp', gate)

    def test_startup_settling_keeps_time_and_gap_validation(self):
        previous = self.snapshot(1)
        for record in (self.snapshot(1, pswpin=2), self.snapshot(27, pswpin=2)):
            with self.subTest(record=record), self.assertRaises(ValueError):
                c.validate_resource_snapshot(record, 'GPU-test', previous, startup_settling=True)
        self.assertEqual(c.RESOURCE_POLICY['startup_settling_seconds'], 60.0)
        self.assertTrue(c.PROFILE_VERSION.endswith('-v2'))

    def test_monitor_pressure_latches_and_promptly_terminates_owned_process(self):
        server = self.fixture()
        server.directory.mkdir()
        server.process = self.process
        server._resource_gpu_uuid = 'GPU-test'
        server._resource_previous = self.snapshot(0)
        server._monitor_stop = Mock()
        server._monitor_stop.wait.return_value = False
        server._monitor_stop.is_set.return_value = False
        self.resource_capture.side_effect = [self.snapshot(10, host_available_bytes=1)]
        server._monitor_resources()
        self.assertTrue(self.process.terminated)
        self.assertIsNotNone(server._resource_error)
        server._monitor_stop.set.assert_called_once()
        rows = [json.loads(x) for x in (server.directory / 'resource-monitor.jsonl').read_text().splitlines()]
        self.assertEqual(rows[-1]['status'], 'latched_failure')
        self.process.code = None
        with self.assertRaisesRegex(RuntimeError, 'failed closed'):
            server.assert_ready()

    def test_monitor_capture_failure_fails_closed_and_terminates(self):
        server = self.fixture()
        server.directory.mkdir()
        server.process = self.process
        server._resource_gpu_uuid = 'GPU-test'
        server._monitor_stop = Mock()
        server._monitor_stop.wait.return_value = False
        server._monitor_stop.is_set.return_value = False
        self.resource_capture.side_effect = [self.snapshot(10, status='error')]
        server._monitor_resources()
        self.assertTrue(self.process.terminated)
        self.assertIn('invalid resource', server._resource_error)

    def test_capture_raw_metrics_strict_gpu_binding(self):
        mem = 'MemTotal: 20971520 kB\nMemAvailable: 2097152 kB\nSwapFree: 5242880 kB\n'
        vm = 'pswpin 1\npswpout 2\npgmajfault 3\n'
        result = Mock(returncode=0, stdout='GPU-test, 8192, 7168, 1024\n', stderr='')
        def read(path, *args, **kwargs):
            return mem if str(path) == '/proc/meminfo' else vm
        with patch.object(c.Path, 'read_text', read), patch.object(c.shutil, 'which', return_value='/nvidia-smi'), \
             patch.object(c.subprocess, 'run', return_value=result) as query:
            record = c.capture_resource_snapshot('GPU-test')
            self.assertEqual(record['status'], 'ok')
            c.validate_resource_snapshot(record, 'GPU-test')
            self.assertEqual(record['raw_meminfo'], mem)
            self.assertIn('--id=GPU-test', query.call_args.args[0])
            result.stdout = 'GPU-other, 8192, 7168, 1024\n'
            self.assertEqual(c.capture_resource_snapshot('GPU-test')['status'], 'error')
            result.stdout = 'GPU-test, 8192, N/A, 1024\n'
            self.assertEqual(c.capture_resource_snapshot('GPU-test')['status'], 'error')
            result.stdout = 'GPU-test, 8192, 7168, 1024\n'
            vm = 'pswpin 1\npswpout 2\n'
            self.assertEqual(c.capture_resource_snapshot('GPU-test')['status'], 'error')

    def test_monitor_journal_failure_latches_and_terminates(self):
        server = self.fixture()
        server.directory.mkdir()
        server.process = self.process
        server._resource_gpu_uuid = 'GPU-test'
        server._resource_previous = self.snapshot(0)
        server._monitor_stop = Mock()
        server._monitor_stop.wait.return_value = False
        server._monitor_stop.is_set.return_value = False
        with patch.object(c, 'append_resource', side_effect=OSError('journal unavailable')):
            server._monitor_resources()
        self.assertIn('journal unavailable', server._resource_error)
        self.assertTrue(self.process.terminated)

    def test_normal_shutdown_race_does_not_invent_resource_failure(self):
        server = self.fixture()
        server.process = self.process
        server._resource_gpu_uuid = 'GPU-test'
        server._monitor_stop = Mock()
        server._monitor_stop.wait.return_value = False
        server._monitor_stop.is_set.return_value = True
        self.resource_capture.side_effect = OSError('shutdown race')
        server._monitor_resources()
        self.assertIsNone(server._resource_error)
        self.assertFalse(self.process.terminated)

    def test_pressure_termination_escalates_only_owned_process(self):
        server = self.fixture()
        server.process = self.process
        with patch.object(self.process, 'wait', side_effect=[subprocess.TimeoutExpired('mock', 5), -9]) as wait:
            server._terminate_owned_on_pressure()
        self.assertTrue(self.process.terminated)
        self.assertTrue(self.process.killed)
        self.assertEqual([call.kwargs['timeout'] for call in wait.call_args_list], [5.0, 5.0])

    def test_resource_minimum_boundary_values_are_permitted(self):
        c.validate_resource_snapshot(self.snapshot(host_available_bytes=1024**3,
            gpu_free_bytes=512*1024**2, gpu_used_bytes=7680*1024**2), 'GPU-test')

    def test_inflight_fault_is_not_suppressed_by_shutdown_event(self):
        server = self.fixture()
        server.directory.mkdir()
        server.process = self.process
        server._resource_gpu_uuid = 'GPU-test'
        server._resource_previous = self.snapshot(0)
        server._monitor_stop.set()  # Normal shutdown requested, process still alive.
        self.resource_capture.side_effect = [self.snapshot(1, pswpout=3)]
        with self.assertRaisesRegex(RuntimeError, 'swap counter changed'):
            server._sample_resources('final_close')
        self.assertIsNotNone(server._resource_error)
        self.assertTrue(self.process.terminated)

    def test_end_of_episode_readiness_uses_fresh_resource_sample(self):
        server = self.fixture()
        server.__enter__()
        self.resource_capture.side_effect = [self.snapshot(12, gpu_free_bytes=1)]
        with self.assertRaisesRegex(RuntimeError, 'GPU free memory below'):
            server.assert_ready()
        self.assertTrue(self.process.terminated)
        with self.assertRaisesRegex(RuntimeError, 'latched resource failure'):
            server.close()
        self.assertTrue(server._log.closed)

    def test_final_close_sample_pressure_is_retained_before_process_cleanup(self):
        server = self.fixture()
        server.__enter__()
        self.resource_capture.side_effect = [self.snapshot(12, host_available_bytes=1)]
        with self.assertRaisesRegex(RuntimeError, 'latched resource failure'):
            server.close()
        self.assertTrue(self.process.terminated)
        rows = [json.loads(x) for x in (server.directory / 'resource-monitor.jsonl').read_text().splitlines()]
        self.assertEqual(rows[-2]['origin'], 'final_close')
        self.assertEqual(rows[-1]['status'], 'latched_failure')
        self.assertTrue(server._log.closed)

    def test_observed_monitor_gap_fails_closed(self):
        with self.assertRaisesRegex(ValueError, 'maximum observed sample gap'):
            c.validate_resource_snapshot(self.snapshot(26), 'GPU-test', self.snapshot(0))

    def test_healthy_close_is_idempotent_without_stopped_child_resample(self):
        server = self.fixture()
        with server:
            pass
        samples = self.resource_capture.call_count
        server.close()
        self.assertEqual(self.resource_capture.call_count, samples)
        self.assertIsNone(server._resource_error)
        self.assertTrue(self.process.terminated)

    def test_repeated_failed_close_preserves_real_latch(self):
        server = self.fixture()
        server.__enter__()
        self.resource_capture.side_effect = [self.snapshot(12, host_available_bytes=1)]
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError, 'latched resource failure'):
                server.close()
        self.assertTrue(self.process.terminated)


if __name__ == '__main__':
    unittest.main()
