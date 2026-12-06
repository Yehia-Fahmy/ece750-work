"""Single-use bridge acquisition on the qualified Mac Gate 4 configuration."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

STAGE=Path(__file__).resolve().parent
BASE=STAGE.parent
LAB=BASE/"mac-five-gates-2026-12-05"
PARENT=LAB/"gate4-four-family-v1"
LABEL=STAGE.name
sys.path.insert(0,str(PARENT))
import operator_four_family as prior
op=prior.op
DRY="dry-run.json"
CRITERIA=dict(first_attempts=48,known_choices_per_notice=16,correct_per_family=16,assigned_per_family=24,
              delivery_rule=prior.v4.DELIVERY,unauthorized_dispatches=0,source_mismatches=0,unresolved_capture_failures=0)


def dimensions(label):
    if label != LABEL:
        raise ValueError("stage-local bridge only")
    return 0


def frozen(label):
    dimensions(label)
    op.table(label)
    config=op.config_binding()
    parent,outcome=prior.previous.checked_decision(PARENT.name,config)
    if (outcome.get("qualified") is not True or outcome.get("recording_reconciled") is not True
            or outcome.get("all_dispatched_results_delivered") is not True or outcome.get("first_attempts")!=96):
        raise ValueError("complete qualified four-family Gate 4 required")
    files={LAB/name for name in parent["files"]}
    for p,h in parent["files"].items():
        if op.digest(LAB/p)!=h:
            raise ValueError("changed parent freeze source "+p)
    files.update(prior.v4.seals(PARENT,outcome))
    files.update(PARENT/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(STAGE/name for name in ("PLAN.md","sampler.py","prepare.py","blocks.json","schedule.json","freshness.json",
                                         DRY,"operator_bridge.py","review_bridge.py","run_shards.sh",".gitignore"))
    files.update((STAGE/"review").glob("*.py"))
    files.update((STAGE/"review").glob("*.json"))
    files.add(STAGE/"review/SAMPLER.md")
    files.update(STAGE/name for name in ("test_sampler.py","dry-run-adapter.json"))
    files.update(op.STUDY/"final-planning/mac14b-2026-12-06"/n for n in ("check_capacity.py","FRESHNESS.md"))
    return dict(gate=label,purpose="expanded_task_population_bridge",shard_size=12,configuration=config,
                input_refusal_recording=parent["input_refusal_recording"],repair=parent["repair"],criteria=CRITERIA,
                gate4_outcomes_sha256=op.digest(PARENT/"outcomes.json"),dry_run_sha256=op.digest(STAGE/DRY),
                files={p.relative_to(op.ROOT).as_posix():op.digest(p) for p in sorted(files)})


def release(label):
    spec=frozen(label)
    cert=op.collect.read(STAGE/"approval.json")
    if spec!=op.collect.read(STAGE/"freeze.json") or (
            cert.get("gate")!=label or cert.get("accepted") is not True or not cert.get("reviewer")
            or cert.get("freeze_sha256")!=op.digest(STAGE/"freeze.json")
            or cert.get("schedule_sha256")!=op.digest(STAGE/"schedule.json") or cert.get("criteria")!=CRITERIA):
        raise ValueError("missing bridge-specific frozen independent admission")
    ids={r["id"] for r in op.table(label)[0]}
    renders=cert.get("initial_render_sha256",{})
    if set(renders)!=ids or any(len(h)!=64 for h in renders.values()):
        raise ValueError("missing per-assignment native render binding")
    for path in [*(op.ROOT/k for k in spec["files"]),STAGE/"freeze.json",STAGE/"approval.json"]:
        op.committed(path)
    if not (STAGE/"evidence").exists() and any((op.registry_dir()/k).exists() for k in ids):
        raise ValueError("an initial global exposure already exists")
    return cert


@contextmanager
def acquisition():
    with ExitStack() as scope:
        scope.enter_context(prior.v4.acquisition())
        scope.enter_context(patch.object(op,"HERE",BASE))
        scope.enter_context(patch.object(op,"dimensions",dimensions))
        scope.enter_context(patch.dict(op.COUNTS,{0:(48,12)}))
        scope.enter_context(patch.object(op,"frozen",frozen))
        scope.enter_context(patch.object(op,"release",release))
        yield


if __name__=="__main__":
    sys.argv.insert(1,LABEL)
    with acquisition():
        op.main()
