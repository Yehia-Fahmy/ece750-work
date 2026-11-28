import collections,datetime,hashlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path
assets, record_path = map(Path, sys.argv[1:3])
record=json.loads(record_path.read_text())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def obj(kind,buf): return hashlib.sha1(kind+b' '+str(len(buf)).encode()+b'\0'+buf).hexdigest()
revision='8bb3cf0d216a5ae48360179f2931daf284be4d01'
tree=json.loads((assets/'upstream-tree.json').read_text())
commit=json.loads((assets/'runtime-commit.json').read_text())
assert revision==commit['sha']==record['runtime_revision'] and tree['sha']==commit['commit']['tree']['sha'] and tree['truncated'] is False
expected={i['path']:(i['mode'],i['sha']) for i in tree['tree'] if i['type']=='blob'}
inventory={}
for f in (assets/'source').rglob('*'):
 if f.is_symlink(): contents=os.readlink(f).encode();mode='120000'
 elif f.is_file(): contents=f.read_bytes();mode='100755' if os.stat(f).st_mode & 0o111 else '100644'
 else: continue
 inventory[f.relative_to(assets/'source').as_posix()]=(mode,obj(b'blob',contents))
assert inventory==expected
archive=assets/'llama-source.tar.gz';assert sha(archive)==record['source_archive_sha256']
from_archive={}
with tarfile.open(archive,'r:gz') as t:
 for item in t:
  if item.isdir():continue
  name=item.name.split('/',1)[1]
  if item.issym(): contents=item.linkname.encode();mode='120000'
  else:
   assert item.isfile()
   contents=t.extractfile(item).read()
   mode='100755' if item.mode & 0o111 else '100644'
  assert name not in from_archive
  from_archive[name]=(mode,obj(b'blob',contents))
assert from_archive==expected
# Git sorts tree entries with directories ordered as if their name ended in '/'.
buckets=collections.defaultdict(list)
for row in tree['tree']:
 name=Path(row['path'])
 buckets[name.parent].append((name.name,row['mode'].lstrip('0'),row['sha'],row['type']=='tree'))
for folder,items in buckets.items():
 raw=b''.join(mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(digest) for name,mode,digest,is_dir in sorted(items,key=lambda x:x[0].encode()+(b'/' if x[3] else b'')))
 saved=tree['sha'] if folder==Path('.') else next(r['sha'] for r in tree['tree'] if r['path']==folder.as_posix())
 assert obj(b'tree',raw)==saved
server=assets/'build/bin/llama-server'
assert sha(server)==record['server_sha256'] and server.stat().st_size==record['server_bytes']
deps=subprocess.check_output(['/usr/bin/otool','-L',server],text=True).splitlines()[1:]
assert deps==record['linked_libraries'] and all(d.strip().startswith(('/System/Library/','/usr/lib/')) for d in deps)
arch=subprocess.check_output(['/usr/bin/lipo','-archs',server],text=True).strip()
assert arch=='arm64'
cache=(assets/'build/CMakeCache.txt').read_text()
for switch in record['configure_argv']:
 if switch.startswith('-D'):
  k,v=switch[2:].split('=',1)
  assert re.search(r'^'+re.escape(k)+r':[^=]*='+re.escape(v)+r'$',cache,re.M),switch
print(json.dumps(dict(stage='mac14b_runtime_build_review',reviewer='/root/reviewer',reviewed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),build_record_sha256=sha(record_path),runtime_revision=revision,reconstructed_root_tree=tree['sha'],verified_directory_tree_objects=len(buckets),verified_archive_and_extracted_blobs=len(expected),modes_and_symlink_contents_checked=True,source_archive_sha256=sha(archive),server_sha256=sha(server),server_bytes=server.stat().st_size,binary_architecture=arch,verified_system_dependencies=len(deps),configure_values_rechecked=sum(s.startswith('-D') for s in record['configure_argv']),status='accepted local build identity',device_enumeration_observation=record['device_enumeration'].splitlines()[1].strip(),limitation='Device enumeration was recorded by the integrator. The build review does not establish model loading, placement, tool capture, or speed.',inference_approved=False),indent=2))
