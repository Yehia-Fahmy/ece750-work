"""Refresh retained exposure evidence locally; verify the portable frozen snapshot."""
from pathlib import Path

from ..cloud32b_final import freshness as historical, operator as old_operator, tasks
from ..cloud32b_matched import support as s
from . import evidence


def build(calibration_state):
    old = s.collect.read(evidence.OLD/'package.json')
    previous = s.collect.read(evidence.OLD/'local-registry-inventory.json')
    history = s.collect.read(evidence.OLD/'freshness-history.json')
    forbidden = historical.verify(history)
    records = []
    for r in previous['records']:
        registry, case = Path(r['source']), Path(r['case_path'])
        if s.digest(registry) != r['registry_sha256'] or s.digest(case) != r['case_sha256']:
            raise ValueError('retained pre-calibration export changed')
        fp = tasks.content_fingerprint(s.collect.read(case))
        if fp != r['task_content_sha256']:
            raise ValueError('retained content fingerprint changed')
        records.append(dict(assignment=r['assignment'],stage=r['stage'],registry_sha256=r['registry_sha256'],
                            case_sha256=r['case_sha256'],task_content_sha256=fp,
                            package_sha256=r['package_sha256']))
    state = Path(calibration_state)
    old_operator.check_registry(old, evidence.OLD/'package.json', state)
    assessment = s.collect.read(evidence.CAL/'assessment.json')
    for name,h in assessment['seals'].items():
        if s.digest(state/'calibration'/name/'seal.json') != h:
            raise ValueError('retained calibration seal differs')
    for path in sorted((state/'registry').glob('*.json')):
        r = s.collect.read(path)
        if r['stage'] != 'calibration' or r['package_sha256'] != evidence.PACKAGE_SHA:
            raise ValueError('unexpected retained calibration registry')
        case = state/r['stage']/r['shard']/'episodes'/r['assignment']/'case.json'
        records.append(dict(assignment=r['assignment'],stage=r['stage'],registry_sha256=s.digest(path),
                            case_sha256=s.digest(case),task_content_sha256=tasks.content_fingerprint(s.collect.read(case)),
                            package_sha256=r['package_sha256']))
    final = sorted(b['task_content_sha256'] for b in old['stages']['final']['blocks'] if b['family'] in evidence.FAMILIES)
    consumed = sorted({r['task_content_sha256'] for r in records})
    if set(final).intersection(forbidden | set(consumed)):
        raise ValueError('final task exposed or overlaps historical excluded content')
    result = dict(schema='cloud32b-final360-retained-freshness-v1',passed=True,
                  historical_inventory_sha256=s.digest(evidence.OLD/'local-registry-inventory.json'),
                  historical_freshness_sha256=s.digest(evidence.OLD/'freshness-history.json'),
                  original_calibration_review_sha256=evidence.REVIEW_SHA,
                  registry_records=records,consumed_content_sha256=consumed,
                  unexposed_final_content_sha256=final,
                  limitations=['Retained exports only; absence of unretained external exposure is not proven.',
                               'Reconcile snapshot against any new runs and target registry at final admission.'],
                  model_requests=0,provider_requests=0)
    verify(result,old)
    return result


def verify(value, old):
    if (value.get('schema')!='cloud32b-final360-retained-freshness-v1' or value.get('passed') is not True or
            value.get('historical_inventory_sha256')!=s.digest(evidence.OLD/'local-registry-inventory.json') or
            value.get('historical_freshness_sha256')!=s.digest(evidence.OLD/'freshness-history.json') or
            value.get('original_calibration_review_sha256')!=evidence.REVIEW_SHA):
        raise ValueError('freshness snapshot provenance differs')
    records=value['registry_records']
    previous=s.collect.read(evidence.OLD/'local-registry-inventory.json')['records']
    calibration={r['id']:r for r in old['stages']['calibration']['schedule']}
    if len(records)!=len(previous)+32 or len({r['assignment'] for r in records})!=len(records):
        raise ValueError('retained exposure denominator/identities differ')
    indexed={r['assignment']:r for r in records}
    for r in previous:
        expected={k:r[k] for k in ('assignment','stage','registry_sha256','case_sha256','task_content_sha256','package_sha256')}
        if indexed.get(r['assignment'])!=expected:
            raise ValueError('prior exposure mapping changed')
    blocks={b['id']:b for b in old['stages']['calibration']['blocks']}
    for ident,row in calibration.items():
        r=indexed.get(ident,{})
        if (r.get('stage')!='calibration' or r.get('package_sha256')!=evidence.PACKAGE_SHA or
                r.get('task_content_sha256')!=blocks[row['block_id']]['task_content_sha256']):
            raise ValueError('calibration exposure missing or misbound')
    final=sorted(b['task_content_sha256'] for b in old['stages']['final']['blocks'] if b['family'] in evidence.FAMILIES)
    consumed=sorted({r['task_content_sha256'] for r in records})
    forbidden=set(s.collect.read(evidence.OLD/'freshness-history.json')['forbidden'])
    if (value.get('consumed_content_sha256')!=consumed or value.get('unexposed_final_content_sha256')!=final or
            len(final)!=120 or set(final).intersection(forbidden | set(consumed))):
        raise ValueError('final freshness/content mapping differs')
    return value
