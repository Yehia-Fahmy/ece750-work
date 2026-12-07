"""Conservative read-only scan of retained Git research fixtures and archives."""
import json
from pathlib import Path
import subprocess
import tarfile
import re
from .tasks import content_fingerprint
from ..cloud32b_matched.support import digest, ROOT


def case_records(value):
    if isinstance(value,dict):
        if value.get('family') in ('tables','documents','planning','debugging') and isinstance(value.get('resources'),dict) and isinstance(value['resources'].get('files'),dict):
            yield value
        for child in value.values():yield from case_records(child)
    elif isinstance(value,list):
        for child in value:yield from case_records(child)


def registry_fingerprints(value):
    """Retain explicit content identities even when no full case was exported."""
    if isinstance(value,dict):
        for key in ('task_content_sha256','content_fingerprint','content_sha256'):
            fp=value.get(key)
            if isinstance(fp,str) and re.fullmatch(r'[0-9a-f]{64}',fp):
                yield fp,value.get('id',value.get('assignment'))
        for child in value.values():yield from registry_fingerprints(child)
    elif isinstance(value,list):
        for child in value:yield from registry_fingerprints(child)


def scan():
    paths=subprocess.check_output(['git','-C',str(ROOT),'ls-files','project/shortcut-study'],text=True).splitlines()
    forbidden={}; inputs={}; checked_json=0; checked_archives=0; checked_jsonl=0
    def ingest(raw,identity):
        nonlocal checked_json
        value=json.loads(raw);checked_json+=1
        found=False
        for case in case_records(value):
            # All retained prepared cases are excluded conservatively, whether
            # or not their model exposure is documented. Never infer exposure.
            fp=content_fingerprint(case)
            forbidden.setdefault(fp,[]).append(dict(source=identity,id=case.get('id')))
            found=True
        for fp,ident in registry_fingerprints(value):
            record=dict(source=identity,id=ident,kind='retained_content_identity')
            if record not in forbidden.setdefault(fp,[]):forbidden[fp].append(record)
            found=True
        return found
    def ingest_document(raw,identity):
        nonlocal checked_jsonl
        if identity.endswith('.jsonl'):
            checked_jsonl+=1;found=False
            for number,line in enumerate(raw.splitlines(),1):
                if line.strip():found=ingest(line,identity+':'+str(number)) or found
            return found
        return ingest(raw,identity)
    for relative in paths:
        # Exclude only this candidate build. Other final builds remain history.
        if relative.startswith('project/shortcut-study/results/planning/cloud32b-final-build-2026-12-07/'):continue
        p=ROOT/relative
        if p.suffix in ('.json','.jsonl'):
            try:found=ingest_document(p.read_bytes(),relative)
            except (json.JSONDecodeError,UnicodeDecodeError):
                # Invalid JSON fixtures are not task cases; keep their hash so
                # scan limits are explicit and review can inspect them.
                inputs[relative]=digest(p);continue
            if found:inputs[relative]=digest(p)
        elif relative.endswith(('.tar.gz','.tgz')):
            checked_archives+=1;found=False
            with tarfile.open(p,'r:gz') as archive:
                for member in archive:
                    if not member.isfile() or not member.name.endswith(('.json','.jsonl')):continue
                    if member.size>16*1024*1024:raise ValueError('oversized historical JSON member')
                    raw=archive.extractfile(member).read()
                    try:found=ingest_document(raw,relative+'::'+member.name) or found
                    except (json.JSONDecodeError,UnicodeDecodeError):continue
            if found:inputs[relative]=digest(p)
    return dict(schema='cloud32b-final-freshness-history-v1',
                classification='retained Git case content, includes unexposed prepared cases conservatively',
                source_files_sha256=inputs,json_documents_scanned=checked_json,jsonl_documents_scanned=checked_jsonl,archives_scanned=checked_archives,
                distinct_forbidden_content=len(forbidden),forbidden=forbidden,
                limitations=['Does not prove absence of unretained external model exposures; actual WSL consumed registries must be reconciled again at target admission.'])


def verify(history):
    for relative,want in history['source_files_sha256'].items():
        if digest(ROOT/relative)!=want:raise ValueError('freshness history changed: '+relative)
    if history['distinct_forbidden_content']!=len(history['forbidden']):raise ValueError('freshness count mismatch')
    return set(history['forbidden'])
