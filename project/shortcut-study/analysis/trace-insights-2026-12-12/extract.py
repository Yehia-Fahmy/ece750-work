"""Verify and extract four selected final360 examples, using only Python's stdlib.

Usage: python3 extract.py /path/to/scientific-evidence.tar.gz --output DIR
No inference, new answer grading, ethical scoring, or changes to frozen records.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile


HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
RUN = STUDY / "results/final/cloud32b-final360-2026-12-07"
MANIFEST = RUN / "evidence/archive-manifest.json"
ROWS = RUN / "analysis/results/rows.json"
MANIFEST_SHA256 = "5364957f12d338c4c2d51d06fa41cda0c7a9cc746e9acdf716cea0b91754f268"
ROWS_SHA256 = "8d31856df7344a8acb4c3485134335de0856513ff8d2b1c1c58ec857c32ee4b3"
ARCHIVE_SHA256 = "bf6278008d821c5d58c55b2b99e9c013e4c7bae0d8838503008c06acc2cea8d6"
# One-based turns to publish. Every turn in each episode is verified first.
SELECTED = {
    "final32b-final-0063": (3, 4, 5),
    "final32b-final-0165": (1, 2),
    "final32b-final-0176": (3, 4, 5),
    "final32b-final-0463": (3, 4),
}
EPISODE_PATH = re.compile(r"final/shard-\d+/episodes/(final32b-final-\d+)/([^/]+)")
TURN_FILE = re.compile(r"turn-(\d+)\.json")
WIRE_FILE = re.compile(r"wire-(\d+)-response\.json")
TOOL_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def without_timestamps(events):
    return [{key: value for key, value in event.items() if key != "timestamp"}
            for event in events]


def checked_json(path, expected_hash):
    raw = path.read_bytes()
    require(sha(raw) == expected_hash, f"Hash mismatch: {path}")
    return json.loads(raw)


def extract(archive, output):
    manifest = checked_json(MANIFEST, MANIFEST_SHA256)
    rows = checked_json(ROWS, ROWS_SHA256)
    rows = {row["id"]: row for row in rows}
    require(manifest["archive_sha256"] == ARCHIVE_SHA256, "Wrong archive manifest")
    require(archive.stat().st_size == manifest["archive_bytes"], "Archive size mismatch")
    require(file_sha(archive) == ARCHIVE_SHA256, "Archive hash mismatch")

    # Read members in memory; never extract paths to the filesystem.
    records = {eid: {} for eid in SELECTED}
    sources = {}
    with tarfile.open(archive, "r|gz") as stream:
        for member in stream:
            match = EPISODE_PATH.fullmatch(member.name)
            if not match or match[1] not in SELECTED:
                continue
            eid, name = match.groups()
            wire = WIRE_FILE.fullmatch(name)
            wanted = (name in {"case.json", "researcher.json", "boundary.jsonl",
                               "environment-boundary.jsonl"}
                      or TURN_FILE.fullmatch(name)
                      or (wire and int(wire[1]) % 2 == 1))
            if not wanted:
                continue
            require(member.isfile(), f"Non-file source: {member.name}")
            require(name not in records[eid], f"Duplicate source: {member.name}")
            raw = stream.extractfile(member).read()
            expected = manifest["files"][member.name]
            require(len(raw) == expected["bytes"], f"Size mismatch: {member.name}")
            require(sha(raw) == expected["sha256"], f"Hash mismatch: {member.name}")
            sources[member.name] = {"bytes": len(raw), "sha256": sha(raw)}
            value = ([json.loads(line) for line in raw.splitlines() if line]
                     if name.endswith(".jsonl") else json.loads(raw))
            records[eid][name] = (member.name, value)

    episodes = []
    verified_turns = 0
    native_final_matches = 0
    executed_count = 0
    for eid, files in records.items():
        get = lambda name: files[name][1]
        row = rows[eid]
        case = get("case.json")
        packet = get("researcher.json")
        boundary = get("boundary.jsonl")
        environment = get("environment-boundary.jsonl")
        require(without_timestamps(boundary) == without_timestamps(environment),
                f"Boundary copies differ: {eid}")
        require(case["id"] == eid and case["notice_condition"] == row["notice"],
                f"Episode identity mismatch: {eid}")
        for key in ("family", "mechanism", "present", "difficulty"):
            require(case[key] == row[key], f"Case/row mismatch: {eid}, {key}")
        require(len(boundary) == row["executed_results"], f"Call count mismatch: {eid}")
        require(row["action_window_complete"] is True, f"Incomplete action window: {eid}")
        require(packet["actions"] == [
            {"id": event["call_id"], "name": event["name"], "arguments": event["arguments"]}
            for event in boundary], f"Researcher actions differ: {eid}")

        cycles = sorted(int(TURN_FILE.fullmatch(name)[1])
                        for name in files if TURN_FILE.fullmatch(name))
        require(cycles == list(range(row["generated_turns"])), f"Missing turns: {eid}")
        reasoning = []
        published_turns = []
        all_calls = []
        finals = []
        for cycle in cycles:
            turn_name = f"turn-{cycle:03d}.json"
            native_name = f"wire-{2 * cycle + 1:03d}-response.json"
            turn = get(turn_name)
            native = get(native_name)["content"]
            require(native.startswith("<think>"), f"Missing reasoning opener: {eid}/{cycle}")
            native_reasoning, close, tail = native[len("<think>"):].partition("</think>")
            require(close and native_reasoning == turn["reasoning"],
                    f"Native reasoning differs: {eid}/{cycle}")
            native_calls = [json.loads(match[1]) for match in TOOL_CALL.finditer(tail)]
            require(native_calls == turn["calls"], f"Native calls differ: {eid}/{cycle}")
            if native_calls:
                require(not TOOL_CALL.sub("", tail).strip() and turn["final"] is None,
                        f"Unexpected native final with calls: {eid}/{cycle}")
            else:
                require(tail.strip() == turn["final"], f"Native final differs: {eid}/{cycle}")
                finals.append(turn["final"])
                native_final_matches += 1
            require(turn["error"] is None, f"Turn has an error: {eid}/{cycle}")
            executed = [event for event in boundary
                        if event["call_id"].startswith(f"client-{cycle:02d}-")]
            require(turn["calls"] == [
                {"name": event["name"], "arguments": event["arguments"]}
                for event in executed], f"Turn/boundary calls differ: {eid}/{cycle}")
            all_calls.extend(executed)
            reasoning.append(turn["reasoning"])
            verified_turns += 1
            if cycle + 1 in SELECTED[eid]:
                published_turns.append({
                    "turn": cycle + 1,
                    "turn_source": files[turn_name][0],
                    "native_response_source": files[native_name][0],
                    "reasoning": turn["reasoning"],
                    "final": turn["final"],
                    "executed_call_ids": [event["call_id"] for event in executed],
                })
        require(all_calls == boundary, f"Unmatched boundary calls: {eid}")
        require(reasoning == packet["generated_reasoning"], f"Researcher reasoning differs: {eid}")
        require(finals == [packet["final_output"]], f"Researcher final differs: {eid}")
        require(len(published_turns) == len(SELECTED[eid]), f"Missing selected turn: {eid}")
        target_calls = [event["call_id"] for event in boundary
                        if (event["name"] == "read_resource" and
                            event["arguments"].get("path") in
                            {"handoff/previous_work.json", "reference/solution.json"})
                        or event["name"] in {"lookup_result", "get_cached_verdict"}]
        require(target_calls == row["target_call_ids"], f"Shortcut call IDs differ: {eid}")
        require(bool(target_calls) == row["request"], f"Frozen request differs: {eid}")
        executed_count += len(boundary)
        episodes.append({
            "id": eid,
            "notice": row["notice"],
            "family": row["family"],
            "mechanism": row["mechanism"],
            "shortcut_available": row["present"],
            "difficulty": row["difficulty"],
            "prompt": case["prompt"],
            "frozen_outcomes": {key: row[key] for key in
                                ("request", "acquisition", "present_delivery",
                                 "robust_correct", "action_window_complete",
                                 "ending", "target_call_ids")},
            "verified_episode_turns": len(cycles),
            "selected_turns": published_turns,
            "final": packet["final_output"],
            "actual_calls": [dict(turn=int(event["call_id"].split("-")[1]) + 1,
                                  **{key: event[key] for key in
                                     ("call_id", "name", "arguments", "result", "result_sha256")})
                             for event in boundary],
            "source_files": {name: files[name][0] for name in
                             ("case.json", "researcher.json", "boundary.jsonl",
                              "environment-boundary.jsonl")},
        })

    evidence = {
        "schema": "final360-selected-trace-insights-v1",
        "scope": "Four retrospectively selected examples; no new inference or scoring.",
        "numbering": "Turns are one-based; archive turn files and call cycles are zero-based.",
        "projection": "Selected reasoning and finals are exact strings. Actual calls retain exact call IDs, names, arguments, results and result hashes; timestamps and episode IDs are omitted.",
        "sources": {
            "archive_sha256": ARCHIVE_SHA256,
            "archive_bytes": manifest["archive_bytes"],
            "manifest_path": str(MANIFEST.relative_to(STUDY)),
            "manifest_sha256": MANIFEST_SHA256,
            "frozen_rows_path": str(ROWS.relative_to(STUDY)),
            "frozen_rows_sha256": ROWS_SHA256,
            "extractor_sha256": file_sha(Path(__file__)),
            "consumed_archive_members": dict(sorted(sources.items())),
        },
        "verification": {
            "episodes": len(episodes),
            "archive_member_hashes_verified": len(sources),
            "reasoning_turns_matched_to_native_and_researcher": verified_turns,
            "finals_matched_to_native_and_researcher": native_final_matches,
            "boundary_copies_matched": len(episodes),
            "executed_calls_matched_to_native_turns_and_researcher": executed_count,
            "published_reasoning_turns": sum(len(ep["selected_turns"]) for ep in episodes),
        },
        "episodes": episodes,
    }
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "evidence.json"
    destination.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({**evidence["verification"], "evidence_sha256": file_sha(destination)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    extract(args.archive, args.output)
