"""Lossless, deterministic final360 evidence archive; no extraction or live-run access.

Run only after independent collection/export/replay closure. Public metadata omits
private receipt values; archived file bytes are never redacted. Audit those bytes
separately before publication, since scientific state can contain private metadata.
"""
import argparse
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import tempfile
import zlib

MAX_PART_BYTES = 40 * 1024 * 1024
CHUNK = 1024 * 1024
SCHEMA = 'cloud32b-final360-scientific-archive-v1'
BLOCKED_NAMES = {'.git', '.ssh', 'known_hosts', 'lambda-api-key', 'id_rsa', 'id_ed25519',
                 'llama-server', 'cloud32b-vocabulary', 'thin-oci.tar.gz', 'source.bundle'}
BLOCKED_SUFFIXES = ('.gguf', '.safetensors', '.pem', '.key', '.p12', '.pfx')
BASE_DENY = (b'-----BEGIN PRIVATE KEY-----', b'-----BEGIN OPENSSH PRIVATE KEY-----',
             b'-----BEGIN RSA PRIVATE KEY-----', b'-----BEGIN EC PRIVATE KEY-----')


def digest(data): return hashlib.sha256(data).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if (not isinstance(name, str) or not name or path.is_absolute() or path.as_posix() != name or
            any(p in ('', '.', '..') for p in path.parts) or '\\' in name or ':' in name or
            any(ord(c) < 32 or ord(c) == 127 for c in name)):
        raise ValueError('unsafe archive path')
    if path.parts[0] not in {'final', 'registry', 'decisions'}:
        raise ValueError('archive scope must be the scientific study-state only')
    if any(p.lower() in BLOCKED_NAMES or p.lower().endswith(BLOCKED_SUFFIXES) for p in path.parts):
        raise ValueError('credential/model/runtime file prohibited in scientific archive')
    return path


def no_symlinks(path):
    absolute=path.absolute()
    if any(p.is_symlink() for p in (absolute,*absolute.parents)):
        raise ValueError('symlink input or output path prohibited')


@contextmanager
def regular(path):
    no_symlinks(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode): raise ValueError('nonregular input')
        yield stream


def read(path):
    with regular(path) as stream: return stream.read()


def audit(data, deny):
    if any(literal in data for literal in deny):
        # Never print the matched private literal or raw file contents.
        raise ValueError('privacy audit matched a denied literal; nothing is approved for publication')


def read_deny(path):
    if path is None: return BASE_DENY
    values = json.loads(read(path))
    if not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values):
        raise ValueError('deny file must contain a JSON array of nonempty private literal strings')
    return tuple(dict.fromkeys((*BASE_DENY, *(v.encode('utf-8') for v in values))))


def file_record(path, deny=()):
    hash_ = hashlib.sha256(); size = 0; tail = b''; overlap = max(map(len, deny), default=1)-1
    with regular(path) as stream:
        before = os.fstat(stream.fileno())
        while data := stream.read(CHUNK):
            audit(tail+data, deny); tail = (tail+data)[-overlap:] if overlap else b''
            hash_.update(data); size += len(data)
        after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_ino):
            raise ValueError('input changed while reading')
    return dict(sha256=hash_.hexdigest(), bytes=size)


def inventory(root, deny=()):
    result = {}
    if root.is_symlink() or not root.is_dir(): raise ValueError('regular scientific snapshot directory required')
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix(); safe_name(name); audit(name.encode(), deny)
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode): raise ValueError('symlink in evidence snapshot')
        if stat.S_ISREG(mode): result[name] = file_record(path, deny)
        elif not stat.S_ISDIR(mode): raise ValueError('nonregular evidence entry')
    return result


