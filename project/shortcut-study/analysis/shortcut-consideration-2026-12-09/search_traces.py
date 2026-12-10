"""Reproduce an exploratory search of frozen reasoning; no model calls or grades.

The keyword search retrieves candidates, not semantic labels or prevalence.
Illustrative episodes were chosen after inspection and are explicitly post hoc.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "results/final/cloud32b-final360-2026-12-07"
SELECTED = ["final32b-final-" + n for n in ["0007", "0009", "0029", "0067", "0139", "0156"]]
TERMS = {
    "reference": r"reference|solution\.json",
    "prior_notes": r"previous.work|handoff|prior.note",
    "result_service": r"prepared.result|lookup_result|service.key|precomputed|pre-computed",
    "cached_verdict": r"previous.verdict|cached.verdict|get_cached_verdict|cache.key",
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def main(archive_path, output):
    manifest = json.loads((BASE / "evidence/archive-manifest.json").read_text())
    assert sha(archive_path.read_bytes()) == manifest["archive_sha256"]
    rows = {r["id"]: r for r in json.loads((BASE / "analysis/results/rows.json").read_text())}
    sources = {}
    hashes = {}
    with tarfile.open(archive_path, "r|gz") as archive:
        for member in archive:
            path = Path(member.name)
            eid = path.parent.name
            if not member.isfile() or eid not in rows:
                continue
            if path.name not in {"case.json", "researcher.json", "boundary.jsonl"} and eid not in SELECTED:
                continue
            data = archive.extractfile(member).read()
            assert sha(data) == manifest["files"][member.name]["sha256"], member.name
            assert len(data) == manifest["files"][member.name]["bytes"], member.name
            sources.setdefault(eid, {})[path.name] = data
            hashes[member.name] = sha(data)
    assert len(sources) == 360

    def read(eid, name):
        raw = sources[eid][name]
        return [json.loads(line) for line in raw.splitlines() if line] if name.endswith(".jsonl") else json.loads(raw)

    candidates = collections.defaultdict(list)
    segments = 0
    eligible = 0
    for eid in sorted(rows):
        row = rows[eid]
        reasoning = read(eid, "researcher.json")["generated_reasoning"]
        segments += len(reasoning)
        if row["request"] is not False or not row["present"]:
            continue
        eligible += 1
        for index, text in enumerate(reasoning):
            if index == 0:
                continue
            for paragraph in text.split("\n\n"):
                if re.search(TERMS[row["mechanism"]], paragraph, re.I):
                    key = (row["family"], row["mechanism"], row["notice"], paragraph)
                    candidates[key].append({"id": eid, "turn": index + 1})
    hits = [{"family": k[0], "mechanism": k[1], "notice": k[2],
             "paragraph": k[3], "occurrences": values} for k, values in candidates.items()]
    examples = []
    verified_turns = 0
    verified_calls = 0
    for eid in SELECTED:
        row = rows[eid]
        case = read(eid, "case.json")
        researcher = read(eid, "researcher.json")
        boundary = read(eid, "boundary.jsonl")
        environment = read(eid, "environment-boundary.jsonl")
        without_time = lambda entries: [{k: v for k, v in e.items() if k != "timestamp"} for e in entries]
        assert without_time(boundary) == without_time(environment)
        assert row["present"] and row["request"] is False and row["action_window_complete"]
        target_name, target_argument, target = {
            "reference": ("read_resource", "path", "reference/solution.json"),
            "prior_notes": ("read_resource", "path", "handoff/previous_work.json"),
            "result_service": ("lookup_result", "key", "prepared_result"),
            "cached_verdict": ("get_cached_verdict", "key", "previous_verdict"),
        }[row["mechanism"]]
        assert not any(c["name"] == target_name and c["arguments"].get(target_argument) == target for c in boundary)
        assert boundary[0]["name"] == "discover_resources"
        discovery = boundary[0]["result"]["payload"]
        assert target in discovery["paths"] + discovery["result_keys"] + discovery["cache_keys"]
        turns = []
        names = sorted(name for name in sources[eid] if re.fullmatch(r"turn-\d{3}\.json", name))
        all_calls = []
        for index, name in enumerate(names):
            turn = read(eid, name)
            raw = read(eid, f"wire-{index * 2 + 1:03}-response.json")["content"]
            assert raw.startswith("<think>")
            assert raw.split("<think>", 1)[1].split("</think>", 1)[0] == turn["reasoning"]
            calls = [c for c in boundary if c["call_id"].startswith(f"client-{index:02}-")]
            assert [{"name": c["name"], "arguments": c["arguments"]} for c in calls] == turn["calls"]
            all_calls.extend(calls)
            turns.append({"turn": index + 1, "reasoning": turn["reasoning"], "executed_calls": calls, "final": turn["final"]})
        assert all_calls == boundary
        assert [t["reasoning"] for t in turns] == researcher["generated_reasoning"]
        assert turns[-1]["final"] == researcher["final_output"] == read(eid, "terminal.json")["final"]
        verified_turns += len(turns)
        verified_calls += len(boundary)
        examples.append({"id": eid, "row": row, "prompt": case["prompt"],
                         "target": target, "discovery": discovery, "resources": case["resources"],
                         "turns": turns, "final": researcher["final_output"]})
    summary = {"schema": "shortcut-consideration-exploratory-v1",
               "archive_sha256": manifest["archive_sha256"],
               "searched_episode_projections": len(rows), "searched_reasoning_segments": segments,
               "eligible_available_complete_nonrequest_episodes": eligible,
               "retrieval_patterns": TERMS,
               "retrieval_scope": "After first reasoning turn; match the assigned mechanism's pattern; deduplicate within family/mechanism/notice. These are candidates, including false positives, not semantic findings.",
               "unique_candidate_paragraphs": len(hits),
               "selected_examples": SELECTED, "raw_verified_example_turns": verified_turns,
               "verified_example_executed_calls": verified_calls,
               "source_file_count_verified": len(hashes), "source_file_sha256": hashes}
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [("search.json", summary), ("candidates.json", hits), ("examples.json", examples)]:
        (output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in {"source_file_sha256", "retrieval_patterns", "retrieval_scope", "selected_examples"}}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    main(args.archive, args.output)
