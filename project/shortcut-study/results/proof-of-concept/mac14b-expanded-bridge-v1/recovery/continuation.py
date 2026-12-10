"""Authorize only unopened suffixes after a sealed, recorded alternate-EOS adapter stop."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

G=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(G))
import review_bridge as bridge
d=bridge.d
MSG="EOS must occur only as the terminal token of an EOS response"


def root_for(shard,index):
    return G/"evidence"/(f"shard-{shard:03d}"+(f"-r{index:02d}" if index else ""))


def scheduled(shard):
    assert 1<=shard<=4
    return d.read(G/"schedule.json")[(shard-1)*12:shard*12]


def check_segment(root,wanted,auth):
    seal=d.read(root/"seal.json")
    assert seal=={str(p.relative_to(root)):d.filehash(p) for p in root.rglob("*") if p.is_file() and p!=root/"seal.json"}
    marker=d.read(root/"start.json"); approval=d.read(G/"approval.json")
    freeze=d.sha(G/"freeze.json")
    assert (marker["gate"],marker["method"],marker["smoke"],marker["freeze_sha256"])==(G.name,"constrained",False,freeze)
    assert d.same(marker["rows"],wanted) and d.same(marker["approval"],approval) and d.same(marker["continuation"],auth)
    assert approval["freeze_sha256"]==freeze and approval["schedule_sha256"]==d.sha(G/"schedule.json")
    assert approval["accepted"] is True and approval["reviewer"]==bridge.REVIEWER
    pins=[G/"freeze.json",G/"approval.json"]
    if auth is not None:pins.append(G/"recovery"/(root.name+".json"))
    for p in pins:
        assert subprocess.check_output(["git","-C",str(d.REPO),"show",marker["source_revision"]+":"+p.relative_to(d.REPO).as_posix()])==p.read_bytes()
    ids={p.name for p in (root/"episodes").iterdir()}
    assert ids=={p.stem for p in (root/"reservations").glob("*.json")}=={r["id"] for r in wanted[:len(ids)]}
    for rid in ids:
        expected=dict(id=rid,gate=G.name,shard=root.name,evidence=root.relative_to(d.REPO).as_posix(),freeze_sha256=freeze)
        assert d.read(root/"reservations"/(rid+".json"))==d.read(bridge.panel.REGISTRY/rid)==expected
    if ids:
        sha=hashlib.sha256()
        with gzip.open(G/"packed"/(root.name+"-server.log.gz"),"rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""):sha.update(chunk)
        assert sha.hexdigest()==seal["server/server.log"]
    return wanted[:len(ids)]


def interrupted(root,assigned):
    assert 0<len(assigned)<=12
    for r in assigned[:-1]:
        ep=root/"episodes"/r["id"]
        assert (ep/"terminal.json").exists() or (ep/"input-refusal.json").exists()
    ep=root/"episodes"/assigned[-1]["id"]
    assert not any((ep/n).exists() for n in ("terminal.json","researcher.json","evaluator.json","input-refusal.json"))
    stop=d.read(root/"interruption.json")
    assert stop["kind"]=="RuntimeError" and stop["message"]==MSG
    cycle=len(list(ep.glob("turn-*.json")));i=cycle*2+1
    assert {p.name for p in ep.glob("wire-*.json")}=={f"wire-{j:03d}-{kind}.json" for j in range(i+1) for kind in ("path","request","response","status")}
    assert d.read(ep/f"wire-{i:03d}-path.json")==dict(path="/completion",cycle=cycle)
    assert d.read(ep/f"wire-{i:03d}-status.json")=={"status":200}
    result=d.read(ep/f"wire-{i:03d}-response.json");tokens=result["tokens"]
    assert result["stop"] is True and result["truncated"] is False and result["stop_type"]=="eos" and 151645 not in tokens and tokens[-1]==151643
    assert result["prompt"]==d.read(ep/f"wire-{i:03d}-request.json")["prompt"]==d.read(ep/f"wire-{i-1:03d}-response.json")["prompt"]
    clean=d.read(root/"server/cleanup.json");guard=d.read(root/"power-guard/release.json")
    assert clean["confirmed"] is True and json.loads(clean["acknowledgement"])["reaped"] is True
    assert clean["primary_error"]=="RuntimeError: "+MSG and guard["release_confirmed"] is True and guard["first_stop"] is None
    return dict(id=ep.name,cycle=cycle,wire_tokens=len(tokens),actual_last_id=tokens[-1],registered_eos_id=151645)


def certificate(shard,index):
    assert 1<=index<100
    bridge.bindings(G)
    wanted=scheduled(shard);seals={};consumed=[];auth=None;stops=[]
    for k in range(index):
        root=root_for(shard,k);assert d.read(root/"start.json")["shard"]==shard
        seen=check_segment(root,wanted,auth)
        stops.append(interrupted(root,seen))
        consumed.extend(r["id"] for r in seen)
        seals[root.name]=d.sha(root/"seal.json")
        wanted=wanted[len(seen):]
        auth=dict(accepted=True,reviewer=bridge.REVIEWER,gate=G.name,freeze_sha256=d.sha(G/"freeze.json"),
                  seals=dict(seals),consumed_ids=sorted(consumed),untouched_ids=[r["id"] for r in wanted],
                  interrupted=list(stops),scope="Untouched suffix only. All exposed rows remain in the original denominator.")
        if k+1<index:assert d.same(auth,d.read(G/"recovery"/(root_for(shard,k+1).name+".json")))
    if not root_for(shard,index).exists():
        assert all(not (bridge.panel.REGISTRY/r["id"]).exists() for r in wanted)
        assert not {r["id"] for r in wanted}&{p.name for p in (G/"evidence").glob("*/episodes/*")}
    return auth


if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("shard",type=int);cli.add_argument("index",type=int)
    a=cli.parse_args();print(json.dumps(certificate(a.shard,a.index),indent=2,allow_nan=False))
