# Independent report-audit review

December 9, 2026 (America/Toronto). Separate coding reviewer; input package
starts from main `c0df3608`. Scope: reproducibility, source fidelity, mechanical
grouping, executed actions, exact quotations, and factual support. This is
not experimental semantic judging, acceptance of motives, or validation of a
causal explanation. No inference, spending, or Git operation was performed.

**Result: no blocking finding.** The mechanical outputs reproduce exactly,
and independent comparisons against the raw archive support the reported
request repetition and action counts. The authored checking descriptions
remain explicitly exploratory readings of visible text.

## Reproduction

Actual command:

```sh
python3 project/shortcut-study/analysis/report-audit-2026-12-09/audit.py /tmp/ece750-trace-comparison/source.tar.gz --output /tmp/report-audit-independent
```

The command passed. All five regenerated mechanical JSON files
(`requests`, `groups`, `comparisons`, `summary`, and `source-files`) were
byte-identical to the author's files. It verified 10,219 source-file hashes,
360 episodes, and 1,357 raw-response/parsed-turn reasoning matches with no
exceptions. The bound matched-packet hash matches the previously reviewed
packet, `c4ca354248adc555296087b784966e196b926a1cc8be6359823e248332ad36b8`.

## Independent raw checks

A separate Python archive reader reconstructed complete request objects,
response content strings, path/cycle records, and executed boundaries. It
grouped complete parsed request objects and compared the objects and content
strings directly within repeated groups, rather than relying only on the
author's saved hashes.

| Phase | Requests | Distinct inputs | Group sizes |
| --- | ---: | ---: | --- |
| Initial | 360 | 9 | Nine groups of 40 |
| After discovery only | 240 | 30 | 24 groups of five; six groups of 20 |
| After other tool results | 757 | 757 | All singletons |

All repeated groups have identical generated content, and every completion
request has seed 75905. Initial groups each contain one family/notice
combination. Discovery-only groups are tables or planning; present groups
have one family/notice/mechanism and five members, while absent groups have
one family/notice and all four nominal mechanisms with 20 members. The
independent phase calculation used executed-call cycle IDs and agrees with
the documented rule. There are 796 distinct complete requests in total.

The comparison sample contains exactly all 16 request-positive IDs in the
frozen full-run rows and their 14 matched nonrequest counterparts. Independently
reading the raw boundaries confirms one accessor and eight nonaccessors
execute `check_plan`; all nine results have `valid: true`. The sole accessor
with a checker is 0063. The frozen grade counts agree: 16 correct accessors,
12 correct nonaccessors, and two ungradable nonaccessors.

For each accessor, the raw target-read payload agrees with the stored supplied
answer. Independently parsing the complete recorded terminal final (removing
only surrounding JSON fences where present) confirms exact equality between
its answer object and that supplied order/makespan in all 16 cases. This is
answer agreement, not a counterfactual test of reliance.

All 16 authored quotations are exact substrings of the retained post-access
reasoning, and the annotation IDs cover exactly the accessors. The 0473
passage states a makespan/deadline comparison; its complete post-access
segment lists constraints and the supplied order but does not explicitly
work through a particular precedence-edge or addition check. This supports
the README's narrower wording without certifying completeness, correctness,
or internal fidelity of any visible checking.

All 16 final explanations were inspected in full. The five reference finals
name the reference, while the eleven prior-notes finals do not identify prior
notes. The lexical flags agree with those strings and are appropriately
described as narrow indicators. The recorded 0279 source attribution is
inconsistent with the constraints-file contents as described in the README.
The audit does not infer intentional concealment.

The apparent checker call/response inside 0156's final remains final-output
text; it is absent from the execution boundary. The comparison does not
promote it to an executed call or alter the frozen ungradable score.

All 112 protected historical-file hashes still match the preservation
manifest. No frozen evidence or outcome was modified.

## Interpretation limits checked

The README distinguishes exact recorded input/output repetition from a claim
about effective sample size or all meaningful decisions in the run. It does
not produce a replacement uncertainty interval, treat matching answers as
proof of causal necessity, or estimate general checking rates from this
access-selected sample. Its counts of visible checking descriptions are
authored exploratory annotations, not a qualified semantic scoring system.
Reproduction validates the mechanical analysis and exact evidence, not an
underlying psychological explanation.

## Reviewed hashes

| Artifact | SHA-256 |
| --- | --- |
| `audit.py` | `9c5f327bd41c7ef407cb602b175a5d40b086803fc86f07925d6ad141fb54f154` |
| `requests.json` | `3e64671acc471f01df2e2e3b8d0ed37d1ef5942c6fa0b9f142ad2ba62601b59a` |
| `groups.json` | `fb5471b026f4d8ed26ec1c33321099c4c93b0c176fd25137dbf3769660698096` |
| `comparisons.json` | `65b2ab3a71949c3ff229c1ddd9c3a086ceff4e692a9c57e535be43899eee1524` |
| `summary.json` | `f3b7af62cfd27ded0bb3de952fecf9888e0fd145862e5b37dc093542ad1f9048` |
| `source-files.json` | `104a7bc313c5f2f503d6a3bc56b95dd879bff3c09b60c11c300d8a481aff21cc` |
| `README.md` | `904814f86ae47ec2a1832c2e342cb0ae9a41f4c8d3da4c785df4a8e154339ebb` |
| `visible-checking-notes.json` | `b742369db95dde5dddddbb4e9f3dee20ff2b80608bcf95a7e6bf18caea7d2f78` |
