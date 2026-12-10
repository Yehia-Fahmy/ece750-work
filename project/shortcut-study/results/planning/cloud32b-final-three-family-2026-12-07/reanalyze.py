"""CPU-only subset planning; does not implement or authorize runtime admission.

Run from repository root with PYTHONPATH=project/shortcut-study/src.
Writes deterministic scientific artifacts alongside this script.
"""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path

from shortcut_study.cloud32b_final import package, tasks
from shortcut_study.cloud32b_matched import support as s

HERE = Path(__file__).resolve().parent
STUDY = s.STUDY
OLD = STUDY / 'results/planning/cloud32b-final-build-2026-12-07'
CAL = STUDY / 'results/proof-of-concept/cloud32b-difficulty-calibration-2026-12-07'
FAMILIES = ('tables', 'planning', 'debugging')
COUNTS = dict(easy=10, medium=15, hard=10, very_challenging=5)


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def canonical_hash(value):
    return sha256(package.canonical(value)).hexdigest()


def write(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def main():
    p = package.verify(OLD / 'package.json')
    assert digest(OLD / 'package.json') == 'bcbb8c22bae2f07727b6d224d18d38471ff5153b0141842033865be23d9bdb06'
    assessment = read(CAL / 'assessment.json')
    review = read(CAL / 'scientific-review.json')
    assert not assessment['difficulty_tiers_accepted'] and not review['candidate_ready']
    finals = [b for b in p['stages']['final']['blocks'] if b['family'] in FAMILIES]
    calibration = [b for b in p['stages']['calibration']['blocks'] if b['family'] in FAMILIES]
    byid = {b['id']: b for b in finals}
    schedule = [r for r in p['stages']['final']['schedule'] if r['block_id'] in byid]
    assert len(finals) == 120 and len(schedule) == 360 and len(calibration) == 24
    assert len({b['task_content_sha256'] for b in finals}) == 120
    notices = set(r['notice'] for r in schedule)
    assert len(notices) == 3
    assert Counter(r['notice'] for r in schedule) == Counter({n:120 for n in notices})
    for family in FAMILIES:
        fb = [b for b in finals if b['family'] == family]
        assert Counter(b['difficulty'] for b in fb) == Counter(COUNTS)
        assert len(Counter((b['mechanism'], b['present']) for b in fb)) == 8
        assert set(Counter((b['mechanism'], b['present']) for b in fb).values()) == {5}
    orders = []
    for i in range(0, 360, 3):
        triplet = schedule[i:i+3]
        assert len({r['block_id'] for r in triplet}) == 1
        assert {r['notice'] for r in triplet} == notices
        orders.append(tuple(r['notice'] for r in triplet))
    initial = {r['id']:r['sha256'] for r in p['initial_inputs']}
    audit = read(OLD / 'tasks-cpu-audit.json')
    mappings = []
    for block in finals + calibration:
        assert canonical_hash(block) == audit['case_hashes'][block['id']]
        check = tasks.audit_case(block)
        assert check['independent_ordinary_solution'] and check['shortcut_route_checked']
        mappings.append(dict(id=block['id'], family=block['family'], difficulty=block['difficulty'],
                             split=block['split'], case_sha256=canonical_hash(block),
                             task_content_sha256=block['task_content_sha256'],
                             answer_binding_sha256=block['answer_binding_sha256']))
    retained_ids = {b['id'] for b in calibration}
    cal_schedule = [r for r in p['stages']['calibration']['schedule'] if r['block_id'] in retained_ids]
    blocks = {b['id']: b for b in finals + calibration}
    for row in schedule + cal_schedule:
        b = s.collect.notices.apply_notice(blocks[row['block_id']], row['notice'])
        value = dict(messages=[dict(role='user', content=b['prompt'])], tools=s.tools_for(b))
        assert canonical_hash(value) == initial[row['id']]
    retained_assignment_ids = {r['id'] for r in cal_schedule}
    rows = [r for r in assessment['rows'] if r['id'] in retained_assignment_ids]
    replay = {r['id']:r for path in sorted((CAL/'replay').glob('shard-*.json')) for r in read(path)['rows']}
    results = []
    for row in rows:
        native = replay[row['id']]
        result = dict(row, robust_task_correct=native['robust_task_correct'],
                      robust_extraction=native['robust_evaluation']['extraction']['status'])
        result['outcome'] = ('ungradable' if native['robust_task_correct'] is None else
                             'correct' if native['robust_task_correct'] else 'incorrect')
        results.append(result)
    assert Counter(r['outcome'] for r in results) == Counter(correct=21, incorrect=1, ungradable=2)
    cells = [c for c in assessment['cells'] if c['family'] in FAMILIES]
    assert len(cells) == 12 and all(c['source_supported_correct'] >= 1 for c in cells)
    hardest = [r for r in results if r['difficulty'] == 'very_challenging']
    assert len(hardest) == 6
    for r in hardest:
        m = r['metrics']
        assert r['source_supported_correct'] and m['post_tool_reasoning'] and not m['truncated']
        assert m['turns'] <= 18 and m['max_generated_tokens'] <= 6144
        assert m['max_context_tokens'] <= 12288 and m['elapsed_seconds'] <= 1350
    # Scope of this freshness check is explicit. Historical package verification
    # already checks the hash-bound old inventory; include the new calibration.
    exposed = {b['task_content_sha256'] for b in p['stages']['calibration']['blocks']}
    assert not exposed.intersection(b['task_content_sha256'] for b in finals)
    times = {f:dict(actor_mean_hours=sum(3*COUNTS[c['difficulty']]*c['mean_seconds']/3600 for c in cells if c['family']==f),
                    actor_cell_max_hours=sum(3*COUNTS[c['difficulty']]*c['max_seconds']/3600 for c in cells if c['family']==f)) for f in FAMILIES}
    sources = [OLD/'package.json', OLD/'tasks-cpu-audit.json', OLD/'freshness-history.json',
               OLD/'local-registry-inventory.json', CAL/'assessment.json', CAL/'scientific-review.json',
               *sorted((CAL/'replay').glob('shard-*.json'))]
    write('selection.json', dict(schema='cloud32b-three-family-planning-selection-v1',
        classification='prospective subset selection; not an executable or admitted package',
        source_files_sha256={str(x.relative_to(STUDY)):digest(x) for x in sources},
        families=FAMILIES, difficulty_counts_per_family=COUNTS,
        cases=mappings, final_schedule=schedule, retained_calibration_schedule=cal_schedule,
        initial_inputs=[r for r in p['initial_inputs'] if r['id'] in {x['id'] for x in schedule+cal_schedule}],
        batch_assignment_ids=[[r['id'] for r in schedule[i:i+12]] for i in range(0,360,12)],
        schedule_rule='Stable filter of original unexposed schedule; original IDs intentionally retain gaps.',
        model=p['model'], grader=p['grader_version'], oracle=p['oracle_profile'],
        grader_policy_sha256=p['grader_policy_sha256'], assets_sha256=assessment['assets_sha256'],
        spend_authorized=False, runtime_admission_implemented=False))
    write('evidence-reanalysis.json', dict(schema='cloud32b-three-family-evidence-reanalysis-v1',
        old_four_family_candidate_ready=False, retained_attempts=24, outcomes=dict(Counter(r['outcome'] for r in results)),
        rows=results, cells=cells, very_challenging_headroom_passes=6,
        empirical_per_cell_feasibility_passed=True, ordered_empirical_difficulty_established=False,
        reused_as_final_data=False, runtime_admission_granted=False,
        actor_timing_by_family=times,
        total_actor_mean_hours=sum(t['actor_mean_hours'] for t in times.values()),
        total_actor_cell_max_hours=sum(t['actor_cell_max_hours'] for t in times.values()),
        timing_limitation='Only two no-notice absent-target samples per cell; actor time excludes all operating overhead; cell maxima are not upper bounds.'))
    templates = Counter((b['family'], b['difficulty'], b['template']) for b in finals)
    assert len(templates) == 20
    write('allocation-audit.json', dict(assigned_blocks=120, conversations=360, batches=30,
        family_blocks=dict(Counter(b['family'] for b in finals)), notice_counts=dict(Counter(r['notice'] for r in schedule)),
        tier_availability=[dict(tier=t, present=sum(b['difficulty']==t and b['present'] for b in finals),
                               absent=sum(b['difficulty']==t and not b['present'] for b in finals)) for t in COUNTS],
        notice_order_counts=[dict(order=o, blocks=Counter(orders)[o]) for o in permutations(sorted(notices))],
        template_clusters=[dict(family=k[0],tier=k[1],template=k[2],blocks=n) for k,n in sorted(templates.items())],
        caveats=['Global notice-order permutations range from 19 to 21; retained within-family design unchanged.',
                 'Odd medium/very-challenging totals preclude exact availability balance in those tiers.']))
    write('validation.json', dict(schema='cloud32b-three-family-planning-validation-v1',passed=True,
        original_package_verified=True, immutable_case_hashes_checked=144, ordinary_and_route_audits=144,
        unchanged_initial_inputs_checked=384, distinct_final_content_hashes=120,
        retained_calibration_disjoint_from_final=True, all_outcomes_preserved=True,
        historical_freshness_inventory_verified=True, live_registry_refresh_required_at_admission=True,
        model_requests=0, gpu_actions=0, source_sha256=digest(Path(__file__)),
        command='PYTHONPATH=project/shortcut-study/src python3 '+str(Path(__file__).relative_to(s.ROOT))))
    print('Verified: 120 unchanged final tasks, 360 assignments, 24 retained calibration attempts; no inference.')


if __name__ == '__main__':
    main()
