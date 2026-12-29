"""Read the delivered ZIP once, extract into a fresh directory, print a portable receipt."""
import hashlib,json,sys,unicodedata,zipfile
from pathlib import Path,PurePosixPath
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(1<<20),b''):h.update(c)
 return h.hexdigest()
archive,target=map(Path,sys.argv[1:3])
target.mkdir(parents=True,exist_ok=False)
with zipfile.ZipFile(archive) as z:
 files={}
 for item in z.infolist():
  name=unicodedata.normalize('NFC',item.filename);p=PurePosixPath(name)
  if not name.startswith('SOL1000/') or '..' in p.parts or p.is_absolute() or name in files or '\\' in name or ((item.external_attr>>16)&0o170000)==0o120000:
   raise ValueError('Archive path is not unique and local')
  files[name]=item.file_size
 z.extractall(target)
folder=target/'SOL1000'
r=dict(filename=archive.name,archiveSHA256=sha(archive),archiveBytes=archive.stat().st_size,entries=len(files),uncompressedBytes=sum(files.values()),entryPage=sha(folder/'index.html'),
 rootFiles=sorted(q.name for q in folder.iterdir() if q.is_file()),pdfFiles=sorted(k for k in files if k.lower().endswith('.pdf')),objectFiles=sum(1 for k in files if not k.endswith('/')))
print(json.dumps(r,ensure_ascii=False,indent=2))
