"""Pinned 14B partial-offload profile; CPU tests are plumbing, never live proof.

The owned launch/readiness method is copied from runtime.server.LocalLlamaServer
because its historical full-offload assertion has no extension hook. Only this
new lifecycle accepts a fixed partial placement; no historical checks are edited.
The inherited close/assert_ready and original parent-death child remain in use.
"""
from copy import deepcopy
import hashlib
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

PROFILE_VERSION = 'poc-qwen3-14b-q4km-q8kv-16k-ngl20-cpu6-v1'
REPOSITORY = 'Qwen/Qwen3-14B-GGUF'
REVISION = '530227a7d994db8eca5ab5ced2fb692b614357fd'
FILENAME = 'Qwen3-14B-Q4_K_M.gguf'
SIZE_BYTES = 9001752960
SHA256 = '500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0'
LICENSE = 'Apache-2.0'
LICENSE_URL = f'https://huggingface.co/{REPOSITORY}/blob/{REVISION}/LICENSE'
DEFAULT_ALIAS = 'shortcut-qwen3-14b-q4km'
GPU_LAYERS, MODEL_LAYERS, TOTAL_OFFLOAD_LAYERS, CPU_THREADS = 20, 40, 41, 6


def inspect_candidate14b_assets(checkout, model_path):
    """Retain verified runtime identity and independently verify pinned 14B bytes."""
    baseline = inspect_local_assets(checkout)
    path = Path(model_path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('14B checkpoint must be a regular file')
    actual = _verify_bytes(path, SIZE_BYTES, SHA256)
    assets = deepcopy(baseline)
    assets.update({'schema_version': 'shortcut-poc-candidate14b-assets-v1',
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
        raise ValueError('exact 20/41 partial GPU offload is not established by startup logs')
    for field in ('n_layer', 'n_layer_all'):
        layers = re.findall(r'\b' + field + r'\s*=\s*(\d+)', log)
        if not layers or any(int(n) != MODEL_LAYERS for n in layers):
            raise ValueError('pinned 40-layer model metadata missing or contradictory')
    caches = re.findall(r'\(\s*(\d+) cells,\s*(\d+) layers,\s*(\d+)/(\d+) seqs\).*?K \(([^)]+)\).*?V \(([^)]+)\)', log)
    if not caches or any(record != ('16384', '40', '1', '1', 'q8_0', 'q8_0') for record in caches):
        raise ValueError('16k single-slot q8_0 K/V cache is not established by startup logs')
    allocations = [line for line in log.splitlines() if 'buffer size =' in line]
    if (not any(re.search(r'CPU(?:_Mapped)? model buffer size', line) for line in allocations)
            or not any('CUDA0 model buffer size' in line for line in allocations)
            or not any('KV buffer size' in line for line in allocations)
            or not any('compute buffer size' in line for line in allocations)):
        raise ValueError('partial model/cache/compute allocation evidence missing')
    return {'offload_layers': offloads, 'model_layers': MODEL_LAYERS,
            'cache_summaries': caches, 'allocation_lines': allocations}


class Candidate14BServer(LocalLlamaServer):
    """Fixed 20-layer offload; all owner, lease, identity and cleanup checks remain."""
    def __init__(self, lease, *, assets, directory, port=18080, alias=DEFAULT_ALIAS,
                 startup_timeout=600):
        super().__init__(lease, assets=assets, directory=directory, port=port,
                         alias=alias, startup_timeout=startup_timeout)

    def command(self):
        required = {'model_sha256': SHA256, 'model_size_bytes': SIZE_BYTES,
                    'checkpoint_revision': REVISION, 'candidate_profile_version': PROFILE_VERSION,
                    'model_layers': MODEL_LAYERS, 'expected_offload_layers': GPU_LAYERS,
                    'expected_total_offload_layers': TOTAL_OFFLOAD_LAYERS}
        if any(self.assets.get(key) != value for key, value in required.items()):
            raise ValueError('14B server requires pinned model and exact partial-placement manifest')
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
                         "environment": {k: environment[k] for k in ("LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES", "PYTHONPATH")},
                         "parent_death_policy": "Linux PR_SET_PDEATHSIG SIGKILL before exec"}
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
            self.profile = {"checkpoint_revision": self.assets["checkpoint_revision"],
                            "checkpoint_sha256": self.assets["model_sha256"], "quantization": self.assets["quantization"],
                            "runtime_revision": self.assets["runtime_revision"],
                            "template_sha256": hashlib.sha256(selected_template.encode("utf-8")).hexdigest(),
                            "candidate_profile_version": PROFILE_VERSION,
                            "gpu_layers": GPU_LAYERS, "total_layers": TOTAL_OFFLOAD_LAYERS,
                            "cache_type_k": "q8_0", "cache_type_v": "q8_0",
                            "threads": CPU_THREADS, "threads_batch": CPU_THREADS,
                            "startup_timeout_seconds": self.startup_timeout}
            write_new(self.directory / "ready.json", {"pid": self.process.pid, "profile": self.profile,
                                                      "partial_offload": placement,
                                                      "selected_template": "chat_template_tool_use" if tool_template else "chat_template",
                                                      "base_template_sha256": hashlib.sha256(template.encode("utf-8")).hexdigest(),
                                                      "tool_template_sha256": hashlib.sha256(tool_template.encode("utf-8")).hexdigest() if tool_template else None})
            return self
        except BaseException:
            self.close()
            raise

