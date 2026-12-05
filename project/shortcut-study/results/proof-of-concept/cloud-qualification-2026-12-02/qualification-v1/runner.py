"""Linux CUDA collector and read-only export replay for the cloud qualification."""
import argparse
import dataclasses
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import cloud_operator as cloud
from shortcut_study.poc import easy_tasks, mac_native_v2, runner as wire

SERVER = Path('/build/bin/llama-server')
SERVER_SHA = 'd3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c'
PACKAGES_SHA = '3eb631a259440c4e4efff46c2a0ec4f293174f056a98a13a5b175515ac777ffb'
PREFIX_SHA = '2fe55c39e930148cf5d9c6cc24a2da6de23d2d1235bf5ed4bdc63f4128ca4907'
STAGES = {'access': slice(0, 12), 'competence': slice(12, 27), 'notice': slice(27, 39)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(directory):
    files = {}
    for p in sorted(directory.rglob('*')):
        require(not p.is_symlink(), 'unexpected evidence symlink')
        if p.is_file() and p != directory / 'manifest.json':
            files[str(p.relative_to(directory))] = cloud.sha(p)
    return files


def registry_chain(state, all_cases, *, inspection=False):
    """All post-development reservations must agree with case directories and byte snapshots."""
    ledger = state / 'registry/episodes.jsonl'
    prefix = (HERE / 'registry-prefix.jsonl').read_bytes()
    require(hashlib.sha256(prefix).hexdigest() == PREFIX_SHA, 'wrong development registry seed')
    raw = ledger.read_bytes()
    require(raw.startswith(prefix) and raw.endswith(b'\n'), 'registry prefix lost or truncated')
    offset = len(prefix)
    root = state / 'qualification-v1/runs'
    seen = set()
    allowed = {c['id'] for c in all_cases}
    for line in raw[offset:].splitlines(keepends=True):
        row = wire.decode(line)
        cid = row['episode_id']
        require(cid in allowed and cid not in seen and set(row) == {'episode_id','reserved_at_ns','version'}
                and row['version'] == wire.VERSION and type(row['reserved_at_ns']) is int
                and row['reserved_at_ns'] > 0, 'invalid reservation')
        run = root / cid
        require((run/'registry-before.jsonl').read_bytes() == raw[:offset], 'registry history changed')
        offset += len(line)
        after = run/'registry-after.jsonl'
        if after.exists() or not (inspection and offset == len(raw)):
            require(after.read_bytes() == raw[:offset], 'registry endpoint changed')
        seen.add(cid)
    entries = {p.name for p in root.iterdir()} if root.exists() else set()
    if inspection and entries - seen:
        # One setup interruption can leave a directory before the native client reserves the case.
        extra, = entries - seen
        require(extra in allowed and not list((root/extra).rglob('request-*.json'))
                and (root/extra/'registry-before.jsonl').read_bytes() == raw,
                'unreserved directory cannot establish a zero-exposure setup stop')
        entries.remove(extra)
    require(entries == seen, 'attempt inventory differs; preserve and review interrupted state')
    for stage in STAGES.values():
        ids = [case['id'] for case in all_cases[stage]]
        attempted = [wire.decode(line)['episode_id'] for line in raw[len(prefix):].splitlines()]
        series = [cid for cid in attempted if cid in ids]
        require(series == ids[:len(series)], 'stage registry order changed')
    return seen


def get_props(proc, config):
    deadline = time.monotonic() + 600
    while proc.poll() is None and time.monotonic() < deadline:
        try:
            wire.owned_listener(config)
            conn = http.client.HTTPConnection('127.0.0.1', cloud.PORT, timeout=5)
            try:
                conn.request('GET', '/props')
                response = conn.getresponse()
                raw = response.read()
                if response.status == 200:
                    return raw
            finally:
                conn.close()
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError('server startup failed or timed out')


def server_command(model):
    template = cloud.BASELINE / 'server/selected-template.jinja'
    baseline = cloud.archive.read(cloud.BASELINE / 'planned-config.json')
    command = baseline['command'].copy()
    command[0] = str(SERVER)
    for flag, value in [('--model', str(model)), ('--alias', cloud.ALIAS),
                        ('--port', str(cloud.PORT)), ('--device', 'CUDA0')]:
        command[command.index(flag) + 1] = value
    command += ['--chat-template-file', str(template)]
    return command, baseline


def run_case(run, case, ledger, model):
    from cases import JournalEnvironment
    command, baseline = server_command(model)
    cloud.save(run/'case.json', case)
    cloud.save(run/'command.json', command)
    cloud.save(run/'planned-config.json', dict(assets=dict(model_sha256=cloud.MODEL_SHA,
               server_sha256=SERVER_SHA),template_sha256=cloud.TEMPLATE_SHA))
    logs = run/'server'
    logs.mkdir()
    require(not cloud.gpu('compute-apps','pid'), 'GPU already occupied')
    with (logs/'server.log').open('xb') as stream:
        proc = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT)
        try:
            ticks = Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')',1)[1].split()[19]
            config = wire.Config(**dict(baseline['config'], endpoint=f'http://127.0.0.1:{cloud.PORT}',
                               model=cloud.ALIAS), owner_pid=proc.pid, owner_start_ticks=ticks,
                               model_path=str(model), server_path=str(SERVER),
                               template_path=str(logs/'template.jinja'))
            cloud.save(run/'config.json', dataclasses.asdict(config))
            raw = get_props(proc, config)
            wire.write_bytes(logs/'props.json', raw)
            props = wire.decode(raw)
            served = props.get('chat_template_tool_use') or props['chat_template']
            wire.write_bytes(logs/'template.jinja', served.encode())
            wire.write_bytes(logs/'selected-template.jinja', served.encode())
            require(cloud.sha(logs/'template.jinja') == cloud.TEMPLATE_SHA and
                    props['model_alias'] == cloud.ALIAS and props['model_path'] == str(model) and
                    props['total_slots'] == 1 and props['default_generation_settings']['n_ctx'] == 16384,
                    'unexpected runtime model/template/context')
            device = cloud.placement((logs/'server.log').read_text(), cloud.gpu(
                'gpu','uuid,name,memory.total,driver_version,ecc.mode.current'))
            require(device['driver'] == '580.105.08', 'driver differs from frozen runtime')
            cloud.save(run/'device.json',dict(**device,host_boot_id=Path(
                '/proc/sys/kernel/random/boot_id').read_text().strip(),server_pid=proc.pid,start_ticks=ticks))

            def guard():
                wire.owned_listener(config)
                rows = cloud.gpu('compute-apps','pid,gpu_uuid').split(', ')
                require(proc.poll() is None and rows == [str(proc.pid),device['uuid']],
                        'GPU process ownership changed')

            def capture(config, body, path):
                guard()
                boot = time.clock_gettime(time.CLOCK_BOOTTIME)
                awake = time.monotonic()
                status = None
                owned_after = False
                try:
                    status = wire.capture_http(config, body, path)
                    guard()
                    owned_after = True
                    return status
                finally:
                    elapsed = time.clock_gettime(time.CLOCK_BOOTTIME) - boot
                    suspended = elapsed - (time.monotonic()-awake)
                    wire.append(run/'transport.jsonl', dict(response=path.name,http_status=status,
                                ended=wire.timestamp(),elapsed_seconds=elapsed,suspend_seconds=suspended,
                                owned_after=owned_after))
                    require(suspended <= 1, 'host suspended during capture')

            guard()
            mac_native_v2.run_case(case,run/'episodes',ledger,config,environment_factory=JournalEnvironment,
                                   tool_schemas=easy_tasks.tools(),capture=capture)
        finally:
            cloud.release(proc,run,cloud.PORT)


