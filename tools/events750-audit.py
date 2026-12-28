"""Read all original and current event exports. Compare metadata, source receipts,
actual decoded picture and sound. Preserve freeze warnings for adjudication.
python3 -B events750-audit.py REPO WORK_QA EVENT_DIRECTORY_NAME
"""
from pathlib import Path
from collections import Counter
import hashlib,subprocess,sys,json,csv,re
import numpy as np
r,q=map(Path,sys.argv[1:3]);e=q/sys.argv[3]
def sha(x):return hashlib.sha256(x.read_bytes() if isinstance(x,Path) else x).hexdigest()
def test(ok,why):
 if not ok:raise RuntimeError(why)
def load(p):return json.loads(p.read_bytes())
paths=['data/state.json','.cache/conform/frames.csv','.cache/sound/mix.wav']
hashes={k:sha(r/k) for k in paths}
clock=list(csv.DictReader((r/paths[1]).read_text().splitlines()))
st=load(r/paths[0]);test(len(st['days'])==750 and len(st['events'])==14 and len(clock)==2467,'750 exact')
vers=['04','05','05','03','03','04','04','04','05','05','06','06','07','07']
def fold(p,seek,duration):
 cmd=['ffmpeg','-nostdin','-v','error','-ss',str(seek/24),'-i',str(p),'-t',str(duration/24),'-vn','-ac','1','-f','f32le','-']
 z=subprocess.check_output(cmd)
 return np.frombuffer(z,'<f4')
def readvid(p):
 cmd=['ffmpeg','-nostdin','-v','error','-xerror','-i',str(p),'-an','-vf','scale=320:180:flags=area','-pix_fmt','gray','-f','rawvideo','-']
 return np.frombuffer(subprocess.check_output(cmd),np.uint8).reshape(-1,180,320)
def decode(p):
 cmd=['ffmpeg','-nostdin','-nostats','-hide_banner','-xerror','-i',str(p),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-']
 out=subprocess.run(cmd,check=True,text=True,capture_output=True)
 rows=[s.split(',')[-1].strip() for s in out.stdout.splitlines() if not s.startswith('#')]
 test(len(set(rows))==len(rows) and 'black_start' not in out.stderr,'duplicate decoded frame or black '+str(p))
 return rows,list(zip(*[list(map(float,re.findall('freeze_'+k+': ([0-9.]+)',out.stderr)))for k in ['start','end']]))
def corr(a,b):
 a=a.astype(np.float64);b=b.astype(np.float64)
 return float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()))
old={}
for m in q.glob('events-*/*/review.json'):
 try:d=load(m)
 except:continue
 old[d['sha256']]=m.parent
seen={};events={};warnings=[]
for idx,ev in enumerate(st['events']):
 k=ev['id'];loc=e/k;meta=loc/'review.json';p=loc/'review.mp4';d=load(meta);prevPath=r/'evidence'/vers[idx]/(k+'.json');before=load(prevPath)
 ref=old.get(before['sha256'])
 test(ref,'missing prior '+k)
 ref=ref/'review.mp4'
 test(sha(p)==d['sha256'] and sha(ref)==before['sha256'],'file mismatch '+k)
 rows=d['records'];n=d['frames'];first=d['first'];last=d['last']
 test(n==len(rows)==last-first+1 and ev==d['event'] and len(set(a[-1] for a in rows))==n,'source records '+k)
 test([a[:-1]for a in rows]==[a[:-1]for a in before['records']],'changed chronological records '+k)
 for j,row in enumerate(rows):
  f,tc,sol,ph,tar,nc,nu,off,evt,dust,ship,h=row;day=st['days'][sol-1];c=clock[f]
  test(f==first+j and tc==c['tc'] and sol==int(c['sol']) and c['id']==tar and abs(ph-float(c['phase']))<.00000551,'timestamp '+k)
  test([nc,nu,off,evt,dust]==[day['population'],day['moduleCount'],'|'.join(day['offline']),'|'.join(day['eventIds']),round(day['dust'],4)],'ledger '+k)
  test(ship=='|'.join(o for a in st['events'] if a['start']==sol and a['kind']=='supply' for o in a['targets']),'ship '+k)
  if f in d['shots']:test(sha(loc/f'f{f:04}-s{sol:04}.jpg')==h,'JPEG '+k)
  if f in seen:test(seen[f]==row,'overlap '+k)
  seen[f]=row
 frameids,alerts=decode(p);previous,old_alerts=decode(ref)
 test(len(frameids)==len(previous)==n,'decode '+k)
 if alerts:
  test(k=='E07' and alerts==old_alerts and all(a>=0 and b<=1 for a,b in alerts),'new low-motion warning '+k)
  warnings.append(dict(event=k,actual=alerts,prior=old_alerts,sameAsPrior=True,decodedUnique=len(set(frameids[:24])),rawUnique=len(set(a[-1]for a in rows[:24])),sourceClockDays=sorted(set(a[2]for a in rows[:24]))))
 a=readvid(p);b=readvid(ref);diff=np.abs(a.astype(np.int16)-b.astype(np.int16));mae=diff.mean((1,2))
 aa=fold(p,0,n);bb=fold(r/paths[2],first,n)
 test(len(aa)==len(bb)==n*2000,'audio duration '+k)
 c=corr(aa[4096:-4096],bb[4096:-4096]);test(c>.995,'PCM '+k)
 events[k]=dict(sha256=d['sha256'],manifest=sha(meta),priorSha=before['sha256'],priorReview=str(prevPath.relative_to(r)),first=first,last=last,tcIn=d['srcIn'],tcOut=d['srcOut'],frameCount=n,clockChanges=0,sourceDifferences=sum(a[-1]!=b[-1] for a,b in zip(rows,before['records'])),uniqueSource=n,decodedUnique=len(set(frameids)),checkedJPEG=len(d['shots']),monoAACvsMix=c,priorVersusNowMAE320x180=float(mae.mean()),worstMAE=float(mae.max()),worstFrame=int(first+np.argmax(mae)))
for k,v in hashes.items():test(sha(r/k)==v,'source changed '+k)
print(json.dumps(dict(result='REVIEW' if warnings else 'PASS',hashes=hashes,events=events,warnings=warnings,frames=sum(v['frameCount']for v in events.values()),uniqueTimes=len(seen),jpg=sum(v['checkedJPEG']for v in events.values())),indent=2))
