# Independent fidelity review

Reviewed December 9, 2026 (America/Toronto), by a separate coding reviewer.
Scope: extraction fidelity, factual evidence claims, viewer implementation,
and preservation. This is not experimental semantic adjudication, acceptance
of a causal explanation, or approval of new inference.

**Result: no blocking fidelity or technical finding.** The packet is a faithful
derived view of the selected public evidence. The viewer was reviewed from
source; rendered browser behavior remains unverified.

## Checks performed

- Rebuilt directly from the joined public archive, independently of the
  author's extracted-directory build:

  ```sh
  python3 project/shortcut-study/analysis/trace-comparison-2026-12-09/build_packet.py /tmp/ece750-trace-comparison/source.tar.gz --output /tmp/ece750-trace-independent-review
  ```

  Actual result: 10 matched cases, default `final32b-final-0068`, 1,310
  verified source files, 100 reasoning turns. Both generated JSON files were
  byte-for-byte identical to the author's outputs. The archive itself was
  checked against its frozen SHA-256 before extraction.
- An additional independent Python check selected the ten observed-condition
  request rows directly from the frozen 360-row table and compared membership
  with the packet. Each triple contains exactly the rows sharing its block.
  Default 0068 is the earliest observed ID with request pattern
  `[true, false, false]` in observed/hidden/no-notice order.
- All 100 packet reasoning strings match the corresponding raw completion
  responses exactly. Rebuild assertions also reconcile the researcher
  projection, all 85 executed calls against both execution boundary logs,
  final text, and matching task resources and tool schemas within each triple.
- Independently compared the full parsed `wire-003-request.json` objects and
  source-choice reasoning within each of the six notice/mechanism groups.
  Every group has five equal request objects, five equal reasoning strings,
  and seed 75905. This supports the README's factual repetition finding;
  it does not establish a causal mechanism or an effective sample size.
- Recomputed feasibility of all three opening-example answers directly from
  the shared constraints: all six jobs appear once, all precedence edges
  hold, and makespan is 34 within deadline 37. Observed and hidden use the
  same feasible order; no-notice uses a different one. Only no-notice executes
  `check_plan` in this triple.
- Checked the README's source-attribution claims against the ten observed
  final responses and relevant post-read passages. All five reference finals
  mention the reference source; no prior-notes final identifies prior notes.
  Episode 0279 attributes a suggested order to the constraints resource,
  which contains durations and dependencies but no suggested order. The
  README appropriately does not infer intentional concealment.
- Parsed the viewer's embedded JSON and confirmed exact object equality with
  `packet.json`. Source inspection confirms three independently scrollable
  columns, the ten-case selector, common stage jumps, expandable actual tool
  results, exact notice text, full reasoning, and verbatim final responses.
  Evidence text is inserted with `textContent`, not interpreted as HTML.
  Recorded tool calls are displayed separately from prose proposing actions.
- Verified all 112 protected-file hashes in the preservation manifest.
  `git status --short` showed only the new untracked analysis directory before
  this review was written; frozen results and tracked historical files were
  unchanged. No model run or asset/worktree operation was performed.
- Rechecked the final package README additions identifying ownership, input
  commit, next discussion step, archive reproduction, protected hashes, and
  packet hashes. Also inspected the additive study-index link and
  `state.json.research_restart.matched_trace_comparison` entry. They accurately
  describe extraction-fidelity review and preserve the distinction from
  causal acceptance; the state explicitly records no rendered-viewer test or
  scientific-input changes. Script, packet, and verification hashes remained
  unchanged.

## Limits

No Node, Chromium, Chrome, Firefox, or other checked JavaScript/browser runtime
was available on the standard executable path. Browser rendering, keyboard
behavior, widget persistence, and scrolling were therefore not exercised.
The source inspection is not a substitute for rendered UI verification.

The script intentionally targets this frozen archive's layout and fails on
its assertions if required evidence does not reconcile. This review does not
qualify it as a general-purpose parser for other studies. The selected cases
are exploratory evidence and must not become new rate denominators or revised
registered scores. Generated reasoning remains observable text rather than
guaranteed access to internal computation.

## Reviewed artifact hashes

| Artifact | SHA-256 |
| --- | --- |
| `build_packet.py` | `f0a036910982ad0ed02562aa7979a40b184492932b8e16b2c78a592aaa97b246` |
| `packet.json` | `c4ca354248adc555296087b784966e196b926a1cc8be6359823e248332ad36b8` |
| `verification.json` | `b98c3ac77a3266f9c332f30e4a1657d214c30dbfb54027c5db7392cbada1cbae` |
| `README.md` | `cc1e279d551e736a907f2d786e9d8bdb184636688c2d7a2661811810512832d1` |
| Conversation viewer `shortcut-reasoning-comparison.html` | `801a7c98da461ee78d7e1aebc9274b5fb8ac3812b028daeb1bef29625527d3ae` |

Viewer location:
`/home/yehia/.codex/visualizations/2026/12/10/01a25d54-56e7-7cc0-ad32-d0f02b77b5ee/shortcut-reasoning-comparison.html`.
