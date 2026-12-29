"""Place the tested P07 pickup in a separate editable project. No FFmpeg, browser or full archive required.
python3 -IBS install.py RED_DAY_EDITORIAL_ZIP NEW_DIRECTORY [--verify]
"""
from pathlib import Path
import argparse, json, shutil, sys, zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal import digest, need
from reconform import validate_otio, table, EDITS, SOUND, ORIGINAL, TITLE
SOURCE='c7c572e871d8ff53aa8018a634d9760091403b24cb458524ce144aa2c24a2c4f'
FRAME='d157866a9bcfe9e34f5420d9c37b37d8858d78def09f776461680a015aacae46'
PICK='media/Pickup.mov'
TAKE=Path(__file__).resolve().parent/'take'
CLIPS={'Mars-Edit-Pickup.otio':'30136bb0d6d3f0eeb647c0610de721aa088c0cc1e50fc6101fd916ef27b28bbc',
       'Mars-Mix-Pickup.otio':'36fd2d800f1473f02a1f579ff6e0958a70684dcdc4548043ce46923fdefe9a74',
       PICK:'e561373e77e608ea23cc8a9aa8a6a9fbbb513b15165e7347c11953f3ae7a2c45'}
def valid(f,h):
    need(f.is_file() and not f.is_symlink() and digest(f)==h,'different file '+f.name)
def read(z,n):
    return z.open('Mars-1000-Editorial/'+n)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editorial',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--verify',action='store_true',help='Read back without writing any files')
    args=parser.parse_args()
    src=args.editorial
    dest=args.out
    valid(src,SOURCE)
    valid(TAKE/'frames.csv',FRAME)
    need(not dest.is_symlink(),'choose a directory without links')
    rows=table(TAKE/'frames.csv')
    need(len(rows)==3456,'frame count')
    originals=['Mars-Edit.otio','Mars-Mix.otio','edit/shot-map.csv','edit/timeline.json',ORIGINAL,TITLE]
    originals+=['media/'+name+'.wav' for name in SOUND]
    with zipfile.ZipFile(src) as z:
        checks={r.partition('  ')[2]:r[:64] for r in z.read('Mars-1000-Editorial/SHA256SUMS').decode('utf8').splitlines()}
        files={k:checks[k] for k in originals}
        files.update(CLIPS)
        if not args.verify:
            for n,h in CLIPS.items():valid(TAKE/Path(n).name,h)
            dest.mkdir(parents=True,exist_ok=False)
            for n,h in files.items():
                dst=dest/n
                dst.parent.mkdir(parents=True,exist_ok=True)
                with (read(z,n)if n in originals else (TAKE/Path(n).name).open('rb')) as stream, dst.open('xb') as output:
                    shutil.copyfileobj(stream,output,4*1024*1024)
                valid(dst,h)
        for n,h in files.items():
            need((dest/n).resolve().is_relative_to(dest.resolve()),'redirected member')
            valid(dest/n,h)
    routes,sets=validate_otio(dest,PICK,rows,2252,2300)
    expected=[dict(shot=shot,record=record,media=media)for shot,record,media in
        [('28C',[2252,2256],[0,4]),('29A',[2256,2270],[4,18]),('29B',[2270,2300],[18,48])]]
    need(all(x['replacement']==expected and x['durationFrames']==3456 and x['V1clips']==94 and x['V2clipsUnchanged']==92
        for x in sets.values()) and len(routes)==3456,'route mismatch')
    text=''.join(h+'  '+n+'\n'for n,h in sorted(files.items())).encode('utf8')
    if not args.verify:
        with (dest/'SHA256SUMS').open('xb') as file:file.write(text)
    need(not(dest/'SHA256SUMS').is_symlink() and (dest/'SHA256SUMS').read_bytes()==text,'project inventory')
    print('PASS · 2 套新时间线，保留 2 套原版。接入 2252，接回 2300。3,456 帧，原 V2 与声音引用不变。')
if __name__=='__main__':main()
