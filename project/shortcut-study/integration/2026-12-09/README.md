# Repository consolidation — December 9, 2026

The researcher requested a review of the completed study and consolidation of relevant work into `main`. This integration combines the completed cloud study at `ea3033fe5f94a70ae470583bfa2d1148e5b34d8e` with the separate Mac branch at `1c520491` while preserving the scientific datasets and their original classifications. GitHub `main` started at `bbf1ad6b`; it was 201 commits behind the cloud branch. The Mac branch contributes 26 further commits beyond their common history.

## What is retained

- The completed 360-conversation cloud study, its frozen analysis, public archive and supplementary answer audit.
- The complete Mac 96-conversation qualification, 48-conversation expanded bridge, retained interruption/recovery evidence, and proposed final-study planning. These are historical studies and are not pooled with the cloud final sample.
- Existing coursework, protected original studies, old failed runs, model assets and worktrees.
- Exact pre-integration [cloud state](cloud-state.json) and [Mac state](mac-state.json). The current state keeps the cloud completion status, adds the separate Mac records, and replaces the stale collecting assignment with the report-discussion task. [Resolution record](merge-resolution.json).

Only the study README and state overlap between the two research branches. The integration also refreshes root/study navigation so a new session reaches the completed study and current course requirements. No actor, grader, task, frozen report, raw evidence or analysis implementation is changed.

## Branch and worktree audit

[The inventory](inventory.json) records every local branch, every fetched `origin` branch, and all seven worktree registrations in this WSL repository. Six checkout directories exist. The old `/tmp/ece750-pr7-review` registration points to an absent directory; its retained commit is preserved rather than pruning the registration. Other hosts' filesystems were not inspected.

The assignment and early research branches were already merged, often by squash or after rebasing. Their old commit IDs therefore need not be ancestors of `main`. GitHub's merged-PR records, retained files, and patch comparisons distinguish these from the two genuinely pending research histories. The smoke-execution branch's remaining commit is patch-equivalent to work already on the cloud branch. The old completion-swarm handoff is retained and superseded. The unfinished November abstention branch is historical development work; applying it over the completed study would restore superseded behavior.

The audit identified 15 exact local branch tips not reachable from fetched remote branch tips, plus the detached review commit. Many are already-merged/rebased history, rather than new implementation work. Publishing sixteen archival tags was rejected by automatic approval review because authorization for that broader external transfer was not established. No tags were created or pushed, and no indirect upload replaces them. These historical branches and the detached registration remain local and unchanged. The inventory retains the proposed destinations with an explicit not-created status. The current cloud and Mac research branches were already published on origin and are the relevant integration scope. No branch history is rewritten or deleted.

Five historical checkouts have no tracked modifications. The old research-project-plan checkout has one untracked `AGENTS.md`, containing older general coursework guidance. Its exact bytes are preserved as [historical-worktree-guidelines.txt](historical-worktree-guidelines.txt), with a hash in the resolution record; the original remains in place. It is not installed over the current research instructions. Ignored raw/model/runtime assets remain local and untouched.

## Validation

- All scientific summary fields reproduce from the 360 published rows with the frozen estimator.
- The public final-study archive verifies: 18,943 selected files, three parts, SHA-256 `bf6278008d821c5d58c55b2b99e9c013e4c7bae0d8838503008c06acc2cea8d6`.
- The 111 protected original files retain their recorded hashes; the protected design snapshot is checked separately in the integration verification record.
- Final-study analysis tests: 13 passed; independent analysis tests: 10 passed; Mac analysis tests: 13 passed; Mac sampler tests: four passed. Total: 40 CPU tests.
- Independent integration review checks both source histories and the resulting files before publication. Its final decision is retained alongside this record.

Archive verification and derived-row reproduction do not constitute a new full native-token replay. The original recording acceptance remains bound to its retained source and evidence. Course submission is still researcher-owned.
