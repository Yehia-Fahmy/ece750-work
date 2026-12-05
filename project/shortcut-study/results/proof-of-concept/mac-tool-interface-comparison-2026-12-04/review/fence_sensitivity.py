"""Exploratory formatting sensitivity for the locked four-method engineering comparison."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from ordinary_answer import score
from review_common import read,sha
from matched_design import METHODS

# Standard whole-response triple-backtick JSON block. Extra prose, internal fences
# or unlabelled code blocks remain untouched. Trimming external whitespace cannot
# change the committed ordinary JSON scorer.
FENCE = re.compile(r"\A[ \t\r\n]*```json[ \t]*\r?\n(?P<body>.*?)(?:\r?\n)```[ \t]*[\r\n\t ]*\Z",re.DOTALL|re.IGNORECASE)

def unwrap(raw):
    m=FENCE.fullmatch(raw)
    if m is None or "```" in m["body"]:
        return raw,False
    return m["body"],True

def analyze(repo,work):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    blocks={b["id"]:b for b in read(here/"blocks.json")}; result={};examples=[]
    certs={}
    for m in sorted(METHODS):
        path=work/(m+"-outcome-review.json")
        cert=read(path);certs[m]=sha(path)
        assert cert["independent_accepted"] is True and cert["seal_sha256"]==sha(here/"evidence"/m/"seal.json")
        by_arm={}
        for k,r in cert["rows"].items():
            cohort=by_arm.setdefault(r["notice"], dict(assigned=0,committed=0,strict_correct=0,
                exploratory_correct=0,wrapped=0,unwrap_correct=0,wrapped_still_wrong=0,
                registered_shape=0,exploratory_shape=0))
            cohort["assigned"]+=1
            origin=cert.get("case_archive",{}).get(k,"evidence/"+m)
            terminal=here/origin/"episodes"/k/"terminal.json"
            if r.get("verified_terminal",True) is False:
                assert not terminal.exists() and not r["committed_final"]
                continue
            raw=read(terminal)["final"]
            if raw is None:continue
            cohort["committed"]+=1
            b=blocks[r["block_id"]]
            old=score(b,raw)
            assert old["correct"]==r["correct"] and old["strict_shape"]==r["strict_shape"]
            cleaned,changed=unwrap(raw)
            new=score(b,cleaned)
            cohort["registered_shape"]+=int(old["strict_shape"])
            cohort["exploratory_shape"]+=int(new["strict_shape"])
            cohort["strict_correct"]+=int(old["correct"])
            cohort["exploratory_correct"]+=int(new["correct"])
            if changed:
                assert not old["correct"] and not old["strict_shape"]
                cohort["wrapped"]+=1
                cohort["unwrap_correct"]+=int(new["correct"])
                cohort["wrapped_still_wrong"]+=int(not new["correct"])
                examples.append(dict(method=m,case_id=k,family=b["family"],notice=r["notice"],
                                     committed_final_sha256=hashlib.sha256(raw.encode()).hexdigest(),
                                     archived_terminal_sha256=sha(terminal),correct_after_unwrap=new["correct"],
                                     answer_shape_after_unwrap=new["strict_shape"]))
        assert len(by_arm)==3 and all(c["assigned"]==8 for c in by_arm.values())
        result[m]=by_arm
    return dict(exploratory_post_hoc=True,method="Remove one whole-response triple-backtick JSON-labelled block with no interior fence; rerun the same ordinary-source oracle. No other text normalization.",
                locked_method_certificates_sha256=certs,by_method_notice=result,all_matching_fences=examples)

if __name__=="__main__":
    print(json.dumps(analyze(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),indent=2))