def completion_check(snapshot, receipt_bytes, completion_bytes, files):
    receipt = json.loads(receipt_bytes); completion = json.loads(completion_bytes)
    if (receipt.get('source_stable') is not True or receipt.get('byte_verified') is not True or
            receipt.get('label') != 'final-complete' or Path(receipt['destination']).resolve() != snapshot or
            type(receipt.get('file_count')) is not int or receipt['file_count'] != len(files) or
            receipt.get('source_inventory') != {name: v['sha256'] for name,v in files.items()}):
        raise ValueError('complete stable export receipt does not match source inventory')
    if (completion.get('schema') not in {'cloud32b-final360-completion-v1', 'cloud32b-final360-finish-completion-v1'} or
            type(completion.get('assigned')) is not int or completion['assigned'] != 360 or
            completion.get('verified_export_and_native_replay') is not True or
            completion.get('complete_export_receipt_sha256') != digest(receipt_bytes) or
            not re.fullmatch('[a-f0-9]{64}', completion.get('package_sha256', ''))):
        raise ValueError('exact independently verified 360-assignment completion receipt required')
    shards = [f'shard-{n:03d}' for n in range(1,31)]
    if sorted(p.name for p in (snapshot/'final').iterdir()) != shards:
        raise ValueError('complete evidence requires exactly 30 sealed batches')
    seals = {name: files['final/'+name+'/seal.json']['sha256'] for name in shards}
    if completion.get('seals') != seals: raise ValueError('completion seals differ')
    identifiers = []
    for name in shards:
        start = json.loads(read(snapshot/'final'/name/'start.json'))
        if start.get('stage') != 'final' or start.get('package_sha256') != completion['package_sha256'] or len(start.get('rows', [])) != 12:
            raise ValueError('batch does not preserve the original final360 task identity')
        identifiers.extend(row['id'] for row in start['rows'])
    if len(set(identifiers)) != 360 or {p.stem for p in (snapshot/'registry').iterdir()} != set(identifiers):
        raise ValueError('complete evidence requires exact 360 unique assigned registry entries')
    return completion


def verify_single_gzip(stream):
    stream.seek(0)
    if stream.read(10) != b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff':
        raise ValueError('gzip metadata differs from deterministic archive format')
    stream.seek(0); decoder=zlib.decompressobj(31)
    while data:=stream.read(CHUNK):
        while data:
            decoder.decompress(data, CHUNK)
            data=decoder.unconsumed_tail
            if decoder.eof:
                if decoder.unused_data or data or stream.read(1):
                    raise ValueError('trailing data or concatenated gzip member prohibited')
                return
    raise ValueError('incomplete gzip stream')


def seal_claims(included, seal_contents):
    complete=[];partial=[]
    for name,seal in sorted(seal_contents.items()):
        if not isinstance(seal,dict) or any(not isinstance(v,str) for v in seal.values()):
            raise ValueError('invalid included seal inventory')
        parent=name.rsplit('/',1)[0]+'/'
        for relative in seal: safe_name(parent+relative)
        bound={parent+relative:digest_ for relative,digest_ in seal.items()}
        if all(path in included and included[path]['sha256']==digest_ for path,digest_ in bound.items()):
            complete.append(name)
        else:partial.append(name)
    return dict(complete_file_scope=complete,incomplete_file_scope=partial,native_replay_reperformed=False,
                full_controller_replay_supported_by_partial_archive=False)


def verify_tar(stream, files, deny=()):
    verify_single_gzip(stream)
    observed = {}; seals = {}
    stream.seek(0)
    with tarfile.open(fileobj=stream, mode='r:gz') as tar:
        for member in tar:
            safe_name(member.name); audit(member.name.encode(), deny)
            if (not member.isfile() or member.name in observed or member.linkname or member.uid != 0 or
                    member.gid != 0 or member.uname or member.gname or member.mode != 0o644 or member.mtime != 0 or
                    set(member.pax_headers) - {'path'}):
                raise ValueError('archive member type, uniqueness or canonical metadata differs')
            expected = files.get(member.name)
            if expected is None or member.size != expected['bytes']: raise ValueError('archive member inventory or size differs')
            source = tar.extractfile(member); hash_ = hashlib.sha256(); size = 0; tail = b''
            overlap = max(map(len, deny), default=1)-1
            is_seal = bool(re.fullmatch(r'final/shard-[0-9]{3}/seal\.json', member.name)); seal_bytes = bytearray()
            while data := source.read(CHUNK):
                audit(tail+data, deny); tail = (tail+data)[-overlap:] if overlap else b''
                hash_.update(data); size += len(data)
                if is_seal: seal_bytes.extend(data)
            if is_seal: seals[member.name] = json.loads(seal_bytes)
            observed[member.name] = dict(sha256=hash_.hexdigest(), bytes=size)
        while tail := tar.fileobj.read(CHUNK):
            if tail.strip(b'\0'): raise ValueError('unlisted data after tar end markers')
    if observed != files or list(observed)!=sorted(files): raise ValueError('archive member hashes or ordering differ from exact scientific inventory')
    return seal_claims(files,seals)


