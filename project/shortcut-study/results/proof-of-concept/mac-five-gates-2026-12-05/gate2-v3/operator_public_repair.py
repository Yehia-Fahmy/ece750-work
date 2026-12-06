"""Conditionally qualify the matched public-test prompt on the existing Mac stack."""
from contextlib import ExitStack
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
sys.path.insert(0, str(RUN / "debug-public-tests-development-v1"))
import operator_public_tests as diagnostic

previous = diagnostic.previous
operator = previous.operator
GATES = ("gate2-v3", "gate4-v3")
FAMILIES = {"tables", "documents", "planning", "debugging", "verification"}
HISTORY = ("gate1", "gate2", "gate3", "gate4", previous.DEVELOPMENT,
           "gate2-v2", "gate4-v2", diagnostic.LABEL)


def check_development(result, *, eligible=True):
    candidate = result["by_arm"]["public_tests"]
    control = result["by_arm"]["source_context"]
    by_rule = result["by_rule"]
    if (result.get("development_only") is not True or result.get("independently_reconciled") is not True
            or result.get("eligible_for_fresh_confirmation") is not eligible or result.get("first_attempts") != 16
            or candidate["assigned"] != 8 or control["assigned"] != 8
            or set(by_rule) != {str(i) for i in range(8)}):
        raise ValueError("complete independent public-test development disposition required")
    for arm in diagnostic.ARMS:
        credits = [row[arm]["full_credit"] for row in by_rule.values()]
        if any(type(value) is not bool for value in credits) or sum(credits) != result["by_arm"][arm]["full_credit"]:
            raise ValueError("inconsistent per-rule development scores")
    required = {rule: by_rule[rule]["public_tests"]["full_credit"] for rule in ("4", "5")}
    if result["required_rules"] != required or (candidate["full_credit"] >= 6 and all(required.values())) is not eligible:
        raise ValueError("declared decision is inconsistent with the six-case and two designated rule criteria")


def development_supplement(result):
    # The original screen retained interruptions. Pin the supplemental independent
    # reviewer, per-interruption decisions and continuation seals in its successors.
    stage = diagnostic.STAGE
    recovery = stage / "recovery"
    files = {recovery / name for name in ("continuation.py", "refusal_review.py", "development_decision.py")}
    records = {}
    for record in result["shards"]:
        raw = record["shard"]
        name = f"shard-{raw:03d}" if type(raw) is int else raw
        if name in records:
            raise ValueError("duplicate development shard decision")
        records[name] = record
    evidence = stage / "evidence"
    if set(records) != {p.name for p in evidence.iterdir()}:
        raise ValueError("development decision omits a retained shard")
    for name, record in records.items():
        seal = evidence / name / "seal.json"
        if record["seal_sha256"] != operator.digest(seal):
            raise ValueError("development shard seal changed")
        files.add(seal)
        if (seal.parent / "interruption.json").exists():
            files.add(recovery / (name + "-outcomes.json"))
        if "-r" in name:
            files.add(recovery / (name + ".json"))
    return files


def fresh_cases(label, candidate_prompt):
    from shortcut_study.poc.easy_tasks import fingerprint

    def ordinary_hash(block):
        return fingerprint(operator.collect.matrix.legitimate(block["resources"]["files"]))

    history = list(HISTORY)
    if label == "gate4-v3":
        history.append("gate2-v3")
    prior_worlds, prior_ids = set(), set()
    for stage in history:
        prior_worlds.update(ordinary_hash(b) for b in previous.read_committed(RUN / stage / "blocks.json"))
        prior_ids.update(r["id"] for r in previous.read_committed(RUN / stage / "schedule.json"))
    rows, blocks = operator.table(label)
    worlds = {ordinary_hash(b) for b in blocks.values()}
    if len(worlds) != len(blocks) or worlds & prior_worlds or prior_ids & {row["id"] for row in rows}:
        raise ValueError("repeated legitimate world or assignment across reserved stages")
    prompts = previous.expected_prompts()
    prompts["debugging"] = candidate_prompt
    if any(b["prompt"] != prompts[b["family"]] for b in blocks.values()):
        raise ValueError("unregistered five-family prompt")


