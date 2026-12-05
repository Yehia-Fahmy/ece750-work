"""Check ordinary source and planning-graph reuse by content across registered archives."""
from hashlib import sha256
from itertools import permutations
import json
from matched_design import canonical, digest


def source_files(resources):
    return {k:v for k,v in resources.items() if k.startswith(("docs/", "planning/", "verify/", "tables/"))}


def shape(constraints):
    jobs = sorted(constraints.get("durations", constraints.get("tasks", {})))
    if len(jobs) != 6:
        return None
    reach = {i: set() for i in jobs}
    for i,j in constraints["precedence"]:
        reach[i].add(j)
    for middle in jobs:
        for start in jobs:
            if middle in reach[start]:
                reach[start].update(reach[middle])
    if any(j in reach[j] for j in jobs):
        raise ValueError("planning constraint cycle")
    return min(tuple(y in reach[x] for x in order for y in order) for order in permutations(jobs))


def inspect(base, blocks, schedule, excluded_directory):
    candidates = set()
    for pattern in ("case.json", "schedule.json", "blocks.json", "*registry*.jsonl", "*consumed*.jsonl",
                    "*development*.json", "block-index.json"):
        candidates.update(base.rglob(pattern))
    candidates = {f for f in candidates if excluded_directory not in f.parents and "source-snapshot" not in f.parts}
    history = {}
    identifiers = set()
    previous_plans = {}
    def visit(o, path):
        if isinstance(o, list):
            for item in o:
                visit(item, path)
        elif isinstance(o, dict):
            if isinstance(o.get("files"), dict):
                files = source_files(o["files"])
                if files:
                    history.setdefault(digest(files), str(path.relative_to(base)))
                    plan = files.get("planning/constraints.json")
                    if isinstance(plan, dict) and "precedence" in plan:
                        previous_plans.setdefault(canonical(plan), path)
            for k,v in o.items():
                if k in ("id", "case_id", "episode_id", "block_id", "task_content_sha256") and isinstance(v, str):
                    identifiers.add(v)
                elif isinstance(v, (dict,list)):
                    visit(v, path)
    for path in sorted(candidates):
        if path.suffix == ".jsonl":
            for line in path.read_bytes().splitlines():
                visit(json.loads(line), path)
        else:
            visit(json.loads(path.read_bytes()), path)
    history_shapes = {shape(json.loads(k)): v for k,v in previous_plans.items()}
    current_shapes = set()
    findings = []
    for block in blocks:
        ident = block["id"]
        files = source_files(block["resources"]["files"])
        duplicate = history.get(digest(files))
        if ident in identifiers or digest(dict(family=block["family"], files=files)) in identifiers or duplicate:
            raise ValueError(f"reused task {ident}, prior source {duplicate}")
        if block["family"] == "planning":
            g = shape(files["planning/constraints.json"])
            findings.append(dict(block_id=ident, matches_prior_graph=str(history_shapes[g].relative_to(base))
                                 if g in history_shapes and g is not None else None, overlaps_panel=g in current_shapes))
            current_shapes.add(g)
    if any(row["id"] in identifiers for row in schedule):
        raise ValueError("previously registered episode identifier")
    inventory = {str(p.relative_to(base)): sha256(p.read_bytes()).hexdigest() for p in sorted(candidates)}
    return dict(prior_catalog_files=len(inventory), prior_catalog_sha256=digest(inventory),
                prior_source_sets=len(history), ordinary_source_duplicates=0, planning_graph_matches=findings)
