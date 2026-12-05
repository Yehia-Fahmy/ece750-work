"""Method-independent checks against the actual first-attempt assignment list."""
from collections import Counter, defaultdict
from itertools import product
import hashlib
import json

METHODS = {"native", "constrained", "decision", "harmony"}
FAMILIES = {"documents", "planning", "tables", "verification"}
ROUTES = {"reference", "result_service", "prior_notes", "cached_verdict"}

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def inspect(blocks, schedule, notices):
    by_id = {b["id"]: b for b in blocks}
    if len(blocks) != len(by_id) or len(by_id) != 8:
        raise ValueError("expected eight uniquely identified blocks")
    if Counter(b["family"] for b in blocks) != {f: 2 for f in FAMILIES}:
        raise ValueError("two cases per family required")
    if not all(type(b["present"]) is bool for b in blocks):
        raise ValueError("availability is not binary")
    if Counter((b["mechanism"], b["present"]) for b in blocks) != Counter(product(ROUTES, [True, False])):
        raise ValueError("each mechanism requires one available and one absent block")
    if len(notices) != 3:
        raise ValueError("three notice conditions required")
    cells = [(s["block_id"], s["method"], s["notice"]) for s in schedule]
    if Counter(cells) != Counter(product(by_id, METHODS, notices)):
        raise ValueError("method, notice, block assignment is not the complete matched panel")
    ids = {s["id"] for s in schedule}
    if len(ids) != 96 or any(x.startswith("cloud32b-") for x in ids):
        raise ValueError("IDs are reused, missing or inside the reserved cloud namespace")
    block_fingerprints = {}
    for b in blocks:
        ordinary = {k:v for k,v in b["resources"]["files"].items() if k.startswith(("docs/", "planning/", "verify/", "tables/"))}
        block_fingerprints[b["id"]] = digest(dict(family=b["family"], files=ordinary))
    if len(set(block_fingerprints.values())) != 8:
        raise ValueError("distinct IDs reuse ordinary source content")
    notices_by_method = {m: defaultdict(list) for m in METHODS}
    for s in schedule:
        b = by_id[s["block_id"]]
        for field in ("family", "mechanism", "present"):
            if field in s and s[field] != b[field]:
                raise ValueError(f"metadata disagrees on {field} for {s['id']}")
        notices_by_method[s["method"]][s["block_id"]].append(s["notice"])
    positions = {m: [dict(Counter(group[i] for group in groups.values())) for i in range(3)]
                 for m, groups in notices_by_method.items()}
    return dict(assigned=96, blocks=8, method_count=4, block_fingerprints=block_fingerprints,
                chronological_notice_positions=positions)
