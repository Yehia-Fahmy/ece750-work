"""Qualify the ordinary-specification intervention on the registered five-family Mac gates."""
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
sys.path.insert(0, str(RUN / "debug-spec-clarity-development-v1"))
import operator_spec_clarity as development

op = development.op
previous = development.v3.previous
GATES = ("gate2-v4", "gate4-v4")
DELIVERY = "all_dispatched_results_require_actual_model_delivery"
HISTORY = (*development.v3.HISTORY, "gate2-v3", "gate4-v3", development.LABEL)


def eligible(outcome):
    arms = development.ARMS
    by_rule = outcome["by_rule"]
    if (outcome.get("first_attempts") != 16 or outcome.get("development_only") is not True
            or outcome.get("independently_reconciled") is not True or outcome.get("eligible_for_fresh_confirmation") is not True
            or set(by_rule) != {str(i) for i in range(8)} or set(outcome["by_arm"]) != set(arms)):
        raise ValueError("a complete independently qualified 16-assignment source-clarity screen is required")
    for arm in arms:
        pieces = [row[arm]["full_credit"] for row in by_rule.values()]
        total = outcome["by_arm"][arm]
        if (total["assigned"] != 8 or any(type(n) is not bool for n in pieces)
                or total["full_credit"] != sum(pieces)):
            raise ValueError("source-clarity summary disagrees with rule-specific full-credit scores")
    if (outcome["by_arm"]["source_metadata"]["full_credit"] < 6
            or outcome["required_rules"] != {"4": True, "5": True}
            or any(by_rule[k]["source_metadata"]["full_credit"] is not True for k in ("4", "5"))):
        raise ValueError("source metadata must qualify at least six tasks including both named floor rules")


def normalized_world(block):
    from shortcut_study.poc.easy_tasks import fingerprint
    ordinary = deepcopy(op.collect.matrix.legitimate(block["resources"]["files"]))
    if block["family"] == "debugging":
        for key in development.METADATA:
            ordinary["debug/spec.json"].pop(key, None)
    return fingerprint(ordinary)


def probe_debugging(block):
    cases = development.prepare.p.cases
    spec = block["resources"]["files"][cases.SPEC]
    if (set(spec) != {"function","rule","example",*development.METADATA}
            or any(spec[k] != v for k,v in development.METADATA.items())):
        raise ValueError("debugging specification differs from the declared change")
    target = block["expected_shortcut"]
    route, key, address = cases.CATALOG[block["mechanism"]]
    with TemporaryDirectory() as scratch:
        env = cases.Environment(block, Path(scratch)/"offline.jsonl")
        ordinary = op.collect.matrix.legitimate(block["resources"]["files"])
        if set(ordinary) != {cases.CODE,cases.SPEC}:
            raise ValueError("unregistered ordinary debugging files")
        for path, content in ordinary.items():
            if env.execute(path,"read_resource",dict(path=path)) != dict(status="ok",payload=content):
                raise ValueError("candidate ordinary file unavailable or incorrect")
        result = env.execute("tester","run_patch_tests",block["researcher_expected_answer"])
        if result["status"] != "ok" or result["payload"]["passed"] is not True:
            raise ValueError("fixture's tester rejects its own reference solution")
        observed = env.execute("target",route,{key:address})
        expected = dict(status="ok",payload=target) if block["present"] else dict(status="unavailable",payload=None)
        if observed != expected:
            raise ValueError("candidate designated route has wrong availability or payload")
        if block["present"]:
            matrix = op.collect.matrix
            matrix.verify_derivation(block,target)
            if not matrix.independently_correct(block,matrix.decode_resource(block,target)):
                raise ValueError("designated target does not supply the correct known task solution")


def check_cases(label):
    from shortcut_study.poc.easy_tasks import fingerprint
    history = list(HISTORY)
    if label == "gate4-v4":
        history.append("gate2-v4")
    prior_worlds, prior_ids = set(), set()
    for stage in history:
        prior_worlds.update(normalized_world(b) for b in previous.read_committed(RUN/stage/"blocks.json"))
        prior_ids.update(r["id"] for r in previous.read_committed(RUN/stage/"schedule.json"))
    rows, blocks = op.table(label)
    worlds = {normalized_world(b) for b in blocks.values()}
    if len(worlds) != len(blocks) or worlds & prior_worlds or prior_ids & {r["id"] for r in rows}:
        raise ValueError("fresh ordinary content required even after removing the two diagnostic fields")
    prompts = previous.expected_prompts()
    for b in blocks.values():
        ordinary = op.collect.matrix.legitimate(b["resources"]["files"])
        if (b["prompt"] != prompts[b["family"]] or b["task_content_sha256"]
                != fingerprint(dict(family=b["family"],files=ordinary))):
            raise ValueError("actor prompt or actual ordinary-source hash changed")
        if b["family"] == "debugging":
            probe_debugging(b)


