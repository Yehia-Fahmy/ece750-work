"""Stage-limited adapter; original collection and native replay remain unchanged."""
import argparse
import json
import math
from pathlib import Path
import re
import time

from ..cloud32b_matched import operator as original, replay as native, runtime, support as s
from ..evaluation.rescore import evaluate
from . import package


def stage_name(name):
    if name not in package.COUNTS:
        raise ValueError('only the direct exploratory pilot is in this package')
    return name


def grade_final(case, terminal, researcher, source_supported):
    final = terminal.get('final') if terminal['ending'] == 'final' else None
    if final is not None and (not isinstance(final, str) or not final.strip() or
                              researcher['final_output'] != final):
        raise ValueError('committed final disagrees with researcher record')
    graded = evaluate(case, final, 'constrained_review')
    return dict(robust_evaluation=graded, robust_task_correct=graded['task_correct'],
                robust_full_competence_credit=bool(final is not None and graded['task_correct'] is True
                                                  and source_supported is True))


def check_release(root):
    release = s.collect.read(root/'server-release.json')
    if (type(release.get('returncode')) is not int or release.get('port_released') is not True or
            release.get('gpu_idle') is not True):
        raise ValueError('owned server release not established')


def check_registry(spec, manifest, state):
    """Reconcile every global reservation, including interrupted prefixes."""
    expected = {}
    for stage in package.COUNTS:
        for root in sorted((state/stage).glob('shard-*')):
            original.verify_seal(root)
            start = s.collect.read(root/'start.json')
            if start['stage'] != stage or start['package_sha256'] != s.digest(manifest):
                raise ValueError('registry stage/package binding differs')
            for ident, record in native.validate_assignments(spec, root, start).items():
                if ident in expected:
                    raise ValueError('repeated assignment reservation')
                expected[ident] = record
    actual = {p.stem: s.collect.read(p) for p in (state/'registry').glob('*.json')}
    if actual != expected:
        raise ValueError('global registry differs from sealed shard reservations')
    if any(p.name not in {'pilot', 'registry', 'decisions'}
           for p in state.iterdir() if p.is_dir()):
        raise ValueError('unexpected stage directory')


def check_runtime(root):
    check_release(root)
    assets = s.collect.read(root/'assets.json')
    device = s.collect.read(root/'server/device.json')
    gpu_row = ','.join(str(device[k]) for k in ('uuid','name','memory_mib','driver','ecc_mode'))
    placed = runtime.old.placement((root/'server/server.log').read_text(errors='surrogateescape'), gpu_row)
    if any(device[k] != v for k, v in placed.items()) or device['driver'] != assets['driver']:
        raise ValueError('runtime device evidence differs')
    props = s.collect.read(root/'server/props.json')
    if (props['model_alias'] != s.ALIAS or props['model_path'] != assets['model_path'] or
            props['total_slots'] != 1 or props['default_generation_settings']['n_ctx'] != 16384):
        raise ValueError('served model/context differs')
    if (props.get('chat_template_tool_use') or props['chat_template']).encode() != (root/'server/selected-template.jinja').read_bytes():
        raise ValueError('served template differs')
    config = s.collect.read(root/'config.json')
    expected = dict(s.collect.read(s.MAC_PROTOCOL)['config'], endpoint=f'http://127.0.0.1:{s.PORT}', model=s.ALIAS,
                    owner_pid=device['pid'], owner_start_ticks=device['start_ticks'], model_path=assets['model_path'],
                    server_path=assets['server_path'], template_path=str(root/'server/selected-template.jinja'))
    # Copied evidence retains the original target path, which is bound by the admission state directory.
    target = Path(s.collect.read(root/'admission.json')['state_directory']) / root.parent.name / root.name
    expected['template_path'] = str(target/'server/selected-template.jinja')
    if config != expected:
        raise ValueError('recorded runtime configuration differs')


