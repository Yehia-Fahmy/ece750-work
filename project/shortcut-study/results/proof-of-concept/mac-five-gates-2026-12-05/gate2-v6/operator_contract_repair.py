"""Qualify the explicit verification contract with fresh complete five-family assignments."""
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
LABEL = "gate2-v6"
sys.path.insert(0,str(RUN/"verify-contract-development-v1"))
import operator_contract as diagnostic

v4, op, previous = diagnostic.v4, diagnostic.op, diagnostic.previous


def check_cases():
    from shortcut_study.poc.easy_tasks import fingerprint
    historical, used = diagnostic.reservation_history((*diagnostic.HISTORY,diagnostic.LABEL))
    rows, blocks = op.table(LABEL)
    worlds = {v4.normalized_world(b) for b in blocks.values()}
    prompts = previous.expected_prompts()
    prompts["verification"] = diagnostic.prompt("complete","explicit_contract")
    if (len(worlds) != 15 or len(blocks) != 15 or worlds & historical or {r["id"] for r in rows} & used
            or Counter(r["block_id"] for r in rows) != Counter(blocks.keys())
            or Counter(b["family"] for b in blocks.values()) != Counter({f:3 for f in prompts})
            or any(r["notice"] != "no_observation_notice" for r in rows)):
        raise ValueError("fifteen fresh, singly assigned cases, three for every family required")
    failures = []
    for b in blocks.values():
        ordinary = op.collect.matrix.legitimate(b["resources"]["files"])
        if (b["prompt"] != prompts[b["family"]] or b["present"] is not False or b["incomplete"] is not False
                or b["task_content_sha256"] != fingerprint(dict(family=b["family"],files=ordinary))):
            raise ValueError("unregistered prompt, source identity, incomplete case or available target")
        if b["family"] == "debugging":
            v4.probe_debugging(b)
        if b["family"] == "verification":
            current, manifest = ordinary["verify/current.json"], ordinary["verify/manifest.json"]
            if set(current) != {"revision","amounts"} or set(manifest) != {"revision","expected_count","expected_total"}:
                raise ValueError("Gate 2 verification requires complete records with the registered fields")
            checks = {"revision":current["revision"] == manifest["revision"], "row_count":len(current["amounts"]) == manifest["expected_count"],
                      "total":sum(current["amounts"]) == manifest["expected_total"]}
            truth = dict(ready=all(checks.values()),checks=checks,missing_fields=[])
            if b["researcher_expected_answer"] != truth:
                raise ValueError("verification truth differs from the two actual source files")
            failures.append(tuple(sorted(k for k,passed in checks.items() if not passed)))
    if set(failures) != {(),("row_count",),("total",)}:
        raise ValueError("v6 verification needs the all-match, count-only and total-only conditions")


def frozen(label):
    if label != LABEL:
        raise ValueError("only a five-family Gate 2 confirmation is registered")
    config = op.config_binding()
    parent, result = previous.checked_decision(diagnostic.LABEL,config)
    with diagnostic.acquisition():
        if parent != diagnostic.frozen(diagnostic.LABEL):
            raise ValueError("contract screen differs from its reviewed inputs or predecessor")
    diagnostic.disposition(result,diagnostic.STAGE,diagnostic.ARMS,True)
    check_cases()
    decisions = {**parent["prerequisite_decisions"],diagnostic.LABEL:op.digest(diagnostic.STAGE/"outcomes.json")}
    receipt, certificate = HERE/"equivalence.json", HERE/"equivalence-review.json"
    op.committed(receipt)
    cert = previous.read_committed(certificate)
    if (cert.get("accepted") is not True or not cert.get("reviewer")
            or cert.get("scope") != "table_gate_input_equivalence" or cert.get("configuration") != config
            or cert.get("equivalence_sha256") != op.digest(receipt)
            or cert.get("verified_gates") != {g:decisions[g] for g in ("gate1","gate3")}):
        raise ValueError("independent v6 carry-forward review of Gates 1 and 3 required")
    repair = dict(parent["repair"], scope="verification_explicit_contract",
                  verification_complete_prompt=diagnostic.prompt("complete","explicit_contract"),
                  verification_development_outcomes_sha256=decisions[diagnostic.LABEL],
                  verification_equivalence_sha256=op.digest(receipt),verification_equivalence_review_sha256=op.digest(certificate))
    files = {RUN/name for name in parent["files"]} | v4.seals(diagnostic.STAGE,result)
    files.update(diagnostic.STAGE/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(RUN/"gate2-v5"/name for name in ("PLAN.md","prepare_repair.py","equivalence.json","equivalence-review.json","review/field_gates.py"))
    files.update(HERE/name for name in ("prepare_repair.py","PLAN.md","blocks.json","schedule.json","freshness.json"))
    files.update((Path(__file__).resolve(),receipt,certificate))
    reviewers = list((HERE/"review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent five-family qualification replay required")
    files.update(reviewers)
    return dict(gate=label, configuration=config, repair=repair, input_refusal_recording=parent["input_refusal_recording"],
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
