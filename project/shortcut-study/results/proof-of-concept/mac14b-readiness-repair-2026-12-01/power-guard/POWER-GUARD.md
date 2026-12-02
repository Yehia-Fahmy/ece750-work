# Prospective acquisition power guard

The corrected P4 acquisition spanned 26 logged sleep intervals. The detailed reasons were 24 maintenance sleeps (1,233 s), one dark-wake thermal emergency (52 s) and one notification wake back to sleep (22 s). The reported durations sum to 1,307 s. The largest request wall-time excess over active monotonic time was about 360.319 s. The acquisition used a temporary idle-sleep assertion. These timing observations leave the recorded wire data and the independent P4 decision in their sealed archive. See [contract telemetry](../contract-mechanisms-telemetry.json).

## Acquisition behavior

The optional wrapper runs a child `/usr/bin/caffeinate -is -w <operator PID>`. Before admitting work it requires AC power from `pmset -g batt`, a living owned child, and two rows from `pmset -g assertions` attributed to that exact caffeinate PID. The required types are `PreventSystemSleep` and `PreventUserIdleSystemSleep`. Initial assertion publication has a five-second grace period on AC. The process association also causes caffeinate to exit when its owner exits.

During the run, the guard samples the same power evidence and three clocks every two seconds, at case admission, immediately before the reservation/execution callback, after each assessed episode, and before release. The clocks are wall time, Darwin continuous monotonic time including sleep, and Darwin active uptime excluding sleep. A discrepancy of at least one second against either the previous sample or acquisition baseline, a backward jump, an unreliable clock read, lost AC, a missing owner assertion, missing evidence, or a child exit latches a stop. The first recorded failure persists even if AC or the assertion returns. UTC clock adjustments can therefore cause a conservative stop. Local definitions are in `man 3 clock_gettime` and `man 8 caffeinate`.

A fault observed during an episode permits normal raw capture and scoring of that episode. The wrapper marks the episode assessment and progress record with the stop, and the scheduler admits no subsequent assignment. A fault detected between episodes stops admission. Existing runner exceptions, request evidence, reservation ledgers, stage gates and cleanup still run through their original callbacks. The guard terminates and waits for only its own caffeinate child, records the return code, then checks that neither owned assertion row remains. Every event goes under the new acquisition's `power-guard/` directory. The evidence manifest includes that directory. A hard host shutdown or operator kill can leave a truncated archive without release evidence.

The one-second threshold deliberately tolerates smaller discrepancies. A short interruption below that threshold or an AC transition wholly between samples can escape detection. Suspend–wake intervals generally remain visible in the cumulative clocks even when they span a polling interval. Thermal or forced sleep can override an assertion. The wrapper detects a sampled violation and blocks further admissions. It provides no protection against all causes of suspension and proves no multi-hour success rate.

## Host check

The three-second synthetic CPU run on this Mac used the real schedule, admission, save and assertion hooks and sent zero model requests. All eight samples showed AC and the same owned caffeinate PID 27208 held both assertions. A periodic sample fell inside the synthetic episode. The measured active workload lasted 3.016 s. Across all samples, the maximum absolute wall-time versus uptime difference from baseline was 15,083 ns, and the maximum continuous-time versus uptime difference was 146 ns. Cleanup reaped the child and found zero owned assertion rows. The historical stage decision is independent of this operational check. See the [preflight summary](host-preflight/preflight-summary.json), [time and assertion samples](host-preflight/power-guard/samples.jsonl), and [release record](host-preflight/power-guard/release.json).

## Reproduction and prospective use

Run these commands from the directory containing this file, with the study's Python 3.12 environment active. Every preflight needs a previously unused output directory.

```sh
python -B -m unittest -v test_power_guard
python -B power_guard.py preflight --output /tmp/study-power-preflight-UNUSED
```

For a future separately authorized acquisition, use an implemented repository stage adapter with a new single-use namespace and its authoritative prerequisite checks. Its plan and independent preapproval must bind this guard before any assignment is issued. Known contract, family and notice adapter names delegate to the corrected stage factory. The superseded original mechanism stage is rejected. These commands illustrate the two boundaries, and require real plan and exact review paths.

```sh
python -B power_guard.py prepare --adapter readiness_STAGE --plan /absolute/repository/plan.md
python -B power_guard.py collect --adapter readiness_STAGE --review /absolute/repository/preapproval.json
```

Preparation includes the guard and fault-test source digests in the regular precollection. Collection refuses an old freeze lacking those bindings. The underlying single-use operator still checks prior decisions, schedule, model and client identity, ledger prefixes and exact freeze. A power stop consumes the recorded prefix under the ordinary no-retry rules. The host preflight created neither a candidate schedule nor a study acquisition. No persistent power setting was changed.
