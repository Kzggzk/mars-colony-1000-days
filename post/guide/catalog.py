"""Issue a public byte catalog and compact index for a signed SOL 1000 directory.
No network. This only reads existing media. Files already present are never replaced.
"""
from pathlib import Path
import argparse,hashlib,json,os,runpy,zipfile
ROOT=Path(__file__).resolve().parents[2]
helper=runpy.run_path(str(ROOT/'tools/restore-release.py'))
check=helper['check'];sha=helper['sha'];relative=helper['relative']
INDEX=helper['INDEX'];TAG=helper['TAG']
groups={
 'start':'start.zip',
 'movies':'brief.mp4 preview.mp4 1080p.mp4 portrait.mp4 4k.mov clean-4k.mov',
 'editing':'clean-hd.mp4 editorial.zip tracks.zip hardware.zip brief-project.zip',
 'research':'interactive.zip visible.zip native-coverage.zip critique.zip lab.zip food.zip',
 'source':'source.zip offline-deps.zip python-rebuild.zip'}
kinds={'red-day-'+n:key for key,ll in groups.items()for n in ll.split()}
def issue(args):
    src=args.input.resolve();dest=args.dest.resolve()
    check(src!=dest and src not in dest.parents,'choose a new distribution directory')
    dest.mkdir(parents=True,exist_ok=True)
    check(not any(dest.iterdir()),'nonempty target')
    lines=(src/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    checks={}
    for line in lines:
        digest,_,n=line.partition('  ')
        relative(n)
        check(n not in checks and helper['path'](src,n).is_file(),n)
        checks[n]=digest
    check(set(n for n in checks if n.startswith('red-day-'))==set(kinds),'expected full media set')
    def record(f,n,g):
        return dict(path=n,group=g,bytes=f.stat().st_size,sha256=sha(f))
    manifest=json.loads((src/'母版分卷/red-day-masters.json').read_bytes())
    masterfiles={'母版分卷/'+n:'shared' for n in ('join-masters.py','README.md','red-day-masters.json')}
    mastermeta={}
    for k,v in manifest['files'].items():
        for r in v['parts']:
            name='母版分卷/'+r['name'];masterfiles[name]=k;mastermeta[name]=r
    check(set(k for k in checks if k.startswith('母版分卷/'))==set(masterfiles),'master volume inventory')
    deliver={**kinds,**masterfiles}
    index=dest/INDEX
    with zipfile.ZipFile(index,'x')as z:
        for n in sorted(set(checks)-set(deliver)|{'SHA256SUMS'}):
            data=(src/n).read_bytes()
            if n!='SHA256SUMS':check(hashlib.sha256(data).hexdigest()==checks[n],'source changed '+n)
            info=zipfile.ZipInfo(n,(2026,12,28,21,32,50))
            info.external_attr=0o100644<<16
            skip=Path(n).suffix.lower()in('.jpg','.mp4','.png','.ods')
            z.writestr(info,data,compress_type=zipfile.ZIP_STORED if skip else zipfile.ZIP_DEFLATED,compresslevel=None if skip else 6)
    with zipfile.ZipFile(index)as z:check(z.testzip()is None,'archive CRC')
    entries=[record(index,INDEX,'index')]
    check(set(args.divide)<=set(deliver) and 8<=args.mib<=256,'unknown part request')
    for name,group in deliver.items():
        f=src/name
        item=record(f,name,group)
        check(item['sha256']==checks[name],'source differs '+name)
        if name in mastermeta:check(all(item[k]==mastermeta[name][k]for k in ('bytes','sha256')),'different master')
        if name in args.divide:
            item['parts']=[]
            with f.open('rb')as srcfile:
                while True:
                    data=srcfile.read(args.mib*1024*1024)
                    if not data:break
                    chunk=dest/(f.name+'.part%03d'%(len(item['parts'])+1))
                    with chunk.open('xb')as fp:fp.write(data)
                    digest=sha(chunk)
                    check(digest==hashlib.sha256(data).hexdigest(),'part differs')
                    item['parts'].append(dict(name=chunk.name,bytes=len(data),sha256=digest))
        entries.append(item)
    c=dict(schema='sol1000/release-1',tag=TAG,checksum=sha(src/'SHA256SUMS'),items=entries)
    f=dest/'red-day-catalog.json'
    f.write_bytes((json.dumps(c,ensure_ascii=False,indent=2)+'\n').encode())
    pin=sha(f)
    check(helper['read_catalog'](f,pin)==c,'read back mismatch')
    template=(ROOT/'tools/restore-release.py').read_text(encoding='utf-8')
    check(template.count("PIN=''")==1,'template')
    issued=template.replace("PIN=''","PIN='"+pin+"'")
    (dest/'restore-release.py').write_bytes(issued.encode())
    kit=dest/'red-day-resume.zip'
    docs={'README.md':Path(__file__).with_name('RECOVER.md'),'restore-release.py':dest/'restore-release.py','red-day-catalog.json':f,'LICENSE':ROOT/'LICENSE'}
    payload={n:v.read_bytes()for n,v in docs.items()}
    payload['SHA256SUMS']=''.join(hashlib.sha256(b).hexdigest()+'  '+n+'\n' for n,b in sorted(payload.items())).encode()
    with zipfile.ZipFile(kit,'x')as z:
        for n,b in sorted(payload.items()):
            info=zipfile.ZipInfo('SOL1000-restore/'+n,(2026,12,28,21,32,50))
            info.external_attr=0o100644<<16
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(kit)as z:
        check(z.testzip()is None and len(z.namelist())==5,'resume kit CRC')
        for n,b in payload.items():check(z.read('SOL1000-restore/'+n)==b,'resume kit item')
    (dest/'SHA256SUMS').write_bytes(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(dest.iterdir())).encode('utf-8'))
    print(len(entries),'objects,',len(checks),'files after assembly,',sum(r['bytes']for r in entries),'bytes')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',required=True,type=Path)
    ap.add_argument('--dest',required=True,type=Path)
    ap.add_argument('--divide',action='append',default=[])
    ap.add_argument('--mib',type=int,default=64)
    issue(ap.parse_args())
