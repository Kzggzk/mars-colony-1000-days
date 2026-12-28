"""Independently verify three camera revisions and link all event frames to their source pictures.
python3 -B prefix750-source.py REPO WORK_RENDER WORK_QA
"""
from pathlib import Path
import numpy as np
from decimal import Decimal,ROUND_HALF_UP
import subprocess,hashlib,json,sys,csv
r,render,qa=map(Path,sys.argv[1:])
def sha(x):return hashlib.sha256(x).hexdigest()
def test(ok,k):
 if not ok:raise ValueError(k)
names=['previz-0750','previz-0750-r2','previz-0750-r3']
clock=list(csv.DictReader((r/'.cache/conform/frames.csv').read_text().splitlines()))
offset={x['frame']:x['shiftX_mm'] for x in json.loads((r/'.cache/conform/lens-shift.json').read_bytes())}
n=2467
test(len(clock)==n and max(int(s['sol']) for s in clock)==750,'only prefix')
vers=[];arrs=[];records=[];deviations=[]
for version in names:
 d=render/version;hs=[];rec=[]
 for i in range(n):
  j=json.loads((d/'records'/f'{i:05}.json').read_bytes()); b=(d/f'{i:05}.jpg').read_bytes()
  test(j['verified'] and j['bytes']==len(b) and j['sha256']==sha(b),(version,i))
  test(i==j['f'] and j['sol']==int(clock[i]['sol']) and j['crew']==int(clock[i]['people']) and j['frameTime']==clock[i]['tc'] and j['modules']==int(clock[i]['modules']),(version,i,'ledger'))
  if version==names[-1]:
   pos=[float(clock[i][k]) for k in ('x','y','z','tx','ty','tz')]
   deviations.append(max(abs(a-b)for a,b in zip(pos,j['cam']['eye']+j['cam']['at'])))
   test(abs(j['cam'].get('shiftX',0)-offset.get(i,0))<1e-10,'lens')
   if i<=71:
    test(j['exposures']==(13 if 11<=i<=26 else 1),'exposure count')
    test(j['reflection']['frame']==i and j['reflection']['site']=='T01' and j['reflection']['faces']==6,'mirror')
  hs.append(j['sha256']);rec.append(j)
 test(len(set(hs))==n,'repeated JPG')
 vers.append(dict(name=version,unique=len(set(hs)),sequenceSHA=sha(''.join(hs).encode())))
 arrs.append(hs);records.append(rec)
test(max(deviations)<.00000051,'projection position')
changes=[[i for i,(a,b) in enumerate(zip(row,arrs[2]))if a!=b]for row in arrs[:2]]
test(changes[0]==list(range(72))+list(range(2420,2467)) and changes[1]==list(range(34)),'unexpected source edit')
for i in range(33,2467):
 x,y=[row[i]['cam'].copy() for row in records[1:]]
 x.pop('shiftX',None); y.pop('shiftX',None)
 test(x==y,('camera moved',i))
def gray(v):return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(render/v/'00033.jpg'),'-f','rawvideo','-pix_fmt','gray','-']),np.uint8).astype(np.int16)
diff=np.abs(gray(names[1])-gray(names[2]))
# Event reels are a separate 960x540 export. Compare identical time and target
# at their native metadata level and both decoded pictures at a common resolution.
def decode(p):
 return np.frombuffer(subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(p),'-an','-vf','scale=160:90:flags=area','-pix_fmt','gray','-f','rawvideo','-']),np.uint8).reshape(-1,160*90)
events={};master=decode(qa/(names[-1]+'.mp4'));by={}

for i in range(1,15):
 k=f'E{i:02}';d=json.loads((qa/'events-0750'/k/'review.json').read_bytes())
 for row in d['records']:
  rec=dict(records[-1][row[0]])
  rec['phase']=float(Decimal(rec['phase']).quantize(Decimal('.00001'),rounding=ROUND_HALF_UP))
  test([row[j] for j in (0,1,2,3,4,5,6)]==[rec[j] for j in ('f','frameTime','sol','phase','target','crew','modules')],('event metadata',k,row[0]))
 video=decode(qa/'events-0750'/k/'review.mp4')
 m=np.abs(video.astype(np.int16)-master[d['first']:d['last']+1]).mean(1)
 by[k]=dict(at=int(np.argmax(m)+d['first']),worst=float(m.max()),average=float(m.mean()))
 test(m.max()<8,('investigate picture',k,by[k]))
 events[k]=len(d['records'])
test(sum(events.values())==1871,'event total')
print(json.dumps(dict(result='PASS',shots=vers,distinctFromR1=changes[0],distinctFromR2=changes[1],linked=events,MAE160vs960and1280=by,maxPoseErrorM=max(deviations),f33SameCamera=True,f33GrayMAE=float(diff.mean()),f33GrayMax=int(diff.max()),f33FractionAbove5=float((diff>5).mean())),indent=2))
