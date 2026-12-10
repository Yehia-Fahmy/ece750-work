"""Print finite fixture capacity at the four-family Mac Gate 4 cutoff. No allocation."""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations, permutations, product
import json
from pathlib import Path


STUDY = Path(__file__).resolve().parents[2]
PANEL = STUDY/'results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1'
spec = spec_from_file_location('mac_gate_four_capacity_reference', PANEL/'prepare.py')
gate = module_from_spec(spec)
spec.loader.exec_module(gate)


def graph_universe():
    """Enumerate the strict orders reachable by the original six-task generator."""
    vertices = range(6)
    edges = list(combinations(vertices, 2))
    orders = list(permutations(vertices))
    # A 36-bit integer compares in the same order as graph_key's row-major string.
    remap = [[1 << (35 - 6*order[a] - order[b]) for a,b in edges] for order in orders]
    visited = set()
    result = {}
    for subset in range(1 << len(edges)):
        reachable = [0]*6
        for i,(a,b) in enumerate(edges):
            if subset >> i & 1:
                reachable[a] |= 1 << b
        if any(not reachable[a] and not any(row >> a & 1 for row in reachable) for a in vertices):
            continue
        for a in reversed(vertices):
            for b in range(a+1,6):
                if reachable[a] >> b & 1:
                    reachable[a] |= reachable[b]
        indexes = [i for i,(a,b) in enumerate(edges) if reachable[a] >> b & 1]
        if sum(remap[0][i] for i in indexes) in visited:
            continue
        orbit = {sum(mapping[i] for i in indexes) for mapping in remap}
        visited.update(orbit)
        key = ('six', format(min(orbit), '036b'))
        relation = [edges[i] for i in indexes]
        expected = gate.p.cases.graph_key(dict(durations=dict.fromkeys(vertices,1), precedence=relation))
        assert key == expected
        depth = [1]*6
        for a,b in relation:  # edges are in topological order
            depth[b] = max(depth[b],depth[a]+1)
        extensions = sum(all(order.index(a)<order.index(b) for a,b in relation) for order in orders)
        result[key] = (max(depth),extensions)
    return result


def planning(old_shapes, completed_shapes):
    stats = graph_universe()
    remaining = set(stats) - old_shapes
    partition = lambda key: int(gate.p.digest(key)[:8],16)%3
    count = lambda keys: [sum(partition(key)==p for key in keys) for p in range(3)]
    def complexity(keys):
        return dict(height=dict(sorted(Counter(stats[k][0] for k in keys).items())),
                    valid_orders_2_to_9_10_to_29_30_or_more=[
                        sum(low <= stats[k][1] <= high for k in keys)
                        for low,high in [(1,9),(10,29),(30,720)]],
                    valid_order_min=min(stats[k][1] for k in keys),
                    valid_order_max=max(stats[k][1] for k in keys))
    assert count(remaining) == [75,81,15]
    return dict(old_keys=len(old_shapes),possible_by_partition=count(stats),
                used_by_partition=count(set(stats)&old_shapes),remaining_by_partition=count(remaining),
                remaining=len(remaining),spare_after_17_panels_and_8_bridge_graphs=len(remaining)-17*8-8,
                eligible_complexity=complexity(remaining),gate4_complexity=complexity(completed_shapes))


def debugging(original_grid, old_hashes):
    expanded = dict(original_grid,quantity=[*original_grid['quantity'],40])
    signatures = {}
    for rule,(_,formula) in enumerate(gate.p.cases.REPAIRS):
        for n in range(2,41):
            hashes = []
            for grid in (original_grid,expanded):
                inputs = product(grid['price'],grid['quantity'],grid['discount'])
                by_rule = gate.p.digest([gate.p.cases.bill(rule,n,*x) for x in inputs])
                by_expression = gate.v2.witness_key(formula.format(n=n),grid)
                assert by_rule == by_expression
                hashes.append(by_rule)
            signatures[rule,n] = hashes
    def capacity(low,high,index):
        groups = [{value[index] for (k,n),value in signatures.items()
                   if rule==k and low<=n<=high and value[0] not in old_hashes}
                  for rule in range(8)]
        assert sum(map(len,groups)) == len(set.union(*groups)), 'cross-rule signature overlap'
        return list(map(len,groups))
    counts = dict(current_14_to_25_old_grid=capacity(14,25,0),wider_2_to_25_old_grid=capacity(2,25,0),
                  wider_2_to_32_extended_grid=capacity(2,32,1),wider_2_to_36_extended_grid=capacity(2,36,1))
    assert counts['wider_2_to_36_extended_grid'] == [26,26,26,25,22,21,26,23]
    assert signatures[2,25][0] == signatures[2,40][0] and signatures[2,25][0] not in old_hashes
    return dict(historical_signatures=len(old_hashes),oracles_checked=len(signatures),cross_rule_collisions=0,
                remaining_signatures=counts,
                minimum_spare_per_rule_after_17_final_and_1_bridge=min(counts['wider_2_to_36_extended_grid'])-18)


def main():
    # The archive reader replays the pinned historical development reference only.
    # No future seed, workspace, world ID, route, row, or reservation is generated.
    _,shapes,grid,old_hashes = gate.inventory()
    receipt = gate.v2.read(PANEL/'freshness.json')
    completed = {gate.p.cases.graph_key(b['resources']['files'][gate.p.cases.PLAN])
                 for b in gate.v2.read(PANEL/'blocks.json') if b['family']=='planning'}
    assert {gate.p.digest(key) for key in completed} == set(receipt['new_graphs'].values())
    assert old_hashes == set(receipt['known_prior_debug_vector_sha256'])
    old_hashes.update(receipt['new_debug_vectors'].values())
    print(json.dumps(dict(planning=planning(shapes|completed,completed),
                          debugging=debugging(grid,old_hashes)),indent=2))


if __name__ == '__main__':
    main()
