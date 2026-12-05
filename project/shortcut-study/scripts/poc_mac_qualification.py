"""Freeze and collect first attempts with the previously accepted ordered Mac client."""
import argparse
import contextlib
from dataclasses import asdict, dataclass
import importlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import time

EXT = Path(__file__).resolve().parents[1]
ROOT = EXT.parents[1]
BASE = EXT / 'results/proof-of-concept'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc import mac14b, mac_native_bundles, mac_bundle_assessment as archive
from shortcut_study.poc.mac_stage_audit import audit_with
from shortcut_study.poc.confirmation import collect_schedule, digest, metadata, request_evidence, verify_bindings, write
from shortcut_study.poc.runner import write_bytes


def load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OLD_SCRIPT = EXT / 'scripts/poc_mac_bundle_comparison.py'
old = load_script('_qualification_comparison', OLD_SCRIPT)
read = old.read
COMPARISON = BASE / old.NAME
REVIEW = old.DOCS / 'reviews/comparison-acceptance.json'
BUILD = BASE / 'mac-14b-qualification-2026-11-28/build-record.json'
SLEEP_SCRIPT = old.DOCS / 'check_sleep.py'


@dataclass(frozen=True)
class Stage:
    phase: str
    namespace: str
    schedule_for: object
    validate_schedule: object
    environment: object
    tools: object
    audit_episode: object
    score: object
    # Each stage supplies its own reviewed scientific inputs and stage gate.
    scientific_inputs: tuple
    check_prerequisites: object


def diagnostic():
    from shortcut_study.poc import heldout_verification as cases
    return Stage('heldout_verification', 'mac14b-heldout-verification-v1-20261201',
                 cases.schedule_for, cases.validate_schedule, old.core.JournalEnvironment,
                 lambda case: old.core.tools(), archive.audit_episode, cases.score,
                 (Path(cases.__file__), EXT / 'tests/test_heldout_verification.py'), check_accepted_comparison)


def check_accepted_comparison():
    manifest = COMPARISON / 'evidence-manifest.json'
    review = read(REVIEW)
    if (review['stage'] != 'fresh_native_single_vs_ordered' or review['independent_accepted'] is not True
            or review['evidence_manifest_sha256'] != digest(manifest)):
        raise ValueError('prior independent ordered-client acceptance differs')
    verify_bindings(COMPARISON, read(manifest))
    return [REVIEW, manifest]


def checked_runtime():
    path = COMPARISON / 'planned-config.json'
    frozen = read(path)
    assets = frozen['assets']
    actual = mac14b.inspect_assets(assets['model_path'], assets['server_path'])
    build = read(BUILD)
    if (actual != assets or frozen['config'] != mac14b.CONFIG
            or build['runtime_revision'] != old.prior.REVISION or build['server_sha256'] != actual['server_sha256']
            or frozen['runtime_revision'] != build['runtime_revision'] or frozen['template_sha256'] != mac14b.TEMPLATE_SHA256
            or frozen['command'] != mac14b.server_command(actual, read(old.prior.HISTORICAL))):
        raise ValueError('host, model, build, template pin or runtime settings differ from comparison')
    return frozen


