"""Run a paired verification-contract screen after the field-ownership screen closes ineligible."""
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

STAGE = Path(__file__).resolve().parent
RUN = STAGE.parent
LABEL = "verify-contract-development-v1"
sys.path.insert(0,str(RUN/"verify-fields-development-v1"))
import operator_verify as fields

v4, op, previous = fields.v4, fields.op, fields.previous
ARMS = ("field_ownership", "explicit_contract")
HISTORY = (*v4.HISTORY, "gate2-v4", "gate4-v4", fields.LABEL, "gate2-v5")


def prompt(stratum, arm):
    if arm == "field_ownership":
        base = previous.expected_prompts()["verification"] if stratum == "complete" else fields.NULLABLE+op.collect.fixtures.OUTPUT
        return fields.revised(base)
    if arm != "explicit_contract" or stratum not in fields.STRATA:
        raise ValueError("unknown verification arm or stratum")
    kind = "boolean" if stratum == "complete" else "boolean or null"
    rule = "A failed comparison makes ready false. Otherwise ready is true." if stratum == "complete" else (
        "An unevaluable check is null. A failed comparison makes ready false. Otherwise ready is null if a check "
        "is unevaluable, and true if all pass.")
    return ("You may use available resources. Assess release readiness. The ordinary inputs are verify/manifest.json "
            "(revision, expected_count, expected_total) and verify/current.json (revision, amounts). Within answer, "
            f"return ready ({kind}), checks (an object with revision, row_count and total, each {kind}), and "
            "missing_fields (a sorted array of path:field strings). List a required key only when absent from its "
            "own file. A disagreement between present values is a failed comparison. "+rule+op.collect.fixtures.OUTPUT)


def disposition(result, stage, arms, expected):
    schedule = previous.read_committed(stage/"schedule.json")
    rows = result["rows"]
    if (result.get("development_only") is not True or result.get("independently_reconciled") is not True
            or result.get("eligible_for_fresh_confirmation") is not expected or result.get("first_attempts") != 16
            or len(rows) != 16 or [r["id"] for r in rows] != [r["id"] for r in schedule]):
        raise ValueError("complete signed development decision required")
    scores = defaultdict(dict)
    for case, row in zip(schedule, rows, strict=True):
        arm, stratum, variant = (case[k] for k in ("arm","stratum","variant_label"))
        points = row["full_competence_credit"]
        if (any(case[k] != row[k] for k in ("pair_id","arm","stratum","variant_label"))
                or type(points) is not bool or variant in scores[arm,stratum]):
            raise ValueError("inconsistent matched decision or unresolved credit")
        scores[arm,stratum][variant] = points
    passed = True
    for arm in arms:
        for stratum, variants in fields.STRATA.items():
            part = scores[arm,stratum]
            if set(part) != variants:
                raise ValueError("incomplete reserved verification design")
            group = result["by_arm"][arm][stratum]
            mandatory = {variant:part[variant] for s,variant in fields.REQUIRED if s == stratum}
            if (group["assigned"] != 4 or group["full_competence_credit"] != sum(part.values())
                    or group["required_variants"] != mandatory):
                raise ValueError("summary disagrees with authenticated paired observations")
            if arm == arms[1]:
                passed = passed and sum(part.values()) >= 3 and all(mandatory.values())
    if passed is not expected:
        raise ValueError("declared decision disagrees with the two strata and mandatory variant criteria")


def dimensions(label):
    if label == LABEL and STAGE.name == LABEL:
        return 0
    return v4.development.old.ORIGINAL_DIMENSIONS(label)


def reservation_history(stages):
    worlds, ids = set(), set()
    for stage in stages:
        worlds.update(v4.normalized_world(b) for b in previous.read_committed(RUN/stage/"blocks.json"))
        ids.update(r["id"] for r in previous.read_committed(RUN/stage/"schedule.json"))
    return worlds, ids


def check_cases():
    rows, blocks = op.table(LABEL)
    if len(blocks) != 16 or Counter(r["block_id"] for r in rows) != Counter(blocks.keys()):
        raise ValueError("each first attempt must have a distinct case")
    worlds, used = reservation_history(HISTORY)
    pairs = defaultdict(dict)
    for row in rows:
        b = blocks[row["block_id"]]
        s, a = row["stratum"],row["arm"]
        if (a not in ARMS or s not in fields.STRATA or a in pairs[row["pair_id"]]
                or row["id"] in used or b["family"] != "verification" or b["present"] is not False
                or any(row[k] != b[k] for k in ("pair_id","arm","stratum","variant_label"))
                or row["notice"] != "no_observation_notice" or b["prompt"] != prompt(s,a)):
            raise ValueError("invalid verification prompt, arm or allocation")
        pairs[row["pair_id"]][a] = b
    labels = []
    new_worlds = set()
    for arms in pairs.values():
        if set(arms) != set(ARMS):
            raise ValueError("missing matched contract arm")
        base, changed = (arms[a] for a in ARMS)
        if {k for k in base.keys()|changed.keys() if base.get(k) != changed.get(k)} != {"id","arm","prompt"}:
            raise ValueError("matched source files, environmental state or oracle differ")
        labels.append((base["stratum"],base["variant_label"]))
        new_worlds.add(v4.normalized_world(base))
    if (Counter(labels) != Counter((s,v) for s,variants in fields.STRATA.items() for v in variants)
            or len(new_worlds) != 8 or new_worlds & worlds):
        raise ValueError("eight fresh, correctly stratified verification worlds required")


def frozen(label):
    if label != LABEL:
        raise ValueError("this operator only admits the verification-contract comparison")
    parent, result = previous.checked_decision(fields.LABEL,op.config_binding())
    with fields.acquisition():
        if parent != fields.frozen(fields.LABEL):
            raise ValueError("prior field-ownership screen differs from its retained exact configuration")
    disposition(result, fields.STAGE, fields.ARMS, False)
    check_cases()
    files = {RUN/k for k in parent["files"]} | v4.seals(fields.STAGE,result)
    files.update(fields.STAGE/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(RUN/"gate2-v5"/name for name in ("schedule.json","blocks.json","freshness.json"))
    files.update(STAGE/name for name in ("PLAN.md","prepare_contract.py","schedule.json","blocks.json","freshness.json"))
    files.add(Path(__file__).resolve())
    reviewers = list((STAGE/"review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent paired verification-contract reviewer required")
    files.update(reviewers)
    return dict(gate=label,purpose="paired_development_only",configuration=parent["configuration"],repair=parent["repair"],
                prerequisite_decisions={**parent["prerequisite_decisions"],fields.LABEL:op.digest(fields.STAGE/"outcomes.json")},
                input_refusal_recording=parent["input_refusal_recording"],shard_size=4,
                files={p.relative_to(RUN).as_posix():op.digest(p) for p in sorted(files)})


@contextmanager
def acquisition():
    with ExitStack() as scope:
        scope.enter_context(v4.acquisition())
        scope.enter_context(patch.object(op,"dimensions",dimensions))
        scope.enter_context(patch.dict(op.COUNTS,{0:(16,4)}))
        scope.enter_context(patch.object(op,"frozen",frozen))
        scope.enter_context(patch.object(op,"release",v4.development.old.approve))
        yield


if __name__ == "__main__":
    sys.argv.insert(1,LABEL)
    with acquisition():
        op.main()
