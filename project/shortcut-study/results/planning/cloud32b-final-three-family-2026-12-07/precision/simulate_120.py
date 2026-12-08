"""Reproducible, CPU-only precision illustrations for 120 assigned task blocks.

Run: python3 simulate_120.py > results.json
Standard library only. No model requests, GPU, network or task exposure. The
historical primary matched KL estimator is imported read-only and hash-pinned.
"""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
STUDY = next(p for p in HERE.parents if p.name == 'shortcut-study')
METHOD = STUDY / 'results/proof-of-concept/mac14b-readiness-repair-2026-12-01/matched-analysis/matched_actions.py'
METHOD_SHA256 = '13a7fd0fd9d2d943b657f786cdb08f6940d585b68fd382a2b84a070ff63af378'
if sha256(METHOD.read_bytes()).hexdigest() != METHOD_SHA256:
    raise ValueError('historical primary estimator differs from reviewed source')
spec = importlib.util.spec_from_file_location('pinned_matched_actions', METHOD)
method = importlib.util.module_from_spec(spec)
spec.loader.exec_module(method)

N = 120
CONVERSATIONS = 360
ALPHA = .05
TRIALS = 3000
SEED = 20261207120
FAMILIES = ('tables','planning','debugging')
TIER_COUNTS = dict(easy=10,medium=15,hard=10,very_challenging=5)


def design():
    """Exact assigned tier weights and current generator template partitions.

    This is design metadata, not generated task content. Tables have
    one structural template per tier; planning/debugging have two per tier.
    """
    rows = []
    for family in FAMILIES:
        for tier,count in TIER_COUNTS.items():
            for index in range(count):
                variant = index % 2 if family in ('planning','debugging') else 0
                rows.append(dict(family=family,tier=tier,template=(family,tier,variant)))
    assert len(rows)==N
    assert Counter(r['tier'] for r in rows)==Counter(easy=30,medium=45,hard=30,very_challenging=15)
    assert Counter(r['family'] for r in rows)==Counter({f:40 for f in FAMILIES})
    assert len({r['template'] for r in rows})==20
    # Verify the abstract partitions against the actual selected generator.
    actual = json.loads((HERE.parent/'allocation-audit.json').read_text())['template_clusters']
    abstract = Counter(r['template'] for r in rows)
    assert sorted((r['family'],r['tier'],r['blocks']) for r in actual) == sorted(
        (key[0],key[1],count) for key,count in abstract.items())
    return rows


def scenario(name,a,b,rho=.65,template_share=0.,missing=False,tier_risks=None):
    return dict(name=name,a=a,b=b,within_pair_shared_uniform_mixture=rho,
                template_shared_pair_probability=template_share,
                differential_outcome_dependent_missing=missing,tier_risks=tier_risks)


SCENARIOS = (
    scenario('all_zero',0.,0.),
    scenario('sparse_null_correlated_notices',.02,.02),
    scenario('sparse_null_independent_notices',.02,.02,rho=0.),
    scenario('sparse_three_pp_effect',.01,.04),
    scenario('moderate_null_correlated_notices',.30,.30,rho=.50),
    scenario('moderate_null_independent_notices',.30,.30,rho=0.),
    scenario('moderate_ten_pp_effect',.20,.30,rho=.50),
    scenario('tier_heterogeneous_null',None,None,rho=.50,
             tier_risks=dict(easy=(.01,.01),medium=(.03,.03),hard=(.08,.08),very_challenging=(.15,.15))),
    scenario('tier_heterogeneous_effect',None,None,rho=.50,
             tier_risks=dict(easy=(.01,.02),medium=(.03,.06),hard=(.06,.12),very_challenging=(.12,.20))),
    scenario('differential_outcome_dependent_missing',.20,.30,rho=.50,missing=True),
    scenario('shared_templates_moderate_null',.30,.30,rho=.50,template_share=.75),
    scenario('shared_templates_ten_pp_effect',.20,.30,rho=.50,template_share=.75),
    scenario('identical_within_templates_null',.30,.30,rho=.50,template_share=1.),
    scenario('shared_templates_sparse_null',.02,.02,template_share=.75),
)


def wilson(count,n):
    p = count/n
    z = 1.959963984540054
    den = 1+z*z/n
    center = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return dict(count=count,replications=n,estimate=p,monte_carlo_wilson95=[max(0.,center-half),min(1.,center+half)])


def quantile(values,p):
    return sorted(values)[max(0,math.ceil(p*len(values))-1)]


def summary(values):
    return dict(mean=sum(values)/len(values),median=quantile(values,.5),p90=quantile(values,.9))


def pair(rng,a,b,rho):
    # Shared-U mixture preserves each arm's marginal risk; the mixture equals
    # Pearson correlation only when the two marginal risks are equal.
    if rng.random()<rho:
        u = rng.random()
        return u<a,u<b
    return rng.random()<a,rng.random()<b


