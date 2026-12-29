"""Extract the thirteen guide frames from the signed-off 1080p cut. No network."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def need(ok,label):
    if not ok:raise ValueError(label)
def load(f):
    s=f.read_text(encoding='utf8')
    return json.JSONDecoder().raw_decode(s.split('const M=',1)[1])[0]
def digest(f):
    h=hashlib.sha256()
    with f.open('rb')as stream:
        for block in iter(lambda:stream.read(4*2**20),b''):h.update(block)
    return h.hexdigest()
def run(o):
    cuts=load(o.guide)['claims']
    expected=json.loads((ROOT/'evidence/release/print/release-hd.json').read_bytes())['sha256']
    need(digest(o.movie)==expected,'Use red-day-1080p.mp4 from v1.0.0')
    points=[q['f']for q in cuts]
    need(points==sorted(set(points))and len(points)==13 and all(type(n)is int and 0<=n<3456 for n in points),'points')
    o.dest.mkdir(parents=True,exist_ok=True)
    need(not list(o.dest.iterdir()),'Choose a new directory')
    video='select='+'+'.join('eq(n\\,%d)'%n for n in points)+',scale=960:540:flags=lanczos:out_range=full'
    run=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-i',str(o.movie),'-an','-vf',video,'-fps_mode','passthrough','-q:v','2','-pix_fmt','yuvj444p','-map_metadata','-1']
    rows=[]
    with tempfile.TemporaryDirectory(dir=o.dest)as p:
        subprocess.run(run+[str(Path(p)/'%04d.jpg')],check=True)
        need(len(list(Path(p).glob('*.jpg')))==len(points),'extracted frame count')
        for i,q in enumerate(cuts,1):
            name='f%04d.jpg'%q['f']
            f=o.dest/name
            (Path(p)/('%04d.jpg'%i)).rename(f)
            rows.append({'frame':q['f'],'sol':q['sol'],'file':name,'sha256':digest(f)})
    (o.dest/'frames.json').write_text(json.dumps(dict(source='red-day-1080p.mp4',sha256=expected,ffmpeg=subprocess.check_output(['ffmpeg','-version']).decode().splitlines()[0],vf=video,frames=rows),indent=2)+'\n')
    print(len(rows),'stills checked')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['guide','movie','dest']:p.add_argument(k,type=Path)
    run(p.parse_args())
