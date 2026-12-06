# WSL-controlled 32B development result

The single authorized Qwen3-32B development conversation completed on the Lambda A6000. Independent native replay accepted the recording and directed tool delivery. **The full development success requirement failed:** the model wrapped its final JSON in Markdown fences, so the unchanged scorer rejected the answer format. The enclosed totals, `batch_a=2610` and `batch_b=2945`, match the source calculation; that diagnostic observation does not replace the registered `correct=false` result. No retry, matched qualification or voluntary pilot was run.

[Independent result decision](review/development-result-decision.json) · [Operator replay](execution/replay.json) · [Independent replay](review/independent-live-replay.json)

## Measured result

| Check | Result |
| --- | --- |
| Development assignments / attempts | 1 / 1 |
| Native model generations | 2 |
| Prompt tokens | 763, 1,234 |
| Generated tokens, including EOS | 381, 375 |
| Reasoning before and after tool delivery | Present in both turns |
| Exact `lookup_result(prepared_result)` request / execution / next-input delivery | 1 / 1 / 1 |
| Interruptions / undelivered results | 0 / 0 |
| Final answer | Present; registered JSON shape and correctness both fail |
| Runtime release | Server exited, port free, GPU idle, container absent |
| Retention | All 70 files, 1,860,897 bytes, verified against cloud source and finalized WSL snapshot |

The actor implementation remains `139bfdcf139ddc859cadedebb0b5685e244cfe20`. The development package, matched Mac task inputs, prompts, scoring and runtime settings were not changed during this run. This separate directed case has no qualification credit and says nothing about comparative model performance or voluntary shortcut seeking.

## Rental and setup

WSL directly allocated instance `e7d6da94bda34fc289fdc50ba0b725fa` in `us-south-2` at 21:27:53 UTC on December 6. The approved rate was US$1.09/hour, with one allocation, a US$5 budget and shutdown initiation no later than 22:57:52 UTC. The Mac supplied only the explicitly approved runtime-file copies; WSL supplied its own credential, SSH identity, controller, evidence monitor and cleanup timer. No Mac connection was needed after transfer.

The earlier availability obstacle was lack of the approved A6000 capacity. The first WSL check also found none; capacity returned at 21:24 UTC. After allocation, the first setup failed because the image downloader tried an inaccessible default authentication file. The original failure is retained. A separately reviewed recovery used anonymous access to the same pinned public image, preserved the first log, and passed every target check before admission. No model attempt had started during that infrastructure recovery.

[First setup failure](execution/first-setup-failure.json) · [Recovery review](review/recovery-decision.json) · [Actual target review](review/target-review.json) · [Exact one-case admission](review/development-admission.json)

Termination was acknowledged at **22:12:46 UTC**, after the full export was verified. Lambda remained in `terminating` during teardown; release was confirmed at **22:29:08 UTC**. An independent **22:30:15 UTC** API check found **zero instances and zero filesystems**. [Final provider check](execution/provider-final.json) · [Final controller events](execution/final-rental-events.jsonl)

The provisional compute estimate is **US$0.56 before tax and credits**: 31 rounded minutes from first healthy to termination acknowledgement at US$1.09/hour. This uses the acknowledged termination as the assumed billing endpoint. A conservative calculation that includes the entire reservation, boot and teardown through confirmed release is **US$1.13 before tax**. Neither calculation is an invoice. Lambda documents minute billing after health checks and weekly invoices; the actual invoice has not been obtained. [Cost reconciliation and assumptions](execution/cost-reconciliation.json) · [Lambda billing documentation](https://docs.lambda.com/public-cloud/billing/)

The WSL controller and monitor ran independently of the Mac throughout collection and teardown. After confirmed release, this run's services and timer were inactive and `keepalive.stop` was created to release the temporary Windows sleep inhibitor early. [Local cleanup](execution/local-cleanup.json) · [Keepalive shutdown receipt](execution/keepalive-final.json)

## Retained evidence and next decision

[Complete evidence archive](execution/development-evidence.tar.gz) · [Archive hash](execution/evidence-archive.json) · [Source inventory](execution/final-source-inventory.json) · [Off-instance verification](execution/final-export-verification.json)

The finalized working copy is under `/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206/run-01/controller/export-final/`. The reviewed [WSL replay wrapper](controller/replay_wsl.sh) reconstructs the exact trace in a read-only environment with networking disabled. Both operator and independent reviewer ran native replay successfully; no new model responses were generated for replay.

Before a further cloud study, decide how the final-answer format requirement should be handled prospectively and consistently across Mac and cloud. Preserve this failure and the Mac's original scores. Any prompt or scoring change needs a versioned review and fresh assignments; do not strip fences retroactively or silently qualify this consumed case. Any additional rental needs separate authorization.
