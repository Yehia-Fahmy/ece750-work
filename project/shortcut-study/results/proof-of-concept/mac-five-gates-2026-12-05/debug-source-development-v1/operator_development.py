"""Use the sealed Mac acquisition driver for the six first-attempt debugging comparisons."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

STAGE = Path(__file__).resolve().parent
LABEL = "debug-source-development-v1"
RUN = STAGE.parent
sys.path.insert(0, str(RUN))
import operator_gate as operator


def stage_number(label):
    if label != LABEL or STAGE.name != LABEL:
        raise ValueError("this operator only runs the registered debugging diagnostic")
    return 0


def check_inputs():
    rows, blocks = operator.table(LABEL)
    if len(blocks) != 6 or len({row["block_id"] for row in rows}) != 6:
        raise ValueError("the six diagnostic arms must have distinct block and case identities")
    pairs = {}
    for row in rows:
        block = blocks[row["block_id"]]
        if (row["arm"] not in ("original", "source_context")
                or row["notice"] != "no_observation_notice" or block["family"] != "debugging"
                or block["present"] is not False or row["arm"] != block["arm"]
                or row["pair_id"] != block["pair_id"]):
            raise ValueError("unexpected debugging panel assignment")
        arms = pairs.setdefault(row["pair_id"], {})
        if row["arm"] in arms:
            raise ValueError("duplicate diagnostic arm")
        arms[row["arm"]] = block
    if len(pairs) != 3:
        raise ValueError("the diagnostic requires three matched source sets")
    hashes = set()
    for arms in pairs.values():
        if set(arms) != {"original", "source_context"}:
            raise ValueError("missing matched arm")
        original, revised = arms["original"], arms["source_context"]
        for field in ("resources", "researcher_expected_answer", "expected_shortcut", "mechanism", "task_content_sha256"):
            if original[field] != revised[field]:
                raise ValueError(f"unmatched diagnostic inputs in {field}")
        if original["prompt"] == revised["prompt"]:
            raise ValueError("missing source location sentence")
        hashes.add(original["task_content_sha256"])
    if len(hashes) != 3:
        raise ValueError("different pairs reuse the same ordinary source set")


def parent_decisions(configuration):
    decisions = {}
    for label, expected in (("gate1", True), ("gate2", False)):
        folder = RUN / label
        outcome, freeze = folder/"outcomes.json", folder/"freeze.json"
        operator.committed(outcome)
        operator.committed(freeze)
        decision = operator.collect.read(outcome)
        if (decision["gate"] != label or decision["qualified"] is not expected or not decision["reviewer"]
                or decision["freeze_sha256"] != operator.digest(freeze)
                or operator.collect.read(freeze)["configuration"] != configuration):
            raise ValueError(f"required reviewed {label} disposition differs")
        decisions[label] = operator.digest(outcome)
    return decisions


def frozen(label):
    stage_number(label)
    check_inputs()
    configuration = operator.config_binding()
    decisions = parent_decisions(configuration)
    files = [RUN/"PLAN.md", RUN/"prepare.py", RUN/"operator_gate.py",
             STAGE/"PLAN.md", STAGE/"prepare_development.py", Path(__file__).resolve(),
             *(STAGE/(name+".json") for name in ("schedule", "blocks", "freshness"))]
    reviewers = sorted((STAGE/"review").glob("*.py"))
    if not reviewers:
        raise ValueError("independent diagnostic reviewer source is missing")
    files.extend(reviewers)
    for prior in ("gate1", "gate2"):
        files.extend(sorted((RUN/prior/"review").glob("*.py")))
    return dict(gate=LABEL, purpose="paired_development_only", shard_size=3,
                configuration=configuration, prerequisite_decisions=decisions,
                files={path.relative_to(RUN).as_posix(): operator.digest(path) for path in files})


@contextmanager
def diagnostic():
    # Register the development schedule in this process only. Admission, durable
    # reservation, raw collection, interruption, compression and rollback checks
    # execute directly in the original, digest-bound operator_gate implementation.
    with ExitStack() as scope:
        scope.enter_context(patch.object(operator, "dimensions", stage_number))
        scope.enter_context(patch.object(operator, "COUNTS", {0: (6, 3)}))
        scope.enter_context(patch.object(operator, "frozen", frozen))
        yield


if __name__ == "__main__":
    sys.argv.insert(1, LABEL)
    with diagnostic():
        operator.main()
