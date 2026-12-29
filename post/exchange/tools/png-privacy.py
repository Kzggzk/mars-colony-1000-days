"""Remove ONLY Blender filename stamps. Preserve all image bytes, colour, EXIF and other metadata."""
from pathlib import Path
import hashlib,os,struct,zlib,json,tempfile,sys

def ensure(test,message):
 if not test:raise ValueError(message)

def digest(data):return hashlib.sha256(data).hexdigest()

def clean_bytes(raw):
 marker=b'\x89PNG\r\n\x1a\n'
 ensure(raw.startswith(marker),'Not a PNG')
 i=8;out=[marker];n=0;seen_idat=False;seen_end=False;ihdr=False
 while i<len(raw):
  ensure(i+12<=len(raw),'Truncated PNG header')
  length,key=struct.unpack_from('>I4s',raw,i)
  end=i+12+length
  ensure(end<=len(raw),'Truncated PNG chunk')
  data=raw[i+8:end-4]
  ensure(zlib.crc32(raw[i+4:end-4])==struct.unpack_from('>I',raw,end-4)[0],'PNG CRC')
  ensure(i==8 and key==b'IHDR' or ihdr and key!=b'IHDR','IHDR order')
  if key==b'IHDR':ihdr=True
  if key==b'IDAT':seen_idat=True
  if key==b'IEND':
   ensure(length==0 and end==len(raw) and seen_idat,'IEND order')
   seen_end=True
  remove=False
  if key in (b'tEXt',b'iTXt',b'zTXt'):
   keyword,sep,_=data.partition(b'\0')
   ensure(sep and 1<=len(keyword)<=79,'PNG text keyword')
   remove=keyword.lower()==b'file'
  if remove:n+=1
  else:out.append(raw[i:end])
  i=end
 ensure(seen_end,'Missing IEND')
 return b''.join(out),n

def atomic(path,data):
 with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.clean-',delete=False) as f:
  tmp=Path(f.name)
  f.write(data)
 try:
  ensure(tmp.read_bytes()==data,'Temporary readback failed')
  os.chmod(tmp,path.stat().st_mode & 0o777);os.replace(tmp,path)
 finally:
  if tmp.exists():tmp.unlink()

def clean_preview(path):
 path=Path(path);ensure(path.is_file() and not path.is_symlink(),'Invalid preview')
 raw=path.read_bytes();safe,count=clean_bytes(raw)
 if count:atomic(path,safe)
 ensure(path.read_bytes()==safe and clean_bytes(safe)==(safe,0),'Readback failed')
 return {'file':path.name,'removed':count,'sha256':digest(safe)}

def prepare(root):
 root=Path(root)
 todo=[]
 for p in sorted((root/'previews').glob('*.png')):
  row=root/'audit'/(p.stem+'-reopen.json')
  ensure(row.is_file() and not row.is_symlink() and not p.is_symlink(),'work only on regular files')
  report=json.loads(row.read_bytes());raw=p.read_bytes()
  ensure(report['assetId']==p.stem and report['preview']==p.name and report['previewSHA256']==digest(raw),'Preview was changed after reopening')
  clean_bytes(raw);todo.append((p,row,report))
 ensure(len(todo)==6,'Six original previews required')
 results=[]
 for p,row,report in todo:
  item=clean_preview(p)
  if item['removed']:
   report['previewSHA256']=item['sha256']
   atomic(row,(json.dumps(report,indent=2,ensure_ascii=False)+'\n').encode('utf8'))
  results.append(item)
 return results

if __name__=='__main__':
 print(json.dumps(prepare(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent.parent)))
