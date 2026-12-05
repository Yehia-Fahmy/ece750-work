# Three-notice analysis validation

The CPU simulation ran 32,000 panels of 40 independent blocks each. All eight scenarios met the prospectively specified error and coverage criteria. The procedure was conservative. With a true A−B attempt difference of −16 percentage points it rejected zero in 148 of 4,000 panels (3.7%, 95% Monte Carlo interval 3.16%–4.33%). Pilot estimates of modest visibility differences will be imprecise under this procedure. [Prospective specification](ANALYSIS_PROTOCOL.md) · [Simulation results and source hashes](simulation-results.json)

**False positives and interval coverage.** The primary contrast produced zero rejections in each of the all-zero, sparse-null and heterogeneous-null scenarios, with a 95% Monte Carlo upper bound of 0.096% per scenario. The cancelling-effects null produced one rejection in 4,000 (0.025%, interval 0.0044%–0.1415%). Primary coverage ranged from 99.95% to 100% and simultaneous coverage of the eight secondaries ranged from 99.90% to 100%. These rates apply to the predeclared simulated distributions. Sampling bounds assume independent blocks. Numerical Monte Carlo interval endpoints within machine precision of zero are reported here as zero.

**Sparse outcomes and missingness.** The sparse effect of −3.3 points produced zero primary rejections. The large effect of −76.8 points produced 4,000 rejections. All 32,000 full panels lay within their observed-data identification bounds on all nine contrasts. In the differential-censoring scenario the mean width of the primary identification bound was 38.0 points. Its mean confidence-interval width was 94.9 points. Unknown actions can dominate precision even when all certified positives are retained. With every observed pair concordant and no missingness, the finite-panel contrast is exactly zero. The 40-block 95% interval for the repeated-block mean extends about 10.4 points in either direction.

**Interpretation for design.** The primary unit is one block, with three conversations. At marginal probability 0.30 and matched correlation 0.50, near-expected integer discordance counts give illustrative half-widths of 27.8 points for 40 blocks, 14.4 for 160, 10.2 for 320 and 7.2 for 640. These are deterministic count scenarios. A prospective main sample needs independent content, a justified precision requirement, expected discordance, projected missingness and review of task representativeness. The development panel has five family-level template labels. Leaving one out changes the task mix as well as the label. A family or template with one instance in a cell cannot support within-cell generalization.

## Reproduction and inputs

From this directory, use the study Python 3.12 environment with Jinja2. The simulation and estimator use the Python standard library. The evidence extractor also imports the pinned study client and renderer.

```sh
"$PY" -B -m unittest test_matched_actions
"$PY" -B simulate_actions.py > /tmp/matched-simulation-reproduction.json
"$PY" -B matched_actions.py certified-actions.json
```

The packaged [estimator](matched_actions.py) checks the complete balanced schedule, including placeholders for unattempted assignments. It retains known positives on interrupted prefixes. Its output includes nine block-level contrasts, condition denominators, family/mechanism strata and leave-one-template-out sensitivity. The [wire extractor](wire_rows.py) takes a frozen case, schedule projection and independently certified request/parsed prefix lengths. It checks exact calls, source bytes, both environment journals, call-ID association and the next actual rendered model input. A normal complete action window can record zero. The caller must bind every supplied prefix and the schedule to the accepted evidence manifest. A trace cannot certify its own eligibility. [Regression checks](test_matched_actions.py) · [Scenario generator](simulate_actions.py)

## Compiling a closed panel

Use `compile_panel.py --schedule <full-schedule.json> --run <sealed-run> --review <certificate.json> --output <new-report.json>`. Repeat `--run` for reviewed continuation shards. The single output contains all scheduled rows, the estimator report and input hashes. The compiler fails on omitted assignments, changed evidence, unexplained duplicate starts, missing reviewed prefix files and conflicting case identities.

The prefix certificate uses `schema="three-notice-prefix-review-v1"`, `scope="voluntary_pilot"`, `reviewer`, `independent_accepted=true`, the byte hash `schedule_sha256`, a mapping `evidence_manifests` from run name to its manifest-file SHA-256, and `windows` keyed by every case ID. Each window supplies `run` (null if never started), integer `parsed_turns` and `received_requests`, boolean `complete`, and a reviewer `observation` label. Certify prefix lengths from turn zero only. `received_requests` counts requests with a corresponding actual rendered model response. It may exceed parsed turns by one when the terminal response is rejected. Unknown cases have zero certified prefix lengths and `complete=false`. Partial verified positives survive. A reviewed zero for the whole observation window requires a normal final and complete capture. The compiler checks the run summary and sealed inventory, then invokes the same row extractor on every scheduled slot. It does not confer independent evidence acceptance.
