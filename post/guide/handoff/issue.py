"""Build an offline player and the optional P09 pickup/verification supplement."""
from pathlib import Path
import base64, json, sys, argparse, zipfile
HERE=Path(__file__).resolve().parent
BUNDLE=(HERE/'picture/proof.json').is_file()
ROOT=HERE if BUNDLE else HERE.parents[2]
sys.path.insert(0,str(HERE))
from seal import EXTRA,BASE,baseline,need,sha,digest
from install import CLIPS,PICK,FRAME
from timing import verify as timing
DOC=HERE if BUNDLE else ROOT/'evidence/release/delivery'
def player(local):
    read=(HERE/'take/compare.mp4').read_bytes()
    numbers=json.loads((HERE/'take/compare.json').read_bytes())
    need(timing(HERE/'take/compare.mp4')==numbers['timing'] and sha(read)==numbers['sha256']and len(numbers['frames'])==96,'presentation guide')
    if local:
        href='<p><a href="赤昼-接片与复算.zip">接片与复算包</a>　<a href="赤昼-完整剪辑工程.zip">原剪辑工程</a>　<a href="赤昼-离线演示器.html#frame=2252&amp;id=P07&amp;view=inspection">从 f2252 进入 3D</a></p>'
        src='data:video/mp4;base64,'+base64.b64encode(read).decode('ascii')
    else:
        href='<p><a href="README.md">操作说明</a>　<a href="take/take.camera.json">相机轨迹</a>　<a href="take/take.mp4">新镜头原片</a>　<a href="picture/proof.json">复验记录</a></p>'
        # Local file origins can taint a canvas. Preserve readback without any browser security exceptions.
        src='data:video/mp4;base64,'+base64.b64encode(read).decode('ascii')
    model=json.dumps(numbers,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    p=(HERE/'comparison.html').read_text(encoding='utf-8')
    for key,replacement in [('__VIDEO__',src),('__DATA__',model),('__LINKS__',href)]:
        need(p.count(key)==1,'template '+key)
        p=p.replace(key,replacement)
    return p.encode('utf8')
def emit(file,data):
    with file.open('xb') as out: out.write(data)
    need(file.read_bytes()==data,'file readback '+file.name)
def kit(out,movie):
    need(digest(movie)==CLIPS[PICK] and digest(HERE/'take/frames.csv')==FRAME,'camera asset')
    objects={'index.html':player(False),'take/Pickup.mov':movie.read_bytes()}
    def add(src,names,folder=''):
        for n in names.split():
            p=src/n
            need(p.is_file() and not p.is_symlink() and folder+n not in objects,'kit member '+n)
            objects[folder+n]=p.read_bytes()
    add(HERE,'README.md prepare.py seal.py compare.py capture.mjs editions.py install.py reconform.py check-kit.py timing.py comparison.html issue.py test-browser.mjs')
    add(HERE/'take','frames.csv take.mp4 take.camera.json take.json compare.mp4 compare.json Mars-Edit-Pickup.otio Mars-Mix-Pickup.otio','take/')
    add(DOC/'picture','proof.json from-saved-take.json report.md','picture/')
    add(DOC/'research','archive-replay.py checks.json editions.json notes.md','research/')
    need(sha(objects['research/archive-replay.py'])=='088a13d1e9a0013dbf0e371c0ec461c97910311892f9a5be522754a0d072d046'
        and sha(objects['research/checks.json'])=='3b2117bebb2cdc5203cee5caa79dff1d13b7b6643150ca036ac66df88b684dbe','research review pairing')
    add(ROOT,'LICENSE NOTICE.md')
    add(ROOT/'docs','earcut-LICENSE.txt','docs/')
    add(ROOT/'film/type','OFL.txt type.json','film/type/')
    add(ROOT/'docs/licenses',' '.join(sorted(p.name for p in (ROOT/'docs/licenses').glob('*.txt'))),'docs/licenses/')
    objects['SHA256SUMS']=''.join(sha(b)+'  '+n+'\n'for n,b in sorted(objects.items())).encode()
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,b in sorted(objects.items()):
            info=zipfile.ZipInfo('SOL1000-kit/'+n,(2026,12,29,4,15,0))
            info.external_attr=0o100644<<16
            method=zipfile.ZIP_STORED if n.endswith(('.mp4','.mov'))else zipfile.ZIP_DEFLATED
            z.writestr(info,b,compress_type=method,compresslevel=6)
    with zipfile.ZipFile(out) as z:
        need(len(z.namelist())==len(objects) and z.testzip() is None,'ZIP CRC')
        for n,b in objects.items():need(z.read('SOL1000-kit/'+n)==b,'different content '+n)
    print(len(objects),'kit files',out.stat().st_size,digest(out))
def augment(archive,package):
    manifest=archive/'SHA256SUMS'
    need(digest(manifest)==BASE and len(baseline(archive))==599,'only extend a verified duplicate of the original archive')
    data=manifest.read_bytes()
    with zipfile.ZipFile(package) as z:
        need(z.testzip()is None and z.read('SOL1000-kit/take/Pickup.mov') and
             sha(z.read('SOL1000-kit/take/Pickup.mov'))==CLIPS[PICK],'kit')
    emit(archive/EXTRA,package.read_bytes())
    ext=archive/'SHA256SUMS.p09'
    emit(ext,data+(digest(package)+'  '+EXTRA+'\n').encode())
    ext.replace(manifest)
    need(len(baseline(archive))==599,'base check')
    print('archive inventory',digest(manifest))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target',type=Path)
    parser.add_argument('--pickup',type=Path)
    parser.add_argument('--extend-copy',type=Path,help='Add an existing kit to a private duplicate of the original inventory')
    a=parser.parse_args()
    if a.extend_copy: augment(a.extend_copy,a.target)
    elif a.pickup: kit(a.target,a.pickup)
    else: emit(a.target,player(True))