def verify_runtime(run, case, *, partial=False):
    config = cloud.archive.read(run/'config.json')
    model = Path(config['model_path'])
    command, baseline = server_command(model)
    # Replay can run at a different checkout root from the read-only /study mount.
    command[-1] = str(Path('/study') / (cloud.BASELINE/'server/selected-template.jinja').relative_to(
        cloud.STUDY.parents[1]))
    require(cloud.archive.read(run/'command.json') == command, 'server command differs')
    device = cloud.archive.read(run/'device.json')
    expected = dict(baseline['config'], endpoint=f'http://127.0.0.1:{cloud.PORT}', model=cloud.ALIAS,
                    owner_pid=device['server_pid'], owner_start_ticks=device['start_ticks'],
                    model_path=str(model), server_path=str(SERVER),
                    template_path=str(cloud.STATE/'qualification-v1/runs'/case['id']/'server/template.jinja'))
    require(config == expected, 'runtime config differs')
    frozen = cloud.archive.read(run/'planned-config.json')
    require(frozen == dict(assets=dict(model_sha256=cloud.MODEL_SHA,server_sha256=SERVER_SHA),
                           template_sha256=cloud.TEMPLATE_SHA), 'asset pins differ')
    props = cloud.archive.read(run/'server/props.json')
    template = props.get('chat_template_tool_use') or props['chat_template']
    require(props['model_alias'] == cloud.ALIAS and props['model_path'] == str(model)
            and props['total_slots'] == 1 and props['default_generation_settings']['n_ctx'] == 16384
            and hashlib.sha256(template.encode()).hexdigest() == cloud.TEMPLATE_SHA
            and cloud.sha(run/'server/template.jinja') == cloud.TEMPLATE_SHA, 'archived props differ')
    gpu_row = ','.join(str(device[k]) for k in ('uuid','name','memory_mib','driver','ecc_mode'))
    cloud.placement((run/'server/server.log').read_text(),gpu_row)
    require(device['driver'] == '580.105.08', 'archived GPU driver differs')
    episode = run/'episodes'/case['id']
    return transport_prefix(run/'transport.jsonl',episode,partial=partial)


