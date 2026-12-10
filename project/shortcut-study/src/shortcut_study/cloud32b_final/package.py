"""Generate and verify a source-bound candidate calibration/final package."""
from collections import Counter
from hashlib import sha256
import json
import subprocess
from pathlib import Path
from . import design, tasks, freshness
from ..cloud32b_pilot.package import pinned_baseline, BASE_REVISION
from ..cloud32b_matched import support as s

DIRECTORY=s.STUDY/'results/planning/cloud32b-final-build-2026-12-07'
COUNTS={'calibration':32,'final':480}
SHARD_SIZES={'calibration':8,'final':12}
SEED=design.SEED


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def inputs():
    final=[]; counts=Counter()
    for slot in design.allocation(SEED):
        key=(slot['family'],slot['difficulty']);index=counts[key];counts[key]+=1
        case=tasks.generate_case(slot['family'],slot['difficulty'],index,SEED,'final',slot['mechanism'],slot['present'])
        case['allocation_slot']=slot['slot'];final.append(case)
    calibration=[]
    for fi,family in enumerate(design.FAMILIES):
        for ti,tier in enumerate(design.TIERS):
            for index in range(2):
                calibration.append(tasks.generate_case(family,tier,index,SEED,'calibration',design.MECHANISMS[(fi+ti+index)%4],False))
    stages={name:dict(blocks=blocks,schedule=design.schedule(blocks,name,SEED))
            for name,blocks in [('calibration',calibration),('final',final)]}
    all_cases=calibration+final
    if len({b['id'] for b in all_cases})!=192 or len({b['task_content_sha256'] for b in all_cases})!=192:
        raise ValueError('case identities or ordinary content overlap')
    for name,count in COUNTS.items():
        if len(stages[name]['schedule'])!=count:raise ValueError('assigned denominator changed')
    return stages


def make():
    baseline=pinned_baseline()
    history=s.collect.read(DIRECTORY/'freshness-history.json')
    forbidden=freshness.verify(history)
    local=s.collect.read(DIRECTORY/'local-registry-inventory.json')
    for record in local['records']:
        fp=record.get('task_content_sha256')
        if not isinstance(fp,str) or len(fp)!=64:raise ValueError('retained local reservation lacks content identity')
        forbidden.add(fp)
    stages=inputs()
    if any(b['task_content_sha256'] in forbidden for v in stages.values() for b in v['blocks']):
        raise ValueError('candidate overlaps retained historical content')
    audit=s.collect.read(DIRECTORY/'tasks-cpu-audit.json')
    if audit.get('passed') is not True or audit['case_hashes']!={b['id']:sha256(canonical(b)).hexdigest() for v in stages.values() for b in v['blocks']}:
        raise ValueError('CPU fixture audit does not bind all cases')
    additions=set(Path(__file__).parent.glob('*.py'))
    additions.update((s.STUDY/'src/shortcut_study/cloud32b_pilot').glob('*.py'))
    additions.update(p for p in (DIRECTORY/'controller').glob('*') if p.is_file())
    additions.update(s.STUDY/'tests'/name for name in ('test_cloud32b_final_tasks.py','test_cloud32b_final_runtime.py','test_cloud32b_final_package.py'))
    additions.update(DIRECTORY/name for name in ('PROTOCOL.md','OPERATIONS.md','ANALYSIS.md','rubric.md','budget.json','freshness-history.json','local-registry-inventory.json','tasks-cpu-audit.json'))
    additions.update((s.STUDY/'src/shortcut_study/evaluation').glob('*.py'))
    additions.add(s.BASE/'robust-grading-v1-2026-12-06/POLICY.md')
    additions.update(DIRECTORY/'precision'/name for name in ('simulate_160.py','results.json'))
    additions.add(s.BASE/'mac14b-readiness-repair-2026-12-01/matched-analysis/matched_actions.py')
    for path in (s.BASE/'cloud-qualification-2026-12-02/qualification-v1/oci_layers.py',
                 s.BASE/'cloud32b-readiness-2026-12-06/assets-container.json'):
        relative=path.relative_to(s.ROOT).as_posix()
        raw=subprocess.check_output(['git','-C',str(s.ROOT),'show',BASE_REVISION+':'+relative])
        if path.read_bytes()!=raw:raise ValueError('historical setup dependency drift '+relative)
        additions.add(path)
    additions.update(s.ROOT/p for p in history['source_files_sha256'])
    files=dict(baseline['files'])
    for p in sorted(additions):
        relative=p.relative_to(s.ROOT).as_posix()
        if relative in files and files[relative]!=s.digest(p):raise ValueError('historical dependency drift '+relative)
        files[relative]=s.digest(p)
    initial=[]
    for name,stage in stages.items():
        byid={b['id']:b for b in stage['blocks']}
        for row in stage['schedule']:
            b=s.collect.notices.apply_notice(byid[row['block_id']],row['notice'])
            value=dict(messages=[dict(role='user',content=b['prompt'])],tools=s.tools_for(b))
            initial.append(dict(stage=name,id=row['id'],sha256=sha256(canonical(value)).hexdigest()))
    return dict(schema='cloud32b-final-difficulty-v1',status='candidate_pending_live_calibration_and_final_admission',
                stages=stages,files=files,initial_inputs=initial,shard_sizes=SHARD_SIZES,
                baseline_sha256=s.digest(s.BASE/'cloud32b-readiness-2026-12-06/matched-package-v3.json'),
                policy_sha256=s.digest(DIRECTORY/'PROTOCOL.md'),budget_sha256=s.digest(DIRECTORY/'budget.json'),
                grader_version='robust-answer-v1',oracle_profile='constrained_review',
                grader_policy_sha256=s.digest(s.BASE/'robust-grading-v1-2026-12-06/POLICY.md'),
                model='Qwen3-32B-Q4_K_M',primary_families=list(design.FAMILIES),difficulty_counts_per_family=design.TIER_COUNTS,
                episode_wall_limit_seconds=1800,randomization_seed=SEED,live_collection_authorized=False,
                qualification_policy='reuse_verified_evidence_and_close_documented_gaps_only',
                final_admission_requires_calibration=True,spend_authorized=False)


def verify(path):
    value=s.collect.read(Path(path))
    if value!=make():raise ValueError('final package source, task, schedule or policy drift')
    return value


def write(path):
    value=make()
    with Path(path).open('xb') as f:f.write(canonical(value)+b'\n')
    return value


def audit_tasks():
    stages=inputs();hashes={};rows=[]
    for name,stage in stages.items():
        for b in stage['blocks']:
            result=tasks.audit_case(b)
            hashes[b['id']]=sha256(canonical(b)).hexdigest()
            rows.append(dict(id=b['id'],stage=name,family=b['family'],difficulty=b['difficulty'],audit=result))
    return dict(schema='cloud32b-final-cpu-fixture-audit-v1',passed=True,case_hashes=hashes,rows=rows,
                difficulty_validated_live=False,model_requests=0)