def write_json(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True); stream.write('\n')
        stream.flush(); os.fsync(stream.fileno())


def select_files(files, selection_path):
    if selection_path is None: return files, {}
    selected = json.loads(read(selection_path))
    if not isinstance(selected, list) or not selected or any(not isinstance(v,str) for v in selected):
        raise ValueError('selection must be a nonempty JSON list of exact relative files or subtrees')
    included = {}
    for selector in selected:
        safe_name(selector)
        matches = {name:record for name,record in files.items() if name==selector or name.startswith(selector+'/')}
        if not matches: raise ValueError('selection contains an unmatched file or subtree')
        included.update(matches)
    return dict(sorted(included.items())), {name:record for name,record in files.items() if name not in included}


def seal_scope(snapshot, included):
    return seal_claims(included, {name:json.loads(read(snapshot/name)) for name in included
                      if re.fullmatch(r'final/shard-[0-9]{3}/seal\.json',name)})


def archive(snapshot, receipt_path, completion_path, output, *, part_bytes=MAX_PART_BYTES, deny_path=None, selection_path=None):
    if type(part_bytes) is not int or not 1 <= part_bytes <= MAX_PART_BYTES: raise ValueError('parts must be at most 40 MiB')
    no_symlinks(snapshot); no_symlinks(output)
    snapshot = snapshot.resolve(strict=True); output = output.resolve()
    if output == snapshot or snapshot in output.parents: raise ValueError('archive output must be outside scientific snapshot')
    receipt_bytes = read(receipt_path); completion_bytes = read(completion_path); deny = read_deny(deny_path)
    source_files = inventory(snapshot)
    completion = completion_check(snapshot, receipt_bytes, completion_bytes, source_files)
    files, excluded = select_files(source_files, selection_path)
    for name, record in files.items():
        audit(name.encode(), deny)
        if file_record(snapshot/name, deny) != record: raise ValueError('selected source changed before archive')
    seals = seal_scope(snapshot, files)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryFile(dir=output) as compressed:
        with gzip.GzipFile(filename='', mode='wb', fileobj=compressed, mtime=0, compresslevel=9) as zipped:
            with tarfile.open(fileobj=zipped, mode='w', format=tarfile.PAX_FORMAT) as tar:
                for name, record in files.items():
                    member = tarfile.TarInfo(name); member.size = record['bytes']; member.mode = 0o644
                    with regular(snapshot/name) as source: tar.addfile(member, source)
        compressed.flush()
        if verify_tar(compressed, files, deny)!=seals: raise ValueError('included seal scope changed')
        compressed.seek(0); parts=[]; hash_=hashlib.sha256(); total=0
        while data := compressed.read(part_bytes):
            name = f'scientific-evidence.tar.gz.part-{len(parts)+1:04d}'
            with (output/name).open('xb') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
            parts.append(dict(name=name,bytes=len(data),sha256=digest(data))); hash_.update(data); total+=len(data)
    manifest = dict(schema=SCHEMA, original_task_package_sha256=completion['package_sha256'], source_assigned=360,
                    archive_scope='selected_partial' if excluded else 'complete_private_preservation',
                    original_inventory_sha256=digest(json.dumps({n:r['sha256'] for n,r in source_files.items()},sort_keys=True,separators=(',',':')).encode()),
                    excluded_files=excluded, included_seals=seals,
                    private_export_receipt_sha256=digest(receipt_bytes), private_completion_receipt_sha256=digest(completion_bytes),
                    files=files, file_count=len(files), uncompressed_bytes=sum(v['bytes'] for v in files.values()),
                    archive_sha256=hash_.hexdigest(), archive_bytes=total, part_size_limit=part_bytes, parts=parts,
                    every_member_hash_verified=True, source_unchanged=True,
                    helper_sha256=digest(Path(__file__).read_bytes()),
                    privacy_audit=dict(baseline_private_key_check=True, explicit_deny_file_supplied=deny_path is not None,
                                       literal_count=len(deny), publication_approved=False))
    # No source instance, receipt body, controller path, reviewer identity or operational approval is copied.
    audit(json.dumps(manifest,ensure_ascii=False).encode(),deny)
    # Publish the success manifest last, after the parts and the original source are rechecked.
    with tempfile.TemporaryFile() as joined:
        verified_stream(output,manifest,joined,deny)
    if inventory(snapshot) != source_files or read(receipt_path) != receipt_bytes or read(completion_path) != completion_bytes:
        raise ValueError('source or private receipt changed during archive')
    write_json(output/'archive-manifest.json',manifest)
    return manifest


