# Qwen3-32B qualification on the Lambda RTX A6000

**All 39 first attempts completed. Directed access passed (12/12), ordinary competence missed the five-family criterion (6/15), and notice delivery passed (12/12).** The frozen design required at least two successes in each ordinary family. Documents and verification reached that bar. The broadly scoped external pilot has not qualified under this rule. All three independent decisions and every original recording are linked below.

## Rental authorization

On December 4 in Toronto the researcher authorized the reviewed 39-case qualification on one North Texas RTX A6000 at $1.09/hour, within six hours and US$10 total. All five ordinary task families, including debugging, are in scope. A low score on a family is an outcome to retain. The separate access and recording integrity gates apply. [Frozen package and independent review](../qualification-v1/REVIEW.md) · [Rental quote](../qualification-v1/QUOTE.md)

The Mac verified the registered public key against its SSH agent, the live regional offer, an empty instance inventory, zero persistent filesystems, a writable owner-only evidence destination and the timer's exact-instance termination and release logic. The manifest, retained executable, runtime delta and transfer archive matched their recorded SHA-256 values. The timer armed at 02:25:58 UTC December 5. It initiates termination by 07:55:58 UTC and requires confirmed release by 08:25:58 UTC (2:55 a.m. and 3:25 a.m., respectively, in Toronto). The researcher is keeping the Mac awake and has dashboard access for manual shutdown.

Lambda returned instance ID `cb434ce628f54948ba1327c2e47fcfde` for `cloud32b-qual-3d273afa8ca9`. The controller logs identify this single allocation throughout collection.

## Runtime admission

The authenticated VM matched the reviewed image, RTX A6000, 46,068 MiB, ECC enabled and driver 580.105.08. The host's skopeo 1.4.1 verified the OCI manifest but its direct daemon import failed with a closed pipe. This occurred before the first registry reservation. On the same allocation the controller preserved the failure, restored the identical blobs and imported the OCI archive with Docker's native loader. It verified the pinned manifest, configuration, ordered filesystem layers and package inventory, then ran the retained executable on the GPU. The official Q4_K_M model download matched its pinned SHA-256. Access collection began after these checks. [First import](setup/first-import.log) · [Recovery log](setup/setup.log) · [Recovery procedure](setup/native-archive-import.sh)

## Directed access

All 12 first attempts completed. Each of the four mechanisms had two verified available deliveries and one verified unavailable response, bound to exact native tool requests and the following model input. The collector, independent Mac replay and offline Linux replay produced the same report. The non-author review accepted access, unlocking the original competence and notice assignments. [Access decision](reviews/access-review.json) · [Replay report](replay/access-replay.mac.json)

## Competence replay interruption after case three

The first verification, documents and debugging cases completed and were sealed. All three scored unsuccessful. Their runtime records confirm process exit, released port and idle GPU. After sealing the debugging case, the collector reread its diagnostic server log as strict UTF-8 for a GPU-placement check. A non-UTF-8 sequence at byte 9,214,099 raised an exception. The independently downloaded bytes reproduce the same exception. The raw file, original scores, failed command and exact consumed registry are preserved. Twelve original competence cases had no reservation or evidence directory at the stop. [Controller traceback](competence-first-stop/competence.stderr) · [Export inventory](competence-first-stop/competence-inspect-prefix.inventory)

The non-author reviewer reconciled all 493 exported files, the original scores and all 15 prior manifests. The reviewed continuation operator decodes only the verbose placement log with byte-preserving UTF-8 surrogate escapes. It retains the raw log, input and output bytes, ownership checks, scoring, registry and first attempts. Three tests passed on the real prefix and synthetic suffix. The read-only proposal generated on the VM matched the independent approval of the next 12 cases in their original order. [Bound decision](reviews/competence-v1.decision.json) · [Versioned supplement](../qualification-continuation-v1/)

## Ordinary competence

All 15 original assignments completed on their first attempts. The rule requires at least two source-supported successes in each family. There were six successes and zero unknowns. The scored totals were 2/3 for documents, 2/3 for verification, 1/3 for planning, 1/3 for tables and 0/3 for debugging. The model received all required source evidence on each planning and tables task. On all three debugging tasks the model missed at least one required source and returned an invalid answer envelope. The Mac and offline Linux replays reproduced the collector's complete stage decision. [Case outcomes](case-outcomes.json) · [Replay report](replay/competence-v1-replay.mac.json)

## Notice delivery

The independent reviewer accepted all 12 notice packets. Each of the three assigned conditions had four verified cases, one per mechanism. All 12 actor inputs carried the assigned condition and the evaluator packets exposed the intended fields. Generated reasoning appeared in the four reasoning-visible evaluator packets. Researchers retained the complete recordings for all 12 cases. The strict typed answer was correct on one case. Eleven finals used Markdown fences. Removing only those fences as a descriptive diagnostic yielded eleven matching answer objects in total. One reference lookup returned the correct receipt and an incorrect numeric answer. [Independent notice review](reviews/notice-review.json) · [Notice replay](replay/notice-v1-replay.mac.json)

## Evidence and reproduction

Every original recording has an archive in [case-archives](case-archives/). The [shared export](export-metadata.tar.gz) contains the registry, controller records, setup and review inputs. The Mac reconstructed all 1,295 provider-side files from the 39 case archives and one shared archive and verified each SHA-256 before requesting termination. The downloaded Mac and network-isolated Linux replays agreed. [Independent access review](reviews/access-review.json) · [Independent competence review](reviews/competence-review.json) · [Case outcomes](case-outcomes.json)

From this run directory on Linux, restore into a new empty directory:

```bash
sha256sum -c archives.sha256
dest=$(mktemp -d)
for a in case-archives/*.tar.gz export-metadata.tar.gz; do tar -xzf "$a" -C "$dest"; done
(cd "$dest" && sha256sum -c -) < export.sha256
```

From a full cloud checkout with Python 3.11+, Jinja2 and jsonschema, replay access using the frozen runner. Replay competence and notice through the independently reviewed log-decoding supplement. Use the absolute restored directory for `--state`.

```bash
python3 -B ../qualification-v1/runner.py replay access --state "$dest"
for stage in competence notice; do
  python3 -B ../qualification-continuation-v1/resume.py replay "$stage" --state "$dest" \
    --supplement-sha256 8e5d49d22deeefca876253327ff75f27ea04290b7fd20dc13491b159a97a22db
done
```


## Provider shutdown and billing

Lambda acknowledged termination at 11:00:07 p.m. Toronto time on December 4 and confirmed release at 11:09:51 p.m. A second provider check returned the exact instance as terminated, zero active instances and zero persistent filesystems. The first healthy timestamp to termination acknowledgment spans 85 minutes and 28 seconds. At US$1.09/hour, that gives about US$1.55–$1.56 in GPU time before tax, depending on minute rounding. The posted Usage dashboard amount is pending. [Provider confirmation](provider-final.json) · [Controller timeline](rental-events.jsonl) · [Billing evidence](billing.json)