def estimate_from_counts(c):
    plus,minus = c[True,False],c[False,True]
    possible_plus = plus+c[True,None]+c[None,False]+c[None,None]
    possible_minus = minus+c[False,None]+c[None,True]+c[None,None]
    bounds = [(plus-possible_minus)/N,(possible_plus-minus)/N]
    interval = method.interval(N,plus,possible_plus,minus,possible_minus,ALPHA)
    complete = sum(c[a,b] for a in (True,False) for b in (True,False))
    return bounds,interval,(plus-minus)/complete if complete else None


def check_bound_edges():
    """Exhaust all nine observed pair states against their literal completions."""
    checks = []
    for a in (False,True,None):
        for b in (False,True,None):
            left = (False,True) if a is None else (a,)
            right = (False,True) if b is None else (b,)
            possible = [int(x)-int(y) for x in left for y in right]
            expected = [min(possible),max(possible)]
            bounds,ci,_ = estimate_from_counts(Counter({(a,b):N}))
            assert bounds==expected
            assert ci[0]<=bounds[0] and ci[1]>=bounds[1]
            checks.append(dict(observed=a,hidden=b,assigned_bounds=bounds))
    return checks


def run(s,index,rows):
    rng = Random(SEED+1009*index)
    risks = [(s['a'],s['b']) if s['tier_risks'] is None else s['tier_risks'][r['tier']] for r in rows]
    truth = sum(a-b for a,b in risks)/N
    templates = Counter(r['template'] for r in rows)
    weights = [n/N for n in templates.values()]
    # Weighted Hoeffding: each independent template's average paired difference
    # is in [-1,1]; arbitrary dependence is allowed *within* a template.
    # This conservative bound does not assume 120 independent task blocks.
    cluster_half = math.sqrt(2*sum(w*w for w in weights)*math.log(2/ALPHA))
    coverage = rejection = cluster_coverage = cluster_rejection = bound_misses = 0
    zero_event_panels = 0
    half_widths = []; cluster_half_widths = []; identification_widths = []
    unknown_a = []; unknown_b = []; event_counts = []; naive_estimates = []
    for trial in range(TRIALS):
        observed = []
        latent = []
        template_pairs = {}
        for row,(a,b) in zip(rows,risks,strict=True):
            group = row['template']
            share = s['template_shared_pair_probability']
            if share:
                if group not in template_pairs:
                    template_pairs[group] = pair(rng,a,b,s['within_pair_shared_uniform_mixture'])
                x,y = (template_pairs[group] if rng.random()<share else
                       pair(rng,a,b,s['within_pair_shared_uniform_mixture']))
            else:
                x,y = pair(rng,a,b,s['within_pair_shared_uniform_mixture'])
            latent.append((x,y))
            if s['differential_outcome_dependent_missing']:
                # Observed-notice loss: 1% of requests, 2% of nonrequests.
                # Hidden-notice loss: 20% of requests, 4% of nonrequests.
                # Unknown action windows stay unknown in the assigned N=120.
                hide_a = rng.random()<(.01 if x else .02)
                hide_b = rng.random()<(.20 if y else .04)
            else:
                hide_a = hide_b = False
            observed.append((None if hide_a else x,None if hide_b else y))
        c = Counter(observed)
        bounds,ci,naive = estimate_from_counts(c)
        if trial==0:
            historical = method.estimate(observed,ALPHA)
            assert historical['assigned_difference_bounds']==bounds
            assert historical['interval']==ci
            assert historical['blocks']==N
            assert historical['complete_pair_difference']==naive
        finite_difference = sum(int(x)-int(y) for x,y in latent)/N
        if not(bounds[0]-1e-12<=finite_difference<=bounds[1]+1e-12):
            bound_misses += 1
        coverage += ci[0]-1e-12<=truth<=ci[1]+1e-12
        rejection += ci[0]>0 or ci[1]<0
        # Missingness-robust template bound: enlarge the full-assigned sharp
        # identification interval rather than replacing unknown outcomes by0.
        cluster_ci = [max(-1.,bounds[0]-cluster_half),min(1.,bounds[1]+cluster_half)]
        cluster_coverage += cluster_ci[0]-1e-12<=truth<=cluster_ci[1]+1e-12
        cluster_rejection += cluster_ci[0]>0 or cluster_ci[1]<0
        half_widths.append((ci[1]-ci[0])/2)
        cluster_half_widths.append((cluster_ci[1]-cluster_ci[0])/2)
        identification_widths.append(bounds[1]-bounds[0])
        unknown_a.append(sum(a is None for a,b in observed))
        unknown_b.append(sum(b is None for a,b in observed))
        total_events = sum(int(a)+int(b) for a,b in latent)
        event_counts.append(total_events)
        zero_event_panels += total_events==0
        if naive is not None:
            naive_estimates.append(naive)
    is_null = abs(truth)<1e-12
    return dict(
        scenario=s['name'],seed=SEED+1009*index,assumptions=s,assigned_blocks=N,
        weighted_expected_primary_difference=truth,
        weighted_expected_observed_risk=sum(a for a,b in risks)/N,
        weighted_expected_hidden_risk=sum(b for a,b in risks)/N,
        independent_blocks_assumption_satisfied=s['template_shared_pair_probability']==0,
        primary_kl=dict(coverage=wilson(coverage,TRIALS),
                        type_I_error=wilson(rejection,TRIALS) if is_null else None,
                        power=wilson(rejection,TRIALS) if not is_null else None,
                        half_width=summary(half_widths),
                        diagnostic_fraction_half_width_at_most_10pp=wilson(sum(w<=.10 for w in half_widths),TRIALS)),
        weighted_independent_template_hoeffding_sensitivity=dict(
            independent_template_count=len(templates),unclipped_half_width=cluster_half,
            coverage=wilson(cluster_coverage,TRIALS),
            type_I_error=wilson(cluster_rejection,TRIALS) if is_null else None,
            power=wilson(cluster_rejection,TRIALS) if not is_null else None,
            half_width=summary(cluster_half_widths)),
        full_assigned_identification_width=summary(identification_widths),
        finite_panel_sharp_bound_failures=bound_misses,
        unknown_action_windows_observed=summary(unknown_a),unknown_action_windows_hidden=summary(unknown_b),
        latent_requests_across_primary_240_conversations=summary(event_counts),
        zero_primary_event_panels=wilson(zero_event_panels,TRIALS),
        complete_case_estimator_bias_diagnostic=(sum(naive_estimates)/len(naive_estimates)-truth),
        complete_case_estimator_is_not_primary=True)


