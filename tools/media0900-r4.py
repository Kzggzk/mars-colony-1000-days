"""Read and compare all E16 revisits and two exact audio prefixes.
Usage: python3 -B media0900.py ROOT WORK_QA [review_folder ...]
"""
import csv,hashlib,json,re,subprocess,sys,wave,math
from pathlib import Path
import numpy as np
r,q=map(Path,sys.argv[1:3]);prev=r/'evidence/08';cache=r/'.cache'; clock=cache/'conform/frames.csv'; sound=cache/'sound'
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
files=['data/state.json','.cache/conform/frames.csv','.cache/conform/landings.json','.cache/conform/permit.json','.cache/sound/sound-cues.json','.cache/sound/mix.json','film/camera.js','film/timeline.js']
hashes={k:sha(r/k) for k in files}
st=load(r/files[0]); frames=list(csv.DictReader(clock.open())); previous=list(csv.DictReader((prev/'frames.csv').open()))
check(len(st['days'])==900 and len(frames)>=2770 and frames[:2611]==previous,'prefix')
for i,c in enumerate(frames):
 d=st['days'][int(c['sol'])-1]
 check(i==int(c['frame'])and c['tc']=='00:%02d:%02d:%02d'%(i//1440,i//24%60,i%24),'timecode')
 check(int(c['people'])==d['population'] and int(c['modules'])==len(d['active']) and c['id'] in d['active'] and c['event']=='|'.join(d['eventIds']),'bind')
 for key,name in [('oxygen','oxygen_kg'),('water','water_kg'),('food','food_kg'),('energy','energy_kWh')]:
  check(abs(float(c[name])-d['ledger'][key]['close'])<=.00000051,'clock state')
check(sorted(set(int(c['sol'])for c in frames))==list(range(1,901)),'coverage')
prefix={}; report={}; current=load(sound/'mix.json')
for item in ['dialogue','foley','score','ambience','mix']:
 p=item+'.wav'; old=q/'audio-proof/sol0800'/p;new=sound/p
 check(sha(new)==current['tracks'][item]['sha256'],'stem')
 ao,an=audio(old),audio(new);check(len(ao)==2611 and len(an)==len(frames),'sample count')
 idx=np.flatnonzero((ao!=an[:len(ao)]).any(1));check(not len(idx) or idx[0]>=2605,'body changed')
 prefix[item]=dict(prior=sha(old),now=sha(new),changed=ranges(idx),shared=sha(an[:2605].tobytes()))
 if item=='mix':mix=pcm(an)
 if item=='foley':fx=pcm(an)
 if item=='dialogue':
  check(not len(idx),'previous dialogue mismatch')
  voice=pcm(an);vrms=10*np.log10(np.mean(voice.reshape(-1,2000,2)**2,(1,2))+1e-18);loud=np.flatnonzero(vrms[2611:]>-56)+2611
  check(loud[0]==2622 and loud[-1]<len(frames)-2,'clipped or misplaced narration')
  voiceRanges=ranges(loud)
  check('Reclaiming water buys us room. A few points decide how much.' in (cache/'conform/en.srt').read_text(),'missing subtitle')
  check('水回收率差几个百分点，就能改变可用的余量。' in (cache/'conform/zh-Hans.srt').read_text(),'missing translation')
cues=[c for c in load(sound/'sound-cues.json') if c.get('frame',0)>=2611];hearing=[]
for c in cues:
 i=c['frame']; v=frames[i]; check(v['id']==c['id'] and int(v['sol'])==c['sol'],'cue')
 eye=np.array([float(v[axis])for axis in 'xyz']);aim=np.array([float(v['t'+k])for k in 'xyz'])-eye
 delta=np.array(c['source_xyz_m'])-eye;dist=float(np.linalg.norm(delta));pan=float(np.clip(1.5*(-aim[2]*delta[0]+aim[0]*delta[2])/(math.hypot(aim[0],aim[2])*dist)+c['side'],-.86,.86))
 check(abs(dist-c['distance_m'])<.0000061 and abs(dist/240-c['air_delay_s'])<.0000061 and abs(pan-c['pan'])<.0000061,'source '+c['name'])
 t=i*2000;hearing.append(dict(name=c['name'],frame=i,dist=dist,pan=pan,ms=dist/.24,prior5=db(fx[t-240:t]),next5=db(fx[t:t+240]),voiceFrameDb=float(vrms[i]),foleyFrameDb=db(fx[t:t+2000])))
permit=load(cache/'conform/permit.json');land=load(cache/'conform/landings.json')['E16']
first,contact=permit['stop'],permit['exit']
for f,n in [(2710,'E16 strut'),(2711,'E16 peak compression'),(permit['ramp'],'E16 ramp'),(2718,'E16 suspension settled'),(first,'E16 pallet'),(contact,'E16 exit permit')]:
 check(len([c for c in cues if c['name'].startswith(n) and c['frame']==f])==(4 if n=='E16 strut'else 1),'landing cue '+n)
meta=[]
folders=sys.argv[3:]or ['events-09-stock','events-09']
for key,stage in zip(['stock']+['r'+str(n)for n in range(1,len(folders))],folders):
 d=q/stage/'E16'; m=d/'review.json'; j=load(m);p=d/'review.mp4';n=j['frames'];first=j['first'];last=j['last']
 check(j['sha256']==sha(p) and n==last-first+1==len(j['records']) and j['event']==st['events'][-1],'review')
 meta.append({a[0]:a[-1]for a in j['records']})
 for i,row in enumerate(j['records']):
  f,tc,sol,phase,target,count,installed,offline,events,dust,ships,h=row;day=st['days'][sol-1]
  check(f==i+first and (sol==872)==(ships=='D02') and (sol!=872 or events=='E16'),'source frame')
  check(target in day['active'] and count==day['population'] and installed==day['moduleCount'] and events=='|'.join(day['eventIds']) and not offline and dust==0,'source state')
  if key!='r1':
   c=list(csv.DictReader((q/stage/'frames.csv').open()))[f] if key=='stock' else frames[f]
   check(int(c['sol'])==sol and tc==c['tc'] and c['id']==target and abs(phase-float(c['phase']))<=.00000551,'time bind')
  if f in j['shots']:check(sha(d/f'f{f:04}-s{sol:04}.jpg')==h,'still')
 proc=subprocess.run(['ffmpeg','-nostats','-xerror','-hide_banner','-i',str(p),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-'],capture_output=True,text=True,check=True)
 digests=[s.split(',')[-1].strip()for s in proc.stdout.splitlines() if s and not s.startswith('#')]
 check(n==len(set(digests))==len(digests) and 'black_start'not in proc.stderr and 'freeze_start'not in proc.stderr,'freeze')
 y=np.frombuffer(subprocess.check_output(['ffmpeg','-xerror','-v','error','-i',str(p),'-vn','-f','f32le','-']),'<f4').reshape(-1,2)
 check(n*2000<=len(y)<n*2000+1024,'length')
 out=y[:n*2000].mean(1);src=pcm(audio(q/'audio-proof/sol0900-stock/mix.wav')[first:last+1]) if key=='stock' else (pcm(audio(q/('audio-proof/sol0900-'+key)/'mix.wav')[first:last+1]) if key=='r1' else mix[first*2000:(last+1)*2000]);ref=src.mean(1)
 def score(k):return corr(out[2500:-2500:17],ref[2500+k:len(out)-2500+k:17])
 best=max(range(-2050,2051,5),key=score);best=max(range(best-4,best+5),key=score)
 c=corr(out[2500:-2500],ref[2500:-2500]); check(best==0 and c>.995,'alignment '+key)
 report[key]=dict(name=str(p.relative_to(q)),mp4=sha(p),manifest=sha(m),frames=n,first=first,last=last,distinct=len(set(digests)),jpegs=len(j['shots']),monoCorr=c,offset=best,extraSamples=len(y)-n*2000,peakDbfs=float(20*np.log10(np.abs(y).max())),monoDb=db(out),stereoDb=db(y))
active=report['r'+str(len(folders)-1)]
check(active['first']<=min(loud) and active['last']>=max(loud),'review lost narration')
delta=[ranges(np.array([f for f,h in a.items() if f in b and h!=b[f]],np.int32))for a,b in zip(meta[1:-1],meta[2:])]
for k in ('r2','r3','r4'):
 check(report[k]['mp4']==report['r2']['mp4'] and report[k]['manifest']==report['r2']['manifest'],'unexpected R2-R4 media change')
for stem in ('mix','score','ambience','dialogue','foley'):
 check(sha(sound/(stem+'.wav'))==sha(q/'audio-proof/sol0900'/(stem+'.wav')),'archived WAV '+stem)
for k,h in hashes.items():check(h==sha(r/k),'changed input '+k)
print(json.dumps(dict(result='PASS',hashes=hashes,clockRows=len(frames),signedClock=sha(prev/'frames.csv'),prefix=prefix,review=report,sourceDifferences=delta,cues=hearing,voiceRanges=voiceRanges),indent=2))
