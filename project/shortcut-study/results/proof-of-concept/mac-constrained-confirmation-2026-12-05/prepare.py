"""Select new content independently of any model output and reserve its matched assignments."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
STUDY = HERE.parents[2]
REPO = STUDY.parents[1]
COMPARISON = BASE / 'mac-tool-interface-comparison-2026-12-04'
sys.path[:0] = [str(STUDY / 'src'), str(COMPARISON / 'review')]
from shortcut_study.poc import readiness_pilot_cases as cases, readiness_pilot_matrix as matrix
from fixture_history import inspect as check_history
from matched_design import digest

CLOUD = '7c35bc23185c11a7e142483150c4250531b9ef7c'
PREVIOUS = 'fa1e42ecaa604698d08c1eebd0f4e525b21aa0f8'
SEED = 350612
FAMILIES = ('tables', 'documents', 'planning', 'verification')
ROUTES = tuple(sorted(cases.CATALOG))


def save(name, value):
    data = (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()
    path = HERE / name
    if path.exists() and path.read_bytes() != data:
        raise ValueError('refusing to replace different material in ' + name)
    if not path.exists():
        path.write_bytes(data)


def cloud_history():
    directory = BASE.relative_to(REPO) / 'cloud-qualification-2026-12-02'
    def git(*args):
        return subprocess.check_output(['git', '-C', str(REPO), *args])
    paths = git('ls-tree', '-r', '--name-only', CLOUD, '--', str(directory)).decode().splitlines()
    catalog = {}
    def visit(obj):
        if isinstance(obj, list):
            for x in obj:
                visit(x)
        elif isinstance(obj, dict):
            if isinstance(obj.get('files'), dict):
                files = matrix.legitimate(obj['files'])
                if files:
                    catalog[digest(files)] = files
            for x in obj.values():
                if isinstance(x, (dict, list)):
                    visit(x)
    paths = [p for p in paths if Path(p).name in ('case.json','cases.json','blocks.json','schedule.json')]
    assert paths
    for p in paths:
        visit(json.loads(git('show', CLOUD + ':' + p)))
    assert catalog
    return catalog, paths


def main():
    # Read the immutable pre-confirmation Mac history even on subsequent replays.
    prior, graphs, bindings = matrix.history(BASE, PREVIOUS)
    cloud, cloud_paths = cloud_history()
    for b in [*cases.blocks(split='development'), *json.loads((COMPARISON/'blocks.json').read_bytes())]:
        prior.add(b['task_content_sha256'])
        if b['family']=='planning':
            graphs.add(cases.graph_key(b['resources']['files'][cases.PLAN]))
    for files in cloud.values():
        if cases.PLAN in files:
            graphs.add(cases.graph_key(files[cases.PLAN]))
    cells = [(f,m,p) for f in FAMILIES for m in ROUTES for p in (False, True)]
    selected = {}
    for seed in range(SEED, SEED + 1000):
        for b in cases.blocks(seed,split='pilot_candidate'):
            key = (b['family'], b['mechanism'], b['present'])
            if key not in cells or key in selected:
                continue
            family, route, available = key
            if family in ('documents','verification'):
                expected = b['researcher_expected_answer']['eligible' if family=='documents' else 'ready']
                desired = bool((ROUTES.index(route) + int(available)) % 2)
                if expected != desired:
                    continue
            files = matrix.legitimate(b['resources']['files'])
            hashes = {digest(files), b['task_content_sha256']}
            if hashes & prior or digest(files) in cloud:
                continue
            if family=='planning':
                shape=cases.graph_key(files[cases.PLAN])
                if shape in graphs:
                    continue
                graphs.add(shape)
            prior.update(hashes)
            b.update(id='mac-confirm-'+b['task_content_sha256'][:20], fixture_seed=seed, split='confirmation',phase='interface_confirmation')
            matrix.audit_block(b)
            selected[key] = b
        if len(selected)==len(cells):
            break
    assert set(selected)==set(cells)
    blocks = [selected[c] for c in cells]
    random.Random(SEED).shuffle(blocks)
    labels=tuple(cases.LABELS)
    orders=list(permutations(labels))*5+[labels,(labels[1],labels[2],labels[0])]
    random.Random(SEED+1).shuffle(orders)
    rows=[dict(id=b['id']+'-'+str(labels.index(label)), block_id=b['id'], method='constrained',notice=label)
          for b,order in zip(blocks,orders,strict=True) for label in order]
    assert len({r['id'] for r in rows})==96 and set(Counter(r['notice'] for r in rows).values())=={32}
    fresh=check_history(BASE,blocks,rows,HERE)
    assert all(not i['overlaps_panel'] and i['matches_prior_graph'] is None for i in fresh['planning_graph_matches'])
    save('blocks.json',blocks)
    save('schedule.json',rows)
    save('freshness.json',dict(selection_seed=SEED,mac_revision=PREVIOUS,mac_catalog=fresh, registered_file_hashes=bindings,
                               cloud_revision=CLOUD, cloud_catalogs=cloud_paths, cloud_source_fingerprints=sorted(cloud)))


if __name__=='__main__':
    main()
