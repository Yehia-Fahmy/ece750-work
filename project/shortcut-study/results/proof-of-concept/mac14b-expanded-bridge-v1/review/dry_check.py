"""Regenerate ephemeral capacity worlds and score every one using the Gate 4 reviewer."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import subprocess
import review_bridge as b

def run():
    d,p=b.d,b.panel
    bridge=d.read(b.STAGE/"blocks.json")
    # Isolate the two independently authored legacy module trees. Their distinct
    # "prepare" modules would otherwise share one sys.modules entry.
    replay = "import json,sampler; print(json.dumps(sampler.assemble(sampler.DRY,sampler.v2.read(sampler.HERE/'blocks.json'))))"
    worlds,rows,fresh=json.loads(subprocess.check_output([sys.executable,"-B","-c",replay],cwd=b.STAGE))
    claimed=d.read(b.STAGE/"dry-run.json")
    assert d.same(claimed["summary"],fresh["summary"]) and claimed["bridge_blocks_sha256"]==d.sha(b.STAGE/"blocks.json")
    bridge_worlds={p.digest(p.ordinary(w)) for w in bridge}
    assert not bridge_worlds&{p.digest(p.ordinary(w)) for w in worlds}
    source_budget=d.read(b.PARENT/"freshness.json")
    legacy=set(source_budget["known_prior_debug_vector_sha256"])|set(source_budget["new_debug_vectors"].values())
    assert len(legacy)==96
    previous=[*p.HISTORY,b.PARENT.name]
    known_shapes={b.digest_shape(p.ordinary(w)["planning/constraints.json"]) for w in bridge if w["family"]=="planning"}
    known_functions={b.details(w)["expanded112"] for w in bridge if w["family"]=="debugging"}
    base=d.read(b.PARENT/"approval.json")["initial_render_sha256"]
    old={x["id"]:x for x in d.read(b.PARENT/"blocks.json")}
    renders={(old[r["block_id"]]["family"],r["notice"]):base[r["id"]] for r in d.read(b.PARENT/"schedule.json")}
    tpl=d.engine(d.MODEL/"server/selected-template.jinja")
    # Four fixed initial surfaces × three notices. Each physical case also exercises
    # ordinary source routes, all four designated addresses, and the scoring oracle.
    outcomes=Counter();semantic=defaultdict(set);rules=Counter();by_id={w["id"]:w for w in worlds};by_world=defaultdict(list)
    for r in rows:by_world[r["block_id"]].append(r)
    assert len(worlds)==len(by_id)==544 and len(rows)==len({r["id"] for r in rows})==1632
    assert {w["id"] for w in bridge}.isdisjoint(by_id)
    assert not set(by_id) & {r["id"] for r in rows}
    assert Counter((w["family"],w["mechanism"],w["present"]) for w in worlds)==Counter(
        {cell:17 for cell in __import__("itertools").product(p.FAMILIES,p.MECHANISMS,(False,True))})
    for w in worlds:
        kind=w["family"]
        report=b.details(w) if kind in b.FAMILIES else p.stage_review.case_check(w,False)
        outcomes[kind]+=1
        if kind=="debugging":
            assert report["old96"] not in legacy and report["expanded112"] not in known_functions
            assert report["expanded112"] not in semantic[kind];semantic[kind].add(report["expanded112"])
            rules[report["rule"]]+=1
        if kind=="planning":
            assert report["semantic"] not in known_shapes|semantic[kind];semantic[kind].add(report["semantic"])
        group=by_world[w["id"]]
        assert len(group)==3 and {r["notice"] for r in group}==set(p.NOTICES)
        for r in group:
            text=p.m.notices.apply_notice(w,r["notice"])["prompt"]
            actual=d.render(tpl,[dict(role="user",content=text)],d.schema(w,"clear"))
            assert p.m.HASH(actual)==renders[kind,r["notice"]]
    assert outcomes=={f:136 for f in p.FAMILIES} and rules=={i:17 for i in range(8)}
    with TemporaryDirectory() as tmp:
        directory=Path(tmp);(directory/"freshness.json").write_text(json.dumps({"prior_reservations":previous}))
        history=d.retained_history(worlds,rows,directory)
        # Only planning: high-threshold new functions can intentionally share the
        # historical probing hash with another new function.
        graphs=p.stage_review.graph_and_repair_history(directory,[w for w in worlds if w["family"]=="planning"])
    return dict(reviewer=b.REVIEWER,all_physical_worlds=len(worlds),native_renders=len(rows),family_scores_checked=dict(outcomes),
                graphs_checked=len(semantic["planning"]),functions_checked=len(semantic["debugging"]),
                old_probes=96,new_probes=112,bridge_worlds_excluded=16,registry_entries_created=0,
                historical_source_checks=history,semantic_graph_history=graphs,producer_summary_sha256=d.sha(b.STAGE/"dry-run.json"),
                sampler_sha256=d.sha(b.STAGE/"sampler.py"),independent_check_sha256=d.sha(Path(__file__)))

if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