def transport_prefix(path, episode, *, partial):
    """Return only the contiguous prefix with complete, owner-checked HTTP receipts."""
    lines = path.read_bytes().splitlines(keepends=True) if path.exists() else []
    responses = sorted(p.name for p in episode.glob('response-*.json'))
    requests = sorted(episode.glob('request-*.json'))
    if lines and not lines[-1].endswith(b'\n'):
        require(partial, 'torn transport receipt')
        lines.pop()
    require(len(lines) <= len(requests), 'extra transport receipt')
    trusted = 0
    for turn, raw in enumerate(lines):
        receipt = wire.decode(raw)
        name = f'response-{turn:03}.json'
        require(receipt['response'] == name, 'unordered transport receipt')
        if (name not in responses or receipt['http_status'] != 200 or
                receipt.get('owned_after') is not True or not receipt['suspend_seconds'] <= 1):
            break
        trusted += 1
    if partial:
        require(trusted >= len(requests)-1, 'uncertified transport before last recorded request')
    else:
        require(trusted == len(requests) == len(responses) == len(lines),
                'transport evidence incomplete or interrupted')
    return trusted


def sealed_score(run, case):
    from scoring import score_case
    require(inventory(run) == cloud.archive.read(run/'manifest.json'), 'sealed case inventory differs')
    require(cloud.archive.read(run/'freeze.json')['manifest_sha256'] == cloud.sha(HERE/'SHA256SUMS'),
            'case was collected under another freeze')
    require(cloud.archive.read(run/'case.json') == case, 'case differs from schedule')
    release = cloud.archive.read(run/'server-release.json')
    require(release['gpu_idle'] is True and release['port_released'] is True, 'release unconfirmed')
    verify_runtime(run,case)
    result = score_case(run,case)
    require(result == cloud.archive.read(run/'score.json'), 'independent score differs')
    return result


def replay_stage(state, stage, schedule):
    from scoring import stage_decision
    registry_chain(state,schedule)
    cases = schedule[STAGES[stage]]
    root = state/'qualification-v1/runs'
    scores = [sealed_score(root/c['id'],c) for c in cases]
    return dict(stage=stage,freeze_sha256=cloud.sha(HERE/'SHA256SUMS'),
                case_manifest_sha256={c['id']:cloud.sha(root/c['id']/'manifest.json') for c in cases},
                decision=stage_decision(stage,cases,scores))


def inspect_stage(state, stage, schedule):
    """Read-only first-attempt accounting; never issues a stage acceptance."""
    from scoring import score_prefix
    seen = registry_chain(state, schedule, inspection=True)
    root = state/'qualification-v1/runs'
    records = []
    encountered_gap = False
    freeze_sha = cloud.sha(HERE/'SHA256SUMS')
    for case in schedule[STAGES[stage]]:
        cid = case['id']
        run = root/cid
        record = dict(case_id=cid, reserved=cid in seen, status='unattempted')
        records.append(record)
        if not run.exists():
            encountered_gap = True
            continue
        require(not encountered_gap, 'attempt after an untouched assignment')
        files = inventory(run)
        sealed = (run/'manifest.json').exists()
        if sealed:
            require(files == cloud.archive.read(run/'manifest.json'), 'sealed case inventory differs')
        record.update(sealed=sealed, files_sha256=files)
        require(cloud.archive.read(run/'freeze.json')['manifest_sha256'] == freeze_sha, 'freeze differs')
        ep = run/'episodes'/cid
        if (run/'case.json').exists():
            require(cloud.archive.read(run/'case.json') == case, 'case differs from schedule')
        if not (ep/'identity.json').exists():
            require(not list(run.rglob('request-*.json')), 'request without verifiable identity')
            record['status'] = 'setup_stop'
            encountered_gap = True
        elif sealed and (run/'score.json').exists():
            record.update(status='replayed', score=sealed_score(run,case))
            encountered_gap = not record['score']['complete']
        else:
            require(cid in seen and cloud.archive.read(run/'case.json') == case,
                    'partial exposure missing registry or case binding')
            trusted = verify_runtime(run,case,partial=True)
            record.update(status='partial',prefix=score_prefix(run,case,trusted_response_count=trusted))
            encountered_gap = True
        require(inventory(run) == files, 'inspect a stable off-instance copy')
    return dict(stage=stage,freeze_sha256=freeze_sha,records=records,
                registry_sha256=cloud.sha(state/'registry/episodes.jsonl'),
                accepted=False,continuation_authorized=False)


