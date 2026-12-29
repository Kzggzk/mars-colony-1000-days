"""Split the two locked masters into raw byte ranges. Read the full input before acceptance."""
from pathlib import Path
import argparse, hashlib, json, os
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--input',required=True,type=Path)
p.add_argument('--dest',required=True,type=Path)
p.add_argument('--mib',type=int,default=192)
args=p.parse_args()
if not 32<=args.mib<=1024:raise ValueError('volume size')
args.dest.mkdir(parents=True,exist_ok=True)
manifest={'schema':1,'partBytes':args.mib*1024*1024,'tag':'masters-v1.0.0','files':{}}
digits=3
for key,src in [('master','hq'),('clean','source')]:
    d=json.loads(Path(f'evidence/release/print/release-{src}.json').read_bytes())
    inp=args.input/d['file']
    if d['status']!='PASS' or inp.stat().st_size!=d['bytes']:raise ValueError(str(inp))
    r=manifest['files'][key]={k:d[k] for k in ('file','bytes','sha256','width','height','frames','fps','profile','audioPCM24Sha256','clean')}
    r['parts']=parts=[]
    srcsha=hashlib.sha256()
    with inp.open('rb') as f:
        while True:
            pos=f.tell()
            b=f.read(manifest['partBytes'])
            if not b:break
            srcsha.update(b)
            digest=hashlib.sha256(b).hexdigest()
            name='SOL1000-'+key+'.mov.'+str(len(parts)+1).zfill(digits)
            path=args.dest/name
            if path.exists():
                if path.stat().st_size!=len(b) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError(name)
            else:
                temp=args.dest/(name+'.'+str(os.getpid())+'.tmp')
                with temp.open('xb')as out:out.write(b)
                temp.replace(path)
            parts.append({'name':name,'offset':pos,'bytes':len(b),'sha256':digest})
    if srcsha.hexdigest()!=d['sha256']:raise ValueError('input changed')
    print(key,len(parts),inp.stat().st_size,srcsha.hexdigest(),flush=True)
out=args.dest/'red-day-masters.json'
data=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
if out.exists() and out.read_bytes()!=data:raise ValueError('existing different manifest')
if not out.exists():out.write_bytes(data)
print(out.name,len(data),hashlib.sha256(data).hexdigest())
