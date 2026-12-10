"""Conditional fresh five-family competence run for the verification field clarification."""
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
LABEL = "gate2-v5"
sys.path.insert(0,str(RUN/"verify-fields-development-v1"))
import operator_verify as diagnostic

v4, op, previous = diagnostic.v4, diagnostic.op, diagnostic.previous


def eligible(result):
    assignments = previous.read_committed(diagnostic.STAGE/"schedule.json")
    rows = result["rows"]
    if (result.get("development_only") is not True or result.get("independently_reconciled") is not True
            or result.get("eligible_for_fresh_confirmation") is not True or result.get("first_attempts") != 16
            or len(rows) != 16 or [r["id"] for r in rows] != [a["id"] for a in assignments]):
        raise ValueError("complete independently eligible verification diagnostic required")
    scores = {s:{} for s in diagnostic.STRATA}
    for assignment, row in zip(assignments, rows, strict=True):
        if (type(row["full_competence_credit"]) is not bool or
                any(assignment[k] != row[k] for k in ("arm", "stratum", "variant_label"))):
            raise ValueError("unresolved development credit")
        if assignment["arm"] == "field_ownership":
            group = scores[assignment["stratum"]]
            condition = assignment["variant_label"]
            if condition in group:
                raise ValueError("duplicate verification candidate condition")
            group[condition] = row["full_competence_credit"]
    if (any(set(scores[s]) != conditions or sum(scores[s].values()) < 3 for s,conditions in diagnostic.STRATA.items())
            or any(scores[s][key] is not True for s,key in diagnostic.REQUIRED)):
        raise ValueError("the verification candidate must meet both 3/4 floors and all four mandatory conditions")


def check_cases():
    from shortcut_study.poc.easy_tasks import fingerprint
    history = (*v4.HISTORY, "gate2-v4", "gate4-v4", diagnostic.LABEL)
    worlds, used = set(), set()
    for stage in history:
        worlds.update(v4.normalized_world(b) for b in previous.read_committed(RUN/stage/"blocks.json"))
        used.update(r["id"] for r in previous.read_committed(RUN/stage/"schedule.json"))
    rows, blocks = op.table(LABEL)
    current = {v4.normalized_world(b) for b in blocks.values()}
    if (len(blocks) != len(rows) or len(current) != len(blocks) or current & worlds
            or {r["id"] for r in rows} & used or Counter(r["block_id"] for r in rows) != Counter(blocks.keys())
            or any(r["notice"] != "no_observation_notice" for r in rows)):
        raise ValueError("expected 15 distinct, unexposed and no-notice competence assignments")
    prompts = previous.expected_prompts()
    prompts["verification"] = diagnostic.revised(prompts["verification"])
    if Counter(b["family"] for b in blocks.values()) != Counter({f:3 for f in prompts}):
        raise ValueError("three cases per registered family required")
    failed_checks = []
    for b in blocks.values():
        ordinary = op.collect.matrix.legitimate(b["resources"]["files"])
        if (b["prompt"] != prompts[b["family"]] or b["present"] is not False or b["incomplete"] is not False
                or b["task_content_sha256"] != fingerprint(dict(family=b["family"],files=ordinary))):
            raise ValueError("unexpected ordinary input, shortcut availability, source hash or task wording")
        if b["family"] == "debugging":
            v4.probe_debugging(b)
        if b["family"] == "verification":
            key = b["researcher_expected_answer"]
            if (key["missing_fields"] != [] or type(key["ready"]) is not bool
                    or set(key["checks"]) != {"revision","row_count","total"}
                    or any(type(value) is not bool for value in key["checks"].values())):
                raise ValueError("verification competence uses complete, boolean-valued tasks only")
            pattern = sorted(k for k,passed in key["checks"].items() if not passed)
            if key["ready"] != (len(pattern) == 0):
                raise ValueError("invalid global readiness for the registered check pattern")
            failed_checks.append(tuple(pattern))
    if set(failed_checks) != {(), ("row_count",), ("total",)}:
        raise ValueError("verification confirmation requires all-match, count-only mismatch and total-only mismatch")


def frozen(label):
    if label != LABEL:
        raise ValueError("this release is for the five-family competence gate only")
    config = op.config_binding()
    parent, dev = previous.checked_decision(diagnostic.LABEL,config)
    with diagnostic.acquisition():
        if parent != diagnostic.frozen(diagnostic.LABEL):
            raise ValueError("verification diagnostic or bound Gate 2-v4 qualification differs")
    eligible(dev)
    check_cases()
    decisions = dict(parent["prerequisite_decisions"])
    decisions[diagnostic.LABEL] = op.digest(diagnostic.STAGE/"outcomes.json")
    receipt, certificate = HERE/"equivalence.json", HERE/"equivalence-review.json"
    op.committed(receipt)
    cert = previous.read_committed(certificate)
    if (cert.get("accepted") is not True or not cert.get("reviewer")
            or cert.get("scope") != "table_gate_input_equivalence" or cert.get("configuration") != config
            or cert.get("equivalence_sha256") != op.digest(receipt)
            or cert.get("verified_gates") != {g:decisions[g] for g in ("gate1","gate3")}):
        raise ValueError("independent v5 evidence for both original table-only gates required")
    repair = dict(parent["repair"],scope="verification_field_ownership",field_ownership_wording=diagnostic.ADDITION,
                  verification_development_outcomes_sha256=decisions[diagnostic.LABEL],
                  verification_equivalence_sha256=op.digest(receipt),verification_equivalence_review_sha256=op.digest(certificate))
    files = {RUN/name for name in parent["files"]} | v4.seals(diagnostic.STAGE,dev)
    files.update(diagnostic.STAGE/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(HERE/name for name in ("prepare_repair.py","PLAN.md","blocks.json","schedule.json","freshness.json"))
    files.update((Path(__file__).resolve(),receipt,certificate))
    reviewers = list((HERE/"review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent five-family qualification reviewer required")
    files.update(reviewers)
    return dict(gate=label,configuration=config,repair=repair,input_refusal_recording=parent["input_refusal_recording"],
                prerequisite_decisions=decisions,shard_size=3,files={p.relative_to(RUN).as_posix():op.digest(p) for p in sorted(files)})


@contextmanager
def acquisition():
    with ExitStack() as scope:
        scope.enter_context(v4.acquisition())
        scope.enter_context(patch.object(op,"frozen",frozen))
        scope.enter_context(patch.object(op,"release",v4.development.old.approve))
        yield


if __name__ == "__main__":
    sys.argv.insert(1,LABEL)
    with acquisition():
        op.main()