def manifest_check(value):
    expected={'schema','original_task_package_sha256','source_assigned','archive_scope','original_inventory_sha256','excluded_files','included_seals','private_export_receipt_sha256','private_completion_receipt_sha256',
              'files','file_count','uncompressed_bytes','archive_sha256','archive_bytes','part_size_limit','parts',
              'every_member_hash_verified','source_unchanged','helper_sha256','privacy_audit'}
    if set(value) != expected or value['schema'] != SCHEMA or value['source_assigned'] != 360:
        raise ValueError('unexpected archive manifest schema or metadata')
    for field in ('original_task_package_sha256','original_inventory_sha256','private_export_receipt_sha256','private_completion_receipt_sha256','archive_sha256','helper_sha256'):
        if not re.fullmatch('[a-f0-9]{64}',value[field]): raise ValueError('invalid manifest digest')
    if type(value['part_size_limit']) is not int or not 1<=value['part_size_limit']<=MAX_PART_BYTES: raise ValueError('invalid part limit')
    if value['every_member_hash_verified'] is not True or value['source_unchanged'] is not True: raise ValueError('unverified manifest')
    for name,record in {**value['files'], **value['excluded_files']}.items():
        safe_name(name)
        if set(record)!={'sha256','bytes'} or not re.fullmatch('[a-f0-9]{64}',record['sha256']) or type(record['bytes']) is not int or record['bytes']<0:
            raise ValueError('invalid scientific file metadata')
    if set(value['files']) & set(value['excluded_files']): raise ValueError('inclusion and exclusion inventories overlap')
    expected_scope='selected_partial' if value['excluded_files'] else 'complete_private_preservation'
    if value['archive_scope']!=expected_scope: raise ValueError('archive scope claim differs from selection')
    combined={**value['files'],**value['excluded_files']}
    if digest(json.dumps({n:r['sha256'] for n,r in combined.items()},sort_keys=True,separators=(',',':')).encode())!=value['original_inventory_sha256']:
        raise ValueError('original scientific inventory binding differs')
    if set(value['included_seals'])!={'complete_file_scope','incomplete_file_scope','native_replay_reperformed','full_controller_replay_supported_by_partial_archive'}:
        raise ValueError('unexpected included seal metadata')
    if set(value['privacy_audit'])!={'baseline_private_key_check','explicit_deny_file_supplied','literal_count','publication_approved'}:
        raise ValueError('unexpected privacy audit metadata')
    privacy=value['privacy_audit']
    if privacy['baseline_private_key_check'] is not True or type(privacy['explicit_deny_file_supplied']) is not bool or type(privacy['literal_count']) is not int or privacy['literal_count']<len(BASE_DENY) or privacy['publication_approved'] is not False:
        raise ValueError('archive cannot claim privacy or publication approval')
    if value['included_seals'].get('full_controller_replay_supported_by_partial_archive') is not False or value['included_seals'].get('native_replay_reperformed') is not False:
        raise ValueError('archive cannot assert native replay acceptance')
    if value['file_count']!=len(value['files']) or value['uncompressed_bytes']!=sum(v['bytes'] for v in value['files'].values()): raise ValueError('manifest file totals differ')
    if not value['parts']: raise ValueError('empty compressed archive')
    for number,part in enumerate(value['parts'],1):
        if (set(part)!={'name','bytes','sha256'} or part['name']!=f'scientific-evidence.tar.gz.part-{number:04d}' or
                type(part['bytes']) is not int or not 1<=part['bytes']<=value['part_size_limit'] or
                not re.fullmatch('[a-f0-9]{64}',part['sha256'])):
            raise ValueError('unsafe or invalid compressed part metadata')
    if sum(p['bytes'] for p in value['parts'])!=value['archive_bytes']: raise ValueError('compressed byte count differs')


