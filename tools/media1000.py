"""python3 -B media1000.py ROOT QA events-10 r1
Independent decoding of 2 event windows, clock prefix, samples and source positions.
Uses only finalized proof data, not the current mutable production cache.
"""
import csv,hashlib,json,re,subprocess,sys,wave,math
from pathlib import Path
import numpy as np
r,q=map(Path,sys.argv[1:3]);prev=r/'evidence/09'; stage=sys.argv[3];sound=q/'audio-proof'/('sol1000-'+sys.argv[4]);clock=sound/'frames.csv'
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
state=r/'data/state.json'
files=[state,clock,sound/'mix.json',sound/'sound-cues.json',prev/'frames.csv']
if (sound/'finale.json').exists():files.extend([sound/'last-permit.json',sound/'finale.json'])
hashes={p:sha(p) for p in files}
st=load(state);frames=list(csv.DictReader(clock.open()));previous=list(csv.DictReader((prev/'frames.csv').open()))
check(len(st['days'])==1000 and len(frames)==3456 and len(previous)==2800 and frames[:2800]==previous,'prefix')
for i,c in enumerate(frames):
 d=st['days'][int(c['sol'])-1]
 check(i==int(c['frame']) and c['tc']=='00:%02d:%02d:%02d'%(i//1440,i//24%60,i%24),'timecode')
 check(int(c['people'])==d['population'] and int(c['modules'])==len(d['active']) and c['id'] in d['active'] and c['event']=='|'.join(d['eventIds']),'bind')
 for key,name in [('oxygen','oxygen_kg'),('water','water_kg'),('food','food_kg'),('energy','energy_kWh')]:
  check(abs(float(c[name])-d['ledger'][key]['close'])<=.00000051,'clock state '+name)
check(list(dict.fromkeys(int(c['sol'])for c in frames))==list(range(1,1001)),'coverage')
prefix={};report={};current=load(sound/'mix.json')
levels={};calc=np.zeros((6912000,2),np.float64)
for item in ['dialogue','foley','score','ambience','mix']:
 p=item+'.wav';old=q/'audio-proof/sol0900'/p;new=sound/p
 check(sha(new)==current['tracks'][item]['sha256'],'stem')
 ao,an=audio(old),audio(new);check(len(ao)==2800 and len(an)==len(frames),'sample count')
 idx=np.flatnonzero((ao!=an[:len(ao)]).any(1));check(not len(idx) or idx[0]>=2794,'body changed')
 prefix[item]=dict(prior=sha(old),now=sha(new),changed=ranges(idx),shared=sha(an[:2794].tobytes()))
 b=pcm(an)
 if item=='mix':mix=b
 else:calc+=b
 if item=='foley':fx=b
 levels[item]=10*np.log10(np.mean(b.reshape(-1,2000,2)**2,(1,2))+1e-18)
 if item=='dialogue':
  check(not len(idx),'previous dialogue mismatch')
  voice=b;vrms=levels[item];loud=np.flatnonzero(vrms[2800:]>-56)+2800
  voiceRanges=ranges(loud)
residual=float(np.max(abs(calc-mix))*2**23)
check(residual<=3,'stem sum '+str(residual));del calc,an,ao
cues=[c for c in load(sound/'sound-cues.json') if c.get('frame',0)>=2800];hearing=[]
for c in cues:
 i=c['frame']; v=frames[i]; check(v['id']==c['id'] and int(v['sol'])==c['sol'],'cue')
 eye=np.array([float(v[axis])for axis in 'xyz']);aim=np.array([float(v['t'+k])for k in 'xyz'])-eye
 delta=np.array(c['source_xyz_m'])-eye;dist=float(np.linalg.norm(delta));pan=float(np.clip(1.5*(-aim[2]*delta[0]+aim[0]*delta[2])/(math.hypot(aim[0],aim[2])*dist)+c['side'],-.86,.86))
 check(abs(dist-c['distance_m'])<.0000061 and abs(dist/240-c['air_delay_s'])<.0000061 and abs(pan-c['pan'])<.0000061,'source '+c['name']+' '+str((dist,pan,c['pan'])))
 t=c.get('emissionSample',i*2000)
 if 'emissionSample'in c:
  check((t+1999)//2000==c['firstExposure'] and abs(t/2000-i)<=.5 and round(c['t']*48000)==t,'sample grid '+c['name'])
 hearing.append(dict(name=c['name'],frame=i,emissionSample=t,exposure=(t+1999)//2000,dist=dist,pan=pan,ms=dist/.24,prior5=db(fx[t-240:t]),next5=db(fx[t:t+240]),voiceFrameDb=float(vrms[i]),foleyFrameDb=db(fx[t:t+2000]),strokeRmsDb=db(fx[t:t+1680]),strokePeakDBFS=float(20*np.log10(np.max(np.abs(fx[t:t+1680]))+1e-10))))
if (sound/'finale.json').exists():
 permit=load(sound/'last-permit.json');finale=load(sound/'finale.json');check(permit['crew']==['C%03d'%i for i in range(113,129)],'seats')
 for f,n in [(3080,'E18 strut'),(3081,'E18 peak compression'),(permit['ramp'],'E18 ramp'),(3088,'E18 suspension settled'),(permit['stop'],'E18 pallet'),(permit['exit'],'E18 exit permit')]:
  check(len([c for c in cues if c['name'].startswith(n) and c['frame']==f])==(4 if n=='E18 strut'else 1),'landing cue '+n)
 route='I07 B04 H08 T01 G08 P03 P06 P10'.split();expected={}
 for i,key in enumerate(route):
  expected[key+' outward']=(round(48000*(136.21+.348*i)),key)
  expected[key+' repeat']=(round(48000*(140.54+.24*(7-i))),'H01')
 for tag,t in [('withdraw',141.25),('final guide',141.90),('final contact',142.36),('final settle',142.527)]:
  expected['T01 '+tag]=(round(48000*t),'T01')
 expected['P10 array answer']=(round(139.42*48000),'P10')
 found={c['name']:(c['emissionSample'],c['emitter']) for c in cues if c['frame']>=3264}
 check(found==expected and len(finale['path'])==192,'relay order '+str({k:v for k,v in found.items() if expected.get(k)!=v}))
 check(len([c for c in cues if c['frame']>=3264])==len(expected),'duplication')
 check(levels['score'][3368:].max()<-115 and levels['ambience'][3414:].max()<-115,'tail')
meta=[];stills={};jpegs={};omitted=[]
for id in ['E17','E18']:
 d=q/stage/id;m=d/'review.json';j=load(m);p=d/'review.mp4';n=j['frames'];first=j['first'];last=j['last']
 check(j['sha256']==sha(p) and n==last-first+1==len(j['records']) and j['event']==st['events'][int(id[1:])-1],'review')
 for i,row in enumerate(j['records']):
  f,tc,sol,phase,target,count,installed,offline,events,dust,ships,h=row;day=st['days'][sol-1]
  check(f==i+first and (sol==967)==(ships=='D02') and (sol!=967 or events=='E18'),'source frame')
  check(target in day['active'] and count==day['population'] and installed==day['moduleCount'] and events=='|'.join(day['eventIds']) and not offline and dust==round(day['dust'],4),'source state')
  c=frames[f];check(int(c['sol'])==sol and tc==c['tc'] and c['id']==target and abs(phase-float(c['phase']))<=.00000551,'time bind')
  if f in j['shots']:check(sha(d/f'f{f:04}-s{sol:04}.jpg')==h,'still')
  if f in jpegs:check(h==jpegs[f],'overlap '+str(f))
  jpegs[f]=h
 proc=subprocess.run(['ffmpeg','-nostats','-xerror','-hide_banner','-i',str(p),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-'],capture_output=True,text=True,check=True)
 digests=[s.split(',')[-1].strip()for s in proc.stdout.splitlines() if s and not s.startswith('#')]
 check(n==len(digests) and 'black_start'not in proc.stderr,'blank')
 repeats=[i+first for i in range(1,n) if digests[i]==digests[i-1]]
 warnings=[s for s in proc.stderr.splitlines() if 'freeze_'in s]
 y=np.frombuffer(subprocess.check_output(['ffmpeg','-xerror','-v','error','-i',str(p),'-vn','-f','f32le','-']),'<f4').reshape(-1,2)
 check(n*2000<=len(y)<n*2000+1024,'length')
 out=y[:n*2000].mean(1);src=mix[first*2000:(last+1)*2000];ref=src.mean(1)
 def score(k):return corr(out[2500:-2500:47],ref[2500+k:len(out)-2500+k:47])
 best=max(range(-2050,2051,5),key=score);best=max(range(best-4,best+5),key=score)
 c=corr(out[2500:-2500],ref[2500:-2500]); check(best==0 and c>.995,'alignment '+stage)
 report[id]=dict(name=str(p.relative_to(q)),mp4=sha(p),manifest=sha(m),frames=n,first=first,last=last,distinct=len(set(digests)),repeats=repeats,freezeWarnings=warnings,jpegs=len(j['shots']),monoCorr=c,offset=best,extraSamples=len(y)-n*2000,peakDbfs=float(20*np.log10(np.abs(y).max())),monoDb=db(out),stereoDb=db(y))
omitted=ranges(np.array(sorted(set(range(2800,3456))-set(jpegs)),np.int32));warnings=[k for k,m in report.items()if m['freezeWarnings']or m['distinct']!=m['frames']]
for k,h in hashes.items():check(h==sha(k),'changed input '+str(k))
print(json.dumps(dict(result='REVIEW'if warnings or omitted else 'PASS',hashes={str(k.relative_to(q) if k.is_relative_to(q) else k.relative_to(r)):v for k,v in hashes.items()},clockRows=len(frames),signedClock=sha(prev/'frames.csv'),prefix=prefix,maxStemResidualLSB=residual,review=report,omitted=omitted,warnings=warnings,cues=hearing,voiceRanges=voiceRanges),indent=2))
