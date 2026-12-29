"""Prepare only verified handoff inputs. Extract into a new, private directory."""
from pathlib import Path,PurePosixPath
import sys,io,os,tarfile,hashlib,zipfile,json,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal import baseline
def check(cond,msg):
 if not cond:raise ValueError(msg)
def sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def dump(p,j):
 p.write_text(json.dumps(j,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def load(p):return json.loads(p.read_bytes())
def cmd_env(out):
 tmp=out/'tmp';tmp.mkdir(exist_ok=True)
 return dict(os.environ, TMPDIR=str(tmp),TEMP=str(tmp),TMP=str(tmp),PYTHONDONTWRITEBYTECODE='1')
def extract(z,n,p):
 p.parent.mkdir(parents=True,exist_ok=True)
 with z.open(n)as src,p.open('xb')as f:shutil.copyfileobj(src,f)
def safe(x):
 part=PurePosixPath(x)
 check(not part.is_absolute() and len(part.parts)>1 and part.parts[0]=='package' and '..' not in part.parts and '\\' not in x,'invalid offline member')
 return Path(*part.parts[1:])
def ready(archive,out,settings):
 m=archive/'SHA256SUMS'
 checks=baseline(archive)
 check(len(checks)==599,'use the sealed 599-item local handoff')
 names=['red-day-source.zip','red-day-offline-deps.zip','red-day-editorial.zip','red-day-tracks.zip','赤昼-离线演示器.html']
 for n in names:check(sha(archive/n)==checks[n],n)
 out.mkdir(parents=True,exist_ok=False)
 cmd_env(out)
 run=out/'capture';run.mkdir()
 dump(out/'inputs.json',dict(count=len(checks),table=sha(m),files={n:checks[n] for n in names}))
 dump(run/'job.json',settings)
 shutil.copyfile(archive/names[-1],run/'viewer.html')
 with zipfile.ZipFile(archive/names[0])as z:
  extract(z,'mars-colony-1000-days/tools/launch.mjs',run/'tools/launch.mjs')
 with zipfile.ZipFile(archive/names[1])as z:
  q=next(v for v in z.namelist()if 'packages/playwright-core-'in v and v.endswith('.tgz'))
  with tarfile.open(fileobj=io.BytesIO(z.read(q)),mode='r:gz')as tf:
   for item in tf:
    if item.isdir():continue
    check(item.isfile(),'non-file Playwright payload')
    p=run/'node_modules/playwright-core'/safe(item.name)
    p.parent.mkdir(parents=True,exist_ok=True)
    with tf.extractfile(item)as src,p.open('xb')as dst:shutil.copyfileobj(src,dst)
 package='Mars-1000-Editorial'
 with zipfile.ZipFile(archive/names[2])as z:
  prefix=package+'/'
  original=z.read(prefix+'SHA256SUMS').decode('utf8').splitlines()
  media={l.partition('  ')[2]:l.partition('  ')[0]for l in original}
  for n in ['Mars-Edit.otio','Mars-Mix.otio','edit/shot-map.csv','edit/timeline.json','media/Colony-HD.mp4','media/Titles-HD.mov',*['media/'+v+'.wav'for v in ('mix','dialogue','foley','score','ambience')]]:
   dst=out/package/n;extract(z,prefix+n,dst)
   check(sha(dst)==media[n],n)
  dump(out/'editorial.json',{n:media[n] for n in media if (out/package/n).is_file()})
 with zipfile.ZipFile(archive/names[3])as z:
  for n in ['mix','dialogue','foley','score','ambience']:
   check(hashlib.sha256(z.read(n+'.wav')).hexdigest()==media['media/'+n+'.wav'],'tracks zip differs from edit media: '+n)
  extract(z,'frames.csv',out/'frames.csv')
 print('PASS • source archive, offline player, files, tracks and comparison timestamps validated',flush=True)
if __name__=='__main__':
 ready(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),dict(frame=2252,id='P07',view='inspection',style='orbit',seconds=2))
