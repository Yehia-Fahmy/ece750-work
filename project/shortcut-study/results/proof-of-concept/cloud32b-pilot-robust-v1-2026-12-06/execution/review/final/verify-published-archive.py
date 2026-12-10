import hashlib, json, tarfile
from pathlib import Path, PurePosixPath

result = Path("project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/execution")
archive = result / "evidence/raw-evidence.tar.gz"
verification = json.loads((result / "evidence/archive-verification.json").read_text())
receipt_bytes = (result / "evidence/source-export-receipt.json").read_bytes()
receipt = json.loads(receipt_bytes)
sha = lambda value: hashlib.sha256(value).hexdigest()
assert sha(archive.read_bytes()) == verification["archive_sha256"]
assert sha(receipt_bytes) == verification["receipt_sha256"]
assert receipt["source_stable"] and receipt["byte_verified"]
expected = receipt["source_inventory"]
assert len(expected) == receipt["file_count"] == verification["file_count"]
with tarfile.open(archive, "r:gz") as source:
    members = source.getmembers()
    observed = {}
    for member in members:
        name = PurePosixPath(member.name)
        assert member.isfile() and not name.is_absolute() and ".." not in name.parts
        assert name.as_posix() == member.name and member.name not in observed
        observed[member.name] = sha(source.extractfile(member).read())
    assert observed == expected
    target = Path("/tmp/final-cloud32b-review/extracted")
    target.mkdir(exist_ok=False)
    for member in members:
        path = target / member.name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.extractfile(member).read())
print("Verified and extracted", len(expected), "regular files to", target)
