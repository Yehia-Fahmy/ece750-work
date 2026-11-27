# Research report verification and handoff

November 26, 2026. Documentation only; no experimental model was loaded or called by this task, and no cloud resource was provisioned.

Two focused research workers produced disjoint provider and model appendices. The coordinator checked the advertised preferred/fallback prices against official pricing pages, verified the proposed model revision and vLLM release, and independently recomputed KV/cache arithmetic and session costs. This caught and corrected doubled KV figures in the model appendix and seven-day storage totals in the main report. Initial context is consistently 16K; 32K is an optional measured expansion.

The provider worker independently reviewed the coordinator's integration/cost proposal. Two material gaps were identified and addressed in the final proposal: full SSH/file export needs a public-IP-capable offer and SSH in the pinned derived container; final export must start before the hard four-hour termination deadline. The coordinator checked the official SSH requirements and added the missing prerequisites and earlier export cutoff. This document review is not implementation acceptance or proof of cloud readiness.

Validation: Python 3 arithmetic assertions passed; all 112 protected hashes (111 historical files plus design snapshot) matched; local report links resolved and whitespace checks passed. [verification.json](verification.json) records the checks. [artifact-manifest.json](artifact-manifest.json) binds the final report package. The Git checkout contains concurrent implementation changes; this task wrote only inside `cloud-compute-research/` and did not stage, commit, edit shared state, or alter runtime code.

Remaining gates before any spending: researcher cost/location decision; live exact offer/account access; pinned derived image digest and downloaded artifact hashes; reviewed remote adapter/authentication/capture implementation; tested independent termination controls; and actual directed live qualification. See [README.md](README.md) for decisions and [deployment.md](deployment.md) for execution and failure-handling requirements.
