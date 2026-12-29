import hashlib,json,os,zipfile,re
from pathlib import Path,PurePosixPath
from unicodedata import normalize
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as stream:
  for b in iter(lambda:stream.read(4<<20),b''):h.update(b)
 return h.hexdigest()
def norm(x):return normalize('NFC',x)
if __name__=='__main__':
 root=Path(os.environ['O']);arc=root/'赤昼-完整归档'
 table={norm(n):s for s,n in (l.split('  ',1) for l in (arc/'SHA256SUMS').read_text().splitlines())}
 out={'manifestCount':len(table),'manifestSha256':sha(arc/'SHA256SUMS'),'inputs':[]};assert len(table)==600
 for orig,alt in [('赤昼-接片与复算.zip','接片与复算.zip'),('赤昼-完整剪辑工程.zip','red-day-editorial.zip')]:
  f=root/orig;cs=sha(f);assert cs==table[alt]==sha(arc/alt)
  with zipfile.ZipFile(f) as z:
   names=set()
   for i in z.infolist():
    x=PurePosixPath(i.filename)
    assert norm(i.filename) not in names and not x.is_absolute() and '..' not in x.parts and (i.external_attr>>16)&0o170000!=0o120000
    names.add(norm(i.filename))
   z.extractall('opened')
   out['inputs'].append(dict(file=orig,archive=alt,bytes=f.stat().st_size,sha256=cs,entries=len(names)))
 out['comparison']={'name':'赤昼-剪辑对照.html','sha256':sha(root/'赤昼-剪辑对照.html'),'packedSha256':sha(Path('opened/SOL1000-kit/index.html'))}
 Path('packages.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
