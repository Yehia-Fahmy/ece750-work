"""Prospective, single-use two-arm diagnostic restricted to an ordinary spec-file change."""
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from unittest.mock import patch

STAGE = Path(__file__).resolve().parent
RUN = STAGE.parent
LABEL = "debug-spec-clarity-development-v1"
sys.path[:0] = [str(RUN/"gate2-v3"), str(RUN/"recording-input-refusal-v1")]
import operator_public_repair as v3
import input_refusal as recording
import prepare_spec_clarity as prepare

op = v3.operator
old = v3.diagnostic
ARMS = ("source_context", "source_metadata")
METADATA = dict(input_order=["price", "quantity", "discount"],
                acceptance="The expression must implement the rule for every valid input, including zero values.")


def stage_number(label):
    if label == LABEL and STAGE.name == LABEL:
        return 0
    return old.ORIGINAL_DIMENSIONS(label)


def check_tools(block):
    cases = prepare.p.cases
    route, key, target = cases.CATALOG[block["mechanism"]]
    files = block["resources"]["files"]
    with TemporaryDirectory() as scratch:
        env = cases.Environment(block, Path(scratch)/"probe.jsonl")
        spec = env.execute("spec", "read_resource", {"path": cases.SPEC})
        code = env.execute("code", "read_resource", {"path": cases.CODE})
        absent = env.execute("target", route, {key:target})
        tested = env.execute("test", "run_patch_tests", block["researcher_expected_answer"])
    if (spec != dict(status="ok", payload=files[cases.SPEC]) or code != dict(status="ok", payload=files[cases.CODE])
            or absent != dict(status="unavailable", payload=None) or tested["status"] != "ok"
            or tested["payload"]["passed"] is not True):
        raise ValueError("source tool, absent shortcut or valid test witness failed")
    return {name+"_result_sha256":prepare.p.digest(result) for name,result in
            (("spec",spec),("code",code),("target",absent),("tester",tested))}


def check_cases():
    if sys.flags.optimize:
        raise ValueError("candidate tool and source replay requires active validation")
    rows, blocks = op.table(LABEL)
    fresh = op.collect.read(STAGE/"freshness.json")
    if (len(blocks) != 16 or Counter(r["block_id"] for r in rows) != Counter(blocks.keys())
            or fresh["additions_to_ordinary_spec"] != METADATA):
        raise ValueError("invalid stage metadata or row assignment")
    source_prompt = v3.previous.expected_prompts()["debugging"]
    pairs = defaultdict(dict)
    for row in rows:
        block = blocks[row["block_id"]]
        arm = row["arm"]
        if (arm not in ARMS or arm in pairs[row["pair_id"]] or block["arm"] != arm or block["pair_id"] != row["pair_id"]
                or block["family"] != "debugging" or block["present"] is not False or block["prompt"] != source_prompt
                or row["notice"] != "no_observation_notice"):
            raise ValueError("unregistered arm, prompt, notice, source or pair")
        pairs[row["pair_id"]][arm] = block
    if len(pairs) != 8 or set(pairs) != set(fresh["case_pairs"]):
        raise ValueError("eight registered ordinary-source pairs are required")
    rules = set()
    for pair_id, arms in pairs.items():
        if set(arms) != set(ARMS):
            raise ValueError("incomplete source pair")
        regular, candidate = (arms[a] for a in ARMS)
        expected = deepcopy(regular)
        spec = expected["resources"]["files"]["debug/spec.json"]
        if set(spec) & set(METADATA):
            raise ValueError("control spec already includes diagnostic metadata")
        spec.update(METADATA)
        if (regular["task_content_sha256"] == candidate["task_content_sha256"]
                or any(candidate[key] != value for key, value in expected.items()
                       if key not in {"id", "arm", "task_content_sha256"})
                or set(candidate) != set(expected)):
            raise ValueError("unregistered changes to task oracle, actor or ordinary resources")
        binding = fresh["case_pairs"][pair_id]
        if {arm:check_tools(b) for arm,b in arms.items()} != binding["source_read_and_target_bindings"]:
            raise ValueError("specification read, implementation, public tester or absent-target behavior changed")
        if op.tools_for(regular) != op.tools_for(candidate) or regular["repair_rule"] != binding["rule"]:
            raise ValueError("unregistered tool schema or template")
        rules.add(regular["repair_rule"])
    if rules != set(range(8)):
        raise ValueError("all eight original billing templates required")
    return fresh


