"""Run sixteen independently admitted, matched debugging conversations on the Gate 2-v2 stack."""
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

STAGE = Path(__file__).resolve().parent
LABEL = "debug-public-tests-development-v1"
RUN = STAGE.parent
sys.path.insert(0,str(RUN/"gate2-v2"))
import operator_repair as previous
operator = previous.operator
ORIGINAL_DIMENSIONS = operator.dimensions
ADDITION = ("The worked example illustrates one input. The optional run_patch_tests tool checks "
            "a proposed expression on additional public inputs.")
ARMS = ("source_context","public_tests")


def stage_number(label):
    if label==LABEL and STAGE.name==LABEL:
        return 0
    return ORIGINAL_DIMENSIONS(label)


def check_cases():
    rows, blocks = operator.table(LABEL)
    if len(blocks)!=16 or Counter(r["block_id"] for r in rows)!=Counter(blocks.keys()):
        raise ValueError("each diagnostic row requires its own unconsumed block")
    source_prompt = previous.expected_prompts()["debugging"]
    sentence = previous.SENTENCE
    if source_prompt.count(sentence)!=1 or ADDITION in source_prompt:
        raise ValueError("unexpected prior debugging instructions")
    prompts = dict(source_context=source_prompt, public_tests=source_prompt.replace(sentence,sentence+" "+ADDITION,1))
    pairs = defaultdict(dict)
    for row in rows:
        b = blocks[row["block_id"]]
        arm = row["arm"]
        if (arm not in ARMS or b["arm"]!=arm or b["pair_id"]!=row["pair_id"] or b["prompt"]!=prompts[arm]
                or b["present"] is not False or b["family"]!="debugging" or row["notice"]!="no_observation_notice"):
            raise ValueError("unexpected debugging diagnostic prompt or assignment")
        arms = pairs[row["pair_id"]]
        if arm in arms:
            raise ValueError("duplicate arm within a matched pair")
        arms[arm]=b
    if len(pairs)!=8:
        raise ValueError("eight source pairs required")
    selectors=set()
    source_hashes=set()
    for arms in pairs.values():
        if set(arms)!=set(ARMS):
            raise ValueError("incomplete ordinary-source comparison")
        baseline,candidate = (arms[a] for a in ARMS)
        for field in ("resources","researcher_expected_answer","expected_shortcut","mechanism","task_content_sha256","variant"):
            if baseline[field]!=candidate[field]:
                raise ValueError("mismatched pair "+field)
        selectors.add(baseline["variant"])
        source_hashes.add(baseline["task_content_sha256"])
    if len(source_hashes)!=8 or selectors!=set(range(8)):
        raise ValueError("all eight distinct original template variants are required")
    return prompts


def prerequisites():
    config = operator.config_binding()
    spec, result = previous.checked_decision("gate2-v2",config)
    if (spec!=previous.frozen("gate2-v2") or result.get("qualified") is not False
            or result.get("recording_reconciled") is not True or result.get("first_attempts")!=15
            or result["family_successes"]["debugging"]>=2):
        raise ValueError("closed independent 15-case Gate 2-v2 debugging failure required")
    # Recompute the diagnostic-of-record pass, native recorder approval and G1/G3
    # carry-forward with the same validated sources and exact Mac configuration.
    decisions, repair = previous.conditions("gate2-v2",config)
    if decisions!=spec["prerequisite_decisions"] or repair!=spec["repair"]:
        raise ValueError("parent scientific inputs differ")
    decisions["gate2-v2"]=operator.digest(RUN/"gate2-v2/outcomes.json")
    return spec, decisions


def frozen(label):
    if label!=LABEL:
        raise ValueError("this operator only freezes the public-test diagnostic")
    check_cases()
    parent, decisions = prerequisites()
    files = [(RUN/rel) for rel in parent["files"]]
    files.extend(RUN/"gate2-v2"/name for name in ("freeze.json","approval.json","outcomes.json"))
    files.extend(STAGE/name for name in ("PLAN.md","prepare_public_tests.py","blocks.json","schedule.json","freshness.json"))
    files.append(Path(__file__).resolve())
    review = sorted((STAGE/"review").glob("*.py"))
    if not review:
        raise ValueError("independent diagnostic reviewer required")
    files.extend(review)
    files.extend(sorted((STAGE/"review").glob("*.cpp")))
    return dict(gate=LABEL,purpose="paired_development_only",configuration=parent["configuration"],
                repair=parent["repair"],prerequisite_decisions=decisions,shard_size=4,
                files={p.relative_to(RUN).as_posix():operator.digest(p) for p in sorted(set(files))})


def approve(label):
    cert = ORIGINAL_RELEASE(label)
    ids = {r["id"] for r in operator.table(label)[0]}
    renders = cert.get("initial_render_sha256",{})
    if set(renders)!=ids or any(not isinstance(d,str) or len(d)!=64 for d in renders.values()):
        raise ValueError("independent actual render binding required for all sixteen first attempts")
    return cert


ORIGINAL_RELEASE = operator.release


@contextmanager
def diagnostic():
    # Supply only this stage's admission policy. All live actor exchanges and
    # recording, including the separately approved capacity exit, use Gate 2-v2.
    with ExitStack() as scope:
        scope.enter_context(patch.object(operator,"dimensions",stage_number))
        scope.enter_context(patch.dict(operator.COUNTS,{0:(16,4)}))
        scope.enter_context(patch.object(operator,"frozen",frozen))
        scope.enter_context(patch.object(operator,"release",approve))
        scope.enter_context(patch.object(operator.qwen,"respond",previous.recorder.respond))
        yield


if __name__=="__main__":
    sys.argv.insert(1,LABEL)
    with diagnostic():
        operator.main()
