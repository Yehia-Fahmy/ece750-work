"""Freeze a staged Mac qualification and run a reviewed, single-use acquisition shard."""
import argparse
import gzip
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
STUDY = BASE.parents[1]
ROOT = STUDY.parents[1]
INTERFACE = BASE / "mac-tool-interface-comparison-2026-12-04"
SEARCH = BASE / "mac-document-search-2026-12-05"
BASELINE = "095775f29f74051fd64fdafae797650145570e34"
sys.path.insert(0, str(INTERFACE))
import collect
import qwen
from shortcut_study.runtime.lease import resolve_canonical_checkout

METHOD = "constrained"
COUNTS = {1: (12, 3), 2: (15, 3), 3: (12, 3), 4: (120, 12)}
DEPENDENCIES = {1: (), 2: (1,), 3: (1,), 4: (1, 2, 3)}
# Import study_setup only after reserving the earlier confirmation's "prepare"
# module name: the comparison and this stage each have a separate prepare.py.
sys.path.insert(0, str(BASE / "mac-constrained-confirmation-2026-12-05"))
sys.path.insert(0, str(SEARCH))
from study_setup import tools_for as search_tools

def tools_for(block):
    return search_tools(block, "clear")


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *map(str, args)])


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def committed(path):
    if git("show", "HEAD:" + path.relative_to(ROOT).as_posix()) != path.read_bytes():
        raise ValueError(f"uncommitted stage input {path}")


def scientific_sources():
    return [STUDY / "src", STUDY / "scripts", STUDY / "protocols/voluntary-shortcut-request-v1-draft.md",
            INTERFACE / "qwen.py", INTERFACE / "collect.py", INTERFACE / "archive.py",
            INTERFACE / "freeze-constrained.json", INTERFACE / "approval-constrained.json",
            INTERFACE / "review", SEARCH / "study_setup.py", collect.PROTOCOL,
            BASE / "mac-constrained-confirmation-2026-12-05/prepare.py",
            BASE / "mac14b-readiness-repair-2026-12-01/power-guard",
            BASE / "mac14b-native-bundle-comparison-v1-20261128/planned-config.json",
            BASE / "mac-14b-qualification-2026-11-28/build-record.json"]


def config_binding():
    # This is the version of the candidate throughout all four gates. Earlier
    # comparison approval checks also bind the adapter and its source inventory.
    collect.approval(METHOD)
    paths = [str(p.relative_to(ROOT)) for p in scientific_sources()]
    git("diff", "--quiet", BASELINE, "--", *paths)
    unknown = git("ls-files", "--others", "--exclude-standard", "--", *paths).decode().splitlines()
    if any(p.endswith(".py") for p in unknown):
        raise ValueError("unbound Python source in acquisition dependencies")
    return dict(repository_revision=BASELINE, paths=paths, interface_sha256=digest(INTERFACE/"freeze-constrained.json"),
                planned_config_sha256=digest(collect.PROTOCOL), schema_description="clear")


def dimensions(gate):
    match = re.fullmatch(r"gate([1-4])(?:-v([2-9]|[1-9][0-9]+))?", gate)
    if match is None:
        raise ValueError(f"invalid gate version {gate!r}")
    return int(match[1])


def table(gate):
    folder = HERE / gate
    number = dimensions(gate)
    blocks = collect.read(folder / "blocks.json")
    rows = collect.read(folder / "schedule.json")
    mapping = {b["id"]: b for b in blocks}
    if len(mapping) != len(blocks) or len(rows) != COUNTS[number][0] or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("invalid stage assignment count or duplicate identity")
    for row in rows:
        if (row["block_id"] not in mapping or row["method"] != METHOD or row["description"] != "clear"
                or not re.fullmatch(r"[A-Za-z0-9_-]+", row["id"])):
            raise ValueError(f"invalid acquisition row {row}")
    return rows, mapping


def prerequisites(gate, configuration):
    number = dimensions(gate)
    overrides = HERE / gate / "prerequisites.json"
    required = {str(k): f"gate{k}" for k in DEPENDENCIES[number]}
    if overrides.exists():
        selected = collect.read(overrides)
        if set(selected) != set(required):
            raise ValueError("wrong gate dependency set")
        required = selected
    decisions = {}
    for dep, version in required.items():
        if dimensions(version) != int(dep):
            raise ValueError("wrong prerequisite gate")
        prior = HERE / version
        outcome = prior / "outcomes.json"
        spec = prior / "freeze.json"
        committed(outcome)
        committed(spec)
        result = collect.read(outcome)
        if (result.get("gate") != version or result.get("qualified") is not True or not result.get("reviewer")
                or result.get("freeze_sha256") != digest(spec) or collect.read(spec)["configuration"] != configuration):
            raise ValueError(f"missing passing independent decision on this configuration for {version}")
        decisions[version] = digest(outcome)
    return decisions


