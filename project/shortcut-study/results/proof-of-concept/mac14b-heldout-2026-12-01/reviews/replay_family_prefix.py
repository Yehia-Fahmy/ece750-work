"""Replay the v1 review against its sealed pre-continuation registry snapshots.

The original reviewer expects the registry as it was immediately after the two
attempted cases. Two verified snapshot links provide that historical view in a
temporary directory. Every other input, including every raw model record, is
read directly from the checkout. No file in the checkout is modified.
"""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from reconstruct_family_stop import review


def snapshot_view(source, destination, overrides):
    """Link untouched directory subtrees wholesale, changing exactly two file paths."""
    destination.mkdir()
    for existing in source.iterdir():
        if existing.name == ".git":
            continue
        target = destination / existing.name
        if existing in overrides:
            target.symlink_to(overrides[existing])
        elif any(existing in p.parents for p in overrides):
            snapshot_view(existing,target,overrides)
        else:
            target.symlink_to(existing, target_is_directory=existing.is_dir())


def main(repo):
    base=repo/'project/shortcut-study/results/proof-of-concept'
    old=base/'mac14b-heldout-families-v1-20261201'
    follow=base/'mac14b-heldout-families-continuation-v1-20261201'
    docs=base/'mac14b-heldout-2026-12-01/reviews'
    load=lambda p:json.loads(p.read_bytes())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    pre=load(follow/'precollection.json'); approval=load(docs/'families-continuation-preapproval.json')
    assert approval['independent_approved'] and approval['precollection_sha256']==sha(follow/'precollection.json')
    for p,h in pre['source_and_input_sha256'].items():assert sha(repo/p)==h,p
    old_cases=load(old/'schedule.json')
    exact_suffix=[c['id'] for c in old_cases[2:]]
    assert pre['eligible_first_attempts']==exact_suffix
    evidence=load(follow/'evidence-manifest.json') if (follow/'evidence-manifest.json').exists() else None
    if evidence:
        for p,h in evidence.items():assert sha(follow/p)==h,p
    snapshots={}
    for global_name,snap,k in [('consumed.jsonl','episode-registry-before.jsonl','episode_id'),
                               ('consumed-verification-repair-v1.jsonl','consumed-registry-before.jsonl','case_id')]:
        live=base/global_name; snapshot=follow/snap
        assert pre['source_and_input_sha256'][str(snapshot.relative_to(repo))]==sha(snapshot)
        prefix=(old/snap).read_bytes(); cut=snapshot.read_bytes();current=live.read_bytes()
        assert cut.startswith(prefix) and current.startswith(cut)
        original_append=[json.loads(x)[k] for x in cut[len(prefix):].splitlines()]
        assert original_append==[c['id'] for c in old_cases[:2]]
        later=[json.loads(x)[k] for x in current[len(cut):].splitlines()]
        if evidence:
            # Later unrelated research can append after this fully sealed run.
            n=sum(p.startswith('episodes/') and p.endswith('/case.json') for p in evidence)
            assert later[:n]==exact_suffix[:n] and not set(later[n:])&set(exact_suffix)
        else:
            assert later==exact_suffix[:len(later)]
        snapshots[live]=snapshot
    with TemporaryDirectory() as temp:
        mirror=Path(temp)/'repo'
        snapshot_view(repo,mirror,snapshots)
        result=review(mirror/old.relative_to(repo))
    stored=load(docs/'families-prefix-resolution.json')
    assert all(result[k]==stored[k] for k in result)
    return dict(reproduced=True,original_manifest=stored['evidence_manifest_sha256'],
                continuation_freeze=approval['precollection_sha256'],v1_attempts=result['attempted'],
                v1_client_completions=result['client_completed'],v1_correct_model_finals=result['model_generated_correct_finals'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required.')
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[6]
    print(json.dumps(main(root),indent=2))
