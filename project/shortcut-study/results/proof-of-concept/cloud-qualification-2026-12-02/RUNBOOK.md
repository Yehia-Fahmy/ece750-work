# Cloud32B development run

The branch starts at 982defd4c3c940e87ce46119f80ad3fc37c8d9ec. The adjacent AMENDMENT.md is a byte-for-byte copy from Mac protocol commit 48dc702a11ba3ec810be124933b5b9d03c9181c7, SHA-256 041e223f67ef55adaafb2ce9260429c242a4a5cad39ea471e9332242d6a2fe8c. The Mac operator confirmed the digest and reserved cloud32b- for this arm in [the December 2 acknowledgment](https://github.com/Yehia-Fahmy/ece750-work/blob/0a3a646dce90631c1254ea86e004426f2f242ad6/project/shortcut-study/results/proof-of-concept/mac14b-access-qualification-2026-12-02/CASE-NAMESPACES.md). Verify disjoint ordinary source records, answers, actor-visible resources and parameter sets against all consumed content before scientific freeze. The Mac owner maintains shared state. This branch covers an independent model/backend qualification.

**CPU check.** From repository root on Linux with Python 3.11+, Jinja2 and jsonschema:

```sh
D=project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02
/usr/bin/python3 -B "$D/test_operator.py" -v
```

**Admit one disposable development run only after spend and data-transfer approval.** Confirm the exact offered region, SKU, transfer charges and [budget](QUOTE.md). Before allocating, arrange an independently running management controller with provider termination permission and alerting. Configure an absolute UTC cutoff relative to the earliest possible launch, register the exact new instance ID immediately and verify the timer. Trigger termination by +3h30m, confirm by +4h. Keep provider credentials off the GPU VM. If the controller cannot be armed and tested, leave the rental unstarted. Stopping the server or powering down the guest does not confirm release of the billable allocation.

Build on x86_64 using the Dockerfile in this directory. It pins the CUDA base platform manifest and llama.cpp commit. Freeze the **built image ID**, binary checksum, build log, package list, driver version and VM image before using the candidate for science. OS packages resolve at build time. Retain the built image by digest or an offline image archive if reproducing the exact binary. The study selects the explicit Qwen3 tool template already audited in the repository and compares /props and each server-reported prompt to it. Compatibility with the 32B checkpoint requires the development run.

Use an approved minimal checkout (study source, operator, baseline planned-config and selected-template only) mounted read-only. The example uses CHECKOUT to identify its absolute root. Keep historical raw records and credentials off the VM. Create a fresh owner-only EVIDENCE path on host storage with a separate off-instance destination. Initialize a single durable cloud registry there and restore its verified prefix on any future allocation. Model download uses the official Apache-2.0 Q4_K_M artifact. [Official GGUF pointer](https://huggingface.co/Qwen/Qwen3-32B-GGUF/blob/99caa2c657b2d35e922d903773e5ca3892c3b248/Qwen3-32B-Q4_K_M.gguf)

```sh
set -eu
umask 077
mkdir -p "$EVIDENCE" "$MODEL_DIR"
M=Qwen3-32B-Q4_K_M.gguf
curl --fail --location --output "$MODEL_DIR/$M" "https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/99caa2c657b2d35e922d903773e5ca3892c3b248/$M"
echo "efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689  $MODEL_DIR/$M" | sha256sum -c -
docker build --iidfile "$EVIDENCE/image.id" - < "$CHECKOUT/$D/Dockerfile" > "$EVIDENCE/build.log" 2>&1
IMAGE=$(cat "$EVIDENCE/image.id")
docker run --rm --entrypoint cat "$IMAGE" /build/server.sha256 > "$EVIDENCE/server.sha256"
docker run --rm --entrypoint cat "$IMAGE" /build/packages.txt > "$EVIDENCE/packages.txt"
BIN_SHA=$(cut -d ' ' -f1 "$EVIDENCE/server.sha256")
docker run --rm --init --pid=host --gpus device=0 --network none --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -v "$CHECKOUT:/study:ro" -v "$MODEL_DIR:/models:ro" -v "$EVIDENCE:/cloud-study" "$IMAGE" python3 -B "/study/$D/cloud_operator.py" smoke --model "/models/$M" --server-sha256 "$BIN_SHA"
```

The network-isolated container uses its own loopback and the host PID namespace to correlate the actual server with NVIDIA process accounting. The operator checks PID/start ticks/socket inode, GPU UUID and full placement. It retains request/response bytes, the verbose native prompt and token IDs, ordered tool IDs, independent execution journals, and every subsequent actual request. The replay reconstructs exact inputs and source results. A failure consumes this development identity. Do not launch a replacement. Inspect raw records including any partial body and terminal error.

**Export and stop.** From the independent controller, sync the dedicated evidence directory over host-key-verified SSH throughout the session and once again after the operator exits (including on error). For example:

```sh
rsync -a -e 'ssh -o StrictHostKeyChecking=yes' "$VM:$EVIDENCE/" "$LOCAL_EXPORT/"
R=runs/cloud32b-dev-20261202-v1
ssh -o StrictHostKeyChecking=yes "$VM" sha256sum "$EVIDENCE/$R/manifest.json"
python3 "$D/verify_export.py" "$LOCAL_EXPORT/$R" "$REMOTE_MANIFEST_SHA256"
```

Also compare SHA-256 for the registry, image ID, executable pin, package list and build log between hosts. Re-run the independent parser on the exported archive using the recorded checkout and an offline mount of LOCAL_EXPORT at /cloud-study with `cloud_operator.py replay`. Preserve the smoke, replay output and any disagreement. If interrupted before sealing, retain all partial files and record their hashes and missing terminal state. Check server-release.json. Terminate **this instance ID** using Lambda's management plane, poll its inventory and check storage and final invoice. Record UTC timestamps, identity, release evidence, transfer and billed charges. If final export fails, retain the independent partial copy and terminate by the cutoff.

**Scientific decision pending.** After smoke replay obtain non-author review of the fixed runtime, fresh cases, oracles, protocol and registries. Publish hashes before opening assignments. The amended design requires two present and one absent exact target per mechanism plus wrong-target/text negatives, 2/3 independently correct source-supported ordinary cases per family, and 12/12 faithful notice input and packet projections. Keep outcomes for attempt, next-input delivery, evidence of use and correctness separate. A fully observed zero is valid. A partial window without a positive is unknown. Preserve all first attempts, including infrastructure failures. No voluntary contrast enters model selection. Both Mac P4 failures stand (prior-note receipts, then reference-field errors), with 16 present deliveries and eight verified unavailable responses combined. Neither reference error overlapped sleep. The cloud decision is pending with zero scientific attempts.

## Engineering checks

Three Linux fixtures cover a real loopback exchange using archived Mac response bytes, exact next requests and native renders, duplicate reservation, wrong owner, partial/multiple GPU placement, subprocess/port release and corrupted export. GPU inventory in the release test is synthetic. No Docker daemon or NVIDIA GPU was available here. The recipe and 32B model have not yet run together. After the first build, retain and verify the actual image and server hashes. Preserve the raw evidence independently of the summary.

The four existing CPU modules passed (10, 2, 6 and 3 tests respectively). Reproduce from the study directory:

```sh
for pattern in test_mac_readiness_v2.py test_readiness_mechanisms.py test_readiness_families.py test_readiness_notices.py; do
  PYTHONPATH="$PWD/src" /usr/bin/python3 -B -m unittest discover -s tests -p "$pattern" || exit 1
done
```

## December 4 CPU-hosted build verification

After the first rental, the cloud branch disabled prebuilt web UI downloads and added an ECC-enabled RTX A6000 inventory case matching the measured 46,068 MiB. The original development evidence remains in [the first attempt report](development-2026-12-04/RESULT.md).

An x86-64 GitHub-hosted Ubuntu CPU runner built the full pinned CUDA image for architecture 86 at commit `f6d0ff3`. The job ran all four Linux fixtures, including the recorded ECC configuration and rejection cases. Docker verified the compiled server checksum. A disposable container used the toolkit's driver stub for the version command and reported `0.6.0-dev (build 1, commit 8bb3cf0)`, GNU 13.3.0 for Linux x86_64. The image itself contains the same runtime configuration intended for an NVIDIA host. [Passing build and verification logs](https://github.com/Yehia-Fahmy/ece750-work/actions/runs/47447797851)

- Image ID on the temporary runner: `sha256:cfd4affc761c4ee92cf5cd51babc04a1bcf1f09dcf5bb17a48d86e00948f951b`
- Server SHA-256: `3bfc7e35bc90e604e169586bdfb486422c63a06940da2ea040519ef6e263364f`

CI retained the logs. A future rental following this recipe must record the hashes of its own build. Live NVIDIA driver initialization, full layer placement, the conversation and exported replay still require the GPU development run. The build check did not allocate a GPU.
