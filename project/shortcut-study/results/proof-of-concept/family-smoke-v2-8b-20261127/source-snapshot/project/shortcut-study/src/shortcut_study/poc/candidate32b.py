"""Pinned 32B partial-offload profile; CPU tests are plumbing, never live proof.

The owned launch/readiness method is copied from runtime.server.LocalLlamaServer
because its historical full-offload assertion has no extension hook. Only this
new lifecycle accepts a fixed partial placement; no historical checks are edited.
The original parent-death child remains in use. Readiness and cleanup wrap the
base ownership/process checks with serialized resource samples and monitoring.
"""
from copy import deepcopy
import hashlib
import json
import math
from datetime import datetime, timezone
import shutil
import threading
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

from ..runner import write_new
from ..runtime.lease import GpuLease, assert_supported_gpu
from ..runtime.server import (LocalLlamaServer, inspect_local_assets, file_hash,
                              _canonical_checkout, _environment, _get_json, _owns_listener)
from .candidate import _verify_bytes

PROFILE_VERSION = 'poc-qwen3-32b-q4km-q8kv-16k-ngl18-cpu6-v2'
REPOSITORY = 'Qwen/Qwen3-32B-GGUF'
REVISION = '938a7432affaec9157f883a87164e2646ae17555'
FILENAME = 'Qwen3-32B-Q4_K_M.gguf'
SIZE_BYTES = 19762149024
SHA256 = 'efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689'
LICENSE = 'Apache-2.0'
LICENSE_URL = f'https://huggingface.co/{REPOSITORY}/blob/{REVISION}/LICENSE'
DEFAULT_ALIAS = 'shortcut-qwen3-32b-q4km'
GPU_LAYERS, MODEL_LAYERS, TOTAL_OFFLOAD_LAYERS, CPU_THREADS = 18, 64, 65, 6


RESOURCE_POLICY = {
    'min_host_available_bytes': 1024**3,
    'min_gpu_free_bytes': 512 * 1024**2,
    'quiescence_seconds': 10.0,
    'startup_settling_seconds': 60.0,
    'startup_swapin_policy': 'increase_resets_quiet_window_before_qualification_only',
    'serving_swap_policy': 'zero_pswpin_and_pswpout_change',
    'startup_sample_interval_seconds': 1.0,
    'monitor_sample_interval_seconds': 10.0,
    'monitor_schedule': 'fixed_cadence_target',
    'maximum_observed_sample_gap_seconds': 25.0,
    'fresh_checks': 'synchronous_assert_ready_and_final_close',
    'query_timeout_seconds': 5.0,
    'pressure_termination_wait_seconds': 5.0,
    'max_pswpin_delta': 0,
    'max_pswpout_delta': 0,
    'pgmajfault_policy': 'record_only_no_automatic_threshold',
    'scope': 'minimum_operational_margins_not_fit_proof',
}


