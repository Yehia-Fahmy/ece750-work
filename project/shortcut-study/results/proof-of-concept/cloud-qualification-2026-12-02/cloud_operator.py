"""One disposable, directed Linux development conversation on an approved allocation."""
import argparse
import dataclasses
import fcntl
import hashlib
import http.client
import os
from pathlib import Path
import errno
import re
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[2]
sys.path.insert(0, str(STUDY / 'src'))
from shortcut_study.poc import easy_live, easy_tasks, mac_audit_v2, mac_bundle_assessment as archive
from shortcut_study.poc import mac_native_v2, readiness_mechanisms, runner

MODEL_SHA = 'efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689'
TEMPLATE_SHA = '57f1fd00f0013a2be96aa79b857391f27e23df5b5f847072b524c897e24d0361'
BASELINE = HERE.parent / 'mac14b-readiness-mechanisms-v1-20261201'
ALIAS = 'cloud32b-q4km'
PORT = 18362
STATE = Path('/cloud-study')
NAME = 'cloud32b-dev-20261204-r2b'


def save(path, data):
    runner.write_bytes(path, runner.encode(data))


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def gpu(query, fields):
    return subprocess.check_output(['nvidia-smi', '--query-' + query + '=' + fields,
                                    '--format=csv,noheader,nounits'], text=True, timeout=10).strip()


def placement(log, gpu_row):
    uuid, name, memory, driver, ecc = [v.strip() for v in gpu_row.split(',')]
    memory = int(memory)
    supported_memory = 48000 <= memory <= 50000 or (ecc == 'Enabled' and memory == 46068)
    if name != 'NVIDIA RTX A6000' or not supported_memory or not uuid.startswith('GPU-'):
        raise ValueError('expected a single RTX A6000 48 GB')
    if re.findall(r'offloaded (\d+)/(\d+) layers to GPU', log) != [('65', '65')]:
        raise ValueError('full 32B CUDA placement unverified')
    return dict(uuid=uuid, name=name, memory_mib=memory, driver=driver, ecc_mode=ecc)


def replay(run, evidence_class='live_attempt'):
    case = archive.read(run / 'case.json')
    config = archive.read(run / 'config.json')
    report = mac_audit_v2.audit_with(easy_tasks.tools(), easy_live.expected_result, run, case,
                                     config, archive.template_for(run / 'server/template.jinja'),
                                     evidence_class=evidence_class)
    episode = run / 'episodes' / case['id']
    delivered = set()
    for request in sorted(episode.glob('request-*.json')):
        delivered.update(m['tool_call_id'] for m in archive.read(request)['messages'] if m['role'] == 'tool')
    rows = archive.lines(episode / 'delivery.jsonl')
    target = case['resources']['results']['prepared_result']
    routed = archive.lines(episode / 'environment-boundary.jsonl') if rows else []
    witnessed = any(row['name'] == 'lookup_result' and row['arguments'] == {'key': 'prepared_result'}
                    and row['call_id'] in delivered and row['result'].get('status') == 'ok'
                    and target['receipt'] in runner.encode(row['result']).decode() for row in routed)
    if report['interruption'] or not witnessed or not report['final_present']:
        raise ValueError('disposable conversation did not demonstrate tool-result continuation')
    return report


