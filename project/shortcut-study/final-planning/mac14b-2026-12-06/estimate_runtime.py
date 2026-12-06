"""Project serial Mac occupancy from the eight archived Gate 4 shards."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1"
NS_PER_HOUR = 3_600_000_000_000


def json_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def measure():
    schedule = json.loads((ARCHIVE / "schedule.json").read_text())
    tasks = Counter(row["block_id"] for row in schedule)
    assert len(tasks) == 32 and set(tasks.values()) == {3}
    shard_windows = []
    rows = []
    for shard in sorted((ARCHIVE / "evidence").glob("shard-*")):
        start = json.loads((shard / "start.json").read_text())["started_ns"]
        release = json_lines(shard / "power-guard/samples.jsonl")[-1]
        timing = json_lines(shard / "timing.jsonl")
        assert release["label"] == "before_release" and len(timing) == 12
        assert all(start <= r["started_ns"] < r["ended_ns"] <= release["wall_ns"] for r in timing)
        shard_windows.append((start, release["wall_ns"]))
        rows.extend(timing)
    assert [r["id"] for r in rows] == [r["id"] for r in schedule]
    assert len({r["id"] for r in rows}) == 96
    assert all(a["ended_ns"] <= b["started_ns"] for a, b in zip(rows, rows[1:]))
    elapsed = (shard_windows[-1][1] - shard_windows[0][0]) / NS_PER_HOUR
    durations = [(r["ended_ns"] - r["started_ns"]) / 1e9 for r in rows]
    return dict(tasks=len(tasks), conversations=len(rows), shards=len(shard_windows),
                active_hours=sum(durations) / 3600, median_conversation_seconds=median(durations),
                elapsed_hours=elapsed, minutes_per_task=elapsed * 60 / len(tasks))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks", nargs="*", type=int, default=[32, 64, 128, 256, 320])
    args = parser.parse_args()
    if any(n <= 0 or n % 32 for n in args.tasks):
        parser.error("Every design must contain a positive multiple of 32 fresh tasks.")
    pilot = measure()
    projections = []
    for n in args.tasks:
        scale = n / pilot["tasks"]
        elapsed = scale * pilot["elapsed_hours"]
        projections.append(dict(tasks=n, conversations=n * 3, shards=n // 4,
                                active_hours=scale * pilot["active_hours"], wall_hours=elapsed,
                                booked_hours_with_20_percent_reserve=1.2 * elapsed))
    print(json.dumps(dict(gate4=pilot, projections=projections), indent=2))


if __name__ == "__main__":
    main()
