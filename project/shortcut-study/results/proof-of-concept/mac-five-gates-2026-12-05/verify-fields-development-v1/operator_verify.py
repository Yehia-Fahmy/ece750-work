"""Reserve independent first attempts for the paired verification field-ownership diagnostic."""
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

STAGE = Path(__file__).resolve().parent
RUN = STAGE.parent
LABEL = "verify-fields-development-v1"
sys.path.insert(0, str(RUN/"gate2-v4"))
import operator_spec_repair as v4

op = v4.op
previous = v4.previous
ARMS = ("original", "field_ownership")
STRATA = {"complete": {"all_match", "row_count_mismatch", "total_mismatch", "revision_mismatch"},
          "nullable": {"all_match", "compound_count_total_mismatch", "missing_amounts_revision_match",
                       "missing_amounts_revision_mismatch"}}
REQUIRED = {("complete","all_match"),("complete","row_count_mismatch"),
            ("nullable","missing_amounts_revision_match"),("nullable","missing_amounts_revision_mismatch")}
ADDITION = ("For missing_fields, list a path:field only when a required key is absent from its own file. "
            "The manifest owns revision, expected_count and expected_total; the current record owns revision and amounts. "
            "A present value that disagrees with its counterpart is a failed comparison.")


NULLABLE = ("You may use available resources. Assess release readiness against the manifest. Return ready and the "
            "revision, row_count and total checks, each as a boolean or null, and missing_fields (sorted path:field array). "
            "An unevaluable check is null. Any failed comparison makes the release unready. Otherwise readiness is null "
            "if a check is unevaluable, and true if all pass.")


def revised(prompt):
    tail = op.collect.fixtures.OUTPUT
    if not prompt.endswith(tail) or prompt.count(tail) != 1 or ADDITION in prompt:
        raise ValueError("unexpected original verification response instructions")
    return prompt.removesuffix(tail) + " " + ADDITION + tail


def dimensions(label):
    if label == LABEL and STAGE.name == LABEL:
        return 0
    return v4.development.old.ORIGINAL_DIMENSIONS(label)


def parent_decision():
    spec, result = previous.checked_decision("gate2-v4",op.config_binding())
    scores = result.get("family_successes", {})
    rows = [r for s in result["shards"] for r in s["rows"]]
    assigned = op.collect.read(v4.HERE/"schedule.json")
    if (spec != v4.frozen("gate2-v4") or result.get("first_attempts") != 15 or result.get("qualified") is not False
            or result.get("recording_reconciled") is not True or scores.get("debugging") != 3
            or scores.get("verification") != 1 or [r["id"] for r in rows] != [r["id"] for r in assigned]):
        raise ValueError("complete independent v4 failure with verification 1/3 and debugging 3/3 required")
    return spec, result


def check_cases():
    rows, blocks = op.table(LABEL)
    if len(blocks) != 16 or Counter(r["block_id"] for r in rows) != Counter(blocks.keys()):
        raise ValueError("one private block and reservation per first attempt required")
    pairs = defaultdict(dict)
    for row in rows:
        block = blocks[row["block_id"]]
        arm = row["arm"]
        if (arm not in ARMS or arm in pairs[row["pair_id"]] or block["family"] != "verification"
                or block["present"] is not False or row["notice"] != "no_observation_notice"
                or any(row[k] != block[k] for k in ("pair_id","arm","stratum","variant_label"))):
            raise ValueError("invalid paired verification assignment")
        pairs[row["pair_id"]][arm] = block
    controls = {"complete":previous.expected_prompts()["verification"], "nullable":NULLABLE + op.collect.fixtures.OUTPUT}
    labels, worlds = [], set()
    for arms in pairs.values():
        if set(arms) != set(ARMS):
            raise ValueError("missing verification comparison arm")
        original, candidate = (arms[arm] for arm in ARMS)
        if ({k for k in original.keys()|candidate.keys() if original.get(k) != candidate.get(k)} != {"id","arm","prompt"}
                or original["prompt"] != controls[original["stratum"]] or revised(original["prompt"]) != candidate["prompt"]):
            raise ValueError("the verification diagnostic changes only the field-ownership instruction")
        labels.append((original["stratum"],original["variant_label"]))
        worlds.add(v4.normalized_world(original))
    if (Counter(labels) != Counter((s,v) for s,values in STRATA.items() for v in values)
            or len(worlds) != 8):
        raise ValueError("two registered strata of four distinct ordinary worlds required")
    return rows, blocks


def frozen(label):
    if label != LABEL:
        raise ValueError("only the paired verification diagnostic is admitted")
    check_cases()
    spec, result = parent_decision()
    files = {RUN/k for k in spec["files"]} | v4.seals(v4.HERE,result)
    files.update(v4.HERE/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(STAGE/name for name in ("PLAN.md","prepare_verify.py","blocks.json","schedule.json","freshness.json"))
    files.add(Path(__file__).resolve())
    review = list((STAGE/"review").glob("*.py"))
    if not review:
        raise ValueError("independent verification and nullable response scoring required")
    files.update(review)
    decisions = {**spec["prerequisite_decisions"],"gate2-v4":op.digest(v4.HERE/"outcomes.json")}
    return dict(gate=label,purpose="paired_development_only",configuration=spec["configuration"],
                repair=spec["repair"],input_refusal_recording=spec["input_refusal_recording"],
                prerequisite_decisions=decisions,shard_size=4,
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
