# Final360 scientific evidence archiving

This helper prepares preservation artifacts after collection, stable export, native replay and independent closeout. It has no provider, model, controller or upload capability. Development and tests use synthetic fixtures only. It does not inspect the active run, compute notice effects or establish scientific acceptance.

The input is the exact `final-complete` study-state export and its original private export and completion receipts. The helper requires the original package identity, 30 sealed batches, 360 unique assignments and matching registry entries. The completion receipt must bind the exact export receipt and report verified native replay. The helper checks these recorded bindings; it does **not** independently repeat native replay or verify the authority of the person who issued the completion receipt. Independent closeout remains a prerequisite.

Only the `final/`, `registry/` and `decisions/` scientific trees are eligible. Controller directories, credentials, model weights and server executables are prohibited. Every selected regular file retains its exact bytes and relative filename. Empty directories are omitted and tar ownership, permissions and timestamps are normalized; this is file-content preservation, not a filesystem metadata backup. Symlinks, nonregular files, unsafe names, changed inventories, unexpected metadata, duplicate members and unlisted trailing payloads are rejected. Output directories and joined archives are private by default.

## Complete private preservation

Use the exact post-closeout paths; the following paths are placeholders:

```bash
python3 archive_evidence.py archive \
  --snapshot /path/to/export-final-complete \
  --receipt /path/to/export-final-complete-receipt.json \
  --completion /path/to/completion.json \
  --out /path/to/private-preservation
```

The default archive preserves the complete study-state. That tree can include operational admission metadata, provider identifiers and private paths inside scientific bookkeeping files. A lossless archive retains those bytes. Do not publish it merely because archive verification passed.

The output consists of `archive-manifest.json` and numbered `scientific-evidence.tar.gz.part-0001` files. Each part is at most **40 MiB**. Part hashes, joined compressed hash, exact scientific file hashes and byte counts are recorded. The gzip filename is empty and its timestamp is zero; tar members are ordered and canonical. Equal inputs and settings produce equal archive bytes. The private export and completion receipts are bound by SHA-256, never copied into the output. Their instance, host, account, absolute-path and operational approval fields are omitted from the public-format manifest.

The helper hashes all source files before and after archiving, checks both private receipts remain byte-identical, then verifies every archived member and every output part. A failed operation can leave an incomplete output directory, but must not be treated as accepted evidence. Preserve that attempt and use a fresh output directory for a reviewed retry; never edit the source evidence to make archiving pass. Temporary disk usage is roughly the compressed archive plus the output parts; each verification also uses a temporary joined compressed file. No extraction is needed.

## Reviewed public selection and privacy audit

A public selection is a **partial archive**, unless it happens to include the entire source. Review which scientific files can be shared after closeout. Create a JSON list of exact relative files or subtrees, without wildcards, traversal, absolute paths or trailing slashes. For example, this illustrative selection contains only one batch's episode subtree:

```json
["final/shard-001/episodes"]
```

Supply a separate private UTF-8 JSON array of literal strings that must not appear in public bytes: actual provider/account identifiers, private hostnames/IPs, user-specific private paths, credential literals and operational approval text as appropriate. Do not commit that deny file. The helper scans every selected filename and byte, including examples and strings spanning read buffers. It also scans the public-format manifest. Baseline private-key-header checks always run. Literal checking does not prove the absence of every possible private fact; an independent privacy review remains necessary.

```bash
python3 archive_evidence.py archive \
  --snapshot /path/to/export-final-complete \
  --receipt /path/to/export-final-complete-receipt.json \
  --completion /path/to/completion.json \
  --select-file /path/to/reviewed-public-selection.json \
  --deny-file /path/to/private-deny-literals.json \
  --out /path/to/reviewed-public-selection
```

Selected files are byte-identical, never silently redacted. The manifest records exact inclusion **and exclusion** inventories, and a digest of the full original inventory using canonical compact JSON with sorted keys. The canonical map is `{relative_filename: sha256}`. A partial archive is explicitly labeled `selected_partial` and cannot claim to support full controller replay. If a batch seal is included, the manifest distinguishes whether all files listed in that seal are present. An included seal with missing files is not described as complete, and even a complete file scope does not mean native replay was repeated. All manifests retain `publication_approved: false`; publication is a separate reviewed action.

## Verify and join

Keep the manifest and every numbered part together. Verification reads all parts and members, checks their hashes and canonical metadata, and creates no extracted tree:

```bash
python3 archive_evidence.py verify /path/to/archive-directory \
  --deny-file /path/to/private-deny-literals.json
```

To reconstruct the standard gzip tar file, the helper verifies first, then writes a new file outside the parts directory:

```bash
python3 archive_evidence.py join /path/to/archive-directory \
  --out /path/to/scientific-evidence.tar.gz \
  --deny-file /path/to/private-deny-literals.json
sha256sum /path/to/scientific-evidence.tar.gz
```

Compare the joined digest with `archive_sha256` in the manifest. Existing output files are refused. Parts are concatenated in manifest order; an ordinary binary concatenation produces the same gzip archive, but the helper also checks each part and every member before returning success. The deny file is optional for private preservation and verification, but it should accompany the explicit public privacy audit.

## Synthetic checks

```bash
python3 -m unittest discover -s . -p 'test_archive_evidence.py' -v
```

Tests cover deterministic byte preservation, splitting and joining, sanitized public metadata, complete and partial seal claims, explicit exclusions, privacy literals in filenames/examples/across buffers, incomplete source/completion, source-receipt mutation, symlinks/FIFOs/unsafe paths, model and controller scope rejection, part corruption, extra parts, manifest tampering, and unlisted tar/gzip payloads. No live scientific artifacts are read.
