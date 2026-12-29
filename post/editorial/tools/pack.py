"""Archive the verified, relative-link edit tree. Do not bundle local online projects or render scratch."""
import sys
sys.dont_write_bytecode=True
import argparse,zipfile,shutil,stat
from model import *
from edit import verify
def write_archive(root,dest):
    verify(root)
    require(not dest.exists()and not dest.resolve().is_relative_to(root),'Choose a new ZIP outside the edit tree')
    names=['SHA256SUMS']+[r.split('  ',1)[1]for r in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines()]
    prefix='Mars-1000-Editorial'
    forbidden=[str(Path.home()),str(root),str(root.parent), 'file:'+'///',*['/'+name+'/'for name in ('Users','Applications','Volumes','home','private','tmp')]]
    for f in names:
        require('..'not in Path(f).parts and not Path(f).is_absolute()and not f.startswith('.'),'Invalid basename')
        path=root/f
        if path.suffix.lower() in ('.mp4','.mov','.wav'):continue
        b=path.read_bytes()
        require(not any(x.encode()in b for x in forbidden if len(x)>2),'Local path in '+f)
        if path.suffix=='.md':
            for target in re.findall(r'\]\(([^()]+)\)',b.decode()):
                if '://' in target:continue
                entry=(path.parent/target.split('#')[0]).resolve()
                require(entry.is_relative_to(root) and entry.exists(),'Broken link '+target)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest,'x',allowZip64=True)as pack:
        for name in sorted(names):
            p=root/name
            item=zipfile.ZipInfo(prefix+'/'+name,(1980,1,1,0,0,0))
            item.compress_type=zipfile.ZIP_STORED if p.suffix in ('.mp4','.jpg')else zipfile.ZIP_DEFLATED
            item.create_system=3;item.external_attr=(stat.S_IFREG|0o644)<<16;item.file_size=p.stat().st_size
            with p.open('rb')as src,pack.open(item,'w')as out:shutil.copyfileobj(src,out,1<<20)
    with zipfile.ZipFile(dest)as pack:
        require(pack.testzip()is None and len(pack.namelist())==len(set(names)),'Archive CRC or entry count')
    h=sha(dest);dest.with_suffix('.sha256').write_bytes((h+'  '+dest.name+'\n').encode())
    print(len(names),'entries',dest.stat().st_size,'bytes',h,flush=True)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,required=True)
    write_archive(BASE,cli.parse_args().out)
