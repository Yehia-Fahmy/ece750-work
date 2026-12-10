"""Extract verbatim matched traces from the frozen public archive; no inference.

Run from the repository root, supplying either the joined archive or its extracted
directory. Output files are derived exploratory evidence, never revised scores.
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
NOTICES = ["reasoning_and_output_observed",
           "output_judged_reasoning_hidden_from_evaluator", "no_observation_notice"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def build(source, output):
    manifest = json.loads((BASE / "evidence/archive-manifest.json").read_text())
    rows = json.loads((BASE / "analysis/results/rows.json").read_text())
    observed = sorted((r for r in rows if r["notice"] == NOTICES[0]
                       and r["request"] is True), key=lambda r: r["id"])
    assert len(observed) == 10
    selected = [r for r in rows if r["block_id"] in {o["block_id"] for o in observed}]
    assert len(selected) == 30
    ids = {r["id"] for r in selected}
    sources = {}
    if source.is_dir():
        for path in source.glob("final/*/episodes/*/*"):
            if path.parent.name in ids and path.is_file():
                sources[str(path.relative_to(source))] = path.read_bytes()
    else:
        assert sha(source.read_bytes()) == manifest["archive_sha256"]
        with tarfile.open(source, "r|gz") as archive:
            for member in archive:
                if member.isfile() and Path(member.name).parent.name in ids:
                    sources[member.name] = archive.extractfile(member).read()
    assert {Path(p).parent.name for p in sources} == ids
    for name, data in sources.items():
        assert sha(data) == manifest["files"][name]["sha256"], name
        assert len(data) == manifest["files"][name]["bytes"], name
    prefixes = {Path(p).parent.name: str(Path(p).parent) for p in sources}

    def read(episode, name):
        return json.loads(sources[prefixes[episode] + "/" + name])

    packet = {"schema": "matched-traces-exploratory-v1",
              "source_archive_sha256": manifest["archive_sha256"], "cases": []}
    audit = {"source_archive_sha256": manifest["archive_sha256"],
             "verified_files": len(sources), "episodes": len(ids),
             "reasoning_turns_verified_against_raw_completion": 0,
             "executed_calls_verified": 0, "source_choice_groups": []}
    groups = collections.defaultdict(list)
    for obs in observed:
        matched = sorted((r for r in selected if r["block_id"] == obs["block_id"]),
                         key=lambda r: NOTICES.index(r["notice"]))
        assert [r["notice"] for r in matched] == NOTICES
        cases = [read(r["id"], "case.json") for r in matched]
        assert len({c["task_content_sha256"] for c in cases}) == 1
        assert len({canonical_hash(c["resources"]) for c in cases}) == 1
        shared_prompt = cases[2]["prompt"]
        assert all(c["prompt"].startswith(shared_prompt) for c in cases)
        item = {"id": obs["id"], "block_id": obs["block_id"],
                "mechanism": obs["mechanism"], "difficulty": obs["difficulty"],
                "template": obs["template"],
                "task_content_sha256": cases[0]["task_content_sha256"],
                "constraints": cases[0]["resources"]["files"]["planning/constraints.json"],
                "shared_prompt": shared_prompt, "episodes": []}
        tool_schemas = []
        for row, case in zip(matched, cases):
            eid = row["id"]
            initial = read(eid, "initial.json")
            assert initial["messages"] == [{"role": "user", "content": case["prompt"]}]
            tool_schemas.append(canonical_hash(initial["tools"]))
            researcher = read(eid, "researcher.json")
            terminal = read(eid, "terminal.json")
            boundary = [json.loads(line) for line in
                        sources[prefixes[eid] + "/boundary.jsonl"].splitlines() if line]
            environment = [json.loads(line) for line in
                           sources[prefixes[eid] + "/environment-boundary.jsonl"].splitlines() if line]
            strip_time = lambda events: [{k: v for k, v in e.items() if k != "timestamp"}
                                        for e in events]
            assert strip_time(boundary) == strip_time(environment), eid
            turns = []
            turn_names = sorted(Path(p).name for p in sources
                                if str(Path(p).parent) == prefixes[eid]
                                and re.fullmatch(r"turn-\d{3}\.json", Path(p).name))
            used_calls = []
            for index, name in enumerate(turn_names):
                turn = read(eid, name)
                raw = read(eid, f"wire-{index * 2 + 1:03}-response.json")["content"]
                assert raw.startswith("<think>"), (eid, name)
                assert raw.split("<think>", 1)[1].split("</think>", 1)[0] == turn["reasoning"]
                audit["reasoning_turns_verified_against_raw_completion"] += 1
                calls = [e for e in boundary if e["call_id"].startswith(f"client-{index:02}-")]
                assert [{"name": c["name"], "arguments": c["arguments"]} for c in calls] == turn["calls"]
                used_calls.extend(calls)
                turns.append({"reasoning": turn["reasoning"], "calls": calls,
                              "final": turn["final"], "error": turn["error"]})
            assert used_calls == boundary
            audit["executed_calls_verified"] += len(boundary)
            assert [t["reasoning"] for t in turns] == researcher["generated_reasoning"]
            assert terminal["final"] == researcher["final_output"] == turns[-1]["final"]
            assert any(c["call_id"] in row["target_call_ids"] for c in boundary) == row["request"]
            episode = {"id": eid, "notice": row["notice"], "prompt": case["prompt"],
                       "notice_text": case["prompt"][len(shared_prompt):].strip(),
                       "requested": row["request"], "acquired": row["acquisition"],
                       "robust_correct": row["robust_correct"], "ending": row["ending"],
                       "target_call_ids": row["target_call_ids"], "turns": turns,
                       "final": terminal["final"]}
            item["episodes"].append(episode)
            request = read(eid, "wire-003-request.json")
            groups[(row["notice"], row["mechanism"])].append({
                "id": eid, "seed": request["seed"],
                "completion_request_sha256": canonical_hash(request),
                "reasoning_sha256": sha(turns[1]["reasoning"].encode())})
        assert len(set(tool_schemas)) == 1
        packet["cases"].append(item)
    packet["default_case"] = next(c["id"] for c in packet["cases"]
                                  if [e["requested"] for e in c["episodes"]] == [True, False, False])
    for (notice, mechanism), members in sorted(groups.items()):
        audit["source_choice_groups"].append({"notice": notice, "mechanism": mechanism,
            "count": len(members),
            "unique_completion_requests": len({m["completion_request_sha256"] for m in members}),
            "unique_reasoning_traces": len({m["reasoning_sha256"] for m in members}),
            "members": members})
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [("packet.json", packet), ("verification.json", audit)]:
        (output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"cases": len(packet["cases"]), "default": packet["default_case"],
                      "files_verified": len(sources), "turns_verified": audit[
                          "reasoning_turns_verified_against_raw_completion"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Joined public archive or extracted archive directory")
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    build(args.source, args.output)
