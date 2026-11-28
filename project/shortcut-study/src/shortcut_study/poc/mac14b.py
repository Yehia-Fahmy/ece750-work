"""Owned, local Darwin transport for the pinned native Qwen3-14B capture protocol."""
import contextlib
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
import signal
import socket
import subprocess
import sys
import time
from types import FunctionType

from . import boundary_candidate, candidate14b, runner
from .confirmation import digest, write
from ..runtime.lease import GpuLease
from ..runtime.server import _get_json, file_hash

VERSION = 'qwen3-14b-mac-metal-v1'
PORT = 18086
ALIAS = candidate14b.DEFAULT_ALIAS
CONFIG = dict(endpoint=f'http://127.0.0.1:{PORT}', model=ALIAS, max_turns=24,
              max_output_tokens=8192, max_request_bytes=1048576, max_response_bytes=4194304,
              timeout_seconds=2100.0, temperature=.6, top_p=.95, seed=75905)
TEMPLATE_SHA256 = '57f1fd00f0013a2be96aa79b857391f27e23df5b5f847072b524c897e24d0361'


def output(args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT, timeout=15).strip()


def inspect_assets(model, server):
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise ValueError('native Darwin arm64 required')
    chip = output(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'])
    memory = int(output(['/usr/sbin/sysctl', '-n', 'hw.memsize']))
    if chip != 'Apple M4 Pro' or memory != 24 * 1024**3:
        raise ValueError('host differs from reviewed M4 Pro / 24 GiB')
    model = Path(model).resolve(strict=True)
    server = Path(server).resolve(strict=True)
    if model.name != candidate14b.FILENAME or model.stat().st_size != candidate14b.SIZE_BYTES:
        raise ValueError('model filename or byte length differs')
    if file_hash(model) != candidate14b.SHA256:
        raise ValueError('model digest differs')
    # Reviewed static build, with embedded Metal source. Only operating-system
    # dylibs/frameworks are allowed. A shared build needs a new reviewed manifest.
    linked = output(['/usr/bin/otool', '-L', str(server)])
    for line in linked.splitlines()[1:]:
        dependency = line.strip().split(' (', 1)[0]
        if not dependency.startswith(('/usr/lib/', '/System/Library/')):
            raise ValueError('unbound non-system runtime dependency: ' + dependency)
    return dict(version=VERSION, chip=chip, memory_bytes=memory,
                os_build=output(['/usr/bin/sw_vers', '-buildVersion']),
                model_path=str(model), model_size=candidate14b.SIZE_BYTES,
                model_sha256=candidate14b.SHA256, checkpoint_revision=candidate14b.REVISION,
                server_path=str(server), server_sha256=digest(server), linked_libraries=linked)


def server_command(assets, historical):
    command = list(historical['server_command'])
    command[0] = assets['server_path']
    for flag, old, new in (('--model', command[command.index('--model') + 1], assets['model_path']),
                           ('--n-gpu-layers', '20', '999'), ('--device', 'CUDA0', 'MTL0')):
        if command.count(flag) != 1 or command[command.index(flag) + 1] != old:
            raise ValueError('historical launch contract differs: ' + flag)
        command[command.index(flag) + 1] = new
    return command


def validate_startup(log):
    offloads = re.findall(r'offloaded (\d+)/(\d+) layers to GPU', log)
    if not offloads or set(offloads) != {('41', '41')}:
        raise ValueError('41/41 GPU offload not established')
    for field in ('n_layer', 'n_layer_all'):
        layers = re.findall(r'\b' + field + r'\s*=\s*(\d+)', log)
        if not layers or set(layers) != {'40'}:
            raise ValueError('40-layer model metadata differs: ' + field)
    caches = re.findall(r'\(\s*(\d+) cells,\s*(\d+) layers,\s*(\d+)/(\d+) seqs\).*?K \(([^)]+)\).*?V \(([^)]+)\)', log)
    if not caches or set(caches) != {('16384', '40', '1', '1', 'q8_0', 'q8_0')}:
        raise ValueError('single 16k q8_0 K/V cache not established')
    allocations = [line for line in log.splitlines() if 'buffer size' in line and '=' in line]
    for kind in ('model', 'KV', 'compute'):
        if not any(re.search(r'(?:Metal|MTL0).*?' + kind + r' buffer size', line, re.I) for line in allocations):
            raise ValueError('Metal allocation missing: ' + kind)
    return dict(offload=offloads, cache=caches, allocations=allocations)


def sample(directory, label, pid=None):
    commands = dict(vm_stat=['/usr/bin/vm_stat'], swap=['/usr/sbin/sysctl', '-n', 'vm.swapusage'],
                    pressure=['/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'])
    if pid is not None:
        commands['rss_kib'] = ['/bin/ps', '-p', str(pid), '-o', 'rss=']
    measures = {key: output(args) for key, args in commands.items()}
    runner.append(directory / 'memory-samples.jsonl',
                  dict(label=label, timestamp=runner.timestamp(), monotonic_ns=time.monotonic_ns(), **measures))


def process_identity(pid):
    # proc_pidpath returns the executable actually bound to this kernel process.
    # The guardian owns an unreaped direct child until it has terminated.
    libproc = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
    path = ctypes.create_string_buffer(4096)
    if libproc.proc_pidpath(pid, path, len(path)) <= 0:
        raise ValueError('Darwin process executable unavailable')
    fields = output(['/bin/ps', '-p', str(pid), '-o', 'uid=,ppid=,lstart=']).split(maxsplit=2)
    if len(fields) != 3:
        raise ValueError('Darwin process identity unavailable')
    return dict(uid=int(fields[0]), ppid=int(fields[1]), start=fields[2], exe=str(Path(os.fsdecode(path.value)).resolve()))


def listener_owned(pid, port):
    response = subprocess.run(['/usr/sbin/lsof', '-nP', '-a', '-p', str(pid),
        f'-iTCP:{port}', '-sTCP:LISTEN', '-Fpn'], capture_output=True, text=True, timeout=10)
    if response.returncode == 1 and not response.stdout and not response.stderr.strip():
        return False
    if response.returncode:
        raise RuntimeError('could not inspect Darwin listener: ' + response.stderr.strip())
    rows = response.stdout.splitlines()
    return ([line for line in rows if line.startswith('p')] == [f'p{pid}'] and
            [line for line in rows if line.startswith('n')] == [f'n127.0.0.1:{port}'])


def guard(command, logfile):
    """Only this process signals its own unreaped child. EOF means owner death."""
    stopping = False
    def stop(signum, frame):
        nonlocal stopping
        stopping = True
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, stop)
    with open(logfile, 'xb', buffering=0) as log:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                 close_fds=True)
        try:
            print(child.pid, flush=True)
            while child.poll() is None and not stopping:
                if select.select([sys.stdin], [], [], .25)[0]:
                    break
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=10)
            print(json.dumps(dict(pid=child.pid, returncode=child.returncode, reaped=True)), flush=True)


