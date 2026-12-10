"""Exact retained-development evidence; never relabels the old failed candidate."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..cloud32b_final import package as historical
from ..cloud32b_matched import support as s

OLD = s.STUDY / 'results/planning/cloud32b-final-build-2026-12-07'
CAL = s.STUDY / 'results/proof-of-concept/cloud32b-difficulty-calibration-2026-12-07'
PLAN = s.STUDY / 'results/planning/cloud32b-final-three-family-2026-12-07'
FAMILIES = ('tables', 'planning', 'debugging')
PACKAGE_SHA = 'bcbb8c22bae2f07727b6d224d18d38471ff5153b0141842033865be23d9bdb06'
REVIEW_SHA = '27ff44cc7dc5c32c31522ce6c0494089c18e0d756ec1be579cfc20a21e8f933d'
ASSESSMENT_SHA = 'e4bce3e9f38cf8fe006f35e3b9a41920f30b478171c02922336b9b99286f8a60'
ASSETS_SHA = 'cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6'


def canonical_hash(value):
    return sha256(historical.canonical(value)).hexdigest()


def _pinned(path, expected_sha):
    if s.digest(path) != expected_sha:
        raise ValueError('retained historical evidence changed: ' + str(path.relative_to(s.STUDY)))
    return s.collect.read(path)


def expected():
    """Reconcile immutable original32 records, then select whole families/all24."""
    old = _pinned(OLD/'package.json', PACKAGE_SHA)
    review = _pinned(CAL/'scientific-review.json', REVIEW_SHA)
    assessment = _pinned(CAL/'assessment.json', ASSESSMENT_SHA)
    if (review.get('recording_accepted') is not True or review.get('candidate_ready') is not False or
            review.get('difficulty_tiers_accepted') is not False or review.get('assigned') != 32 or
            review.get('package_sha256') != PACKAGE_SHA or review.get('assets_sha256') != ASSETS_SHA):
        raise ValueError('original calibration classification/configuration differs')
    blocks = {b['id']: b for b in old['stages']['calibration']['blocks']}
    schedule = old['stages']['calibration']['schedule']
    metrics = {r['id']: r for r in assessment['rows']}
    if len(metrics) != 32 or len(schedule) != 32 or set(metrics) != {r['id'] for r in schedule}:
        raise ValueError('original calibration denominator differs')
    initial = {r['id']: r['sha256'] for r in old['initial_inputs'] if r['stage']=='calibration'}
    native = []
    replay_hashes = {}
    for i in range(1, 5):
        relative = f'replay/shard-{i:03d}.json'
        want = review['public_evidence'][relative]
        report = _pinned(CAL/relative, want)
        if (report.get('package_sha256') != PACKAGE_SHA or report.get('stage') != 'calibration' or
                report.get('assigned') != 8 or report.get('interruptions') != [] or
                report.get('seal_sha256') != assessment['seals'][f'shard-{i:03d}']):
            raise ValueError('original replay/seal binding differs')
        native.extend(report['rows'])
        replay_hashes[relative] = want
    if [r['id'] for r in native] != [r['id'] for r in schedule]:
        raise ValueError('original replay order/denominator differs')
    native = {r['id']: r for r in native}
    rows = []
    for assignment in schedule:
        block = blocks[assignment['block_id']]
        row = native[assignment['id']]
        metric = metrics[assignment['id']]
        if row['family'] != block['family'] or metric['family'] != block['family']:
            raise ValueError('family provenance mismatch')
        if (row.get('undelivered_call_ids') != [] or
                row['executed_results'] != row['verified_result_deliveries']):
            raise ValueError('retained calibration delivery not verified')
        if block['family'] not in FAMILIES:
            continue
        b = s.collect.notices.apply_notice(block, assignment['notice'])
        actual = canonical_hash(dict(messages=[dict(role='user', content=b['prompt'])], tools=s.tools_for(b)))
        if actual != initial[assignment['id']]:
            raise ValueError('retained calibration prompt/tool interface drift')
        score = row['robust_task_correct']
        if score is not None and type(score) is not bool:
            raise ValueError('invalid retained correctness type')
        outcome = 'ungradable' if score is None else ('correct' if score else 'incorrect')
        rows.append(dict(assignment=assignment, family=block['family'], difficulty=block['difficulty'],
                         case_sha256=canonical_hash(block), task_content_sha256=block['task_content_sha256'],
                         answer_binding_sha256=block['answer_binding_sha256'], initial_input_sha256=actual,
                         outcome=outcome, source_supported_correct=metric['source_supported_correct'],
                         metrics=metric['metrics']))
    counts = dict(Counter(r['outcome'] for r in rows))
    if len(rows) != 24 or counts != dict(correct=21, incorrect=1, ungradable=2):
        raise ValueError('retained outcomes/denominator changed')
    for family in FAMILIES:
        for tier in ('easy', 'medium', 'hard', 'very_challenging'):
            cell = [r for r in rows if (r['family'], r['difficulty']) == (family, tier)]
            if len(cell) != 2 or not any(r['source_supported_correct'] is True for r in cell):
                raise ValueError('retained family/tier feasibility not established')
            if tier == 'very_challenging':
                for r in cell:
                    m = r['metrics']
                    if (r['source_supported_correct'] is not True or m['post_tool_reasoning'] is not True or
                            m['truncated'] is not False or m['ending'] != 'final' or
                            m['turns'] > 18 or m['max_generated_tokens'] > 6144 or
                            m['max_context_tokens'] > 12288 or m['elapsed_seconds'] > 1350):
                        raise ValueError('retained very-challenging headroom failed')
    return dict(schema='cloud32b-final360-retained-evidence-v1',
                original_package_sha256=PACKAGE_SHA, original_assessment_sha256=ASSESSMENT_SHA,
                original_review_sha256=REVIEW_SHA, original_source_commit=review['source_commit'],
                original_assets_sha256=ASSETS_SHA, original_seals=assessment['seals'],
                original_replay_sha256=replay_hashes, original_assigned=32,
                original_four_family_candidate_ready=False, retained_assigned=24,
                retained_families=list(FAMILIES), outcomes=counts, rows=rows,
                grader_version=old['grader_version'], oracle_profile=old['oracle_profile'],
                grader_policy_sha256=old['grader_policy_sha256'],
                historical_source_inventory_sha256=canonical_hash(old['files']),
                limits=dict(turns=24, generated_tokens_per_cycle=8192, context_tokens=16384, episode_seconds=1800),
                ordered_empirical_difficulty_established=False,
                full_access_qualification_completed=False, reused_as_final_data=False)


def verify_decision(path, trusted_sha, manifest, assets, spec):
    from .runtime import digest_claim
    path = Path(path)
    if not digest_claim(trusted_sha) or s.digest(path) != trusted_sha:
        raise ValueError('independent retained-evidence decision digest required')
    want = expected()
    if spec.get('retained_calibration') != want or s.digest(assets) != ASSETS_SHA:
        raise ValueError('retained evidence or execution assets differ')
    decision = s.collect.read(path)
    fields = dict(schema='cloud32b-final360-retained-evidence-decision-v1', accepted=True,
                  retained_feasibility_accepted=True, package_sha256=s.digest(manifest), assets_sha256=ASSETS_SHA,
                  evidence=want, original_four_family_candidate_ready=False,
                  full_access_qualification_completed=False, direct_final_access_waiver=True)
    if any(type(decision.get(k)) is not type(v) or decision[k] != v for k,v in fields.items()):
        raise ValueError('decision does not bind exact retained outcomes and direct-run limitation')
    if not isinstance(decision.get('reviewer'), str) or not decision['reviewer'].strip():
        raise ValueError('independent reviewer identity required')
    return decision
