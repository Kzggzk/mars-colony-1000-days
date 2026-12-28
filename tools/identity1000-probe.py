"""Read a 4K saved object mask, stratify foreground probes and trace independent geometric IDs.
python3 -B identity1000-probe.py ROOT ID_FOLDER [THREE_ROOT]
"""
from pathlib import Path
import json,sys,hashlib,subprocess
from PIL import Image
import numpy as np
r,q=map(Path,sys.argv[1:3]); tool=Path(__file__).with_name('identity1000-rays.mjs')
def sha(b):return hashlib.sha256(b).hexdigest()
def test(ok,msg):
 if not ok:raise ValueError(msg)
doc=json.loads((q/'label-manifest.json').read_bytes());w,h=doc['w'],doc['h']
test((w,h)==(3840,2160) and 0<doc['end']<=1000 and doc['frames'],'format')
state=json.loads((r/'data/state.json').read_bytes())
test(doc['end']<=len(state['days'])<=1000,'end')
keys=[a['id']for g in ('modules','crew')for a in state[g] if a['sol']<=doc['end']]
if doc.get('schema')==2:
 keys.extend(e['id']+'-'+kind for e in state['events'] if e['kind']=='supply' and e['start']<=doc['end'] for kind in ('SHIP','CART'))
test(doc['codes']=={k:[i+1,(37*i+71)%253+1,(151*i+17)%251+1]for i,k in enumerate(keys)},'wrong palette')
request=dict(w=w,h=h,end=doc['end'],frames=[]);masks={}
for f in doc['frames']:
 name=f['name'];p=q/(name+'-ids.png');pic=q/(name+'.png');day=state['days'][f['sol']-1]
 test(sha(p.read_bytes())==f['labels']and sha(pic.read_bytes())==f['picture'],'picture hash')
 test(f['active']==day['active']and f['crew']==[c['id']for c in state['crew']if c['sol']<=f['sol']],'wrong IDs')
 rec=f['rec'];view=rec['views'][0]
 test(rec['frame']==f['f']and rec['sol']==f['sol']and rec['mode']==f['mode']and len(rec['views'])==1,'clock')
 test(abs(rec['seconds']-f['f']/24)<1e-8 and 0<=rec['phase']<=1,'clock seconds')
 im=Image.open(p).convert('RGB');test(im.size==(w,h),'identity resolution')
 arr=np.asarray(im,dtype=np.uint8);labels=np.ascontiguousarray(arr[:,:,0]);palette=np.array([[0,0,0]]+list(doc['codes'].values()),np.uint8)
 test(np.array_equal(palette[labels],arr),'mixed RGB')
 allcounts=np.bincount(labels.ravel(),minlength=len(keys)+1);counts={k:int(n)for k,n in zip(keys,allcounts[1:])if n}
 samples={}
 def sample(x,y):
  i=labels[y,x];same=labels[y-1:y+2,x-1:x+2]
  if i and np.all(same==i):samples[(x,y)]=keys[i-1]
 for y in range(38,h-1,93):
  for x in range(62,w-1,117):sample(x,y)
 # A witness within each actor's widest horizontal row. This includes sparsely projected people.
 ids=np.r_[0,np.flatnonzero(np.diff(labels.ravel())!=0)+1,h*w]
 best={}
 for start,stop in zip(ids[:-1],ids[1:]):
  i=int(labels.ravel()[start]);size=stop-start
  if not i or size<2 or start//w!=(stop-1)//w:continue
  if i not in best or size>best[i][0]:best[i]=(size,(start+stop-1)//2)
 for i,(size,n) in best.items():
  x,y=int(n%w),int(n//w)
  if 0<x<w-1 and 0<y<h-1:samples[(x,y)]=keys[i-1]
 request['frames'].append(dict(f=f['f'],sol=f['sol'],preset=view['preset'],selected=view['target'],phase=rec['phase'],seconds=rec['seconds'],samples=[[x,y,k] for (x,y),k in samples.items()]))
 masks[name]=dict(counts=counts,labels=f['labels'],picture=f['picture'])
res=subprocess.run(['node',str(tool),str(r)]+sys.argv[3:],input=json.dumps(request),capture_output=True,text=True)
if res.returncode:raise RuntimeError(res.stderr)
j=json.loads(res.stdout)
legacy=doc.get('schema')!=2
unexpected=[];mis=0;total=0
for row in j['output']:
 total+=row['total']
 for code,n in row['mismatches'].items():
  mis+=n
  if not (legacy and code in ('D02>E14-CART','D02>E14-SHIP')):unexpected.append([row['f'],code,n])
print(json.dumps(dict(result='FAIL' if unexpected else 'LEGACY-MISATTRIBUTION' if mis else 'PASS',end=doc['end'],manifest=sha((q/'label-manifest.json').read_bytes()),labels=masks,probes=total,mismatches=mis,unexpected=unexpected,**j),indent=2))