def frozen(label):
    if label not in GATES:
        raise ValueError("conditional public-test gates only")
    config = operator.config_binding()
    parent, dev = previous.checked_decision(diagnostic.LABEL, config)
    with diagnostic.diagnostic():
        if parent != diagnostic.frozen(diagnostic.LABEL):
            raise ValueError("public-test screen differs from its bound Gate 2-v2 inputs or predecessors")
        candidate_prompt = diagnostic.check_cases()["public_tests"]
    check_development(dev)
    fresh_cases(label, candidate_prompt)
    decisions = {**parent["prerequisite_decisions"],
                 diagnostic.LABEL: operator.digest(diagnostic.STAGE / "outcomes.json")}
    receipt = HERE / "equivalence.json"
    certificate = HERE / "equivalence-review.json"
    operator.committed(receipt)
    review = previous.read_committed(certificate)
    if (review.get("accepted") is not True or not review.get("reviewer")
            or review.get("scope") != "table_gate_input_equivalence" or review.get("configuration") != config
            or review.get("equivalence_sha256") != operator.digest(receipt)
            or review.get("verified_gates") != {g: decisions[g] for g in ("gate1", "gate3")}):
        raise ValueError("independent table-only gate equivalence certificate required")
    repair = dict(parent["repair"], scope="debugging_optional_public_tests",
                  optional_public_test_wording=diagnostic.ADDITION,
                  public_test_development_outcomes_sha256=decisions[diagnostic.LABEL],
                  public_test_equivalence_sha256=operator.digest(receipt),
                  public_test_equivalence_review_sha256=operator.digest(certificate))
    files = {RUN / name for name in parent["files"]} | development_supplement(dev)
    files.update(diagnostic.STAGE / name for name in ("freeze.json", "approval.json", "outcomes.json"))
    if label == "gate4-v3":
        gate2, result = previous.checked_decision("gate2-v3", config)
        scores = result.get("family_successes", {})
        if (gate2 != frozen("gate2-v3") or gate2["repair"] != repair or result.get("qualified") is not True
                or result.get("recording_reconciled") is not True or result.get("first_attempts") != 15
                or set(scores) != FAMILIES or any(type(v) is not int or not 2 <= v <= 3 for v in scores.values())):
            raise ValueError("a complete five-family pass under the identical v3 repair is required")
        decisions["gate2-v3"] = operator.digest(HERE / "outcomes.json")
        files.update(RUN / name for name in gate2["files"])
        files.update(HERE / name for name in ("freeze.json", "approval.json", "outcomes.json"))
    stage = RUN / label
    files.update([Path(__file__).resolve(), HERE / "prepare_repair.py", HERE / "PLAN.md", receipt, certificate])
    files.update(stage / name for name in ("PLAN.md", "blocks.json", "schedule.json", "freshness.json"))
    reviewers = sorted((HERE / "review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent v3 qualification reviewer required")
    files.update(reviewers)
    files.update((stage / "review").glob("*.py"))
    return dict(gate=label, configuration=config, repair=repair, prerequisite_decisions=decisions,
                shard_size=operator.COUNTS[operator.dimensions(label)][1],
                files={p.relative_to(RUN).as_posix(): operator.digest(p) for p in sorted(files)})


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in GATES:
        raise SystemExit("usage: operator_public_repair.py {gate2-v3,gate4-v3} {freeze,preflight,collect,archive,restore,verify} [shard]")
    with ExitStack() as bindings:
        bindings.enter_context(patch.object(operator, "frozen", frozen))
        bindings.enter_context(patch.object(operator, "release", diagnostic.approve))
        bindings.enter_context(patch.object(operator.qwen, "respond", previous.recorder.respond))
        operator.main()
