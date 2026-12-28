"""Check decoded video, temporal edits, sample boundaries, source positions.
python3 -B prefix750-media-r3.py ROOT WORK_QA LATCH_MEASUREMENTS
"""
from pathlib import Path
import subprocess,sys,json,wave,csv,math,hashlib,re
import numpy as np
repo,q=map(Path,sys.argv[1:3]);geo=Path(sys.argv[3]);sound=repo/'.cache/sound';con=repo/'.cache/conform'
def sha(x):return hashlib.sha256(x.read_bytes() if isinstance(x,Path) else x).hexdigest()
def test(ok,k):
 if not ok:raise ValueError(k)
def load(p):return json.loads(p.read_bytes())
def corr(a,b):return float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()))
def runs(x):
 return [[int(r[0]),int(r[-1])]for r in np.split(x,np.where(np.diff(x)>1)[0]+1) if len(r)]
sc=load(geo);test(sc['result']=='PASS','latch')
files=[repo/'data/state.json',con/'frames.csv',con/'lock.json',sound/'mix.json',sound/'sound-cues.json',repo/'film/timeline.js',repo/'film/camera.js',repo/'scene/latch.js',con/'lens-shift.json',con/'room-bridge.json']
hashes={str(x.relative_to(repo)):sha(x)for x in files}
st=load(files[0]);frames=list(csv.DictReader(files[1].read_text().splitlines()))
test(len(st['days'])==750 and len(frames)==2467,'actual 750 only')
seen=set()
for f,c in enumerate(frames):
 s=int(c['sol']);d=st['days'][s-1];seen.add(s)
 test(f==int(c['frame']) and c['tc']=='00:%02d:%02d:%02d'%(f//1440,f//24%60,f%24),'timecode')
 test(int(c['people'])==d['population'] and int(c['modules'])==d['moduleCount'] and c['id'] in d['active'] and c['event']=='|'.join(d['eventIds']),'state')
 for k,y in [('oxygen','oxygen_kg'),('water','water_kg'),('food','food_kg'),('energy','energy_kWh')]:
  test(abs(float(c[y])-d['ledger'][k]['close'])<.00000051,'balance')
test(seen==set(range(1,751)),'missing sol')
for k,v in sc['hashes'].items():
 test(sha(repo/k)==v,'stale geometry '+k)
# Read only the existing f0..32 projection offsets and verify their return to zero.
offset=load(con/'lens-shift.json');lamp=offset[0]['shiftX_mm']
test(len(offset)==33 and 0<lamp<5,'shift length')
def pace(t):return 0.78*(3*t*t-2*t*t*t)+.22*t
for f,row in enumerate(offset):
 test(row['frame']==f and abs(row['shiftX_mm']-lamp*(1-pace(max(0,(f-11)/22))))<1e-8,'shift curve')
test(abs(float(re.search(r'p[.]shiftX=([0-9.]+)',(repo/'film/camera.js').read_text())[1])-lamp)<1e-10,'projection manifest')
# Extrapolate the outgoing observer without extending the simulation.
[bridge]=load(con/'room-bridge.json');p=pace(36/111)
test(bridge['frame']==2420 and bridge['previous']==frames[2419]['shot']=='31' and bridge['current']==frames[2420]['shot']=='31B','cut')
test(bridge['releaseSamples']==1152 and bridge['emitter']==frames[2419]['id']=='H06','emitter')
eye=[46,18+6*p,101-39*p]
test(math.dist(bridge['eye'],eye)<1e-8 and bridge['source']==[24,2.7,48] and abs(math.dist(eye,bridge['source'])-bridge['source_m'])<.0000006,'outgoing pose')

dirs=[q/'audio-proof'/s for s in ('sol0700','sol0750-base','sol0750-c')]+[sound]
test(sha(dirs[0]/'mix.json')==sha(repo/'evidence/07/mix.json'),'signed 700')
pcm={};noise={};n=2467
for name in ('dialogue','foley','mix','score','ambience'):
 a=[];hs=[]
 for i,loc in enumerate(dirs):
  m=load(loc/'mix.json');p=loc/(name+'.wav');h=sha(p);hs.append(h)
  test(h==m['tracks'][name]['sha256'],'wav')
  with wave.open(str(p))as w:
   test(w.getparams()[:4]==(2,3,48000,(2415 if not i else n)*2000),'format')
   a.append(np.frombuffer(w.readframes(w.getnframes()),np.uint8).reshape(-1,12000))
 diffs=[runs(np.flatnonzero((a[i]!=a[i+1][:len(a[i])]).any(1)))for i in range(3)]
 test(np.array_equal(a[0][:2403],a[1][:2403]),'old body '+name)
 test(np.array_equal(a[1][72:],a[2][72:]),'first edit '+name)
 # The outgoing camera and sound remain unchanged through the end of f2419.
 test(np.array_equal(a[2][:2420],a[3][:2420]),'precut '+name)
 test(hs[-1]==sha(q/'audio-proof'/'sol0750-r3'/(name+'.wav'))==sha(q/'audio-proof'/'sol0750'/(name+'.wav')),'stale source '+name)
 samplesChanged=np.flatnonzero((a[2].reshape(-1,6)!=a[3].reshape(-1,6)).any(1))
 if name in ('score','dialogue'):test(not len(samplesChanged),'dialogue or score touch '+name)
 else:test(int(samplesChanged[0])==4840001,'late or early ambience/equipment '+name)
 pcm[name]=dict(shaByEdit=hs,changedFrames=diffs,common=sha(a[-1][72:2403].tobytes()),
   identicalFirstSampleCount=4840000,preCutSha=sha(a[3][:2420].tobytes()),
   firstChangedSample=int(samplesChanged[0]) if len(samplesChanged) else None)
 if name in ('mix','foley'):
  u=a[-1].reshape(-1,3).astype(np.int32);b=u[:,0]+(u[:,1]<<8)+(u[:,2]<<16)
  b[b>=2**23]-=2**24
  y=b.reshape(-1,2)/float(2**23)
  if name=='foley':foley=y
  else:mix=y
soundRows=[]
for j,l in enumerate(load(files[2])):
 c=load(files[4])[j];f=c['frame'];sm=c['emissionSample'];t=sm/48000
 test(c['name']==l['name'] and t==l['t']==c['t'] and sm==l['sample'] and f==round(sm/2000)==l['nearest'] and math.ceil(sm/2000)==l['visible']==c['firstExposure'],'clock')
 p=next(x for x in sc['snapshots']if x['time']==t)
 if j==0:pos=p['followerEdge']
 if j==1:pos=p['contact']
 if j==2:
  # Acoustic centre at the mounting plane beneath socket head.
  pos=p['handgripFront'][:];pos[2]-=.0128
 delta=np.linalg.norm(np.array(pos)-np.array(c['source_xyz_m']))
 test(delta<1e-6,'origin')
 a=frames[f];eye=np.array([float(a[k]) for k in 'xyz']);aim=np.array([float(a['t'+k])for k in 'xyz'])-eye
 d=np.array(pos)-eye;dist=float(np.linalg.norm(d));pan=1.5*(-aim[2]*d[0]+aim[0]*d[2])/(math.hypot(aim[0],aim[2])*dist)
 test(abs(dist-c['distance_m'])<6e-6 and abs(pan-c['pan'])<6e-6 and abs(dist/240-c['air_delay_s'])<6e-6,'air path')
 def db(b):return float(10*np.log10((b*b).mean()))
 soundRows.append(dict(name=c['name'],sample=sm,nearest=f,firstExposure=c['firstExposure'],sourceErrorM=delta,dist=dist,pan=pan,ms=dist/.24,rms2msBefore=db(foley[sm-96:sm]),rms2msAfter=db(foley[sm:sm+96])))
clipReports=[];before=None
for num,file in enumerate(['previz-0750.mp4','previz-0750-r3.mp4']):
 p=q/file;cmd=['ffmpeg','-v','info','-nostats','-hide_banner','-xerror','-i',str(p),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-']
 run=subprocess.run(cmd,check=True,capture_output=True,text=True)
 ids=[s.split(',')[-1].strip()for s in run.stdout.splitlines()if not s.startswith('#')]
 test(len(ids)==len(set(ids))==n and 'black_start' not in run.stderr,'black/repeat')
 alerts=[[round(24*a),round(24*b)]for a,b in zip(*[list(map(float,re.findall('freeze_'+k+': ([0-9.]+)',run.stderr)))for k in ['start','end']])]
 test(all(a>=1283 and b<=1320 for a,b in alerts),'unexpected near-static')
 samples=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(p),'-vn','-f','f32le','-']),'<f4').reshape(-1,2)
 test(n*2000<=len(samples)<n*2000+1024,'sample length')
 loud=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(p),'-vn','-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True,check=True).stderr
 video=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-an','-vf','scale=160:90:flags=area','-pix_fmt','gray','-f','rawvideo','-'])
 gray=np.frombuffer(video,np.uint8).reshape(n,-1)
 changes={}
 if before is not None:
  diffs=np.abs(gray.astype(np.int16)-before).mean(1)
  changes={'MAE8bitAbove1':runs(np.flatnonzero(diffs>1)), 'bodyMaxMAE':float(diffs[33:2420].max()),'bodyMeanMAE':float(diffs[33:2420].mean())}
  # R1 carried a different pitch for all 72 frames of shot 01. Isolate the
  # R2 horizontal-axis change from this prior correction using all three edits.
  guide=q/'latch-750-c'/'clock.csv';prior=list(csv.DictReader(guide.read_text().splitlines()))
  a=prior[:2420];test(len(a)==2420,'original clock')
  changes['originalClockSha256']=sha(guide)
  changedKeys={k:runs(np.array([i for i,r in enumerate(a) if r[k]!=frames[i][k]])) for k in a[0]}
  changes['clockChanges']={k:v for k,v in changedKeys.items() if len(v)}
  test(set(changes['clockChanges']).issubset({'ty','focus_m'}),'R1 azimuth or source changed')
  changes['priorPitchSample']={'frame':41,'ty':[a[41]['ty'],frames[41]['ty']]}
  r2=q/'previz-0750-r2.mp4'
  test(sha(r2)=='46a45fa70343d328349e29cc08892c5f6ed787388a09aa6f4d61b5b1d1e18b93','R2')
  priorVideo=subprocess.check_output(['ffmpeg','-v','error','-i',str(r2),'-an','-vf','scale=160:90:flags=area','-pix_fmt','gray','-f','rawvideo','-'])
  diff2=np.abs(np.frombuffer(priorVideo,np.uint8).reshape(n,-1).astype(np.int16)-gray).mean(1)
  changes['r2MAE8bitAbove1']=runs(np.flatnonzero(diff2>1))
  changes['r2Body33Max']=float(diff2[33:2420].max())
  changes['r1Body72Max']=float(diffs[72:2420].max())
  changes['r1AfterShiftAbove1']=runs(np.flatnonzero((diffs>1)&(np.arange(n)>=33)&(np.arange(n)<2420)))
  changes['firstSamePitchAndShift']=next(i for i in range(33,72) if a[i]['ty']==frames[i]['ty'])
  test(changes['r2Body33Max']<1 and changes['r1Body72Max']<1,'unexpected edit')
  test(changes['r1AfterShiftAbove1']==[[33,68]],'R1 retained pitch correction')
 before=gray
 mono=samples[:n*2000].mean(axis=1)
 if num:
  y=mix.mean(axis=1)
 else:
  y=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(dirs[2]/'mix.wav'),'-ac','1','-f','f32le','-']),'<f4')
 def co(k):return corr(mono[4096:-4096:199],y[4096+k:n*2000-4096+k:199])
 best=max(range(-2500,2501,10),key=co);best=max(range(best-9,best+10),key=co)
 direct=corr(mono[4096:-4096],y[4096:-4096]);test(best==0 and direct>.995,'sync')
 clipReports.append(dict(name=file,sha256=sha(p),decodedUnique=len(set(ids)),black=0,lowMotionExclusive=alerts,decodedPerChannel=len(samples),nominal=n*2000,audioShiftSamples=best,monoCorrelation=direct,loudness=' '.join(loud.split('Summary:')[-1].split())[:300],**changes))
for k,h in hashes.items():test(h==sha(repo/k),'input changed '+k)
print(json.dumps(dict(result='PASS',hashes=hashes,lock=sha(geo),positions=soundRows,soloFrames=2467,dayCount=len(seen),pcmEdits=['700','750-base','750-C','750-R3'],shiftMM=lamp,roomTransition=bridge,pcmComparison=pcm,files=clipReports),indent=2))