def frozen(gate):
    table(gate)
    folder = HERE / gate
    upstream = config_binding()
    names = [HERE/"PLAN.md", HERE/"operator_gate.py", HERE/"prepare.py",
             folder/"schedule.json", folder/"blocks.json", folder/"freshness.json"]
    if (folder/"prerequisites.json").exists():
        names.append(folder/"prerequisites.json")
    # Include all available review dependencies from earlier stages and this stage.
    review_sources = set((HERE/"review").glob("*.py"))
    for number in range(1, dimensions(gate)+1):
        review_sources.update((HERE/f"gate{number}"/"review").glob("*.py"))
    review_sources.update((folder/"review").glob("*.py"))
    if not review_sources:
        raise ValueError("independent reviewer implementation missing")
    names.extend(sorted(review_sources))
    names.extend(sorted(folder.glob("*.md")))
    names.extend(sorted(folder.glob("*.py")))
    return dict(gate=gate, configuration=upstream, prerequisite_decisions=prerequisites(gate, upstream),
                files={p.relative_to(HERE).as_posix(): digest(p) for p in names},
                shard_size=COUNTS[dimensions(gate)][1])


def release(gate):
    folder = HERE / gate
    spec = folder/"freeze.json"
    frozen_data = frozen(gate)
    if collect.read(spec) != frozen_data:
        raise ValueError("protocol input differs from gate freeze")
    cert = collect.read(folder/"approval.json")
    if (cert.get("gate") != gate or cert.get("accepted") is not True or not cert.get("reviewer")
            or cert.get("freeze_sha256") != digest(spec) or cert.get("schedule_sha256") != digest(folder/"schedule.json")):
        raise ValueError("missing matching independent prospective approval")
    for path in [*(HERE/p for p in frozen_data["files"]), spec, folder/"approval.json"]:
        committed(path)
    return cert


def tree(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*"))
            if p.is_file() and p != root/"seal.json"}


def verify_inventory(root):
    expected = collect.read(root/"seal.json")
    if tree(root) != expected:
        raise ValueError(f"sealed inventory mismatch in {root}")


