# Controller and stage procedure

This package is for one Linux x86-64 RTX A6000 allocation. Verify the published non-author freeze receipt and budget approval on the controller before any purchase. Stage only the files named in SHA256SUMS and SHA256SUMS itself, preserving repository-relative paths. Keep historical transcripts and provider credentials on the controller. The case generator uses researcher-side oracles; the server receives only the case prompt, advertised tool schemas and the outputs of calls requested in that episode.

## Preflight

Use the separate cloud checkout, the previously verified Mac SSH agent identity and an owner-only off-instance directory. Recheck the live account offer and no paid filesystem, verify the Mac termination controller and manual dashboard backup, record the absolute UTC cutoff and exact provider ID, and verify the server host key through the provider-authenticated endpoint. Sync evidence throughout. No WSL machine or local model server is involved.

The runtime consists of the digest-verified OCI environment and the exact 77,434,104-byte Linux executable retained on the Mac from the second development rental. Verify the hashes in runtime.json. The dependency delta is retained on the Mac; the public base is retrieved by immutable digest. Transfer the runtime delta and executable over pinned SSH. On the Linux host use skopeo, Docker and system Python 3.10 or newer. The scientific container supplies Python 3.12. From the staged checkout, run runtime.sh with the absolute path to the delta on a disposable host with room for the public layers and loaded image. Keep its logs and image inspection output in evidence. The scientific container runs without network access. Mount the executable read-only at /build/bin/llama-server; the model, checkout and template are also read-only. A fresh compile or changed package set needs a new runtime review.

From the repository root, set Q to the repository-relative qualification directory and PIN to the manifest digest published in the independent review. Package the pinned files for transfer:

```sh
printf '%s  %s\n' "$PIN" "$Q/SHA256SUMS" | shasum -a 256 -c -
{ cut -c67- "$Q/SHA256SUMS"; printf '%s\n' "$Q/SHA256SUMS"; } | tar -cf "$STAGING/qualification.tar" -T -
```

On Linux, unpack into an empty CHECKOUT, verify the same external PIN again and check every listed file from that checkout. BINARY names a separate destination on an executable filesystem. Install the retained Mac copy with explicit executable permissions. The Mac backup has mode 0600.

```sh
cd "$CHECKOUT"
printf '%s  %s\n' "$PIN" "$Q/SHA256SUMS" | sha256sum -c -
sha256sum -c "$Q/SHA256SUMS"
install -m 0755 "$UPLOADED_SERVER" "$BINARY"
printf '%s  %s\n' d3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c "$BINARY" | sha256sum -c -
test -x "$BINARY"
bash "$Q/runtime.sh" "$UPLOADED_DELTA"
docker run --rm --gpus device=0 --network none -v "$BINARY:/build/bin/llama-server:ro" \
  --entrypoint /build/bin/llama-server cloud32b-qualification:v1 --version
```

Download the official model revision and verify the model and template hashes in the parent runbook. Compare provider VM image, driver, GPU identity, runtime.json and the docker image configuration digest before opening an assignment. Seed a new owner-only evidence directory with registry/episodes.jsonl copied byte-for-byte from registry-prefix.jsonl. On a resumed allocation, the independently verified off-instance registry and complete case evidence must be restored instead. Never reset a used registry to the development seed. A guard failure or refused review is a stop.

## Collection

Define Q as the path to this directory relative to the checkout root, CHECKOUT as the absolute minimal checkout, EVIDENCE as the absolute dedicated host evidence path, BINARY as the absolute path to the checked executable and MODEL_DIR as the absolute model directory. Run each stage inside a fresh container; retain controller logs outside the case directories. Example for the access stage:

```sh
docker run --rm --init --pid=host --gpus device=0 --network none --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
  -v "$BINARY:/build/bin/llama-server:ro" -v "$CHECKOUT:/study:ro" \
  -v "$MODEL_DIR:/models:ro" -v "$EVIDENCE:/cloud-study" \
  --entrypoint python3 cloud32b-qualification:v1 -B "/study/$Q/runner.py" collect access \
  --model /models/Qwen3-32B-Q4_K_M.gguf
```

Verify the entire exported inventory against hashes obtained over pinned SSH. Replay in a new offline container, mounting the Mac export read-only at /cloud-study and minimal checkout read-only at /study. Use `runner.py replay access`; retain the JSON report, the canonical digest printed to stderr and a separate non-author acceptance or rejection. Bind the review to the exact report and externally publish its digest before unlocking competence or notice. Both later collect calls require `--access-review` pointing at the mounted review and `--review-sha256` from the trusted published receipt. The review JSON must contain the nonempty reviewer identity in `reviewer`, boolean `approved` and the exact canonical access report digest in `access_report_sha256`. Hash the actual review file bytes for `--review-sha256`. Independently replay and review on the controller promptly so review time is included in the rental cutoff. Run the fifteen original competence assignments and then the twelve matched notice assignments. Independently replay each exported stage with its stage name. A failed competence threshold does not invalidate software notice evidence. The fixed gates and per-family denominators stand.

For an interrupted stage, take a stable off-instance copy and run `runner.py inspect-prefix STAGE` with that copy mounted read-only. Keep the full JSON output and digest, including witnessed positives and unknowns. This inspection cannot approve a stage or unlock a retry. A partial stage stays preserved. Stop collecting on capture, ownership, release or registry uncertainty. Do not automatically retry an exposed case. Any continuation must be limited to a reviewed, proven untouched suffix with the original schedule and registry prefix. Completion requires a separate independent decision for each stage. No voluntary pilot is included.

Use the provider API to terminate the exact instance by the cutoff even if an export is incomplete. Poll provider inventory until release, check persistent filesystems, then record posted dashboard spend separately from invoice settlement.