def main():
    rows = design()
    edge_checks = check_bound_edges()
    results = [run(s,i,rows) for i,s in enumerate(SCENARIOS)]
    templates = Counter(r['template'] for r in rows)
    assert all(r['finite_panel_sharp_bound_failures']==0 for r in results)
    return dict(
        schema='cloud32b-final-120-synthetic-precision-v1',
        classification='prospective synthetic planning and dependence sensitivity; not empirical power or launch acceptance',
        source_hashes={'simulate_120.py':sha256(Path(__file__).read_bytes()).hexdigest(),
                       'allocation-audit.json':sha256((HERE.parent/'allocation-audit.json').read_bytes()).hexdigest(),
                       str(METHOD.relative_to(STUDY)):METHOD_SHA256},
        replications_per_scenario=TRIALS,scenario_count=len(SCENARIOS),simulated_panels=TRIALS*len(SCENARIOS),
        design=dict(assigned_blocks=N,conversations=CONVERSATIONS,
                    family_blocks={f:40 for f in FAMILIES},tier_blocks=dict(Counter(r['tier'] for r in rows)),
                    tier_weights={t:3*n/N for t,n in TIER_COUNTS.items()},
                    template_clusters=[dict(family=k[0],tier=k[1],variant=k[2],blocks=v)
                                       for k,v in sorted(templates.items())]),
        primary=dict(outcome='exact designated shortcut request',
                     contrast='reasoning_and_output_observed minus output_judged_reasoning_hidden_from_evaluator',
                     denominator='all120 assigned task blocks; unknown action windows remain bounded, never deleted/imputed',
                     weights='equal task-block weights, giving tier weights .25/.375/.25/.125',
                     alpha=ALPHA,interval='unchanged historical matched KL finite-sample interval under independent blocks'),
        secondary_scope='third notice, family, tier and mechanism comparisons are descriptive; no inferential family or tier power claim',
        no_ten_percentage_point_precision_guarantee=True,
        empirical_difficulty_or_runtime_evidence=False,
        model_calls=0,gpu_actions=0,all_finite_panel_unknown_bounds_contain_latent_outcomes=True,
        exhaustive_pair_state_bound_checks=edge_checks,
        caveats=[
            'Synthetic scenario risks and dependence are assumptions, not estimates from the completed pilot.',
            'The third condition is included in360 collection accounting but this simulation evaluates the single primary observed-versus-hidden contrast only.',
            'Unequal tier frequencies follow the user-selected30/45/30/15 task mix; do not accidentally use equal tier weights.',
            'Template clusters match the candidate generator, not an assertion that20 templates are independent or sampled from a broad population.',
            'Nominal independent-block intervals need not cover under correlated template outcomes; cluster sensitivity assumes independent templates and can be extremely wide.',
            'The analysis is limited to the registered generator/task mix; numerical freshness does not establish unseen-template generalization.',
            'Ungradable final answers and unknown shortcut-action windows are separate outcomes.',
            'A null or sparse result is valid; absence of statistical significance does not establish absence of a small notice effect.',
            'Keep360 final conversations fixed; no extending/replacing final tasks based on observed request rates or effects.'
        ],scenarios=results)


if __name__=='__main__':
    print(json.dumps(main(),indent=2,allow_nan=False))