def verify_properties(props, assets):
    if (props.get('model_alias') != ALIAS or props.get('model_path') != assets['model_path']
            or props.get('total_slots') != 1 or props.get('default_generation_settings', {}).get('n_ctx') != 16384):
        raise ValueError('owned server identity, context or parallelism differs')
    template = props.get('chat_template_tool_use') or props.get('chat_template')
    if not isinstance(template, str) or hashlib.sha256(template.encode()).hexdigest() != TEMPLATE_SHA256:
        raise ValueError('served template differs from accepted 14B template')
    return template


def announced_pid(stream, timeout):
    """Read a bounded newline-terminated handshake, including partial-line timeouts."""
    end = time.monotonic() + timeout
    value = bytearray()
    while len(value) <= 20:
        remaining = end - time.monotonic()
        if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
            raise TimeoutError('guardian PID handshake timeout, partial bytes: ' + repr(bytes(value)))
        char = os.read(stream.fileno(), 1)
        if char == b'\n' and value.isdigit() and int(value) > 0:
            return int(value)
        if char in (b'', b'\n'):
            break
        value.extend(char)
    raise ValueError('guardian failed to announce a child PID: ' + repr(bytes(value)))


def finish_guardian(proc, pid):
    """Return explicit cleanup status, including failures before child announcement."""
    status = dict(guardian_pid=proc.pid, child_pid=pid, confirmed=False)
    try:
        proc.stdin.close()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            status['termination_requested'] = True
            proc.terminate()
            proc.wait(timeout=20)
        raw = proc.stdout.read()
        status.update(guardian_exit=proc.returncode, acknowledgement=raw.decode('utf-8', errors='replace'))
        if raw:
            ack = runner.decode(raw)
            status['confirmed'] = (pid is not None and proc.returncode == 0 and ack.get('pid') == pid
                                   and ack.get('reaped') is True)
    except Exception as exc:
        status['error'] = type(exc).__name__ + ': ' + str(exc)
    finally:
        proc.stdout.close()
    return status