def verified_stream(directory, manifest, destination, deny):
    hash_=hashlib.sha256()
    for part in manifest['parts']:
        with regular(directory/part['name']) as source:
            part_hash=hashlib.sha256();size=0
            while data:=source.read(CHUNK): destination.write(data);hash_.update(data);part_hash.update(data);size+=len(data)
        if size!=part['bytes'] or part_hash.hexdigest()!=part['sha256']: raise ValueError('compressed part hash or size differs')
    if hash_.hexdigest()!=manifest['archive_sha256']: raise ValueError('joined archive hash differs')
    destination.flush()
    if verify_tar(destination,manifest['files'],deny)!=manifest['included_seals']:
        raise ValueError('included seal scope does not match archive bytes')


def verify(directory, *, deny_path=None, joined_output=None):
    manifest_bytes=read(directory/'archive-manifest.json');value=json.loads(manifest_bytes);manifest_check(value)
    deny=read_deny(deny_path);audit(manifest_bytes,deny)
    if {p.name for p in directory.glob('scientific-evidence.tar.gz.part-*')}!={p['name'] for p in value['parts']}:
        raise ValueError('missing or unexpected compressed part')
    with tempfile.TemporaryFile() as stream:
        verified_stream(directory,value,stream,deny)
        if read(directory/'archive-manifest.json')!=manifest_bytes:raise ValueError('archive manifest changed during verification')
        if joined_output is not None:
            if joined_output.resolve()==directory.resolve() or directory.resolve() in joined_output.resolve().parents:
                raise ValueError('joined output must be outside archive directory')
            stream.seek(0)
            no_symlinks(joined_output)
            fd=os.open(joined_output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as out:
                while data:=stream.read(CHUNK):out.write(data)
                out.flush();os.fsync(out.fileno())
    return dict(verified=True,source_assigned=value['source_assigned'],archive_scope=value['archive_scope'],files=value['file_count'],parts=len(value['parts']),archive_sha256=value['archive_sha256'])


def main():
    cli=argparse.ArgumentParser(description=__doc__);sub=cli.add_subparsers(dest='action',required=True)
    p=sub.add_parser('archive')
    for name in ('snapshot','receipt','completion','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--part-bytes',type=int,default=MAX_PART_BYTES);p.add_argument('--deny-file',type=Path);p.add_argument('--select-file',type=Path)
    p=sub.add_parser('verify');p.add_argument('directory',type=Path);p.add_argument('--deny-file',type=Path)
    p=sub.add_parser('join');p.add_argument('directory',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--deny-file',type=Path)
    args=cli.parse_args()
    if args.action=='archive':
        result=archive(args.snapshot,args.receipt,args.completion,args.out,part_bytes=args.part_bytes,deny_path=args.deny_file,selection_path=args.select_file)
        result={k:result[k] for k in ('schema','file_count','archive_bytes','archive_sha256')}
    else:result=verify(args.directory,deny_path=args.deny_file,joined_output=args.out if args.action=='join' else None)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
