"""Read and compare all E15 revisits and two exact audio prefixes.
Usage: python3 -B media0800.py ROOT WORK_QA STAGE_750_TREE
"""
import csv,hashlib,json,re,subprocess,sys,wave,math
from pathlib import Path
import numpy as np
r,q,prev=map(Path,sys.argv[1:4]);cache=r/'.cache'; clock=cache/'conform/frames.csv'; sound=cache/'sound'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes() if isinstance(p,Path) else p).hexdigest()
def check(condition,why):
 if not condition:raise ValueError(why)
def audio(p):
 with wave.open(str(p)) as fp:
  check(fp.getparams()[:3]==(2,3,48000),'format')
  return np.frombuffer(fp.readframes(fp.getnframes()),np.uint8).reshape(-1,12000)
def pcm(b):
 a=b.reshape(-1,3).astype(np.int32)
 y=a[:,0]+(a[:,1]<<8)+(a[:,2]<<16);y[y>=2**23]-=2**24
 return y.reshape(-1,2)/2**23
def corr(a,b):
 return float(np.sum(a*b)/np.sqrt(np.sum(a*a)*np.sum(b*b)))
def db(x):return float(10*np.log10(np.mean(x*x)+1e-18))
def ranges(indices):return [[int(k[0]),int(k[-1])]for k in np.split(indices,np.where(np.diff(indices)>1)[0]+1) if len(k)]
files=['data/state.json','.cache/conform/frames.csv','.cache/conform/landings.json','.cache/conform/receipt.json','.cache/sound/sound-cues.json','.cache/sound/mix.json','film/camera.js','film/timeline.js']
hashes={k:sha(r/k) for k in files}
st=load(r/files[0]); frames=list(csv.DictReader(clock.open())); previous=list(csv.DictReader((prev/'frame-clock.csv').open()))
check(len(st['days'])==800 and len(frames)==2611 and frames[:2467]==previous,'prefix')
for i,c in enumerate(frames):
 d=st['days'][int(c['sol'])-1]
 check(i==int(c['frame'])and c['tc']=='00:%02d:%02d:%02d'%(i//1440,i//24%60,i%24),'timecode')
 check(int(c['people'])==d['population'] and int(c['modules'])==len(d['active']) and c['id'] in d['active'] and c['event']=='|'.join(d['eventIds']),'bind')
 for key,name in [('oxygen','oxygen_kg'),('water','water_kg'),('food','food_kg'),('energy','energy_kWh')]:
  check(abs(float(c[name])-d['ledger'][key]['close'])<=.00000051,'clock state')
check(sorted(set(int(c['sol'])for c in frames))==list(range(1,801)),'coverage')
prefix={}; report={}; current=load(sound/'mix.json')
for item in ['dialogue','foley','score','ambience','mix']:
 p=item+'.wav'; old=q/'audio-proof/sol0750'/p;new=sound/p
 check(sha(new)==sha(q/'audio-proof/sol0800'/p)==current['tracks'][item]['sha256'],'stem')
 ao,an=audio(old),audio(new);check(len(ao)==2467 and len(an)==2611,'sample count')
 idx=np.flatnonzero((ao!=an[:len(ao)]).any(1));check(not len(idx) or idx[0]>=2455,'body changed')
 prefix[item]=dict(prior=sha(old),now=sha(new),changed=ranges(idx),shared=sha(an[:2455].tobytes()))
 if item=='mix':mix=pcm(an)
 if item=='foley':fx=pcm(an)
 if item=='dialogue':check(np.max(an[2467:])==0,'later dialogue')
cues=[c for c in load(sound/'sound-cues.json') if c.get('frame',0)>=2467];hearing=[]
for c in cues:
 i=c['frame']; v=frames[i]; check(v['id']==c['id'] and int(v['sol'])==c['sol'],'cue')
 eye=np.array([float(v[axis])for axis in 'xyz']);aim=np.array([float(v['t'+k])for k in 'xyz'])-eye
 delta=np.array(c['source_xyz_m'])-eye;dist=float(np.linalg.norm(delta));pan=float(np.clip(1.5*(-aim[2]*delta[0]+aim[0]*delta[2])/(math.hypot(aim[0],aim[2])*dist)+c['side'],-.86,.86))
 check(abs(dist-c['distance_m'])<.0000061 and abs(dist/240-c['air_delay_s'])<.0000061 and abs(pan-c['pan'])<.0000061,'source '+c['name'])
 t=i*2000;hearing.append(dict(name=c['name'],frame=i,dist=dist,pan=pan,ms=dist/.24,prior5=db(fx[t-240:t]),next5=db(fx[t:t+240])))
for f,n in [(2497,'ninth harvest'),(2542,'E15 strut'),(2549,'E15 suspension'),(2550,'E15 ramp'),(2557,'E15 front'),(2558,'E15 rear'),(2561,'E15 pallet'),(2575,'E15 shoe'),(2585,'E15 jaw'),(2598,'G10 commissioned')]:
 check(len([c for c in cues if c['name'].startswith(n) and c['frame']==f])==(4 if n in ['E15 strut','E15 shoe']else 1),'landing cue '+n)
meta=[]
for key,stage in [('stock','events-08-stock'),('r1','events-08'),('r2','events-08-r2'),('r3','events-08-r3')]:
 d=q/stage/'E15'; m=d/'review.json'; j=load(m);p=d/'review.mp4';n=j['frames'];first=j['first'];last=j['last']
 check(j['sha256']==sha(p) and n==last-first+1==len(j['records']) and j['event']==st['events'][-1],'review')
 meta.append({a[0]:a[-1]for a in j['records']})
 for i,row in enumerate(j['records']):
  f,tc,sol,phase,target,count,installed,offline,events,dust,ships,h=row;day=st['days'][sol-1]
  check(f==i+first and (sol==780)==(ships=='D02') and (sol!=780 or events=='E15'),'source frame')
  check(target in day['active'] and count==day['population'] and installed==day['moduleCount'] and events=='|'.join(day['eventIds']) and not offline and dust==0,'source state')
  if key!='stock':
   c=frames[f]
   check(int(c['sol'])==sol and tc==c['tc'] and c['id']==target and abs(phase-float(c['phase']))<=.00000551,'time bind')
  if f in j['shots']:check(sha(d/f'f{f:04}-s{sol:04}.jpg')==h,'still')
 proc=subprocess.run(['ffmpeg','-nostats','-xerror','-hide_banner','-i',str(p),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-'],capture_output=True,text=True,check=True)
 digests=[s.split(',')[-1].strip()for s in proc.stdout.splitlines() if s and not s.startswith('#')]
 check(n==len(set(digests))==len(digests) and 'black_start'not in proc.stderr and 'freeze_start'not in proc.stderr,'freeze')
 y=np.frombuffer(subprocess.check_output(['ffmpeg','-xerror','-v','error','-i',str(p),'-vn','-f','f32le','-']),'<f4').reshape(-1,2)
 check(n*2000<=len(y)<n*2000+1024,'length')
 out=y[:n*2000].mean(1);src=pcm(audio(q/'audio-proof/sol0800-stock/mix.wav')[first:last+1]) if key=='stock' else mix[first*2000:(last+1)*2000];ref=src.mean(1)
 def score(k):return corr(out[2500:-2500:17],ref[2500+k:len(out)-2500+k:17])
 best=max(range(-2050,2051,5),key=score);best=max(range(best-4,best+5),key=score)
 c=corr(out[2500:-2500],ref[2500:-2500]); check(best==0 and c>.995,'alignment '+key)
 report[key]=dict(name=str(p.relative_to(q)),mp4=sha(p),manifest=sha(m),frames=n,first=first,last=last,distinct=len(set(digests)),jpegs=len(j['shots']),monoCorr=c,offset=best,extraSamples=len(y)-n*2000,peakDbfs=float(20*np.log10(np.abs(y).max())),monoDb=db(out),stereoDb=db(y))
delta=ranges(np.array([f for f,h in meta[1].items() if h!=meta[2][f]],np.int32))
change3=ranges(np.array([f for f,h in meta[2].items() if h!=meta[3][f]],np.int32))
check(change3==[[2479,2513]],'new edits outside 31D')
a,b=[sha(subprocess.check_output(['ffmpeg','-v','error','-i',str(q/report[k]['name']),'-map','0:a:0','-c:a','copy','-f','adts','-']))for k in ('r2','r3')]
check(a==b,'AAC changed between R2 and R3')
for k,h in hashes.items():check(h==sha(r/k),'changed input '+k)
print(json.dumps(dict(result='PASS',hashes=hashes,clockRows=len(frames),signedClock=sha(prev/'frame-clock.csv'),prefix=prefix,review=report,r1ToR2SharedRangeDiff=delta,r2ToR3Diff=change3,sharedAAC=a,cues=hearing),indent=2))
