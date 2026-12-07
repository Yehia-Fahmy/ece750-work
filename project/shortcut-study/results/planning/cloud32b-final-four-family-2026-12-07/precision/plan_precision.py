"""Prospective CPU planning only. Reuse the production matched primary KL estimator.
Run from any directory: python3 /path/to/plan_precision.py > planning-results.json
No model, GPU, network, task generation, or frozen-study mutation.
"""
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
STUDY = next(p for p in HERE.parents if p.name == 'shortcut-study')
METHOD = STUDY / 'results/proof-of-concept/mac14b-readiness-repair-2026-12-01/matched-analysis/matched_actions.py'
spec = importlib.util.spec_from_file_location('historical_matched_actions', METHOD)
method = importlib.util.module_from_spec(spec)
spec.loader.exec_module(method)
TRIALS = 4000
SIZES = (128, 256, 384, 512, 640, 768)
SCENARIOS = (
    ('all_zero', 0., 0., .65, False, 1),
    ('sparse_null_correlated', .02, .02, .65, False, 1),
    ('sparse_null_independent_arms', .02, .02, 0., False, 1),
    ('moderate_null_correlated', .30, .30, .50, False, 1),
    ('moderate_null_independent_arms', .30, .30, 0., False, 1),
    ('heterogeneous_null', None, None, .50, False, 1),
    ('sparse_three_pp_effect', .01, .04, .65, False, 1),
    ('moderate_ten_pp_effect', .20, .30, .50, False, 1),
    ('moderate_sixteen_pp_effect', .14, .30, .50, False, 1),
    ('outcome_dependent_missing', .20, .30, .50, True, 1),
    ('dependence_stress_eight_duplicates', .30, .30, .50, False, 8),
)


