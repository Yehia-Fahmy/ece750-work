"""Verify the complete 360-case export before optional explicitly approved release."""
from export import inventory
from rental import write_new, extension
from shortcut_study.cloud32b_final360_finish import operator, package
from shortcut_study.cloud32b_matched import support as s


def completion_value(root):
    setup = s.collect.read(root / 'launch.json')
    config = s.collect.read(extension(root) / 'orchestration.json')
    manifest = config['checkout'] + '/' + config['manifest_relative']
    from pathlib import Path
    manifest = Path(manifest)
    exported = root / 'export-final-complete'
    receipt_path = root / 'export-final-complete-receipt.json'
    receipt = s.collect.read(receipt_path)
    if (receipt.get('source_stable') is not True or receipt.get('byte_verified') is not True or
            receipt.get('source_inventory') != inventory(exported) or
            receipt.get('label') != 'final-complete' or receipt.get('destination') != str(exported) or
            receipt.get('source_instance') != (root / 'instance-id').read_text().strip()):
        raise ValueError('complete export is not stable and byte verified')
    amendment = Path(config['checkout']) / config['amendment_relative']
    operator.verify_amendment(amendment, manifest)
    from shortcut_study.cloud32b_final360_auto import package as tasks
    spec = tasks.verify(manifest)
    if s.digest(manifest) != s.digest(Path(setup['manifest'])):
        raise ValueError('completion package differs from approved rental')
    roots = sorted((exported / 'final').glob('shard-*'))
    if [p.name for p in roots] != [f'shard-{i:03d}' for i in range(1, 31)]:
        raise ValueError('final completion requires exactly30shards')
    operator.check_controls(exported, manifest, roots[0] / 'assets.json', amendment)
    boundary_path = extension(root) / 'boundary.json'
    boundary = s.collect.read(boundary_path)
    if config.get('boundary_sha256') != s.digest(boundary_path):
        raise ValueError('completion migration boundary changed')
    prefix = boundary['prefix_seals']
    if prefix != {p.name: s.digest(p / 'seal.json') for p in roots[:len(prefix)]}:
        raise ValueError('completion preserved prefix differs from independently admitted boundary')
    operator.check_registry(spec, manifest, exported)
    assigned = []
    for recorded in roots:
        operator.prior.original.verify_seal(recorded)
        operator.verified_advance(exported, recorded, 'final', manifest, amendment)
        start = s.collect.read(recorded / 'start.json')
        if int(recorded.name.split('-')[1]) > len(prefix):
            if (start.get('admission_sha256') != config['admission_sha256'] or
                    s.digest(recorded / 'admission.json') != config['admission_sha256'] or
                    start.get('execution_amendment_sha256') != s.digest(amendment)):
                raise ValueError('completion new execution admission differs')
        elif 'execution_amendment_sha256' in start:
            raise ValueError('original boundary was relabeled as amended')
        assigned.extend(start['rows'])
    if assigned != spec['stages']['final']['schedule'] or len(assigned) != 360:
        raise ValueError('completion is not exact full assigned denominator')
    return dict(schema='cloud32b-final360-finish-completion-v1', execution_amendment_sha256=s.digest(amendment), package_sha256=s.digest(manifest),
                services_sha256=s.digest(extension(root) / 'services.json'),
                complete_export_receipt_sha256=s.digest(receipt_path),
                seals={p.name: s.digest(p / 'seal.json') for p in roots}, assigned=360,
                verified_export_and_native_replay=True)


def verify_completion(root, value):
    if value != completion_value(root): raise ValueError('completion evidence changed')
    return value


def record_completion(root):
    value = completion_value(root)
    path = extension(root) / 'completion.json'
    if path.exists(): verify_completion(root, s.collect.read(path))
    else: write_new(path, value)
    return value