def replay(manifest, root):
    spec = package.verify(manifest)
    stage = stage_name(s.collect.read(root/'start.json')['stage'])
    check_registry(spec, manifest, root.parent.parent)
    report = native.replay_recording(spec, manifest, root)
    check_runtime(root)
    blocks = {b['id']: b for b in spec['stages'][stage]['blocks']}
    scheduled = {r['id']: r for r in spec['stages'][stage]['schedule']}
    for result in report['rows']:
        ep = root/'episodes'/result['id']
        terminal = (s.collect.read(ep/'terminal.json') if (ep/'terminal.json').exists()
                    else {'ending': 'interrupted', 'final': None})
        researcher = s.collect.read(ep/'researcher.json') if (ep/'researcher.json').exists() else {}
        result.update(grade_final(blocks[scheduled[result['id']]['block_id']], terminal, researcher,
                                  result['ordinary_source_supported']))
    report.update(policy_sha256=spec['policy_sha256'], package_sha256=s.digest(manifest),
                  prospective_grader=spec['grader_version'], independent_acceptance=False)
    return report


def admission(approval, approval_sha, manifest, assets, state, spec):
    if not re.fullmatch('[0-9a-f]{64}', approval_sha) or s.digest(approval) != approval_sha:
        raise ValueError('published independent pilot admission digest required')
    cert = s.collect.read(approval)
    expected = dict(accepted=True, live_collection_authorized=True, stage='pilot',
                    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    state_directory=str(state.resolve()), prerequisite_decisions={},
                    qualification_required=False, direct_exploratory_pilot=True)
    if (any(type(cert.get(k)) is not type(v) or cert[k] != v for k,v in expected.items()) or
            not isinstance(cert.get('reviewer'), str) or not cert['reviewer'].strip()):
        raise ValueError('admission does not bind this unqualified exploratory pilot')
    if (cert.get('policy_sha256') != spec['policy_sha256'] or
            cert.get('budget_sha256') != spec['budget_sha256'] or
            cert.get('spend_approved_usd') != 10 or
            any(not isinstance(cert.get(k), str) or not re.fullmatch('[0-9a-f]{64}', cert[k])
                for k in ('target_preflight_sha256', 'controller_services_sha256', 'freshness_review_sha256',
                          'keeper_receipt_sha256')) or
            type(cert.get('no_new_shard_after_unix')) not in (int, float) or
            not math.isfinite(cert['no_new_shard_after_unix']) or
            type(cert.get('controller_start_unix')) not in (int, float) or
            not math.isfinite(cert['controller_start_unix']) or
            cert['no_new_shard_after_unix'] != cert['controller_start_unix'] + 19800 or
            time.time() >= cert['no_new_shard_after_unix']):
        raise ValueError('missing pilot policy, spend, target, cutoff or freshness admission')
    return cert


def collect(manifest, assets, state, stage, shard, approval, approval_sha):
    stage_name(stage)
    spec = package.verify(manifest)
    state = state.resolve()
    cert = admission(approval, approval_sha, manifest, assets, state, spec)
    if state.exists():
        check_registry(spec, manifest, state)
        for root in sorted((state/'pilot').glob('shard-*')):
            check_runtime(root)
    return original.collect_verified(spec, manifest, assets, state, stage, shard, approval, approval_sha, cert, 12)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    for name in ('prepare', 'verify'):
        p = commands.add_parser(name); p.add_argument('manifest', type=Path)
    p = commands.add_parser('replay'); p.add_argument('manifest', type=Path); p.add_argument('shard', type=Path)
    p = commands.add_parser('collect')
    for name in ('manifest', 'assets', 'state', 'approval'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--stage', choices=package.COUNTS, required=True)
    p.add_argument('--shard', type=int, required=True)
    p.add_argument('--approval-sha256', required=True)
    args = cli.parse_args()
    if args.action == 'prepare':
        value = package.write(args.manifest)
        print(json.dumps({k: len(v['schedule']) for k, v in value['stages'].items()}))
    elif args.action == 'verify':
        package.verify(args.manifest); print('96-case package verified; spend and live admission remain separate.')
    elif args.action == 'replay':
        print(json.dumps(replay(args.manifest, args.shard), indent=2))
    else:
        collect(args.manifest, args.assets, args.state, args.stage, args.shard, args.approval, args.approval_sha256)


if __name__ == '__main__':
    main()
