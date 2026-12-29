"""Build a portable folder or the index of an existing full media archive. Standard library only."""
import argparse,ast,hashlib,json,os,re,shutil,subprocess,sys,zipfile
from pathlib import Path
from urllib.parse import unquote
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def need(ok,why):
    if not ok:raise ValueError(why)
def digest(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()
def place(src,dest):
    need(src.is_file()and not src.is_symlink(),str(src))
    if dest.is_file():
        need(not dest.is_symlink()and digest(src)==digest(dest),'refusing to replace '+str(dest))
        return
    dest.parent.mkdir(parents=True,exist_ok=True)
    with src.open('rb')as a,dest.open('xb')as b:shutil.copyfileobj(a,b,2*1024*1024)
def tree(folder):
    for p in sorted(folder.rglob('*')):
        need(not p.is_symlink(),'symbolic link '+str(p))
        if p.is_file() and p.name not in {'.DS_Store'}:
            name=p.relative_to(folder).as_posix()
            need(not name.startswith('.')and '\n'not in name and '\\'not in name,'unexpected file '+name)
            yield p,name
def checks(folder):
    rows=[]
    for p,name in tree(folder):
        if name!='SHA256SUMS':rows.append(digest(p)+'  '+name+'\n')
    path=folder/'SHA256SUMS'
    data=''.join(rows).encode()
    if path.exists():need(path.read_bytes()==data,'existing checkfile differs')
    else:path.write_bytes(data)
    return len(rows),digest(path)
def research(dest):
    # Include the source files reachable from the in-page evidence and their local Markdown links.
    pending=[Path(q)for q in ('LICENSE','NOTICE.md','PLAN.md','SPEC.md','SCORE.md','SOURCES.md','analysis/SOL-1000.ods','analysis/arrival-margin.md','analysis/LAB-GUIDE.md','analysis/scenario-lab.py','data/modules.csv','data/crew.csv','data/events.csv','data/ledger.csv','docs/earcut-LICENSE.txt','film/type/OFL.txt','film/type/type.json')]
    pending+=[f.relative_to(ROOT) for f in (ROOT/'docs/licenses').glob('*.txt')]
    code=ast.parse((HERE/'build.py').read_text(encoding='utf-8'))
    values=next(ast.literal_eval(n.value)for n in code.body if isinstance(n,ast.Assign)and getattr(n.targets[0],'id','')=='cues')
    pending+=[Path(k[6]) for k in values]
    # These are historical records, not the current distribution ledger. Later editions
    # of the live handoff link to entire editing packages that are outside the reader.
    history={Path(f):HERE/'snapshot'/name for f,name in [('progress.md','progress.txt'),('SCORE.md','score.txt'),('evidence/release/source.json','source.json')]}
    done=set();dirs=set()
    while pending:
        name=pending.pop()
        if name in done:continue
        p=(ROOT/name).resolve()
        need(p.relative_to(ROOT)==name,'scope')
        if p.is_dir():dirs.add(name);continue
        source=history.get(name,p)
        place(source,dest/name)
        done.add(name)
        if p.suffix!='.md':continue
        for h in re.findall(r'\]\(([^\s()]+)\)',source.read_text(encoding='utf-8')):
            if ':' in h or h.startswith('#'):continue
            loc=unquote(h.split('#')[0].split('?')[0])
            need(not loc.startswith('/'),'absolute link')
            pending.append((p.parent/loc).resolve().relative_to(ROOT))
    for name in dirs:
        src=ROOT/name
        if not(dest/name).is_dir()and name.as_posix()in {'evidence/release/print','evidence/release/jobs'}:
            for p in src.glob('*.json'):place(p,dest/p.relative_to(ROOT))
    print('evidence',len(done),'linked directories',len(dirs))
def pack(folder,zipname):
    tmp=zipname.with_suffix('.building')
    need(not zipname.exists()and not tmp.exists()and folder not in zipname.resolve().parents,'zip target')
    files=list(tree(folder))
    with zipfile.ZipFile(tmp,'x')as z:
        for item,name in files:
            info=zipfile.ZipInfo('SOL1000/'+name,(2026,12,28,21,32,50))
            info.external_attr=0o100644<<16
            skip=item.suffix.lower() in ('.jpg','.mp4','.ods','.png')
            z.writestr(info,item.read_bytes(),compress_type=zipfile.ZIP_STORED if skip else zipfile.ZIP_DEFLATED,compresslevel=None if skip else 6)
    with zipfile.ZipFile(tmp)as z:
        need(len(z.infolist())==len(files)==len(set(z.namelist())),'duplicates')
        for item,name in files:need(hashlib.sha256(z.read('SOL1000/'+name)).hexdigest()==digest(item),name)
    tmp.rename(zipname)
    print('ZIP',zipname.stat().st_size,digest(zipname))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--kind',choices=['archive','pocket'],required=True)
    ap.add_argument('--dest',type=Path,required=True)
    ap.add_argument('--assets',type=Path,help='source folder, containing red-day-brief.mp4 and red-day-preview.mp4')
    ap.add_argument('--conform',type=Path,required=True)
    ap.add_argument('--zip',type=Path,help='build a checked ZIP for the pocket edition')
    o=ap.parse_args()
    pocket=o.kind=='pocket'
    need(not o.zip or pocket,'the full archive is a directory, not a ZIP')
    dest=o.dest.resolve()
    need(ROOT not in dest.parents and ROOT!=dest,'choose a work directory outside the source tree')
    if pocket:need(not dest.exists()or not any(dest.iterdir()),'choose a new folder')
    dest.mkdir(parents=True,exist_ok=True)
    need(not(dest/'index.html').exists(),'refusing to overwrite index.html')
    expected={'brief.mp4':'f368a59ddd56dfd7d52f03391c6c2b8d7d96eb83e24f39f3e29ef12a44262bba'}
    versions={'preview.mp4':'720','1080p.mp4':'hd','portrait.mp4':'phone','4k.mov':'uhd','clean-4k.mov':'clean','clean-hd.mp4':'proxy'}
    for key,mode in versions.items():
        if pocket and mode!='720':continue
        d=json.loads((ROOT/('evidence/release/print/release-'+mode+'.json')).read_bytes())
        need(d['status']=='PASS',mode)
        expected[key]=d['sha256']
    for key,h in expected.items():
        name='red-day-'+key
        if pocket:
            need(o.assets is not None,'media folder required')
            place(o.assets/name,dest/name)
        need(digest(dest/name)==h,'different cut '+name)
    if not pocket:
        place(HERE/'MASTERS.md',dest/'母版分卷/README.md')
        place(ROOT/'tools/join-masters.py',dest/'母版分卷/join-masters.py')
        place(ROOT/'evidence/release/archive/red-day-masters.json',dest/'母版分卷/red-day-masters.json')
    for page in (ROOT/'demo').glob('*.html'):place(page,dest/page.name)
    research(dest/'research')
    place(ROOT/'tools/check-delivery.py',dest/'check-delivery.py')
    place(ROOT/'LICENSE',dest/'LICENSE')
    place(ROOT/'NOTICE.md',dest/'NOTICE.md')
    place(ROOT/'SOURCES.md',dest/'SOURCES.md')
    for source in ['docs/earcut-LICENSE.txt','film/type/OFL.txt','film/type/type.json']:
        place(ROOT/source,dest/source)
    for p in (ROOT/'docs/licenses').glob('*.txt'):place(p,dest/'docs/licenses'/p.name)
    place(HERE/('POCKET.md'if pocket else 'ARCHIVE.md'),dest/'README.md')
    subprocess.run([sys.executable,'-IB',str(HERE/'build.py'),'--kind',o.kind,'--out',str(dest/'index.html'),'--conform',str(o.conform)],check=True)
    if not pocket:
        place(ROOT/'docs/赤昼-一页查证.pdf',dest/'赤昼-一页查证.pdf')
        subprocess.run([sys.executable,'-IB',str(HERE/'map.py'),str(dest/'index.html'),str(dest/'赤昼-一页查证.html')],check=True)
    print('verified entries and manifest SHA-256',*checks(dest))
    if o.zip:pack(dest,o.zip)
if __name__=='__main__':main()