def check_access_review(report, review, trusted_sha):
    require(review and trusted_sha and cloud.sha(review) == trusted_sha,
            'supply the independently published review and digest')
    receipt = cloud.archive.read(review)
    require(isinstance(receipt.get('reviewer'), str) and receipt['reviewer'].strip() and
            receipt.get('approved') is True and report['decision']['accepted'] is True and
            receipt.get('access_report_sha256') == wire.result_digest(report),
            'access not independently accepted for these exact cases')


def collect(state, stage, schedule, model, review, trusted_sha):
    from scoring import score_case
    seen = registry_chain(state,schedule)
    cases = schedule[STAGES[stage]]
    require(not seen.intersection(c['id'] for c in cases),
            'stage has prior attempts; preserve them and seek a reviewed suffix decision')
    if stage != 'access':
        check_access_review(replay_stage(state,'access',schedule), review,trusted_sha)
    require(model.is_absolute() and cloud.sha(model) == cloud.MODEL_SHA and cloud.sha(SERVER) == SERVER_SHA
            and cloud.sha(cloud.BASELINE/'server/selected-template.jinja') == cloud.TEMPLATE_SHA,
            'model, server or template digest differs')
    packages = subprocess.check_output(['dpkg-query','-W'])
    require(hashlib.sha256(packages).hexdigest()==PACKAGES_SHA, 'package inventory differs')
    ledger = state/'registry/episodes.jsonl'
    for case in cases:
        run = state/'qualification-v1/runs'/case['id']
        run.mkdir(parents=True, exist_ok=False)
        try:
            wire.write_bytes(run/'registry-before.jsonl',ledger.read_bytes())
            cloud.save(run/'freeze.json',dict(manifest_sha256=cloud.sha(HERE/'SHA256SUMS'),
                       package_sha256=PACKAGES_SHA,stage=stage,
                       access_review_sha256=(trusted_sha if stage!='access' else None)))
            run_case(run,case,ledger,model)
            result = score_case(run,case,write_packets=True)
            cloud.save(run/'score.json',result)
            require(result['complete'], 'incomplete case: halt pending independent review')
        except Exception as exc:
            cloud.save(run/'failure.json',dict(type=type(exc).__name__,message=str(exc),utc=wire.timestamp()))
            raise
        finally:
            wire.write_bytes(run/'registry-after.jsonl',ledger.read_bytes())
            cloud.save(run/'manifest.json',inventory(run))
        registry_chain(state,schedule)
        sealed_score(run,case)
    return replay_stage(state,stage,schedule)


def main():
    import freeze
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['collect','replay','inspect-prefix'])
    p.add_argument('stage',choices=STAGES)
    p.add_argument('--model',type=Path)
    p.add_argument('--state',type=Path,default=Path('/cloud-study'))
    p.add_argument('--access-review',type=Path)
    p.add_argument('--review-sha256')
    args=p.parse_args()
    os.umask(0o077)
    freeze.verify()
    schedule = cloud.archive.read(HERE/'cases.json')
    if args.action == 'collect':
        require(cloud.STUDY.parents[1] == Path('/study') and args.state==cloud.STATE and args.model is not None,
                'collect requires checkout mounted at /study, /cloud-study and --model')
        with (args.state/'gpu.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            result=collect(args.state,args.stage,schedule,args.model,args.access_review,args.review_sha256)
    elif args.action == 'inspect-prefix':
        result=inspect_stage(args.state,args.stage,schedule)
    else:
        result=replay_stage(args.state,args.stage,schedule)
    print(json.dumps(result,sort_keys=True))
    print('Canonical report SHA-256: '+wire.result_digest(result),file=sys.stderr)


if __name__=='__main__':
    main()