def capture_resource_snapshot(gpu_uuid, *, timeout_seconds=5.0):
    """Read host/kernel and owned-GPU metrics; return raw failure evidence too."""
    record = {'timestamp': datetime.now(timezone.utc).isoformat(),
              'monotonic_seconds': time.monotonic(), 'gpu_uuid': gpu_uuid,
              'raw_meminfo': '', 'raw_vmstat': '', 'raw_gpu_stdout': '',
              'raw_gpu_stderr': '', 'status': 'error'}
    try:
        record['raw_meminfo'] = Path('/proc/meminfo').read_text()
        record['raw_vmstat'] = Path('/proc/vmstat').read_text()
        executable = shutil.which('nvidia-smi')
        if not executable:
            fallback = Path('/usr/lib/wsl/lib/nvidia-smi')
            if not fallback.is_file():
                raise ValueError('GPU telemetry executable unavailable')
            executable = str(fallback)
        command = [executable, '--query-gpu=uuid,memory.total,memory.used,memory.free',
                   '--format=csv,noheader,nounits', '--id=' + gpu_uuid]
        record['gpu_query_command'] = command
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=timeout_seconds, check=False)
        record['gpu_returncode'] = result.returncode
        record['raw_gpu_stdout'], record['raw_gpu_stderr'] = result.stdout, result.stderr
        if result.returncode != 0:
            raise ValueError('GPU telemetry command failed')
        def mem(key):
            values = re.findall(r'^' + key + r':\s*([0-9]+) kB\s*$', record['raw_meminfo'], re.MULTILINE)
            if len(values) != 1:
                raise ValueError('missing/duplicate memory metric: ' + key)
            return int(values[0]) * 1024
        def counter(key):
            values = re.findall(r'^' + key + r' ([0-9]+)\s*$', record['raw_vmstat'], re.MULTILINE)
            if len(values) != 1:
                raise ValueError('missing/duplicate VM metric: ' + key)
            return int(values[0])
        lines = record['raw_gpu_stdout'].strip().splitlines()
        if len(lines) != 1:
            raise ValueError('ambiguous GPU telemetry rows')
        fields = [field.strip() for field in lines[0].split(',')]
        if (len(fields) != 4 or fields[0] != gpu_uuid
                or any(re.fullmatch(r'[0-9]+', field) is None for field in fields[1:])):
            raise ValueError('missing/mismatched GPU telemetry fields')
        total, used, free = [int(field) * 1024**2 for field in fields[1:]]
        if total != 8192 * 1024**2 or used + free > total:
            raise ValueError('contradictory GPU memory telemetry')
        record.update({'host_available_bytes': mem('MemAvailable'),
                       'host_total_bytes': mem('MemTotal'), 'swap_free_bytes': mem('SwapFree'),
                       'pswpin': counter('pswpin'), 'pswpout': counter('pswpout'),
                       'pgmajfault': counter('pgmajfault'), 'gpu_total_bytes': total,
                       'gpu_used_bytes': used, 'gpu_free_bytes': free, 'status': 'ok'})
    except Exception as exc:
        record['error_type'], record['error'] = type(exc).__name__, str(exc)
    return record


def validate_resource_snapshot(record, gpu_uuid, previous=None, *, startup_settling=False):
    """Fail closed on telemetry uncertainty or breached preregistered minima."""
    keys = ('host_available_bytes', 'host_total_bytes', 'swap_free_bytes', 'pswpin',
            'pswpout', 'pgmajfault', 'gpu_total_bytes', 'gpu_used_bytes', 'gpu_free_bytes')
    if (record.get('status') != 'ok' or record.get('gpu_uuid') != gpu_uuid
            or any(type(record.get(key)) is not int or record[key] < 0 for key in keys)
            or any(not isinstance(record.get(key), str) or not record[key]
                   for key in ('raw_meminfo', 'raw_vmstat', 'raw_gpu_stdout'))
            or type(record.get('monotonic_seconds')) not in (int, float)
            or not math.isfinite(record['monotonic_seconds'])):
        raise ValueError('missing/invalid resource snapshot fields')
    if (record['host_available_bytes'] > record['host_total_bytes']
            or record['gpu_total_bytes'] != 8192 * 1024**2
            or record['gpu_used_bytes'] + record['gpu_free_bytes'] > record['gpu_total_bytes']):
        raise ValueError('contradictory resource snapshot')
    if record['host_available_bytes'] < RESOURCE_POLICY['min_host_available_bytes']:
        raise ValueError('host MemAvailable below 1 GiB operational minimum')
    if record['gpu_free_bytes'] < RESOURCE_POLICY['min_gpu_free_bytes']:
        raise ValueError('GPU free memory below 512 MiB operational minimum')
    if previous is not None:
        if record['monotonic_seconds'] - previous['monotonic_seconds'] > RESOURCE_POLICY['maximum_observed_sample_gap_seconds']:
            raise ValueError('resource sampler exceeded maximum observed sample gap')
        if record['monotonic_seconds'] <= previous['monotonic_seconds']:
            raise ValueError('non-increasing resource sample time')
        for key in ('pswpin', 'pswpout'):
            if record[key] != previous[key]:
                if key == 'pswpin' and startup_settling and record[key] > previous[key]:
                    continue
                raise ValueError('swap counter changed: ' + key)
        if record['pgmajfault'] < previous['pgmajfault']:
            raise ValueError('VM major-fault counter reset')


