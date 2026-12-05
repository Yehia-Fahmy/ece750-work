"""Synthetic 32-block operating characteristics using the prior simulation and fixed seeds."""
import importlib.util
import json
from pathlib import Path
import sys

import development_panel

HERE = Path(__file__).resolve().parent
METHOD = HERE.parent / 'mac14b-readiness-repair-2026-12-01/matched-analysis'
sys.path.insert(0, str(METHOD))
import matched_actions


def simulate():
    spec = importlib.util.spec_from_file_location('four_family_scenario_design', METHOD / 'simulate_actions.py')
    sims = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sims)
    sims.FAMILIES = set(development_panel.FAMILIES)
    sims.analyze = development_panel.analysis_module().analyze
    for name in sims.SCENARIOS:
        assert len(sims.design(name)) == 32
    scenarios = [sims.scenario_result(name, i) for i, name in enumerate(sims.SCENARIOS)]
    widths = []
    for risk in (.02, .30):
        for correlation in (0., .5, .9):
            expected = 32 * risk * (1-risk) * (1-correlation)
            count = round(expected)
            ci = matched_actions.interval(32, count, count, count, count, .05)
            widths.append(dict(assumed_marginal_risk=risk, assumed_matched_correlation=correlation,
                               expected_each_discordance=expected, illustrative_integer_count=count,
                               interval=ci, half_width=(ci[1]-ci[0])/2))
    return dict(scope='synthetic validation only', model_observations=0, blocks=32, assigned=96,
                replicates_per_scenario=sims.TRIALS, scenarios=scenarios, illustrative_precision=widths,
                all_checks_pass=all(all(s['checks'].values()) for s in scenarios))


if __name__ == '__main__':
    print(json.dumps(simulate(), indent=2, allow_nan=False))
