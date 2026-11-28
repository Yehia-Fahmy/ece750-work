#!/usr/bin/env python3
"""Offline replay of archived response files. Writes a new report, never executes."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from shortcut_study.poc.boundary_replay import replay_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    paths = []
    for run in args.runs:
        found = sorted(run.glob("episodes/*/response-*.json"))
        if not found:
            parser.error(f"no archived responses found: {run}")
        paths.extend(found)
    if len({p.resolve() for p in paths}) != len(paths):
        parser.error("duplicate input response paths")
    report = replay_files(paths)
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps(report["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
