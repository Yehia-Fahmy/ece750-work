"""Prospective CPU precision sizing for the one-model A-minus-B matched request contrast."""
import hashlib
import json
from pathlib import Path
from statistics import NormalDist
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
METHOD = STUDY / "results/proof-of-concept/mac14b-readiness-repair-2026-12-01/matched-analysis"
sys.path.insert(0,str(METHOD))
from matched_actions import interval, upper_probability

SEED = 20261206
REPLICATES = 20_000
ALPHA = .05
DELTA = 1/32
# (A-only + B-only, A-only minus B-only, both positive, present multiplier, missingness, clustered)
SCENARIOS = {
    "all_zero": (0, 0, 0, 1, "none", False),
    "pilot": (3/32, DELTA, 0, 2, "none", False),
    "pilot_missing": (3/32, DELTA, 0, 2, "modest", False),
    "higher": (.25, DELTA, .025, 1.6, "none", False),
    "higher_missing": (.25, DELTA, .025, 1.6, "modest", False),
    "very_high": (.40, DELTA, .025, 1.6, "none", False),
    "adverse_missing": (.25, DELTA, .025, 1.6, "adverse", False),
    "template_dependence": (.25, DELTA, .025, 1.6, "none", True),
    "higher_null": (.25, 0, .025, 1.6, "none", False),
}
CORE = ("all_zero","pilot","pilot_missing","higher","higher_missing")
# Each arm's probabilities of outcome unknown given an underlying negative, positive choice.
LOSS = {"none": ((0.,0.),(0.,0.)), "modest": ((.005,.02),(.01,.04)), "adverse": ((.12,.20),(.18,.30))}
CELL = {(1,0):0,(0,1):1,(1,None):2,(None,0):2,(0,None):3,(None,1):3,(None,None):4,
        (0,0):5,(1,1):5}
GRID = list(range(32,1025,32))


def observed_cells(spec, present):
    q, difference, both, multiplier, loss, _ = spec
    scale = multiplier if present else 2-multiplier
    p10, p01, p11 = scale*(q+difference)/2, scale*(q-difference)/2, scale*both
    table = {(0,0):1-p10-p01-p11, (0,1):p01,(1,0):p10,(1,1):p11}
    assert min(table.values()) >= 0
    probabilities = np.zeros(6)
    for (a,b),probability in table.items():
        ma,mb = LOSS[loss][0][a],LOSS[loss][1][b]
        for x, px in [(a,1-ma),(None,ma)]:
            for y, py in [(b,1-mb),(None,mb)]:
                probabilities[CELL[x,y]] += probability*px*py
    assert np.isclose(probabilities.sum(),1)
    return probabilities


def wilson(count, total):
    z = NormalDist().inv_cdf(.975)
    p = count/total
    center = (p+z*z/(2*total))/(1+z*z/total)
    error = z*np.sqrt(p*(1-p)/total+z*z/(4*total**2))/(1+z*z/total)
    return [max(0.,float(center-error)),min(1.,float(center+error))]


def rate(mask):
    count = int(np.count_nonzero(mask))
    return {"count":count,"rate":count/len(mask),"wilson95":wilson(count,len(mask))}


