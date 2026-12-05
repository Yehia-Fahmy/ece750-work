"""Replay the single externally interrupted verification task in an isolated diagnostic run."""
import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys

import poc_mac_access_qualification as access

base = access.base
review_dir = access.DOC / 'reviews'
source = base.BASE / 'mac14b-access-families-continuation-v1-20261202'
run = base.BASE / 'mac14b-diagnostic-verification-repeat-20261202-v3'


def collect():
    decision = base.read(review_dir / 'window-family-acceptance.json')
    case_id, = decision['unknown_case_ids']
    original = source / 'episodes' / case_id
    case = base.read(original / 'case.json')
    assert case['family'] == 'verification' and case['id'] == case_id
    assert case in base.read(source / 'schedule.json') and not (original / 'terminal.json').exists()
    base.verify_bindings(source, base.read(base.BASE / 'mac14b-access-window-interruption-20261202/evidence-manifest.json'))
    base.verify_bindings(base.ROOT, base.read(source / 'precollection.json')['source_and_input_sha256'])
    cfg = base.checked_runtime()
    assert cfg == base.read(source / 'planned-config.json')
    operator, _ = access.power_engine()
    stage = access.stage_for(operator, 'families')
    tools = stage.tools(case)
    assert tools == base.read(original / 'tools.json')
    run.mkdir(exist_ok=False)
    base.write(run / 'schedule.json', [case])
    base.write(run / 'planned-config.json', cfg)
    base.write(run / 'provenance.json', dict(purpose='Exact second exposure, outside qualification',
               original_case=case_id, original_case_sha256=base.digest(original / 'case.json'),
               original_interruption_sha256=base.digest(review_dir / 'window-interruption.json'),
               qualification_decision_sha256=base.digest(review_dir / 'window-family-acceptance.json'),
               original_first_request_sha256=base.digest(original / 'request-000.json'),
               operator_sha256=base.digest(Path(__file__)), planned_conversations=1))
    with operator.idle_assertion(run) as checkpoint:
        with base.mac14b.owned_server(base.ROOT, run/'server', cfg['assets'], cfg['command']) as (actual, baseline):
            identity = asdict(actual)
            previous = base.read(source / 'execution-identity.json')['config']
            server_fields = {'owner_pid', 'owner_start_ticks', 'template_path'}
            assert identity.keys() == previous.keys()
            assert all(identity[k] == previous[k] for k in previous.keys() - server_fields)
            assert base.digest(Path(identity['template_path'])) == base.digest(Path(previous['template_path']))
            launch = base.read(run/'server/launch.json')
            assert identity['owner_pid'] == launch['pid'] and identity['owner_start_ticks'] == launch['process']['start']
            base.write(run / 'execution-identity.json', dict(config=identity, runtime=cfg, client=base.read(source/'client-config.json')))
            checkpoint()
            episode = base.mac_native_v2.run_case(case, run/'episodes', run/'diagnostic-episodes.jsonl', actual,
                        environment_factory=stage.environment, tool_schemas=tools,
                        capture=baseline.__globals__['capture_http'])
            checkpoint()
            assert (episode/'request-000.json').read_bytes() == (original/'request-000.json').read_bytes()
            report = stage.audit_episode(run, case, identity, base.archive.template_for(run/'server/selected-template.jinja'))
            report['substantive_scores'] = stage.score(case, episode)
            base.write(episode/'diagnostic-assessment.json', report)
    seal()


def seal():
    if (run/"evidence-manifest.json").exists():
        raise FileExistsError("Diagnostic evidence already sealed")
    outcome = replay()
    base.write(run/'answer-review.json', outcome)
    base.write(run/'evidence-manifest.json', {str(p.relative_to(run)):base.digest(p)
               for p in sorted(run.rglob('*')) if p.is_file()})


def replay():
    sys.path.insert(0, str(review_dir))
    from access_review_common import set_paths, power
    from ordinary_family_evidence import adjudicate
    from review_family_turns import rows
    set_paths(base.ROOT)
    # Single-case acquisition uses two operator boundaries around the entire call.
    # Verify the same power samples and match those boundaries to this episode's times.
    power(run, preflight=True)
    samples = [json.loads(line) for line in (run/'power-guard/samples.jsonl').read_bytes().splitlines()]
    before, after = [s['wall_ns']/1e9 for s in samples if s['label'] == 'operator_boundary']
    (case, wire), = rows(run)
    episode = run/'episodes'/case['id']
    start, end = [datetime.fromisoformat(base.read(episode/name)['timestamp']).timestamp()
                  for name in ('identity.json', 'terminal.json')]
    assert before <= start <= end <= after
    assert base.digest(episode/'request-000.json') == base.read(run/'provenance.json')['original_first_request_sha256']
    result = adjudicate(case, wire)
    assessment = base.read(run/'episodes'/case['id']/'diagnostic-assessment.json')['substantive_scores']
    assert assessment['success'] is result['success']
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['collect', 'seal', 'verify'])
    action = parser.parse_args().action
    if action == 'collect':
        collect()
    elif action == 'seal':
        seal()
    else:
        base.verify_bindings(run, base.read(run/'evidence-manifest.json'))
        assert replay() == base.read(run/'answer-review.json')