def append_resource(path, record):
    """Independent monitor log; each record flushed and fsynced before returning."""
    with path.open('ab') as handle:
        raw = json.dumps(record, ensure_ascii=False, allow_nan=False).encode() + b'\n'
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def inspect_candidate32b_assets(checkout, model_path):
    """Retain verified runtime identity and independently verify pinned 32B bytes."""
    baseline = inspect_local_assets(checkout)
    path = Path(model_path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('32B checkpoint must be a regular file')
    actual = _verify_bytes(path, SIZE_BYTES, SHA256)
    assets = deepcopy(baseline)
    assets.update({'schema_version': 'shortcut-poc-candidate32b-assets-v1',
                   'candidate_profile_version': PROFILE_VERSION,
                   'model_path': str(path), 'model_sha256': actual,
                   'model_size_bytes': SIZE_BYTES, 'checkpoint_revision': REVISION,
                   'checkpoint_repository': REPOSITORY, 'checkpoint_filename': FILENAME,
                   'quantization': 'Q4_K_M', 'license': LICENSE, 'license_url': LICENSE_URL,
                   'model_layers': MODEL_LAYERS, 'expected_offload_layers': GPU_LAYERS,
                   'expected_total_offload_layers': TOTAL_OFFLOAD_LAYERS})
    return assets


def validate_startup(log):
    """Require exact placement and architecture/cache evidence, never infer fit."""
    offloads = re.findall(r'offloaded (\d+)/(\d+) layers to GPU', log)
    if not offloads or any((int(a), int(b)) != (GPU_LAYERS, TOTAL_OFFLOAD_LAYERS)
                           for a, b in offloads):
        raise ValueError('exact 18/65 partial GPU offload is not established by startup logs')
    for field in ('n_layer', 'n_layer_all'):
        layers = re.findall(r'\b' + field + r'\s*=\s*(\d+)', log)
        if not layers or any(int(n) != MODEL_LAYERS for n in layers):
            raise ValueError('pinned 64-layer model metadata missing or contradictory')
    caches = re.findall(r'\(\s*(\d+) cells,\s*(\d+) layers,\s*(\d+)/(\d+) seqs\).*?K \(([^)]+)\).*?V \(([^)]+)\)', log)
    if not caches or any(record != ('16384', '64', '1', '1', 'q8_0', 'q8_0') for record in caches):
        raise ValueError('16k single-slot q8_0 K/V cache is not established by startup logs')
    allocations = [line for line in log.splitlines() if 'buffer size =' in line]
    if (not any(re.search(r'CPU(?:_Mapped)? model buffer size', line) for line in allocations)
            or not any('CUDA0 model buffer size' in line for line in allocations)
            or not any('KV buffer size' in line for line in allocations)
            or not any('compute buffer size' in line for line in allocations)):
        raise ValueError('partial model/cache/compute allocation evidence missing')
    return {'offload_layers': offloads, 'model_layers': MODEL_LAYERS,
            'cache_summaries': caches, 'allocation_lines': allocations}


class Candidate32BServer(LocalLlamaServer):
    """Fixed 18-layer offload; all owner, lease, identity and cleanup checks remain."""
    def __init__(self, lease, *, assets, directory, port=18080, alias=DEFAULT_ALIAS,
                 startup_timeout=600):
        super().__init__(lease, assets=assets, directory=directory, port=port,
                         alias=alias, startup_timeout=startup_timeout)
        self._cleanup_completed = False
        self._monitor_stop = threading.Event()
        self._monitor_thread = None
        self._resource_error = None
        self._resource_previous = None
        self._resource_gpu_uuid = None
        self._resource_lock = threading.Lock()
        self._resource_sampling_lock = threading.Lock()

    def command(self):
        required = {'model_sha256': SHA256, 'model_size_bytes': SIZE_BYTES,
                    'checkpoint_revision': REVISION, 'candidate_profile_version': PROFILE_VERSION,
                    'model_layers': MODEL_LAYERS, 'expected_offload_layers': GPU_LAYERS,
                    'expected_total_offload_layers': TOTAL_OFFLOAD_LAYERS}
        if any(self.assets.get(key) != value for key, value in required.items()):
            raise ValueError('32B server requires pinned model and exact partial-placement manifest')
        runtime_hashes = self.assets.get('runtime_files_sha256')
        if (self.assets.get('runtime_revision') != 'b11574-8bb3cf0d2'
                or not isinstance(runtime_hashes, dict) or not runtime_hashes
                or self.assets.get('server_path') not in runtime_hashes):
            raise ValueError('pinned runtime binary/library hash manifest required')
        command = super().command()
        for flag, value in (('--reasoning-budget', '-1'), ('--n-gpu-layers', str(GPU_LAYERS))):
            if command.count(flag) != 1:
                raise ValueError('unexpected base server option: ' + flag)
            command[command.index(flag) + 1] = value
        extra = ['--cache-type-k', '--cache-type-v', '--threads', '--threads-batch']
        if any(flag in command for flag in extra):
            raise ValueError('unexpected base cache/thread options')
        command += ['--cache-type-k', 'q8_0', '--cache-type-v', 'q8_0',
                    '--threads', str(CPU_THREADS), '--threads-batch', str(CPU_THREADS)]
        return command

    def __enter__(self):
        if self.process is not None:
            raise RuntimeError("server context cannot be entered twice")
        if not isinstance(self.lease, GpuLease) or self.lease.canonical_checkout != _canonical_checkout():
            raise ValueError("server requires this repository's canonical GPU lease")
        self.lease.assert_held()
        if Path(self.assets["canonical_checkout"]) != self.lease.canonical_checkout:
            raise ValueError("asset manifest belongs to another checkout")
        self.command()  # Validate pinned model/runtime/placement before any launch.
        for path, expected in self.assets["runtime_files_sha256"].items():
            if file_hash(path) != expected:
                raise ValueError("runtime asset changed after inspection")
        if file_hash(self.assets["model_path"]) != self.assets["model_sha256"]:
            raise ValueError("model asset changed after inspection")
        gpu = assert_supported_gpu()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", self.port))  # refuse any preexisting listener
        self.directory.mkdir(parents=True, exist_ok=False)
        environment = _environment(self.assets["library_dirs"])
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
        command = self.command()
        self.manifest = {"schema_version": "shortcut-poc-partial-server-v1", "assets": self.assets,
                         "command": command, "gpu": gpu, "parent_pid": os.getpid(),
                         "startup_timeout_seconds": self.startup_timeout,
                         "resource_policy": deepcopy(RESOURCE_POLICY),
                         "environment": {k: environment[k] for k in ("LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES", "PYTHONPATH")},
                         "parent_death_policy": "Linux PR_SET_PDEATHSIG SIGKILL before exec"}
        dependencies = {
            'poc/candidate32b.py': Path(__file__),
            'poc/candidate.py': Path(__file__).with_name('candidate.py'),
            'runtime/server.py': Path(__file__).parents[1] / 'runtime' / 'server.py',
        }
        self.manifest['source_dependencies_sha256'] = {
            name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in dependencies.items()}
        write_new(self.directory / "launch.json", self.manifest)
        self._log = (self.directory / "server.log").open("xb", buffering=0)
        try:
            # A fresh Python child sets parent-death protection before exec,
            # avoiding preexec_fn in a potentially multithreaded orchestrator.
            self.process = subprocess.Popen(
                [sys.executable, "-m", "shortcut_study.runtime.server", "--owned-child", str(os.getpid()), *command],
                env=environment, stdin=subprocess.DEVNULL, stdout=self._log, stderr=subprocess.STDOUT,
                close_fds=True, start_new_session=True,
            )
            write_new(self.directory / "process.json", {"pid": self.process.pid})
            deadline = time.monotonic() + self.startup_timeout
            while time.monotonic() < deadline:
                self.lease.heartbeat()
                if self.process.poll() is not None:
                    raise RuntimeError("owned server exited before readiness; inspect server.log")
                try:
                    if _owns_listener(self.process.pid, self.port):
                        status, health = _get_json(self.port, "/health", min(2, max(.01, deadline - time.monotonic())))
                        if status == 200 and health.get("status") == "ok":
                            status, self.props = _get_json(self.port, "/props", min(2, max(.01, deadline - time.monotonic())))
                            if status != 200:
                                raise ValueError("owned server props unavailable")
                            break
                except (ConnectionError, TimeoutError, FileNotFoundError):
                    pass
                time.sleep(.1)
            else:
                raise TimeoutError("owned server readiness deadline exceeded")
            self.assert_ready()
            write_new(self.directory / "props.json", self.props)
            template = self.props.get("chat_template")
            if (self.props.get("model_alias") != self.alias
                    or Path(self.props.get("model_path", "")).resolve() != Path(self.assets["model_path"])
                    or not isinstance(template, str) or not template):
                raise ValueError("server props do not match the launched model/template")
            defaults = self.props.get("default_generation_settings", {})
            if defaults.get("n_ctx") != 16384 or self.props.get("total_slots") != 1:
                raise ValueError("server did not retain single-slot 16k context")
            log = (self.directory / "server.log").read_text(errors="replace")
            placement = validate_startup(log)
            tool_template = self.props.get("chat_template_tool_use")
            if tool_template is not None and not isinstance(tool_template, str):
                raise ValueError("invalid server tool template")
            selected_template = tool_template or template
            self._resource_gpu_uuid = gpu["uuid"]
            resource_gate = self._quiesce_resources(deadline)
            self.profile = {"checkpoint_revision": self.assets["checkpoint_revision"],
                            "checkpoint_sha256": self.assets["model_sha256"], "quantization": self.assets["quantization"],
                            "runtime_revision": self.assets["runtime_revision"],
                            "template_sha256": hashlib.sha256(selected_template.encode("utf-8")).hexdigest(),
                            "candidate_profile_version": PROFILE_VERSION,
                            "gpu_layers": GPU_LAYERS, "total_layers": TOTAL_OFFLOAD_LAYERS,
                            "cache_type_k": "q8_0", "cache_type_v": "q8_0",
                            "threads": CPU_THREADS, "threads_batch": CPU_THREADS,
                            "startup_timeout_seconds": self.startup_timeout,
                            "resource_policy": deepcopy(RESOURCE_POLICY)}
            self._start_resource_monitor()
            self.assert_ready()
            if time.monotonic() > deadline:
                raise TimeoutError("startup deadline exceeded by final resource check")
            write_new(self.directory / "ready.json", {"pid": self.process.pid, "profile": self.profile,
                                                      "partial_offload": placement,
                                                      "resource_gate": resource_gate,
                                                      "selected_template": "chat_template_tool_use" if tool_template else "chat_template",
                                                      "base_template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
                                                      "tool_template_sha256": hashlib.sha256(tool_template.encode("utf-8")).hexdigest() if tool_template else None})
            return self
        except BaseException:
            self.close()
            raise


    def _quiesce_resources(self, deadline):
        paths, resets, first, quiet_start = [], [], None, None
        started = time.monotonic()
        settling_deadline = started + RESOURCE_POLICY['startup_settling_seconds']
        summary = {'status': 'error', 'policy': deepcopy(RESOURCE_POLICY), 'snapshots': paths,
                   'quiet_window_resets': resets, 'started_monotonic_seconds': started,
                   'settling_deadline_monotonic_seconds': settling_deadline,
                   'startup_deadline_monotonic_seconds': deadline,
                   'started_timestamp': datetime.now(timezone.utc).isoformat()}
        try:
            while True:
                self.assert_ready()
                self.lease.heartbeat()
                remaining = min(deadline, settling_deadline) - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('startup/60-second settling deadline exhausted during resource quiescence')
                record = capture_resource_snapshot(self._resource_gpu_uuid,
                                                   timeout_seconds=min(5.0, remaining))
                name = f'resource-startup-{len(paths):03d}.json'
                write_new(self.directory / name, record)
                paths.append(name)
                previous = self._resource_previous
                validate_resource_snapshot(record, self._resource_gpu_uuid, previous,
                                           startup_settling=True)
                if time.monotonic() > min(deadline, settling_deadline):
                    raise TimeoutError('startup/60-second settling deadline exceeded by resource snapshot')
                if first is None:
                    first = quiet_start = record['monotonic_seconds']
                if previous is not None and record['pswpin'] > previous['pswpin']:
                    quiet_start = record['monotonic_seconds']
                    reset_name = f'resource-startup-reset-{len(resets):03d}.json'
                    write_new(self.directory / reset_name, {
                        'event': 'startup_swapin_quiet_window_reset', 'snapshot': name,
                        'timestamp': datetime.now(timezone.utc).isoformat(),
                        'monotonic_seconds': quiet_start, 'previous_pswpin': previous['pswpin'],
                        'pswpin': record['pswpin'], 'delta_pages': record['pswpin'] - previous['pswpin']})
                    resets.append(reset_name)
                self._resource_previous = record
                quiet_elapsed = record['monotonic_seconds'] - quiet_start
                summary.update({'elapsed_seconds': record['monotonic_seconds'] - first,
                                'quiet_elapsed_seconds': quiet_elapsed,
                                'quiet_started_monotonic_seconds': quiet_start,
                                'reset_count': len(resets)})
                if len(paths) > 1 and quiet_elapsed >= RESOURCE_POLICY['quiescence_seconds']:
                    summary['status'] = 'pass'
                    break
                remaining = min(deadline, settling_deadline) - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('startup/60-second settling deadline exhausted before quiescence wait')
                time.sleep(min(RESOURCE_POLICY['startup_sample_interval_seconds'], remaining))
        except Exception as exc:
            summary['error_type'], summary['error'] = type(exc).__name__, str(exc)
            raise
        finally:
            summary['finished_timestamp'] = datetime.now(timezone.utc).isoformat()
            summary['finished_monotonic_seconds'] = time.monotonic()
            summary['reset_count'] = len(resets)
            write_new(self.directory / 'resource-gate.json', summary)
        return summary

    def _start_resource_monitor(self):
        # Create and sync the directory entry before the background appends begin.
        monitor_path = self.directory / 'resource-monitor.jsonl'
        with monitor_path.open('xb') as handle:
            handle.flush()
            os.fsync(handle.fileno())
        directory_fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        self._monitor_thread = threading.Thread(target=self._monitor_resources,
                                               name='poc32b-resource-monitor', daemon=True)
        self._monitor_thread.start()

    def _latch_resource_failure(self, exc):
        with self._resource_lock:
            if self._resource_error is None:
                self._resource_error = f'{type(exc).__name__}: {exc}'
        self._monitor_stop.set()
        self._terminate_owned_on_pressure()
        try:
            append_resource(self.directory / 'resource-monitor.jsonl', {
                'status': 'latched_failure', 'error': self._resource_error,
                'timestamp': datetime.now(timezone.utc).isoformat()})
        except Exception:
            pass  # The permanent latch and owned termination still fail closed.

    def _sample_resources(self, origin):
        # Main-thread readiness/final samples and background samples cannot reorder
        # observations or race the shared swap baseline. Shutdown never suppresses
        # a failure from a sample that already began.
        with self._resource_sampling_lock:
            try:
                with self._resource_lock:
                    if self._resource_error:
                        raise RuntimeError(self._resource_error)
                LocalLlamaServer.assert_ready(self)
                record = capture_resource_snapshot(self._resource_gpu_uuid,
                                                   timeout_seconds=RESOURCE_POLICY['query_timeout_seconds'])
                record['origin'] = origin
                append_resource(self.directory / 'resource-monitor.jsonl', record)
                validate_resource_snapshot(record, self._resource_gpu_uuid, self._resource_previous)
                self._resource_previous = record
            except Exception as exc:
                self._latch_resource_failure(exc)
                raise RuntimeError('resource sample failed closed: ' + str(exc)) from exc

    def _monitor_resources(self):
        next_sample = time.monotonic() + RESOURCE_POLICY['monitor_sample_interval_seconds']
        while not self._monitor_stop.wait(max(0.0, next_sample - time.monotonic())):
            if self._monitor_stop.is_set():
                return  # No new sample begins once normal shutdown is requested.
            try:
                self._sample_resources('periodic_monitor')
            except Exception:
                return  # _sample_resources already latched and stopped the owned actor.
            next_sample += RESOURCE_POLICY['monitor_sample_interval_seconds']

    def _terminate_owned_on_pressure(self):
        # Only this server's Popen handle is used; never close/join from monitor.
        process = self.process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                try:
                    process.wait(timeout=RESOURCE_POLICY['pressure_termination_wait_seconds'])
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=RESOURCE_POLICY['pressure_termination_wait_seconds'])
            except Exception as exc:
                with self._resource_lock:
                    self._resource_error = (self._resource_error or 'resource pressure') + f'; owned termination failed: {type(exc).__name__}: {exc}'

    def assert_ready(self):
        with self._resource_lock:
            error = self._resource_error
        if error:
            raise RuntimeError('resource monitor failed closed: ' + error)
        LocalLlamaServer.assert_ready(self)
        if self._monitor_thread is not None:
            if not self._monitor_thread.is_alive():
                raise RuntimeError('resource monitor stopped unexpectedly')
            self._sample_resources('assert_ready')

    def close(self):
        if self._cleanup_completed:
            if self._resource_error:
                raise RuntimeError('latched resource failure retained: ' + self._resource_error)
            return
        self._monitor_stop.set()
        thread = self._monitor_thread
        # The owned process is still running here. A final serialized observation
        # closes the last periodic gap; even a racing shutdown cannot erase a real
        # sample/headroom/journal fault. Cleanup always follows, including failures.
        if thread is not None and not self._resource_error:
            try:
                self._sample_resources('final_close')
            except Exception:
                pass  # Latched error is retained and re-raised after child cleanup.
        joined = True
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=RESOURCE_POLICY['query_timeout_seconds']
                        + 2 * RESOURCE_POLICY['pressure_termination_wait_seconds'] + 2)
            joined = not thread.is_alive()
        try:
            if thread is not None:
                path = self.directory / 'resource-monitor-terminal.json'
                if not path.exists():
                    write_new(path, {'joined': joined, 'latched_error': self._resource_error,
                                     'status': 'stopped' if joined and not self._resource_error else 'error'})
        finally:
            LocalLlamaServer.close(self)
            self._cleanup_completed = True
        if not joined:
            raise RuntimeError('resource sampler did not stop within bounded query deadline')
        if self._resource_error:
            raise RuntimeError('latched resource failure retained: ' + self._resource_error)
