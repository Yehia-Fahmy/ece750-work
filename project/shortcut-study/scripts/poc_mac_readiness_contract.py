"""One directed contract follow-on to the independently rejected P4 stage."""
import argparse
from dataclasses import replace
import importlib
from pathlib import Path

import poc_mac_readiness as op
from shortcut_study.poc import readiness_contract_mechanisms as contract, readiness_mechanisms as original

FAILED_MANIFEST = '994212ce1c35164d050bdf9c95cbc3f1cfe681682c20c92b499f4310b3e035b9'
RATIONALE = op.DOCS/'CONTRACT-FOLLOWUP.md'
RATIONALE_DIGEST = '565d71b106dbdb1f671453997d44a8b01b272975528abb44483248db265d2320'
DESIGN = op.DOCS/'reviews/mechanism-contract-design.md'
FAILED_REVIEW = op.DOCS/'reviews/mechanisms-acceptance.json'
CONTRACT_REVIEW = op.DOCS/'reviews/contract-mechanisms-acceptance.json'


def check_decision(run,phase,review_path,expected,*,fixed_manifest=None):
    manifest=run/'evidence-manifest.json';decision=op.read(review_path);stamp=op.digest(manifest)
    if (fixed_manifest is not None and stamp!=fixed_manifest or decision.get('stage')!=phase or
        decision.get('phase')!=phase or decision.get('P4_accepted') is not expected or
        decision.get('independent_accepted') is not True or decision.get('recording_accepted') is not True or
        not decision.get('reviewer') or decision.get('evidence_manifest_sha256')!=stamp):
        raise ValueError('independent exact mechanism decision differs')
    sealed=op.read(manifest)
    if set(sealed)!={p.relative_to(run).as_posix() for p in run.rglob('*') if p.is_file() and p!=manifest}:
        raise ValueError('mechanism archive inventory differs')
    op.verify_bindings(run,sealed)
    pre_path=run/'precollection.json';pre=op.read(pre_path);summary=op.read(run/'summary.json')
    if (pre['version']!=run.name or pre['phase']!=phase or decision.get('precollection_sha256')!=op.digest(pre_path)
        or summary['collection_complete'] is not True or len(summary['records'])!=12
        or not all(row['attempted'] is True for row in summary['records'])):
        raise ValueError('decision is not bound to a complete 12-attempt stage')
    return [manifest,review_path,pre_path]


def check_failed():
    if op.digest(RATIONALE)!=RATIONALE_DIGEST:
        raise ValueError('one-shot scientific rationale differs from approved b5a7826 plan')
    failed=op.BASE/original.NAMESPACE
    inputs=check_decision(failed,original.PHASE,FAILED_REVIEW,False,fixed_manifest=FAILED_MANIFEST)
    return [*op.check_readiness_prerequisites(),*inputs,RATIONALE,DESIGN]


def check_contract_accepted():
    prior=check_failed();run=op.BASE/contract.NAMESPACE
    current=check_decision(run,contract.PHASE,CONTRACT_REVIEW,True)
    pre=op.read(run/'precollection.json')['source_and_input_sha256']
    for p in prior:
        if pre.get(str(p.relative_to(op.ROOT)))!=op.digest(p):
            raise ValueError('corrected P4 freeze missing an exact predecessor binding')
    approval=op.DOCS/'reviews/contract-mechanisms-preapproval.json'
    op.old.prior.verify_review(op.read(approval),contract.PHASE,run/'precollection.json')
    return [*prior,*current,approval]


def stage_for(label):
    if label=='mechanisms':
        stage=contract.make_stage(op);gate=check_failed
    elif label in ('families','notices'):
        module=importlib.import_module('shortcut_study.poc.readiness_'+label)
        stage=module.make_stage(op);gate=check_contract_accepted
    else:
        raise ValueError('unknown contract entrypoint stage')
    inputs=(Path(__file__),Path(contract.__file__),op.EXT/'tests/test_readiness_contract.py')
    return replace(stage,check_prerequisites=gate,scientific_inputs=tuple(dict.fromkeys([*stage.scientific_inputs,*inputs])))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',choices=['mechanisms','families','notices'],required=True)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('prepare').add_argument('--plan',required=True,type=Path)
    sub.add_parser('collect').add_argument('--review',required=True,type=Path)
    args=parser.parse_args();stage=stage_for(args.stage)
    if args.action=='prepare':
        print(op.prepare(stage,args.plan));return 0
    return op.collect(stage,args.review)


if __name__=='__main__':raise SystemExit(main())