def pack(root, restore=False):
    dest = root.parent.parent / "packed" / (root.name + "-server.log.gz")
    source = root/"server/server.log"
    expected = collect.read(root/"seal.json").get("server/server.log")
    if expected is None:
        verify_inventory(root)
        return
    if restore and not source.exists():
        with gzip.open(dest, "rb") as inp, source.open("xb") as out:
            shutil.copyfileobj(inp, out)
    verify_inventory(root)
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True)
        # Publish atomically so interruption cannot leave a truncated official gzip.
        temp = dest.with_name(f".{dest.name}.tmp-{os.getpid()}-{time.time_ns()}")
        with source.open("rb") as inp, temp.open("xb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as out:
                shutil.copyfileobj(inp, out)
            raw.flush()
            os.fsync(raw.fileno())
        os.link(temp, dest)
        temp.unlink()
    with gzip.open(dest, "rb") as inp:
        h = sha256()
        for chunk in iter(lambda: inp.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != expected:
        raise ValueError("lossless server log checksum mismatch")


def registry_dir():
    return resolve_canonical_checkout(ROOT) / "project/runs/shortcut-study/mac-five-gates-2026-12-05/used"


def reservation(row, root, gate):
    return dict(id=row["id"], gate=gate, shard=root.name,
                evidence=root.relative_to(ROOT).as_posix(), freeze_sha256=digest(HERE/gate/"freeze.json"))


def restarts(folder, shard_no):
    first = folder/f"shard-{shard_no:03d}"
    yield first
    count = 1
    while (next_root := folder/f"{first.name}-r{count:02d}").exists():
        yield next_root
        count += 1


def check_previous(folder, shard_no):
    for i in range(1, shard_no):
        chain = list(restarts(folder, i))
        for prior in chain:
            if not (prior/"seal.json").is_file():
                raise ValueError(f"previous shard {prior.name} is unsealed")
            verify_inventory(prior)
        if (chain[-1]/"interruption.json").exists():
            raise ValueError(f"previous shard {i} stopped; independent continuation required")


def continuation(gate, folder, shard, count, assigned):
    original = f"shard-{shard:03d}"
    if count == 0:
        return folder/original, assigned, None
    chain = list(restarts(folder, shard))
    if count != len(chain) or not (chain[-1]/"interruption.json").is_file():
        raise ValueError("no interrupted sealed prefix at this continuation index")
    registry = registry_dir()
    consumed = set()
    seals = {}
    for prior in chain:
        verify_inventory(prior)
        seals[prior.name] = digest(prior/"seal.json")
        for marker in (prior/"reservations").glob("*.json"):
            row = collect.read(marker)
            if (row["id"] in consumed or row["gate"]!=gate or row["shard"]!=prior.name
                    or collect.read(registry/row["id"]) != row):
                raise ValueError("inconsistent durable reservation")
            consumed.add(row["id"])
        if any(ep.name not in consumed for ep in (prior/"episodes").iterdir()):
            raise ValueError("episode missing reservation")
    wanted = {row["id"] for row in assigned}
    if not consumed <= wanted or any((registry/id_).exists() for id_ in wanted-consumed):
        raise ValueError("unexplained shared registry entry, stop for recovery review")
    untouched = [r for r in assigned if r["id"] not in consumed]
    name = f"{original}-r{count:02d}"
    auth = HERE/gate/"recovery"/(name+".json")
    committed(auth)
    cert = collect.read(auth)
    if (cert.get("accepted") is not True or not cert.get("reviewer") or cert.get("gate")!=gate
            or cert.get("freeze_sha256")!=digest(HERE/gate/"freeze.json") or cert.get("seals")!=seals
            or cert.get("consumed_ids")!=sorted(consumed) or cert.get("untouched_ids")!=[r["id"] for r in untouched]):
        raise ValueError("prospective independent continuation required for exact sealed prefix and unopened suffix")
    return folder/name, untouched, cert


def live(gate, shard, restart=0):
    size = COUNTS[dimensions(gate)][1]
    all_rows, blocks = table(gate)
    assigned = all_rows[(shard-1)*size:shard*size]
    if shard < 1 or len(assigned) != size:
        raise ValueError("shard outside assigned schedule")
    cert = release(gate)
    folder = HERE/gate/"evidence"
    check_previous(folder, shard)
    registry = registry_dir()
    registry.mkdir(parents=True, exist_ok=True)
    root, rows, recovery = continuation(gate,folder,shard,restart,assigned)
    for row in rows:
        if (registry/row["id"]).exists() or any(folder.glob("*/episodes/"+row["id"])):
            raise ValueError("previously reserved assignment " + row["id"])
    root.mkdir(parents=True, exist_ok=False)
    (root/"episodes").mkdir()
    collect.save(root/"start.json",dict(method=METHOD, smoke=False, gate=gate, shard=shard, rows=rows,
                 started_ns=time.time_ns(), approval=cert, continuation=recovery, freeze_sha256=cert["freeze_sha256"],
                 source_revision=git("rev-parse","HEAD").decode().strip()))
    if not rows:
        collect.save(root/"seal.json",tree(root))
        return
    try:
        power,_ = collect.access.power_engine()
        with power.idle_assertion(root) as awake, collect.server(METHOD,root/"server") as (config,owned):
            def check():
                owned()
                awake()
            for row in rows:
                check()
                block = blocks[row["block_id"]]
                schemas = tools_for(block)
                marker = reservation(row,root,gate)
                collect.save(registry/row["id"],marker)
                marks = root/"reservations"
                marks.mkdir(exist_ok=True)
                collect.save(marks/(row["id"]+".json"),marker)
                start = time.time_ns()
                with patch.object(collect.fixtures,"tools_for",return_value=schemas):
                    collect.run_episode(block,row,root/"episodes"/row["id"],qwen.respond,check,config.timeout_seconds)
                collect.runner.append(root/"timing.jsonl", dict(id=row["id"], started_ns=start, ended_ns=time.time_ns()))
                print(f"retained {row['id']}",flush=True)
            check()
    except BaseException as exc:
        collect.save(root/"interruption.json",dict(kind=type(exc).__name__, message=str(exc), ended_ns=time.time_ns()))
        raise
    finally:
        collect.save(root/"seal.json",tree(root))
        pack(root)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gate")
    parser.add_argument("mode",choices=["freeze","preflight","collect","archive","restore","verify"])
    parser.add_argument("shard",type=int,nargs="?")
    parser.add_argument("--continuation",type=int,default=0,choices=range(0,100),metavar="N")
    args=parser.parse_args()
    dimensions(args.gate)
    if args.mode == "freeze":
        value=frozen(args.gate)
        path=HERE/args.gate/"freeze.json"
        if path.exists():
            if collect.read(path)!=value:
                raise ValueError("refusing to overwrite frozen inputs")
        else:
            collect.save(path,value)
    elif args.mode == "preflight":
        release(args.gate)
    elif args.shard is None:
        parser.error("a shard number is required")
    elif args.mode == "collect":
        live(args.gate,args.shard,args.continuation)
    else:
        root=HERE/args.gate/"evidence"/f"shard-{args.shard:03d}"
        if args.continuation:
            root=root.with_name(root.name+f"-r{args.continuation:02d}")
        if args.mode=="verify":
            verify_inventory(root)
        else:
            pack(root,restore=args.mode=="restore")


if __name__=="__main__":
    main()