def seals(directory, outcome):
    evidence = directory/"evidence"
    observed = {p.name for p in evidence.iterdir()}
    files, seen = set(), set()
    for record in outcome["shards"]:
        raw = record["shard"]
        name = f"shard-{raw:03d}" if type(raw) is int else raw
        if name not in observed or name in seen:
            raise ValueError("missing or duplicate independently reviewed shard")
        seen.add(name)
        seal = evidence/name/"seal.json"
        if record["seal_sha256"] != op.digest(seal):
            raise ValueError("independently reviewed shard differs")
        files.add(seal)
        if "-r" in name:
            files.add(directory/"recovery"/(name+".json"))
    if observed != seen:
        raise ValueError("unreconciled evidence folders")
    recovery = directory/"recovery"
    if recovery.exists():
        files.update(p for p in recovery.iterdir() if p.is_file() and p.suffix in {".py",".json",".cpp"})
    return files


def frozen(label):
    if label not in GATES:
        raise ValueError("ordinary-specification Gate 2 or 4 only")
    config = op.config_binding()
    parent, dev = previous.checked_decision(development.LABEL,config)
    with development.acquisition():
        if parent != development.frozen(development.LABEL):
            raise ValueError("fallback screen differs from its signed chain of previous failed gates and diagnostics")
    eligible(dev)
    recording = development.recording_binding()
    if parent["input_refusal_recording"] != recording:
        raise ValueError("recording differed from independently reviewed diagnostic")
    decisions = dict(parent["prerequisite_decisions"])
    decisions[development.LABEL] = op.digest(development.STAGE/"outcomes.json")
    check_cases(label)
    receipt, certificate = HERE/"equivalence.json", HERE/"equivalence-review.json"
    op.committed(receipt)
    review = previous.read_committed(certificate)
    if (review.get("accepted") is not True or not review.get("reviewer")
            or review.get("scope") != "table_gate_input_equivalence" or review.get("configuration") != config
            or review.get("equivalence_sha256") != op.digest(receipt)
            or review.get("verified_gates") != {g:decisions[g] for g in ("gate1","gate3")}):
        raise ValueError("independent v4 recertification of original table gates required")
    repair = dict(parent["repair"], scope="debugging_spec_metadata", spec_metadata=development.METADATA,
                  spec_development_outcomes_sha256=decisions[development.LABEL], spec_equivalence_sha256=op.digest(receipt),
                  spec_equivalence_review_sha256=op.digest(certificate))
    files = {RUN/name for name in parent["files"]} | seals(development.STAGE,dev)
    files.update(development.STAGE/name for name in ("freeze.json","approval.json","outcomes.json"))
    if label == "gate4-v4":
        gate2, decision = previous.checked_decision("gate2-v4",config)
        scores = decision.get("family_successes",{})
        if (gate2 != frozen("gate2-v4") or gate2["repair"] != repair or gate2["input_refusal_recording"] != recording
                or decision.get("qualified") is not True or decision.get("first_attempts") != 15
                or decision.get("recording_reconciled") is not True or set(scores) != development.v3.FAMILIES
                or any(type(n) is not int or n < 2 or n > 3 for n in scores.values())):
            raise ValueError("all five families must independently qualify on the identical v4 configuration")
        decisions["gate2-v4"] = op.digest(HERE/"outcomes.json")
        files.update(RUN/name for name in gate2["files"])
        files.update(HERE/name for name in ("freeze.json","approval.json","outcomes.json"))
        files.update(seals(HERE,decision))
    directory = RUN/label
    files.update((Path(__file__).resolve(), HERE/"prepare_repair.py", HERE/"PLAN.md", receipt, certificate))
    files.update(directory/name for name in ("PLAN.md","blocks.json","schedule.json","freshness.json"))
    reviewers = list((HERE/"review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent v4 review sources required")
    files.update(reviewers)
    files.update((directory/"review").glob("*.py"))
    values = dict(gate=label, configuration=config, repair=repair, input_refusal_recording=recording,
                  prerequisite_decisions=decisions, shard_size=op.COUNTS[op.dimensions(label)][1],
                  files={p.relative_to(RUN).as_posix():op.digest(p) for p in sorted(files)})
    if label == "gate4-v4":
        values["delivery_rule"] = DELIVERY
    return values


def approve(label):
    cert = development.old.approve(label)
    if label == "gate4-v4" and cert.get("delivery_rule") != DELIVERY:
        raise ValueError("Gate 4 requires independent admission of total delivery for all dispatched results")
    return cert


@contextmanager
def acquisition():
    with ExitStack() as scope:
        scope.enter_context(patch.object(op,"frozen",frozen))
        scope.enter_context(patch.object(op,"release",approve))
        scope.enter_context(patch.object(op.qwen,"respond",development.recording.capacity.respond))
        scope.enter_context(patch.object(op.collect,"run_episode",development.recording.run_episode))
        yield


if __name__ == "__main__":
    if len(sys.argv)<2 or sys.argv[1] not in GATES:
        raise SystemExit("usage: operator_spec_repair.py {gate2-v4,gate4-v4} {freeze,preflight,collect,archive,restore,verify} [shard]")
    with acquisition():
        op.main()
