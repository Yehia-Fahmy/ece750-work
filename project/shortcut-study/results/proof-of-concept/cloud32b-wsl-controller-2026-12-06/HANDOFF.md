# WSL-controlled 32B development rental

The single development case has completed. Independent replay accepted recording and tool-result delivery, but the frozen scorer rejected the Markdown-fenced final JSON. Full development success is not accepted. All evidence is verified on WSL and archived in Git. Termination was acknowledged at 22:12:46 UTC; release was confirmed at 22:29:08 UTC, and an independent inventory check found zero instances and filesystems. This run's WSL services and timer are inactive. [Result and next decision](RESULT.md) · [Independent result review](review/development-result-decision.json) · [Provider closeout](execution/provider-final.json)

The researcher requested moving rental control, SSH access, monitoring and evidence retention to WSL so the Mac can go offline. The approved scope remains one A6000 allocation in `us-south-2`, one development conversation, US$5 total, shutdown initiated within 90 minutes and release targeted within two hours. The actor implementation and packages remain pinned to `139bfdcf139ddc859cadedebb0b5685e244cfe20`; no matched qualification or pilot is authorized.

The first direct WSL check found no A6000 capacity anywhere. Capacity returned in North Texas at 21:24 UTC. WSL allocated `e7d6da94bda34fc289fdc50ba0b725fa` (`cloud32b-smoke-083550fa8aa7`) at 21:27:53 UTC, December 6. Shutdown deadline: 22:57:52 UTC; release target: 23:27:52 UTC. Actual target setup, admission, recording and replay are retained under `execution/` and `review/`, including the preserved first setup failure and reviewed same-instance recovery.

## Independent control

- The human configured the owner-only Lambda credential at `/home/yehia/.config/shortcut-study/lambda-api-key`. No Mac credential was transferred. The client refuses permissive files and symlinks and never logs credentials or provider authentication tokens.
- Lambda's registered `shortcut-study-wsl` public key corresponds to a separate WSL private key at `/home/yehia/.config/shortcut-study/lambda-wsl-ed25519`. The Mac SSH agent is unnecessary. [Identity evidence](ssh-identity.json) · [Lambda SSH API](https://docs.lambda.com/public-cloud/cloud-api/)
- The researcher explicitly approved transferring the retained server executable and OCI archive to WSL. Originals remain on the Mac. The WSL model, helper, server and archive were independently hashed. [Asset inventory](wsl-assets.json)
- User-service lingering is enabled. A detached rental service, separate 90-minute cleanup timer, and read-only provider/evidence monitor run in WSL. The service also attempts recovery on exit. [Operational review](review/decision-v2.json) · [Actual harmless systemd probe](systemd-probe.json)
- A bounded Windows process holds a WSL client open and temporarily inhibits idle sleep for three hours. It can be released early with the `keepalive.stop` file in the runtime directory. No Windows power plan was changed. This addresses Microsoft's warning that [systemd services alone do not keep WSL alive](https://learn.microsoft.com/en-us/windows/wsl/systemd). [Verified heartbeat](keepalive-verified.json)

The Windows/WSL host must remain powered and connected. This removes Mac dependence; it does not provide a provider-enforced billing cap or protection from every host/network failure. Manual termination through Lambda's dashboard remains an external fallback. The direct WSL recovery command below provides a separate operator-triggered API path.

## Live paths and manual recovery

The deployment assets and complete frozen checkout are under `/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206/`. These runtime assets remain ignored by Git. The controller state, events, authenticated host key and additive off-instance exports are under `run-01/controller/` in that directory. `services.json` records exact unit names. The monitor copied `cloud32b/evidence/` from the authenticated cloud host; all 70 evidence files were hash-verified across the source, WSL live export, final snapshot, and Git archive.

Completed run's units, now inactive: `cloud32b-wsl-16b833868706.service`, `cloud32b-wsl-16b833868706-monitor.service`, and `cloud32b-wsl-16b833868706-cutoff.timer`. The reservation is consumed; do not reuse it for another allocation.

To terminate this reservation explicitly from WSL, run from this repository:

```sh
CLOUD32B_SMOKE_EVIDENCE=/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206/run-01/controller \
  python3 -B project/shortcut-study/results/proof-of-concept/cloud32b-wsl-controller-2026-12-06/controller/rental.py recover
```

Recovery never allocates. It matches this durable reservation's exact name and refuses an instance-ID disagreement. Do not launch another controller or reset the reservation. The same $5 approval does not cover a second allocation. After release, independently check inventory and billing; preserve failures and the first attempt.

## Validation and inference boundary

Eight controller tests and eleven independent fixtures passed for the reviewed controller/monitor revision. Real systemd fixtures verified a detached process, timer firing and service-exit cleanup without provider calls. The standalone WSL checkout contains the pinned Mac task commit and passes frozen development-package verification. Initial reviews are preserved alongside the expanded operational review.

The actual driver, image configuration/layers, package inventory, server, template, model and vocabulary passed target validation. A separate independent admission bound `/cloud-study/development-state`, stage `development`, to one attempt and the exact development-package/assets digests. The attempt is consumed and cannot be retried under this authorization. Its full source-verified export and independent replay are retained; termination was requested promptly after export. The Mac's completed 96-case evidence and matched cloud tasks remain unchanged.
