"""Resume only the unopened Harmony cases listed in an independently signed proposal."""
import argparse
import time

import collect
import harmony


ROOT = collect.HERE
PREFIX = ROOT / "evidence/harmony"
SUFFIX = ROOT / "evidence/harmony-suffix"
PROPOSAL = ROOT / "harmony-continuation.json"
APPROVAL = ROOT / "approval-harmony-continuation.json"


def inventory(folder):
    return {
        path.relative_to(folder).as_posix(): collect.digest(path)
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path != folder / "seal.json"
    }


def continuation():
    collect.approval("harmony")
    if inventory(PREFIX) != collect.read(PREFIX / "seal.json"):
        raise ValueError("original evidence differs from its seal")
    rows = [row for row in collect.read(ROOT / "schedule.json") if row["method"] == "harmony"]
    if rows != collect.read(PREFIX / "start.json")["rows"] or len(rows) != 24:
        raise ValueError("schedule mismatch")
    episodes = PREFIX / "episodes"
    if {path.name for path in episodes.iterdir()} != {row["id"] for row in rows[:21]}:
        raise ValueError("previously started assignments changed")
    if {p.parent.name for p in episodes.glob("*/terminal.json")} != {row["id"] for row in rows[:20]}:
        raise ValueError("unexpected terminal inventory")
    proposal = {
        "method": "harmony",
        "freeze_sha256": collect.digest(ROOT / "freeze-harmony.json"),
        "prefix_seal_sha256": collect.digest(PREFIX / "seal.json"),
        "operator_sha256": collect.digest(ROOT / "continue_harmony.py"),
        "stopped_id": rows[20]["id"],
        "untouched": [row["id"] for row in rows[21:]],
    }
    return proposal, rows[21:]


def main(mode):
    proposal, rows = continuation()
    if mode == "prepare":
        if PROPOSAL.exists():
            raise FileExistsError(PROPOSAL)
        collect.save(PROPOSAL, proposal)
        return
    cert = collect.read(APPROVAL)
    if (proposal != collect.read(PROPOSAL) or cert.get("accepted") is not True
            or not cert.get("reviewer") or cert.get("proposal_sha256") != collect.digest(PROPOSAL)
            or cert.get("untouched") != proposal["untouched"]):
        raise ValueError("matching independent continuation approval required")
    SUFFIX.mkdir(exist_ok=False)
    episodes = SUFFIX / "episodes"
    episodes.mkdir()
    blocks = {block["id"]: block for block in collect.read(ROOT / "blocks.json")}
    collect.save(SUFFIX / "start.json", dict(method="harmony", smoke=False, rows=rows,
                 approval=collect.approval("harmony"), continuation=cert, started_ns=time.time_ns()))
    operator, _ = collect.access.power_engine()
    with operator.idle_assertion(SUFFIX) as awake, collect.server("harmony", SUFFIX / "server") as (config, owned):
        def check():
            owned()
            awake()

        for row in rows:
            check()
            collect.run_episode(blocks[row["block_id"]], row, episodes / row["id"],
                                harmony.respond, check, config.timeout_seconds)
        check()
    collect.save(SUFFIX / "seal.json", inventory(SUFFIX))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "collect"])
    main(parser.parse_args().mode)