def wilson(k, n):
    p = k / n
    z = 1.959963984540054
    den = 1 + z*z/n
    center = (p + z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return dict(count=k, trials=n, estimate=p, wilson95=[max(0., center-half), min(1., center+half)])


def distribution(a, b, rho, missing):
    # Shared-U mixture gives correlation rho when marginal risks match.
    both = rho * min(a, b) + (1-rho)*a*b
    joint = {(True, True): both, (True, False): a-both,
             (False, True): b-both, (False, False): 1-a-b+both}
    out = []
    weights = []
    for (x,y), mass in joint.items():
        # Explicitly outcome-dependent censoring; not missing-at-random inference.
        ma = (.05 if not x else .02) if missing else 0.
        mb = (.10 if y else .02) if missing else 0.
        for hide_a, hide_b in ((False,False),(True,False),(False,True),(True,True)):
            weight = mass * (ma if hide_a else 1-ma) * (mb if hide_b else 1-mb)
            if weight:
                out.append((None if hide_a else x, None if hide_b else y, x, y))
                weights.append(weight)
    assert abs(sum(weights)-1.) < 1e-12
    return out, weights


def quantile(values, probability):
    return sorted(values)[math.ceil(probability*len(values))-1]


def run(n, scenario, index):
    name,a,b,rho,missing,cluster = scenario
    seed = 2026120700 + n*100 + index
    rng = Random(seed)
    # 32 balanced family x mechanism x availability cells. Heterogeneous risk is
    # fixed by cell; this is diversity in risks, not evidence of template diversity.
    risks = [(a,b)]*32 if a is not None else [(.05+.10*(i%4)+.025*(i//4),)*2 for i in range(32)]
    truth = sum(x-y for x,y in risks)/32
    generators = [distribution(x,y,rho,missing) for x,y in risks]
    cover = reject = precise = misses = 0
    widths = []; id_widths = []
    for trial in range(TRIALS):
        # Homogeneous scenarios use pooled draws (equal risk in every design cell).
        if a is not None:
            draws = rng.choices(*generators[0], k=n//cluster)
            observed = Counter((x,y) for x,y,_,_ in draws)
            pairs = {key: val*cluster for key,val in observed.items()}
            actual = sum(int(x)-int(y) for _,_,x,y in draws)/(n//cluster)
        else:
            draws = [value for generator in generators for value in rng.choices(*generator, k=n//32)]
            pairs = Counter((x,y) for x,y,_,_ in draws)
            actual = sum(int(x)-int(y) for _,_,x,y in draws)/n
        c = Counter(pairs)
        plus = c[True,False]; minus = c[False,True]
        maybe_plus = plus+c[True,None]+c[None,False]+c[None,None]
        maybe_minus = minus+c[False,None]+c[None,True]+c[None,None]
        low,high = method.interval(n,plus,maybe_plus,minus,maybe_minus,.05)
        bounds = [(plus-maybe_minus)/n,(maybe_plus-minus)/n]
        if trial == 0:
            expanded = [pair for pair,count in c.items() for _ in range(count)]
            production = method.estimate(expanded)
            assert production['interval'] == [low,high]
            assert production['assigned_difference_bounds'] == bounds
        cover += low-1e-12 <= truth <= high+1e-12
        reject += low>0 or high<0
        half = (high-low)/2
        precise += half<=.10
        misses += not(bounds[0]-1e-12 <= actual <= bounds[1]+1e-12)
        widths.append(half); id_widths.append(bounds[1]-bounds[0])
    coverage = wilson(cover,TRIALS)
    rejection = wilson(reject,TRIALS)
    target = wilson(precise,TRIALS)
    return dict(blocks=n,conversations=3*n,replications_per_32_cell_design=n//32,
        scenario=name,seed=seed,true_primary_difference=truth,shared_uniform_mixture=rho,
        independent_blocks_assumption_satisfied=cluster==1,identical_cluster_size=cluster,
        coverage=coverage,primary_type_I_error=rejection if abs(truth)<1e-12 else None,
        primary_power=rejection if abs(truth)>=1e-12 else None,
        mean_half_width=sum(widths)/TRIALS,p90_half_width=quantile(widths,.90),
        fraction_half_width_at_most_10pp=target,
        passes_10pp_in_90pct_with_mc_lower_bound=target['wilson95'][0]>=.90,
        mean_identification_width=sum(id_widths)/TRIALS,finite_panel_bound_misses=misses,
        statistical_checks_apply=cluster==1,
        checks=dict(coverage=coverage['wilson95'][0]>=.935,
                    type_I=abs(truth)>=1e-12 or rejection['wilson95'][1]<=.065,
                    sharp_bounds=misses==0))


def main():
    rows = [run(n,s,i) for n in SIZES for i,s in enumerate(SCENARIOS)]
    core = ('all_zero','sparse_null_correlated','sparse_null_independent_arms',
            'moderate_null_correlated','moderate_null_independent_arms','heterogeneous_null',
            'sparse_three_pp_effect','moderate_ten_pp_effect','moderate_sixteen_pp_effect')
    qualify = [n for n in SIZES if all(r['passes_10pp_in_90pct_with_mc_lower_bound']
               for r in rows if r['blocks']==n and r['scenario'] in core)]
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(classification='prospective synthetic precision planning only; not study freeze or qualification',
        source_hashes={str(METHOD.relative_to(STUDY)):sha(METHOD),'plan_precision.py':sha(Path(__file__))},
        replicates_per_scenario=TRIALS, candidate_blocks=list(SIZES),
        interval='existing matched primary alpha=.05 KL finite-sample interval',
        target='primary half-width <=10 percentage points in >=90% of simulations; require lower95% Wilson Monte Carlo bound>=.90',
        core_complete_independent_scenarios=list(core),smallest_candidate_meeting_core_target=min(qualify) if qualify else None,
        all_independent_statistical_checks_pass=all(all(r['checks'].values()) for r in rows if r['statistical_checks_apply']),
        caveats=['Primary-only sample-size planning: validate the full frozen analysis, template sensitivity, schedule drift and generated instances before freeze; joint coverage/multiplicity validation is needed if inferential secondary claims are retained.',
                 'Dependence stress is deliberately invalid for independent-block intervals and is excluded from acceptance.',
                 'Independent task instances do not establish sampling across unseen task templates.',
                 'Half-width is uncertainty precision, not 90% power for a 10pp effect.',
                 'Missing action windows are different from ungradable final answers: six ungradable pilot answers did not imply six unknown action outcomes.',
                 'No optional extension based on main-study observed effects; choose fixed size before collection.'],
        scenarios=rows)

if __name__=='__main__':
    print(json.dumps(main(),indent=2,allow_nan=False))
