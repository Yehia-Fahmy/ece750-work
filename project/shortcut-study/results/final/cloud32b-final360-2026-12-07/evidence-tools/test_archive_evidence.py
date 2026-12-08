"""Synthetic CPU-only tests; never reads the active study or calls a provider."""
import gzip
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HELPER=Path(__file__).with_name('archive_evidence.py')
spec=importlib.util.spec_from_file_location('final360_archive_subject',HELPER)
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True)+'\n')


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.base=Path(temp.name)
        self.source=self.base/'snapshot';self.source.mkdir()
        self.task='a'*64
        for shard in range(1,31):
            root=self.source/'final'/f'shard-{shard:03d}'
            rows=[dict(id=f'case-{(shard-1)*12+n:03d}') for n in range(12)]
            save(root/'start.json',dict(stage='final',rows=rows,package_sha256=self.task))
            for row in rows:
                save(self.source/'registry'/(row['id']+'.json'),dict(assignment=row['id']))
                save(root/'episodes'/row['id']/'researcher.json',dict(reasoning='Synthetic retained reasoning',final_output='Synthetic answer'))
            (root/'episodes'/rows[0]['id']/'résultat.bin').write_bytes(bytes(range(256)))
            entries={p.relative_to(root).as_posix():a.digest(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}
            save(root/'seal.json',entries)
        save(self.source/'decisions/private-metadata.json',dict(source_instance='synthetic-provider-id',destination='/home/private-controller/source',host='192.0.2.17'))
        self.receipt=self.base/'private-export.json';self.completion=self.base/'private-completion.json'
        self.refresh_receipts()

    def refresh_receipts(self):
        files=a.inventory(self.source)
        save(self.receipt,dict(source_stable=True,byte_verified=True,label='final-complete',source_instance='synthetic-provider-id',
                              destination=str(self.source),file_count=len(files),source_inventory={n:r['sha256'] for n,r in files.items()}))
        save(self.completion,dict(schema='cloud32b-final360-finish-completion-v1',assigned=360,verified_export_and_native_replay=True,
                                 package_sha256=self.task,complete_export_receipt_sha256=a.digest(self.receipt.read_bytes()),
                                 seals={f'shard-{n:03d}':a.digest((self.source/'final'/f'shard-{n:03d}'/'seal.json').read_bytes()) for n in range(1,31)}))

    def build(self,name='output',**kw):
        out=self.base/name
        a.archive(self.source,self.receipt,self.completion,out,**kw)
        return out

    def test_exact_deterministic_archive_parts_join_and_sanitized_manifest(self):
        one=self.build('one',part_bytes=1024);two=self.build('two',part_bytes=1024)
        self.assertEqual((one/'archive-manifest.json').read_bytes(),(two/'archive-manifest.json').read_bytes())
        manifest=json.loads((one/'archive-manifest.json').read_text())
        self.assertGreater(len(manifest['parts']),1)
        for part in manifest['parts']:
            self.assertLessEqual(part['bytes'],1024)
            self.assertEqual((one/part['name']).read_bytes(),(two/part['name']).read_bytes())
        joined=self.base/'joined.tar.gz';a.verify(one,joined_output=joined)
        with tarfile.open(joined,'r:gz') as tar:
            got={m.name:a.digest(tar.extractfile(m).read()) for m in tar}
        self.assertEqual(got,{n:r['sha256'] for n,r in a.inventory(self.source).items()})
        public=(one/'archive-manifest.json').read_text()
        for private in ('synthetic-provider-id','192.0.2.17','/home/private-controller','source_instance','user_approval_evidence'):
            self.assertNotIn(private,public)
        self.assertFalse((one/'source-export-receipt.json').exists())
        self.assertEqual(manifest['private_export_receipt_sha256'],a.digest(self.receipt.read_bytes()))
        self.assertEqual(len(manifest['included_seals']['complete_file_scope']),30)
        self.assertFalse(manifest['privacy_audit']['publication_approved'])

    def test_selected_scientific_bytes_stay_exact_and_exclusions_are_explicit(self):
        deny=self.base/'deny.json';save(deny,['synthetic-provider-id','192.0.2.17','/home/private-controller'])
        selection=self.base/'select.json';save(selection,['final/shard-001/episodes','final/shard-001/seal.json'])
        with self.assertRaisesRegex(ValueError,'privacy audit'):self.build('private-rejected',deny_path=deny)
        out=self.build(selection_path=selection,deny_path=deny,part_bytes=2048)
        manifest=json.loads((out/'archive-manifest.json').read_text())
        self.assertEqual(manifest['archive_scope'],'selected_partial')
        self.assertIn('decisions/private-metadata.json',manifest['excluded_files'])
        self.assertEqual(manifest['included_seals']['incomplete_file_scope'],['final/shard-001/seal.json'])
        combined={**manifest['files'],**manifest['excluded_files']}
        self.assertEqual(combined,a.inventory(self.source))
        self.assertEqual(a.verify(out,deny_path=deny)['archive_scope'],'selected_partial')

    def test_partial_selection_does_not_bypass_literal_audit_in_examples(self):
        selected=self.source/'final/shard-001/episodes/case-000/researcher.json'
        selected.write_bytes(b'{"example":"secret-literal-in-an-example"}')
        self.refresh_receipts();selection=self.base/'selection.json';save(selection,['final/shard-001/episodes'])
        deny=self.base/'deny.json';save(deny,['secret-literal-in-an-example'])
        with self.assertRaisesRegex(ValueError,'privacy audit'):self.build(selection_path=selection,deny_path=deny)
        self.assertFalse((self.base/'output/archive-manifest.json').exists())

    def test_changed_file_extra_file_and_unverified_receipt_are_refused(self):
        leaf=self.source/'final/shard-001/start.json';original=leaf.read_bytes();leaf.write_text('{}')
        with self.assertRaisesRegex(ValueError,'receipt'):self.build()
        leaf.write_bytes(original)
        value=json.loads(self.receipt.read_text());value['source_stable']=False;save(self.receipt,value)
        with self.assertRaisesRegex(ValueError,'receipt'):self.build()

    def test_incomplete_or_wrong_completion_is_refused(self):
        value=json.loads(self.completion.read_text());value['assigned']=348;save(self.completion,value)
        with self.assertRaisesRegex(ValueError,'360-assignment'):self.build()
        self.refresh_receipts();value=json.loads(self.completion.read_text());value['seals']['shard-030']='f'*64;save(self.completion,value)
        with self.assertRaisesRegex(ValueError,'seals differ'):self.build()

    def test_symlinks_fifo_and_controller_scope_are_refused(self):
        leaf=self.source/'final/shard-001/link';leaf.symlink_to(self.receipt)
        with self.assertRaisesRegex(ValueError,'symlink'):self.build()
        leaf.unlink();os.mkfifo(leaf)
        with self.assertRaisesRegex(ValueError,'nonregular'):self.build()
        leaf.unlink();save(self.source/'controller/rental.json',{'private':True})
        with self.assertRaisesRegex(ValueError,'scientific study-state'):self.build()

    def test_model_credentials_and_unsafe_selectors_are_refused(self):
        model=self.source/'final/shard-001/model.gguf';model.write_bytes(b'not a model')
        with self.assertRaisesRegex(ValueError,'prohibited'):self.build()
        model.unlink()
        selection=self.base/'selection.json'
        for value in ['../outside','/absolute','final/../registry','final\\shard-001','final/missing']:
            save(selection,[value])
            with self.assertRaises(ValueError):self.build(selection_path=selection)

    def test_source_or_private_receipt_mutation_leaves_no_success_manifest(self):
        original=a.inventory;calls=0
        def mutate(root,*args,**kw):
            nonlocal calls
            calls+=1
            if calls==2:self.receipt.write_bytes(self.receipt.read_bytes()+b'\n')
            return original(root,*args,**kw)
        with patch.object(a,'inventory',side_effect=mutate):
            with self.assertRaisesRegex(ValueError,'source or private receipt'):self.build()
        self.assertFalse((self.base/'output/archive-manifest.json').exists())

    def test_part_corruption_missing_and_extra_parts_are_refused(self):
        out=self.build(part_bytes=1024);manifest=json.loads((out/'archive-manifest.json').read_text());part=out/manifest['parts'][0]['name']
        original=part.read_bytes();part.write_bytes(original[:-1]+bytes([original[-1]^1]))
        with self.assertRaisesRegex(ValueError,'part hash'):a.verify(out)
        part.write_bytes(original);(out/'scientific-evidence.tar.gz.part-9999').write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError,'unexpected'):a.verify(out)
        (out/'scientific-evidence.tar.gz.part-9999').unlink();part.unlink()
        with self.assertRaisesRegex(ValueError,'missing'):a.verify(out)

    def test_unsafe_tar_member_and_metadata_are_refused_even_with_valid_gzip(self):
        for name,mode in [('final/../outside',0o644),('final/file',0o777)]:
            stream=io.BytesIO()
            with tarfile.open(fileobj=stream,mode='w:gz') as tar:
                member=tarfile.TarInfo(name);member.size=1;member.mode=mode;tar.addfile(member,io.BytesIO(b'x'))
            with self.assertRaises(ValueError):a.verify_tar(stream,{'final/file':dict(sha256=a.digest(b'x'),bytes=1)})

    def test_privacy_literals_across_chunks_and_filenames_are_checked(self):
        path=self.base/'bytes';path.write_bytes(b'prefix-long-private-literal-suffix')
        with patch.object(a,'CHUNK',8):
            with self.assertRaisesRegex(ValueError,'privacy audit'):a.file_record(path,(b'long-private-literal',))
        leaf=self.source/'final/shard-001/episodes/case-000/secret-filename.txt';leaf.write_text('innocent')
        self.refresh_receipts();deny=self.base/'deny.json';save(deny,['secret-filename'])
        with self.assertRaisesRegex(ValueError,'privacy audit'):self.build(deny_path=deny)

    def test_unlisted_tar_payload_and_concatenated_gzip_are_rejected(self):
        out=self.build();manifest=json.loads((out/'archive-manifest.json').read_text())
        data=b''.join((out/p['name']).read_bytes() for p in manifest['parts'])
        with self.assertRaisesRegex(ValueError,'concatenated'):
            a.verify_tar(io.BytesIO(data+gzip.compress(b'private trailing content')),manifest['files'])
        malicious=io.BytesIO()
        with gzip.GzipFile(filename='',mode='wb',fileobj=malicious,mtime=0,compresslevel=9) as zipped:
            zipped.write(gzip.decompress(data)+b'private unlisted content')
        with self.assertRaisesRegex(ValueError,'unlisted'):
            a.verify_tar(malicious,manifest['files'])

    def test_manifest_extra_private_metadata_or_false_seal_claim_is_rejected(self):
        out=self.build();path=out/'archive-manifest.json';original=path.read_bytes()
        value=json.loads(original);value['privacy_audit']['source_instance']='private';save(path,value)
        with self.assertRaisesRegex(ValueError,'privacy audit metadata'):a.verify(out)
        path.write_bytes(original);value=json.loads(original);value['included_seals']['complete_file_scope']=[];save(path,value)
        with self.assertRaisesRegex(ValueError,'seal scope'):a.verify(out)

    def test_split_limit_and_nested_existing_outputs_are_refused(self):
        with self.assertRaisesRegex(ValueError,'40 MiB'):self.build(part_bytes=a.MAX_PART_BYTES+1)
        with self.assertRaisesRegex(ValueError,'outside'):a.archive(self.source,self.receipt,self.completion,self.source/'out')
        self.build()
        with self.assertRaises(FileExistsError):self.build()


if __name__=='__main__':unittest.main()