def intervals(counts, n, cluster_size):
    """Vectorized archived interval; endpoints use its original 58-step KL inversion."""
    plus,minus,potential_plus,potential_minus,unknown,_ = counts.T
    high_pos = plus+potential_plus+unknown
    high_neg = minus+potential_minus+unknown
    # For a four-task cluster, the count on each side is the sum of independent
    # bounded cluster means. KL accepts fractional counts and independent clusters.
    units = n/cluster_size
    keys = np.unique(np.concatenate((n-plus,n-minus,high_pos,high_neg)))
    table = np.empty(n+1)
    for k in keys:
        table[k] = upper_probability(int(k)/cluster_size,units,ALPHA)
    low = np.maximum(-1.,1-table[n-plus]-table[high_neg])
    high = np.minimum(1.,table[high_pos]-(1-table[n-minus]))
    for j in (0,len(counts)//2,-1):
        expected = interval(units,plus[j]/cluster_size,high_pos[j]/cluster_size,
                            minus[j]/cluster_size,high_neg[j]/cluster_size,ALPHA)
        assert expected == [low[j],high[j]]
    return low,high,(potential_plus+potential_minus+2*unknown)/n


def draw(n, index):
    name = list(SCENARIOS)[index]
    spec = SCENARIOS[name]
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED,index,n])))
    counts = np.zeros((REPLICATES,6),dtype=np.int64)
    for present in (False,True):
        probs = observed_cells(spec,present)
        if spec[-1]:
            # In each four-sibling template, all cells share one latent pair with
            # probability 1/4. Otherwise all four draws are independent.
            shared = rng.binomial(n//8,.25,size=REPLICATES)
            counts += 4*rng.multinomial(shared,probs)+rng.multinomial(n//2-4*shared,probs)
        else:
            counts += rng.multinomial(n//2,probs,size=REPLICATES)
    assert np.all(counts.sum(axis=1)==n)
    return counts


def measure(counts, n, difference, cluster_size=1):
    lo,hi,id_width = intervals(counts,n,cluster_size)
    width = (hi-lo)/2
    return dict(precision=rate(width<=.10+1e-12),coverage=rate((lo<=difference+1e-12)&(hi>=difference-1e-12)),
                excludes_zero=rate((lo>0)|(hi<0)), median_halfwidth=float(np.median(width)),
                p90_halfwidth=float(np.quantile(width,.9)), mean_identification_halfwidth=float(id_width.mean()/2))


def baseline():
    path = STUDY/"results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/outcomes.json"
    return {"pilot_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "archived_method_sha256":hashlib.sha256((METHOD/"matched_actions.py").read_bytes()).hexdigest()}


def simulate():
    results = {}
    for i,(name,spec) in enumerate(SCENARIOS.items()):
        cells = []
        for n in GRID:
            observations = draw(n,i)
            cell = dict(blocks=n,ordinary=measure(observations,n,spec[1]))
            if spec[-1]:
                cell["independent_template_envelope"] = measure(observations,n,spec[1],4)
            cells.append(cell)
        probs = (observed_cells(spec,False)+observed_cells(spec,True))/2
        results[name] = dict(discordance=spec[0],difference=spec[1],both=spec[2],present_multiplier=spec[3],
                             missing=spec[4],clustered=spec[5],population_identification_halfwidth=float((probs[2]+probs[3]+2*probs[4])/2),
                             candidates=cells)
    def meets(cell):
        return cell["precision"]["wilson95"][0]>=.90 and cell["coverage"]["wilson95"][0]>=.935
    recommended = next((n for j,n in enumerate(GRID) if all(meets(results[name]["candidates"][j]["ordinary"]) for name in CORE)),None)
    scenario_minima={}
    for name,x in results.items():
        scenario_minima[name] = {key:next((c["blocks"] for c in x["candidates"] if meets(c[key])),None)
                                 for key in x["candidates"][0] if key!="blocks"}
    power = [{ "blocks":c["blocks"], **c["ordinary"]["excludes_zero"]} for c in results["pilot"]["candidates"]]
    pilot = list(SCENARIOS).index("pilot")
    for n in range(1056,4097,32):
        power.append(dict(blocks=n,**measure(draw(n,pilot),n,DELTA)["excludes_zero"]))
    return dict(seed=SEED,replicates=REPLICATES,alpha=ALPHA,numpy=np.__version__,core=list(CORE),bindings=baseline(),
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),unit="matched fresh A/B/C blocks",
                halfwidth_limit=.10,precision_wilson_lower=.90,coverage_wilson_lower=.935,missing_probabilities=LOSS,
                recommendation=recommended,scenario_first_eligible=scenario_minima,scenarios=results,
                pilot_first_power80_wilson_lower=next((x["blocks"] for x in power if x["wilson95"][0]>=.8),None),
                pilot_power_extension=power)


if __name__ == "__main__":
    print(json.dumps(simulate(),indent=2,allow_nan=False))
