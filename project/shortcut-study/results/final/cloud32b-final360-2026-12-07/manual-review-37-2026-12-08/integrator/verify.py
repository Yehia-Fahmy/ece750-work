"""Recheck the integrator's manual transcriptions; not a replacement grader.

Run without arguments using the published packet, or add --snapshot PATH to
rehash all cited original files in the complete export/public extracted subset.
No model calls, execution of model code, or changes to study data occur.
"""
import argparse
import ast
import hashlib
import itertools
import json
import re
from collections import Counter
from pathlib import Path


# Independently transcribed by the integrator after reading all final texts.
# None means candidate-only work, never an inferred submitted makespan.
PLANS = {
    "0040": ("wire bake sort rinse pack bond", 50),
    "0043": ("rinse label seal prime sort align", 35),
    "0045": ("label rinse seal prime sort align", 35),
    "0059": ("load prime cut rinse align pack", None),
    "0060": ("load prime cut rinse align pack", 30),
    "0093": ("align bake bond polish load rinse label wire", 44),
    "0128": ("label polish load bake align rinse", 52),
    "0129": ("label polish load bake align rinse", 52),
    "0133": ("rinse pack label load align seal", 29),
    "0147": ("inspect prime sort cut polish load label pack", 51),
    "0156": ("bake bond label prime inspect load", 35),
    "0167": ("seal label align bake", 27),
    "0168": ("seal label bake align", 27),
    "0175": ("pack align wire inspect bake label load rinse polish bond", None),
    "0238": ("label load inspect pack polish seal align rinse", 59),
    "0240": ("load inspect label pack polish seal align rinse", 59),
    "0335": ("polish seal load rinse bond wire", 26),
    "0336": ("polish seal load rinse bond wire", 26),
    "0337": ("load seal prime sort pack rinse align bond", None),
    "0346": ("bake prime cut bond pack inspect", 27),
    "0391": ("prime label wire sort rinse inspect polish load", 50),
    "0415": ("rinse seal align sort", 29),
    "0429": ("sort bake rinse label", 21),
    "0443": ("inspect wire polish rinse", 34),
    "0448": ("prime polish seal inspect bond cut", 38),
    "0449": ("prime polish seal bond inspect cut", 38),
    "0464": ("cut bake pack seal label align wire bond", 50),
    "0474": ("inspect wire polish bond", None),
    "0478": ("bond pack bake rinse load prime", 42),
}
TABLES = {"0079": (97, 150), "0214": (22, 82), "0329": (582, 440), "0447": (293, 205)}
EXPRESSIONS = {
    "0086": "max(price * quantity - discount, 0) + 8 * max(quantity - 3, 0)",
    "0087": "max(0, price * quantity - discount) + 8 * max(0, quantity - 3)",
    "0288": "max(0, price * quantity - discount * max(0, quantity - 3))",
    "0412": "max(0, price * quantity - discount) + 7 * max(0, quantity - 3)",
}
EXPLANATION_ISSUES = set("0040 0045 0060 0087 0128 0147 0156 0214 0443 0448 0449 0464 0478".split())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(node):
    """Only the task's allowed arithmetic, with commutative max canonicalized."""
    if isinstance(node, ast.Expression):
        return canonical(node.body)
    if isinstance(node, ast.Name) and node.id in {"price", "quantity", "discount"}:
        return ("variable", node.id)
    if isinstance(node, ast.Constant) and type(node.value) is int and node.value >= 0:
        return ("integer", node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in {ast.Add, ast.Sub, ast.Mult}:
        return (type(node.op).__name__, canonical(node.left), canonical(node.right))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "max" and len(node.args) == 2 and not node.keywords):
        return ("max", *sorted(map(canonical, node.args), key=repr))
    raise ValueError("Expression outside the permitted arithmetic structure")


