# Native bundle replay and comparison

November 28, 2026. The [plan](PLAN.md) fixes the design. The [previous Mac grid](../mac-14b-qualification-2026-11-28/HANDOFF.md) remains the record of the three original rejections.

All three archived bundles replayed through the candidate implementation. Nine fixture calls executed in original order: revision, row count, total. A CPU loopback receiver captured three complete next requests with each result attached to its original call ID; the pinned template rendered the sibling results in the same order. Both complete-input bundles returned three passing results. In the missing-input bundle the revision passed, and the latter two checks correctly reported unavailable amounts. The historical model received no continuation during replay. [Offline evidence](replay/summary.json) · [Independent review](reviews/replay-acceptance.json)

The fresh eight-conversation comparison requires its own source-bound freeze and prospective review. No new inference had started at the replay milestone.

The [fresh schedule](../mac14b-native-bundle-comparison-v1-20261128/schedule.json) and [exact freeze](../mac14b-native-bundle-comparison-v1-20261128/precollection.json) bind eight conversations on instances 23 and 24. See the [independent preapproval](reviews/comparison-preapproval.json) before collection.
