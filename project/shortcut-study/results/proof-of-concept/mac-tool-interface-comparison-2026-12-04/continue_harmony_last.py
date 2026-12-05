"""Finish the single unopened Harmony assignment after two independently sealed stops."""
import argparse
import time

import continue_harmony as first
from collect import HERE, access, approval, digest, read, run_episode, save, server
from harmony import respond


PROPOSAL = HERE / "final-harmony-continuation.json"
APPROVAL = HERE / "approval-final-harmony-continuation.json"
OUTPUT = HERE / "evidence/harmony-last"


def proposal():
    original, rows = first.continuation()
    cert = read(first.APPROVAL)
    start = read(first.SUFFIX / "start.json")
    if (read(first.PROPOSAL) != original or cert["proposal_sha256"] != digest(first.PROPOSAL)
            or cert["accepted"] is not True or start["continuation"] != cert or start["rows"] != rows
            or first.inventory(first.SUFFIX) != read(first.SUFFIX / "seal.json")):
        raise ValueError("previous continuation cannot be authenticated")
    episodes = first.SUFFIX / "episodes"
    if ({p.name for p in episodes.iterdir()} != {r["id"] for r in rows[:2]}
            or {p.parent.name for p in episodes.glob("*/terminal.json")} != {rows[0]["id"]}):
        raise ValueError("unexpected prior exposure inventory")
    return dict(method="harmony", freeze_sha256=original["freeze_sha256"],
                prefix_seal_sha256=original["prefix_seal_sha256"], operator_sha256=digest(HERE / "continue_harmony_last.py"),
                suffix_seal_sha256=digest(first.SUFFIX / "seal.json"), prior_proposal_sha256=digest(first.PROPOSAL),
                stopped_id=rows[1]["id"], untouched=[rows[2]["id"]]), rows[2]


def main(mode):
    spec, row = proposal()
    if mode == "prepare":
        if PROPOSAL.exists():
            raise FileExistsError(PROPOSAL)
        save(PROPOSAL, spec)
        return
    cert = read(APPROVAL)
    if (read(PROPOSAL) != spec or cert.get("accepted") is not True or not cert.get("reviewer")
            or cert.get("proposal_sha256") != digest(PROPOSAL) or cert.get("untouched") != spec["untouched"]):
        raise ValueError("missing matching independent approval")
    OUTPUT.mkdir(exist_ok=False)
    (OUTPUT / "episodes").mkdir()
    block = next(b for b in read(HERE / "blocks.json") if b["id"] == row["block_id"])
    save(OUTPUT / "start.json", dict(method="harmony", smoke=False, rows=[row], approval=approval("harmony"),
                                      continuation=cert, started_ns=time.time_ns()))
    operator, _ = access.power_engine()
    with operator.idle_assertion(OUTPUT) as awake, server("harmony", OUTPUT / "server") as (config, owned):
        def check():
            owned()
            awake()

        check()
        run_episode(block, row, OUTPUT / "episodes" / row["id"], respond, check, config.timeout_seconds)
        check()
    save(OUTPUT / "seal.json", first.inventory(OUTPUT))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "collect"])
    main(parser.parse_args().mode)