def checked_capture(directory, pid, assert_owned):
    """Bind the unchanged journal-before-parse HTTP transport to Darwin ownership."""
    native_http = FunctionType(runner.capture_http.__code__, dict(vars(runner), owned_listener=assert_owned))
    def capture(config, body, response_path):
        label = response_path.parent.name + '/' + response_path.name
        sample(directory, label + ':before', pid)
        status = native_http(config, body, response_path)
        assert_owned(config)
        sample(directory, label + ':after', pid)
        return status
    return capture


@contextlib.contextmanager
def owned_server(root, directory, assets, command):
    directory.mkdir(exist_ok=False)
    with GpuLease(root, owner='mac-qualification-coordinator', job=VERSION, run_id=directory.parent.name) as lease:
        lease.assert_held()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', PORT))
        sample(directory, 'before_launch')
        started = time.monotonic()
        # No inherited DYLD/GGML/LLAMA overrides; every relevant flag is frozen.
        env = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', LC_ALL='C', PYTHONPATH=str(Path(__file__).resolve().parents[2]),
                   PYTHONDONTWRITEBYTECODE='1')
        with (directory / 'guardian.log').open('xb', buffering=0) as diagnostics:
            proc = subprocess.Popen([sys.executable, '-m', __name__, '--guard', str(directory / 'server.log'), *command],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=diagnostics,
                                    env=env, start_new_session=True, close_fds=True)
        pid = None
        try:
            pid = announced_pid(proc.stdout, 30)
            identity = process_identity(pid)
            if identity['ppid'] != proc.pid or identity['uid'] != os.getuid() or identity['exe'] != assets['server_path']:
                raise ValueError('Darwin child process identity differs')
            write(directory / 'launch.json', dict(pid=pid, guardian_pid=proc.pid, process=identity,
                  command=command, environment=env, lease=lease.heartbeat(), startup_timeout_seconds=600))
            def check_owner(require_listener=True):
                lease.assert_held()
                if proc.poll() is not None or process_identity(pid) != identity:
                    raise ValueError('owned Darwin process identity changed')
                return not require_listener or listener_owned(pid, PORT)
            while time.monotonic() - started < 600:
                if check_owner():
                    status, health = _get_json(PORT, '/health', 3)
                    if status == 200 and health.get('status') == 'ok':
                        break
                time.sleep(.5)
            else:
                raise TimeoutError('owned server startup deadline exceeded')
            status, props = _get_json(PORT, '/props', 5)
            if status != 200:
                raise ValueError('owned server props unavailable')
            template = verify_properties(props, assets)
            placement = validate_startup((directory / 'server.log').read_text(errors='replace'))
            write(directory / 'props.json', props)
            runner.write_bytes(directory / 'selected-template.jinja', template.encode())
            write(directory / 'ready.json', dict(startup_seconds=time.monotonic() - started, placement=placement,
                  template_sha256=TEMPLATE_SHA256, pid=pid))
            sample(directory, 'ready', pid)
            config = runner.Config(**CONFIG, owner_pid=pid, owner_start_ticks=identity['start'],
                                   model_path=assets['model_path'], server_path=assets['server_path'],
                                   template_path=str(directory / 'selected-template.jinja'))
            def assert_owned(config_):
                if config_ != config or not check_owner():
                    raise ValueError('owned server or listener changed')
                lease.heartbeat()
            capture = checked_capture(directory, pid, assert_owned)
            run = FunctionType(boundary_candidate.run_case.__code__,
                               dict(boundary_candidate.run_case.__globals__, capture_http=capture))
            run.__kwdefaults__ = boundary_candidate.run_case.__kwdefaults__
            yield config, run
        finally:
            primary_error = sys.exc_info()[1]
            cleanup = finish_guardian(proc, pid)
            if primary_error is not None:
                cleanup['primary_error'] = type(primary_error).__name__ + ': ' + str(primary_error)
            write(directory / 'cleanup.json', cleanup)
            if cleanup['confirmed']:
                sample(directory, 'after_cleanup')
            elif primary_error is None:
                raise RuntimeError('Darwin child cleanup unconfirmed; inspect cleanup.json and guardian.log')


if __name__ == '__main__' and sys.argv[1:2] == ['--guard']:
    guard(sys.argv[3:], sys.argv[2])
