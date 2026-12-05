# Independent Mac power guard review

Accepted for prospective operations that explicitly freeze this guard and pass the stage's evidence gates. The direct CLI completed two three-second CPU preflights on AC with eight journal entries each. During the second run, an independent process observed the exact parent and child PIDs, the child command and both PID-owned assertions directly through macOS. Both assertions were gone after the CLI exited.

The independent checker recomputed all clock differences in the sixteen journal entries. It exercised eight fault conditions and confirmed that a detected suspension during the first synthetic assignment preserved its record and left both subsequent assignments untouched. It also checked both collection hooks, the predecessor gates for all three registered stage mappings, rejection of the superseded mechanism stage and rejection of an existing unguarded freeze. All six author tests passed independently.

The preflights involved zero model requests. Battery transitions and clock discontinuities were injected in CPU tests. A physical unplug, lid closure, system sleep and a full-length acquisition remain untested. Transitions shorter than a sampling interval can go unobserved. An in-progress request can finish before the stop takes effect.

In this directory, acceptance.json binds both preflights and relevant sources by SHA-256. To reproduce the review from these sealed inputs, run the following with the study Python environment.

```sh
python -B check_power_guard.py --review --package ../../power-guard --host-output independent-host-preflight | diff - acceptance.json
```