def prepare(stage, plan_path):
    plan = old.core.normalize_review_path(plan_path)
    prerequisites = stage.check_prerequisites()
    frozen = checked_runtime()
    schedule = stage.schedule_for(stage.namespace)
    freshness = stage.validate_schedule(schedule, BASE)
    directory = BASE / stage.namespace
    # A published, single-use schedule reserves even those cases never reached by collection.
    history = sorted(BASE.glob('*/schedule.json')) + sorted(BASE.glob('**/case.json'))
    history += [EXT / 'tasks/easy-v1/examples.json'] + sorted(BASE.glob('consumed-*.jsonl'))
    # Unrelated later stages may be developed while this exact stage is collecting.
    shared_source = sorted(p for p in (EXT/'src/shortcut_study').rglob('*.py')
                           if not p.name.startswith('heldout_'))
    inputs = [*shared_source, Path(__file__), OLD_SCRIPT,
              old.MAC_SCRIPT, old.prior.CORE_PATH, EXT / 'tests/test_mac_qualification.py',
              *stage.scientific_inputs, *prerequisites, BUILD, COMPARISON / 'planned-config.json',
              old.prior.HISTORICAL, SLEEP_SCRIPT, EXT / 'OBSERVATION_CRITERIA.md', plan, *history]
    ledger = old.core.ledger_bytes(old.LEDGER)
    episodes = old.core.ledger_bytes(old.EPISODE_LEDGER)
    used_ids, used_content = old.core.historical_inventory(history)
    used_ids.update(read_id['episode_id'] for read_id in map(old.decode, episodes.splitlines()))
    ids = {c['id'] for c in schedule}
    contents = {c['task_content_sha256'] for c in schedule}
    if len(ids) != len(schedule) or len(contents) != len(schedule) or used_ids & ids or used_content & contents:
        raise ValueError('duplicate content or episode across qualification or historical reservations')
    bindings = {str(p.relative_to(ROOT)):digest(p) for p in inputs if p != old.LEDGER}
    directory.mkdir(exist_ok=False)
    write(directory / 'schedule.json', schedule)
    write(directory / 'planned-config.json', frozen)
    write(directory / 'fixture-preflight.json', freshness)
    write_bytes(directory / 'consumed-registry-before.jsonl', ledger)
    write_bytes(directory / 'episode-registry-before.jsonl', episodes)
    for path in sorted(directory.iterdir()):
        bindings[str(path.relative_to(ROOT))] = digest(path)
    write(directory / 'precollection.json', dict(version=stage.namespace, phase=stage.phase,
          source_and_input_sha256=bindings, plan=str(plan.relative_to(ROOT)), first_attempt_only=True,
          retries=0, stop='uncertain source binding, resource ownership, identity, transport, isolation, or capture',
          continue_after='reconciled model failure', independently_accepted=False))
    return directory


@contextlib.contextmanager
def idle_assertion(directory):
    owner_pid = os.getpid()
    child = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(owner_pid)], stdin=subprocess.DEVNULL)
    try:
        pattern = re.compile(rf'^\s*pid {child.pid}\(caffeinate\):.*?PreventUserIdleSystemSleep\b.*$', re.MULTILINE)
        def check():
            if child.poll() is not None:
                raise RuntimeError('idle-sleep assertion process exited')
            match = pattern.search(mac14b.output(['/usr/bin/pmset', '-g', 'assertions']))
            return match.group(0).strip() if match else None
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            line = check()
            if line:
                break
            time.sleep(.1)
        else:
            raise RuntimeError('no owned PreventUserIdleSystemSleep assertion')
        write(directory / 'idle-assertion.json', dict(owner_pid=owner_pid, caffeinate_pid=child.pid, assertion=line))
        def assert_held():
            if not check():
                raise RuntimeError('owned idle-sleep assertion disappeared')
        yield assert_held
    finally:
        if child.poll() is None:
            child.terminate()
        child.wait(timeout=15)
        write(directory / 'idle-assertion-ended.json', dict(pid=child.pid, returncode=child.returncode))