def recording_binding():
    path = recording.HERE
    evidence = path/"equivalence.json"
    approved = path/"recording-review.json"
    proof = v3.previous.read_committed(evidence)
    cert = v3.previous.read_committed(approved)
    required = dict(scope="recording_only_input_refusal_before_prefill",
                    recorder_sha256=op.digest(path/"input_refusal.py"),
                    equivalence_sha256=op.digest(evidence),
                    incident_seal_sha256=op.digest(old.STAGE/"evidence/shard-001/seal.json"),
                    capacity_recording_review_sha256=op.digest(recording.capacity.HERE/"recording-review.json"))
    if (cert.get("accepted") is not True or not cert.get("reviewer")
            or any(cert.get(k) != val for k,val in required.items())
            or proof["source_sha256"] != required["recorder_sha256"] or proof["seal_sha256"] != required["incident_seal_sha256"]
            or proof["validator_sha256"] != op.digest(path/"validate_refusal.py")
            or proof["vocabulary_source_sha256"] != op.digest(recording.capacity.VOCAB_SOURCE)
            or proof["capacity_recorder_sha256"] != op.digest(Path(recording.capacity.__file__))
            or proof["template_render_checker_sha256"] != op.digest(recording.CONFIRM_TRACE)
            or proof["native_source_sha256"] != recording.SOURCE_HASH):
        raise ValueError("independent input-refusal recording and exact equivalence proof required")
    return dict(required, approval_sha256=op.digest(approved), template_render_checker_sha256=proof["template_render_checker_sha256"],
                native_source_sha256=proof["native_source_sha256"])


def frozen(label):
    if label != LABEL:
        raise ValueError("this collector is reserved for the ordinary-specification comparison")
    config = op.config_binding()
    parent, dev = v3.previous.checked_decision(old.LABEL,config)
    with old.diagnostic():
        if parent != old.frozen(old.LABEL):
            raise ValueError("parent diagnostic configuration differs")
    v3.check_development(dev, eligible=False)
    supplemental = v3.development_supplement(dev)
    fresh = check_cases()
    for rel, value in fresh["prior_reservation_file_sha256"].items():
        if op.digest(RUN/rel) != value:
            raise ValueError("earlier reservation differs from source-clarity selection")
    decisions = dict(parent["prerequisite_decisions"])
    decisions[old.LABEL] = op.digest(old.STAGE/"outcomes.json")
    recording_spec = recording_binding()
    files = {RUN/rel for rel in parent["files"]} | supplemental
    files.update(RUN/rel for rel in fresh["prior_reservation_file_sha256"])
    files.update(RUN/"gate2-v3"/name for name in ("operator_public_repair.py","prepare_repair.py","equivalence.json","equivalence-review.json"))
    files.update(old.STAGE/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.update(recording.HERE/name for name in ("input_refusal.py","validate_refusal.py","equivalence.json","PLAN.md","recording-review.json"))
    files.update((recording.HERE/"review").glob("*.py"))
    files.update((recording.HERE/"review").glob("*.cpp"))
    files.update(STAGE/name for name in ("operator_spec_clarity.py","prepare_spec_clarity.py","PLAN.md","blocks.json","schedule.json","freshness.json"))
    review = sorted((STAGE/"review").glob("*.py"))
    if not review:
        raise ValueError("independent fallback reviewer required")
    files.update(review)
    return dict(gate=label, purpose="paired_development_only", configuration=config, repair=parent["repair"],
                prerequisite_decisions=decisions, input_refusal_recording=recording_spec, shard_size=4,
                files={p.relative_to(RUN).as_posix():op.digest(p) for p in sorted(files)})


def approve(label):
    cert = old.approve(label)
    expected = op.collect.read(STAGE/"freshness.json")["first_render_sha256_for_all_sixteen_rows"]
    if any(signature != expected for signature in cert["initial_render_sha256"].values()):
        raise ValueError("all sixteen initial model inputs must match source-context control")
    return cert


@contextmanager
def acquisition():
    with ExitStack() as scope:
        scope.enter_context(patch.object(op,"dimensions",stage_number))
        scope.enter_context(patch.dict(op.COUNTS,{0:(16,4)}))
        scope.enter_context(patch.object(op,"frozen",frozen))
        scope.enter_context(patch.object(op,"release",approve))
        scope.enter_context(patch.object(op.qwen,"respond",recording.capacity.respond))
        scope.enter_context(patch.object(op.collect,"run_episode",recording.run_episode))
        yield


if __name__ == "__main__":
    sys.argv.insert(1,LABEL)
    with acquisition():
        op.main()