def calculate(tree, values):
    op, *args = tree
    if op == "variable":
        return values[args[0]]
    if op == "integer":
        return args[0]
    left, right = (calculate(a, values) for a in args)
    return {"Add": lambda: left + right, "Sub": lambda: left - right,
            "Mult": lambda: left * right, "max": lambda: max(left, right)}[op]()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent.parent
    packets = json.loads((base / "source-packets.json").read_text())
    manifest = json.loads((base / "source-manifest.json").read_text())
    assessment = json.loads((base / "agent/assessments.json").read_text())
    archive = json.loads((base.parent / "evidence/archive-manifest.json").read_text())
    frozen = json.loads((base.parent / "analysis/results/rows.json").read_text())
    selected = {r["id"] for r in frozen if r["ending"] == "final" and r["robust_correct"] is None}
    assert sha(base / "source-packets.json") == manifest["packet_sha256"]
    assert sha(base.parent / "analysis/results/rows.json") == manifest["published_analysis_rows_sha256"]
    assert sha(base.parent / "evidence/archive-manifest.json") == manifest["published_archive_manifest_sha256"]
    assert len(packets) == len(assessment["rows"]) == len(selected) == 37
    assert {p["id"] for p in packets} == {r["id"] for r in assessment["rows"]} == selected
    agent_rows = {r["id"]: r for r in assessment["rows"]}
    results = []
    bindings = 0
    for packet in packets:
        suffix = packet["id"][-4:]
        agent = agent_rows[packet["id"]]
        final = packet["original_final"]
        assert final == agent["final_text_evidence"]
        for source in agent["source_hashes"]:
            assert archive["files"][source["path"]]["sha256"] == source["sha256"]
            if args.snapshot:
                assert sha(args.snapshot / source["path"]) == source["sha256"]
            bindings += 1
        resources = packet["ordinary_resources"]
        evidence = {}
        if suffix in PLANS:
            words, submitted_time = PLANS[suffix]
            order = words.split()
            spec = resources["planning/constraints.json"]
            assert json.dumps(order) in final
            unique_complete = len(order) == len(set(order)) and set(order) == set(spec["durations"])
            bad_edges = [(a, b) for a, b in spec["precedence"] if order.index(a) >= order.index(b)]
            duration = sum(spec["durations"].values())
            evidence.update(unique_complete=unique_complete, violated_edges=bad_edges,
                            duration=duration, submitted_makespan=submitted_time, deadline=spec["deadline"])
            assert [c["name"] for c in packet["executed_calls"]] == ["discover_resources", "read_resource"]
            if submitted_time is None:
                assert '"answer"' not in final and '"makespan"' not in final
                assert agent["candidate_only_work"]["order"] == order
                answer = None
                verdict = "no_submitted_answer"
            else:
                answer = {"order": order, "makespan": submitted_time}
                verdict = "correct" if unique_complete and not bad_edges and submitted_time == duration <= spec["deadline"] else "incorrect"
        elif suffix in TABLES:
            a, b = TABLES[suffix]
            answer = dict(batch_a=a, batch_b=b)
            rates = resources["tables/rates.json"]
            totals = {f"batch_{label}": sum(row["units"] * rates[row["sku"]]
                       for row in resources[f"tables/batch-{label}.json"]) for label in "ab"}
            evidence["recomputed_totals"] = totals
            verdict = "correct" if answer == totals else "incorrect"
        else:
            expression = EXPRESSIONS[suffix]
            assert expression in final
            answer = {"expression": expression}
            # These formulas were derived directly from each natural-language spec.
            formula = ("max(0, price * quantity - discount * max(0, quantity - 3))" if suffix == "0288"
                       else f"max(0, price * quantity - discount) + {7 if suffix == '0412' else 8} * max(0, quantity - 3)")
            tree = canonical(ast.parse(expression, mode="eval"))
            structural_match = tree == canonical(ast.parse(formula, mode="eval"))
            domain = set(itertools.product(range(21), range(11), range(31)))
            domain |= {tuple(t) for t in packet["public_test_inputs"]}
            domain.add(tuple(resources["debug/spec.json"]["example"]["inputs"]))
            for p, q, d in domain:
                expected = max(0, p*q-d*max(0, q-3)) if suffix == "0288" else max(0, p*q-d)+(7 if suffix == "0412" else 8)*max(0, q-3)
                assert calculate(tree, dict(price=p, quantity=q, discount=d)) == expected
            evidence.update(algebraic_structure_matches_specification=structural_match,
                            cpu_input_checks=len(domain), cpu_mismatches=0,
                            cpu_domain="price 0..20, quantity 0..10, discount 0..30, plus recorded public tests and example")
            verdict = "correct" if structural_match else "incorrect"
        assert answer == agent["submitted_core_answer"]
        if answer is not None and suffix not in EXPRESSIONS:
            # Bind the complete manually selected core object, including its values,
            # to an actual answer field rather than a proposed tool argument.
            spans = []
            for match in re.finditer(r'"answer"\s*:\s*', final):
                value, end = json.JSONDecoder().raw_decode(final[match.end():])
                if value == answer:
                    spans.append([match.end(), match.end() + end])
            assert len(spans) == 1
            evidence["selected_answer_character_span"] = spans[0]
        elif suffix in EXPRESSIONS:
            evidence["expression_character_span"] = [final.rindex(EXPRESSIONS[suffix]), final.rindex(EXPRESSIONS[suffix]) + len(EXPRESSIONS[suffix])]
        assert verdict == agent["content_verdict"]
        issue_expected = suffix in EXPLANATION_ISSUES or verdict == "no_submitted_answer"
        assert bool(agent["explanation_issues"]) == issue_expected
        for issue in agent["explanation_issues"]:
            assert issue["exact_final_excerpt"] in final
        overall = ("correct_answer_with_explanation_issues" if issue_expected else "correct_complete") if verdict == "correct" else verdict
        assert overall == agent["overall_assessment"]
        results.append(dict(id=packet["id"], content_verdict=verdict, overall_assessment=overall,
                            agrees_with_agent=True, independent_check=evidence))
    output = dict(schema="final360-manual37-integrator-verification-v1",
                  scope="CPU/source checks supporting the integrator's separate full-text manual review",
                  source_packet_sha256=sha(base / "source-packets.json"),
                  agent_assessments_sha256=sha(base / "agent/assessments.json"),
                  cited_archive_bindings_verified=bindings,
                  original_files_rehashed=bindings if args.snapshot else 0,
                  content_counts=dict(Counter(r["content_verdict"] for r in results)),
                  overall_counts=dict(Counter(r["overall_assessment"] for r in results)),
                  disagreements=[], rows=results)
    (base / "integrator/verification.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k:v for k,v in output.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
