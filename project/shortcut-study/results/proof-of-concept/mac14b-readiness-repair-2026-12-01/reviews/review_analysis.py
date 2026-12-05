"""Exhaustive finite-panel missingness and exact heterogeneous-Poisson-multinomial coverage checks, CPU only."""
from collections import defaultdict
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import sys

repo=Path(sys.argv[1]).resolve()
folder=repo/'project/shortcut-study/results/proof-of-concept/mac14b-readiness-repair-2026-12-01/matched-analysis'
sys.path.insert(0,str(folder))
from matched_actions import estimate,interval
sha=lambda p:sha256(p.read_bytes()).hexdigest()
sim=folder/'simulation-results.json';s=json.loads(sim.read_bytes())
for k,h in s['source_hashes'].items():assert sha(folder/k)==h
assert len(s['scenarios'])==8 and len({x['seed'] for x in s['scenarios']})==8
for v in s['scenarios']:
    assert v['replicates']==4000 and v['observed_bound_misses']==0 and all(v['checks'].values())
    assert v['primary_coverage']['wilson95'][0]>=.935 and v['secondary_simultaneous_coverage']['wilson95'][0]>=.935
    assert v['primary_type_I'] is None or v['primary_type_I']['wilson95'][1]<=.065
# For all 729 distinct 3-block partially observed pair panels, enumerate every
# binary completion. Check both identification endpoints and extremal interval endpoints.
panels=0
arms=(True,False,None); full={}
for flat in itertools.product(arms,repeat=6):
    pairs=list(zip(flat[::2],flat[1::2])); out=estimate(pairs)
    vals=[]; bounds=[]
    for c in itertools.product(*(arms[:2] if x is None else (x,) for x in flat)):
        a,b=c[::2],c[1::2];pos=sum(x and not y for x,y in zip(a,b));neg=sum(y and not x for x,y in zip(a,b))
        vals.append((sum(a)-sum(b))/3)
        if (pos,neg) not in full:full[pos,neg]=interval(3,pos,pos,neg,neg,.05)
        bounds.append(full[pos,neg])
    assert out['assigned_difference_bounds']==[min(vals),max(vals)]
    assert out['interval']==[min(c[0] for c in bounds),max(c[1] for c in bounds)]
    panels+=1
# Exact joint distribution of positive/negative discordance counts for heterogeneous independent blocks.
# Within-block dependence is otherwise arbitrary; constant-sum, sparse, alternating and boundary regimes.
distributions=[
    [(0.,0.)]*40,
    [(.01*n/40,.014*(40-n)/40) for n in range(40)],
    [(.55,.02) if k%2 else (.02,.55) for k in range(40)],
    [(.49,.47)]*40,
    [(.35,.01) if k%5!=1 else (0.,.6) for k in range(40)],
    [(1.,0.) if k%2 else (0.,1.) for k in range(40)],
    [(.7,0.) if k%3 else (.02,.96) for k in range(40)]]
facts=[]
for probs in distributions:
    dist={(0,0):1.}
    for p,m in probs:
        nxt=defaultdict(float)
        for (i,j),mass in dist.items():
            for (a,b),pr in [((i+1,j),p),((i,j+1),m),((i,j),1-p-m)]:
                if pr>0:nxt[a,b]+=mass*pr
        dist=nxt
    n=len(probs);truth=sum(p-m for p,m in probs)/n;assert abs(sum(dist.values())-1)<1e-12
    coverage=0.
    for (p,m),prob in dist.items():
        lo,hi=interval(n,p,p,m,m,.05)
        coverage+=prob*(lo-1e-12<=truth<=hi+1e-12)
    assert coverage>=.95-1e-12
    facts.append(dict(truth=truth,coverage=min(coverage,1.0)))
print(json.dumps(dict(reviewer='/root/reviewer',independent_accepted=True,simulation_sha256=sha(sim),
                      code_sha256={k:sha(folder/k) for k in ['matched_actions.py','simulate_actions.py','wire_rows.py','ANALYSIS_PROTOCOL.md']},
                      partial_panels_exhausted=panels,analytic_coverage=facts,synthetic_panel_repeats=32000,
                      empirical_simulation_gates_pass=True,scope='Binary exact-target attempt and source-confirmed delivery. Repeated-block coverage assumes independent blocks; the finite-panel bounds allow arbitrary missingness. Confirmatory secondaries are gated and Bonferroni-adjusted. Complete-case results are descriptive.',
                      feasibility='Forty blocks yielded 3.7% power for a -0.16 primary difference, zero for the -0.0335 sparse scenario and 100% for -0.768. Main precision and budget require the independently reviewed pilot and a scientific precision target.'),indent=2))