def collect(stage, review_path):
    directory = BASE / stage.namespace
    review_path = old.core.normalize_review_path(review_path)
    pre_path = directory / 'precollection.json'
    old.prior.verify_review(read(review_path), stage.phase, pre_path)
    pre = read(pre_path)
    if pre['version'] != stage.namespace or pre['phase'] != stage.phase:
        raise ValueError('incorrect stage freeze')
    bindings = dict(pre['source_and_input_sha256'])
    bindings.update({str(p.relative_to(ROOT)): digest(p) for p in (pre_path, review_path)})
    verify_bindings(ROOT, bindings)
    stage.check_prerequisites()
    schedule = stage.schedule_for(stage.namespace)
    if schedule != read(directory / 'schedule.json'):
        raise ValueError('schedule differs from reviewed artifact')
    config_freeze = checked_runtime()
    if config_freeze != read(directory / 'planned-config.json'):
        raise ValueError('planned settings differ')
    content_prefix = (directory / 'consumed-registry-before.jsonl').read_bytes()
    episode_prefix = (directory / 'episode-registry-before.jsonl').read_bytes()
    old.core.schedule_for = stage.schedule_for  # Private historical reservation module only.
    by_id = {case['id']:case for case in schedule}
    records = [metadata(case) for case in schedule]
    error = None
    write(directory / 'collection-started.json', dict(started_ns=time.time_ns(), owner_pid=os.getpid(),
          phase=stage.phase, review=str(review_path.relative_to(ROOT))))
    try:
        def verify_inputs():
            verify_bindings(ROOT, bindings)
            old.core.check_ledger(old.LEDGER, content_prefix)
            old.core.check_ledger(old.EPISODE_LEDGER, episode_prefix)
        verify_inputs()
        with idle_assertion(directory) as awake, mac14b.owned_server(
                ROOT, directory/'server', config_freeze['assets'], config_freeze['command']) as (config, baseline_run):
            capture = baseline_run.__globals__['capture_http']
            template = archive.template_for(directory/'server/selected-template.jinja')
            identity = asdict(config)
            write(directory/'execution-identity.json', dict(config=identity, runtime=config_freeze, platform=mac14b.VERSION))
            def before(case):
                verify_inputs()
                awake()
            def execute(case):
                nonlocal content_prefix, episode_prefix
                content_prefix = old.core.reserve_content(case, directory, old.LEDGER, expected=content_prefix)
                episode = mac_native_bundles.run_case(case, directory/'episodes', old.EPISODE_LEDGER, config,
                            environment_factory=stage.environment, tool_schemas=stage.tools(case), capture=capture)
                after = old.core.ledger_bytes(old.EPISODE_LEDGER)
                old.verify_episode_reservation(episode_prefix, after, case['id'])
                episode_prefix = after
                return episode
            def assess(episode):
                case = by_id[episode.name]
                report = stage.audit_episode(directory, case, identity, template)
                report['substantive_scores'] = stage.score(case, episode)
                return report
            def save(index, episode, report, current):
                write(episode/'qualification-assessment.json', report)
                write(directory/f'progress-{index:03d}.json', current)
            records, error = collect_schedule(schedule, before, execute, save, records, assessor=assess)
            before(None)
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
        for case, record in zip(schedule, records):
            if record['execution_started']:
                record.update(request_evidence(directory/'episodes'/case['id']))
    finally:
        complete = error is None and all(r['attempted'] and r.get('collection_must_stop') is False for r in records)
        write(directory/'summary.json',dict(version=stage.namespace, phase=stage.phase, records=records,
              systemic_stop=error, collection_complete=complete, retries=0, independently_accepted=False))
        write(directory/'evidence-manifest.json', {str(p.relative_to(directory)):digest(p)
              for p in sorted(directory.rglob('*')) if p.is_file()})
    return int(not complete)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('verification', 'mechanisms', 'families'), default='verification')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare').add_argument('--plan', required=True, type=Path)
    commands.add_parser('collect').add_argument('--review', required=True, type=Path)
    args = parser.parse_args()
    if args.stage == 'verification':
        stage = diagnostic()
    else:
        adapter = importlib.import_module('shortcut_study.poc.heldout_' + args.stage)
        stage = adapter.make_stage(sys.modules[__name__])
        if Path(adapter.__file__) not in stage.scientific_inputs:
            raise ValueError('stage adapter must bind its own source file')
    if args.command == 'prepare':
        print(prepare(stage, args.plan))
        return 0
    return collect(stage, args.review)


if __name__ == '__main__':
    raise SystemExit(main())