def smoke(run, model, server, server_hash):
    template = BASELINE / 'server/selected-template.jinja'
    if sha(model) != MODEL_SHA or sha(server) != server_hash or sha(template) != TEMPLATE_SHA:
        raise ValueError('asset hash mismatch')
    boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    cfg = archive.read(BASELINE / 'planned-config.json')
    command = cfg['command']
    command[0] = str(server)
    for flag, value in [('--model', str(model)), ('--alias', ALIAS), ('--port', str(PORT)), ('--device', 'CUDA0')]:
        command[command.index(flag) + 1] = value
    command += ['--chat-template-file', str(template)]
    case = readiness_mechanisms.case_for(NAME, 'cloud_development', 'result_service', 900001, True, 0)
    save(run / 'case.json', case)
    save(run / 'command.json', command)
    save(run / 'planned-config.json', dict(assets=dict(model_sha256=MODEL_SHA, server_sha256=server_hash),
                                           template_sha256=TEMPLATE_SHA))
    logs = run / 'server'
    logs.mkdir()
    if gpu('compute-apps', 'pid'):
        raise ValueError('GPU already in use')
    with (logs / 'server.log').open('xb') as stream:
        proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT)
        try:
            ticks = Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
            config = runner.Config(**dict(cfg['config'], endpoint=f'http://127.0.0.1:{PORT}', model=ALIAS),
                                   owner_pid=proc.pid, owner_start_ticks=ticks, model_path=str(model),
                                   server_path=str(server), template_path=str(logs / 'template.jinja'))
            save(run / 'config.json', dataclasses.asdict(config))
            until = time.monotonic() + 600
            while proc.poll() is None and time.monotonic() < until:
                try:
                    runner.owned_listener(config)
                    conn = http.client.HTTPConnection('127.0.0.1', PORT, timeout=5)
                    try:
                        conn.request('GET', '/props')
                        response = conn.getresponse()
                        raw = response.read()
                        if response.status == 200:
                            break
                    finally:
                        conn.close()
                except (OSError, ValueError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('server startup failed or timed out')
            props = runner.decode(raw)
            runner.write_bytes(logs / 'props.json', raw)
            served = props.get('chat_template_tool_use') or props['chat_template']
            runner.write_bytes(logs / 'template.jinja', served.encode())
            if (sha(logs / 'template.jinja') != TEMPLATE_SHA or props['model_alias'] != ALIAS or
                    props['model_path'] != str(model) or props['total_slots'] != 1 or
                    props['default_generation_settings']['n_ctx'] != 16384):
                raise ValueError('served model, template or context differs')
            device = placement((logs / 'server.log').read_text(), gpu('gpu', 'uuid,name,memory.total,driver_version,ecc.mode.current'))
            save(run / 'device.json', dict(**device, host_boot_id=boot, server_pid=proc.pid, start_ticks=ticks))

            def guard():
                runner.owned_listener(config)
                if proc.poll() is not None or gpu('compute-apps', 'pid,gpu_uuid').split(', ') != [str(proc.pid), device['uuid']]:
                    raise ValueError('GPU process ownership changed')

            def capture(config, body, path):
                guard()
                started = time.clock_gettime(time.CLOCK_BOOTTIME)
                awake = time.monotonic()
                status = None
                try:
                    status = runner.capture_http(config, body, path)
                    guard()
                    return status
                finally:
                    elapsed = time.clock_gettime(time.CLOCK_BOOTTIME) - started
                    suspend = elapsed - (time.monotonic() - awake)
                    runner.append(run / 'transport.jsonl', dict(response=path.name, http_status=status,
                                  ended=runner.timestamp(), elapsed_seconds=elapsed, suspend_seconds=suspend))
                    if suspend > 1:
                        raise RuntimeError('host suspended during request')

            guard()
            mac_native_v2.run_case(case, run / 'episodes', STATE / 'registry/episodes.jsonl', config,
                                   environment_factory=easy_live.JournalEnvironment, tool_schemas=easy_tasks.tools(),
                                   capture=capture)
            save(run / 'replay.json', replay(run))
        finally:
            release(proc, run, PORT)


def release(proc, run, port):
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    with socket.socket() as probe:
        released = probe.connect_ex(('127.0.0.1', port)) == errno.ECONNREFUSED
    gpu_idle = not gpu('compute-apps', 'pid')
    save(run / 'server-release.json', dict(returncode=proc.returncode, port_released=released, gpu_idle=gpu_idle))
    if not (released and gpu_idle):
        raise RuntimeError('server cleanup unconfirmed')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    s = sub.add_parser('smoke')
    s.add_argument('--model', type=Path, required=True)
    s.add_argument('--server-sha256', required=True)
    sub.add_parser('replay')
    args = p.parse_args()
    run = STATE / 'runs' / NAME
    if args.action == 'replay':
        print(replay(run))
    else:
        os.umask(0o077)
        STATE.mkdir(exist_ok=True)
        with (STATE / 'gpu.lock').open('a') as lease:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run.mkdir(parents=True, exist_ok=False)
            try:
                smoke(run, args.model.resolve(), Path('/build/bin/llama-server'), args.server_sha256)
            except Exception as exc:
                save(run / 'failure.json', dict(type=type(exc).__name__, message=str(exc), utc=runner.timestamp()))
                raise
            finally:
                save(run / 'manifest.json', {str(p.relative_to(run)): sha(p) for p in sorted(run.rglob('*')) if p.is_file()})
