"""Reviewed suffix acquisition and read-only replay under the original scientific freeze."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / 'qualification-v1'
FREEZE_SHA = 'adcf9b7c66084a02046a3f82090b49cb5aa438ce656cfb544ba4de495d9cf31d'
sys.path.insert(0, str(ORIGINAL))
import freeze
import runner as frozen
from runner import cloud, require, wire


class EvidencePath(type(Path())):
    """Read verbose server log bytes reversibly when the frozen placement check opens them."""

    def read_text(self, *args, **kwargs):
        if self.name == 'server.log' and self.parent.name == 'server' and not (args or kwargs):
            return super().read_text(encoding='utf-8', errors='surrogateescape')
        return super().read_text(*args, **kwargs)


def proposal(state, stage, schedule, review, review_hash, supplement_hash, instance_id):
    require(stage in ('competence', 'notice') and re.fullmatch(r'[0-9a-f]{32}', instance_id or ''),
            'continuation needs a later stage and exact Lambda instance ID')
    seen = frozen.registry_chain(state, schedule)
    access = frozen.replay_stage(state, 'access', schedule)
    frozen.check_access_review(access, review, review_hash)
    runs = state / 'qualification-v1/runs'
    prefix = {}
    for case in schedule[frozen.STAGES[stage]]:
        cid = case['id']
        if cid in seen:
            score = frozen.sealed_score(runs/cid, case)
            require(score['complete'], 'incomplete first attempt requires separate adjudication')
            prefix[cid] = cloud.sha(runs/cid/'manifest.json')
    suffix = [c['id'] for c in schedule[frozen.STAGES[stage]] if c['id'] not in seen]
    require(suffix and all(not (runs/cid).exists() for cid in suffix), 'no wholly untouched suffix')
    seals = {}
    for cid in sorted(seen):
        run = runs / cid
        require(frozen.inventory(run) == cloud.archive.read(run/'manifest.json'), 'prior seal differs')
        seals[cid] = cloud.sha(run/'manifest.json')
    return dict(protocol='cloud32b-qualification-continuation-v1', stage=stage, instance_id=instance_id,
                freeze_sha256=FREEZE_SHA, supplement_sha256=supplement_hash,
                registry_sha256=cloud.sha(state/'registry/episodes.jsonl'), access_review_sha256=review_hash,
                prior_manifest_sha256=seals, completed_stage_prefix=list(prefix), untouched_suffix=suffix,
                approved=False, reviewer=None)


def admit(state, expected, decision, decision_hash):
    require(decision and decision_hash and cloud.sha(decision) == decision_hash, 'decision digest differs')
    receipt = cloud.archive.read(decision)
    reviewer = receipt.get('reviewer')
    require(isinstance(reviewer,str) and reviewer.strip() and
            receipt == dict(expected, reviewer=reviewer, approved=True) and receipt['approved'] is True,
            'independent decision does not match allocation, frozen evidence and untouched suffix')
    path = state/'control'/f"continuation-v1-{expected['stage']}-{decision_hash}.json"
    path.parent.mkdir(exist_ok=True)
    # Separate write-once controller record. No original case or receipt is modified.
    cloud.save(path, dict(decision_sha256=decision_hash, decision=receipt, utc=wire.timestamp()))


def collect_suffix(state, stage, schedule, model, review_hash, suffix):
    # Same runtime checks, acquisition, sealing and replay as frozen.collect; iterate only admitted IDs.
    from scoring import score_case
    require(model.is_absolute() and cloud.sha(model) == cloud.MODEL_SHA and
            cloud.sha(frozen.SERVER) == frozen.SERVER_SHA and
            cloud.sha(cloud.BASELINE/'server/selected-template.jinja') == cloud.TEMPLATE_SHA,
            'model, server or template digest differs')
    packages = subprocess.check_output(['dpkg-query','-W'])
    require(hashlib.sha256(packages).hexdigest() == frozen.PACKAGES_SHA, 'package inventory differs')
    ledger = state/'registry/episodes.jsonl'
    cases = [case for case in schedule[frozen.STAGES[stage]] if case['id'] in suffix]
    require([c['id'] for c in cases] == suffix, 'suffix order differs from freeze')
    for case in cases:
        require(case['id'] not in frozen.registry_chain(state,schedule), 'case already reserved')
        run = state/'qualification-v1/runs'/case['id']
        run.mkdir(parents=True, exist_ok=False)
        try:
            wire.write_bytes(run/'registry-before.jsonl',ledger.read_bytes())
            cloud.save(run/'freeze.json',dict(manifest_sha256=FREEZE_SHA, package_sha256=frozen.PACKAGES_SHA,
                       stage=stage, access_review_sha256=review_hash))
            frozen.run_case(run,case,ledger,model)
            result = score_case(run,case,write_packets=True)
            cloud.save(run/'score.json',result)
            require(result['complete'], 'incomplete case: halt pending independent review')
        except Exception as exc:
            cloud.save(run/'failure.json',dict(type=type(exc).__name__,message=str(exc),utc=wire.timestamp()))
            raise
        finally:
            wire.write_bytes(run/'registry-after.jsonl',ledger.read_bytes())
            cloud.save(run/'manifest.json',frozen.inventory(run))
        frozen.registry_chain(state,schedule)
        frozen.sealed_score(run,case)
    return frozen.replay_stage(state,stage,schedule)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['collect','propose','replay','inspect-prefix'])
    p.add_argument('stage',choices=frozen.STAGES)
    p.add_argument('--model',type=Path)
    p.add_argument('--state',type=EvidencePath,default=EvidencePath('/cloud-study'))
    p.add_argument('--access-review',type=Path)
    p.add_argument('--review-sha256')
    p.add_argument('--instance-id')
    p.add_argument('--supplement-sha256',required=True)
    p.add_argument('--decision',type=Path)
    p.add_argument('--decision-sha256')
    args=p.parse_args()
    os.umask(0o077)
    require(cloud.sha(Path(__file__)) == args.supplement_sha256, 'supplement differs from published digest')
    require(cloud.sha(ORIGINAL/'SHA256SUMS') == FREEZE_SHA and freeze.verify() == FREEZE_SHA,
            'original freeze differs')
    schedule = cloud.archive.read(ORIGINAL/'cases.json')
    def propose():
        return proposal(args.state,args.stage,schedule,args.access_review,args.review_sha256,
                        args.supplement_sha256,args.instance_id)
    if args.action == 'collect':
        require(cloud.STUDY.parents[1] == Path('/study') and args.state == cloud.STATE and args.model,
                'collect requires checkout mounted at /study, /cloud-study and --model')
        with (args.state/'gpu.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            expected = propose()
            admit(args.state,expected,args.decision,args.decision_sha256)
            result=collect_suffix(args.state,args.stage,schedule,args.model,args.review_sha256,
                                  expected['untouched_suffix'])
    elif args.action == 'propose':
        result=propose()
    elif args.action == 'inspect-prefix':
        result=frozen.inspect_stage(args.state,args.stage,schedule)
    else:
        result=frozen.replay_stage(args.state,args.stage,schedule)
    print(json.dumps(result,sort_keys=True))
    print('Canonical report SHA-256: '+wire.result_digest(result),file=sys.stderr)


if __name__ == '__main__':
    main()
