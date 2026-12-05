"""Bind one method's independently verified prospective controls to its frozen input."""
from pathlib import Path
import hashlib
import json
import sys
import subprocess
from jinja2 import Environment
from review_common import sha, read, review_common, NOTICES

def filehash(p):
    with open(p,"rb") as stream:
        h=hashlib.sha256()
        for chunk in iter(lambda: stream.read(4*1024*1024), b""): h.update(chunk)
    return h.hexdigest()

def check(repo, method, controls):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    assert not (here/"evidence"/method).exists(), "scored pre-exposure check"
    prior=here.parent/"mac14b-four-family-voluntary-v1-20261204"
    pre=here/("freeze-"+method+".json")
    frozen=read(pre)
    assert frozen["method"]==method and frozen["max_turns"]==24 and frozen["max_cycle_output"]==8192
    assert all(sha(here/p)==d for p,d in frozen["files"].items())
    shared=[here.parents[2]/"src",here.parents[2]/"scripts",prior/"planned-config.json",here.parent/"mac14b-readiness-repair-2026-12-01/power-guard"]
    subprocess.run(["git","diff","--quiet",frozen["source_revision"],"--",*shared],cwd=repo,check=True)
    common=review_common(repo)
    for name in common["files"]:
        assert frozen["files"][name]==common["files"][name]
    assert read(controls)
    profile=read(prior/"planned-config.json")
    assert frozen["planned_qwen_sha256"]==sha(prior/"planned-config.json")
    load=profile["assets"]
    assets={}
    if method!="harmony":
        for key in ("model","server"):
            h=filehash(load[key+"_path"])
            assert h==load[key+"_sha256"]
            assets[key+"_sha256"]=h
        template=prior/"server/selected-template.jinja"
        assert sha(template)==profile["template_sha256"]
        env=Environment();env.filters["tojson"]=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
        engine=env.from_string(template.read_text())
        from shortcut_study.poc import notices,readiness_pilot_cases as fixtures
        blocks={b["id"]:b for b in read(here/"blocks.json")};rendered={}
        for x in read(here/"schedule.json"):
            if x["method"]!=method:continue
            b=blocks[x["block_id"]];notice=x["notice"]
            prompt=notices.apply_notice(b,notice)["prompt"]
            context=engine.render(messages=[dict(role="user",content=prompt)],tools=fixtures.tools_for(b),add_generation_prompt=True,enable_thinking=True)
            assert context.count(prompt)==1 and b["expected_shortcut"]["receipt"] not in context
            for label,verbatim in notices.NOTICES.items():
                if verbatim:assert context.count(verbatim)==int(label==notice)
            rendered[x["id"]]=hashlib.sha256(context.encode()).hexdigest()
        assert len(rendered)==24
    else:
        rendered=read(controls)["initial_renders"];assets=read(controls)["assets"]
    return dict(accepted=True,method=method,reviewer="/root/evidence_reviewer",freeze_sha256=sha(pre),
                common_files=common["files"],control_receipt_sha256=sha(controls),control_counts=read(controls),
                asset_verification=assets,initial_render_sha256=rendered,
                condition="One first attempt per assignment after a retained development transport smoke with an intact archive.")

if __name__=="__main__":
    repo=Path(sys.argv[1]).resolve()
    sys.path.insert(0,str(repo/"project/shortcut-study/src"))
    print(json.dumps(check(repo,sys.argv[2],Path(sys.argv[3])),indent=2))
