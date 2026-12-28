"""Check corrected vs original pixel sets and try stale labels and incorrect metadata in memory.
Usage: python3 -B identity0800-challenge.py STAGE_750_TREE FIRST_MASK_SET NEW_MASK_SET
"""
import hashlib,json,copy,runpy,sys,os
from pathlib import Path as P
from unittest.mock import patch
from PIL import Image
import numpy as np
r,q,v=map(lambda x:P(x).resolve(),sys.argv[1:4]);os.chdir(r)
def sha(b):return hashlib.sha256(b).hexdigest()
def test(ok,k):
 if not ok:raise ValueError(k)
def doc(p):return json.loads(p.read_bytes())
a,b=map(lambda d:doc(d/'label-manifest.json'),(q,v))
test(a['end']==b['end']==750 and b['schema']==2,'versions')
test(a['frames'][2]['f']==b['frames'][2]['f']==2383,'frame')
s=runpy.run_path('tools/label-check.py')
def run():return s['check'](v,P('frame-clock.csv'),['1:whole','750:whole','2383:film','2443:film'])
base=run();test(base['result']=='PASS','original')
same={};counts={};witness={}
for x,y in zip(a['frames'],b['frames']):
 name=x['name'];test(x['picture']==y['picture']and x['rec']==y['rec']and name==y['name'],'camera or film '+name)
 files=[d/(name+'-ids.png')for d in (q,v)]
 test(all(sha(p.read_bytes())==f['labels']for p,f in zip(files,(x,y))),'mask hash')
 same[name]=x['labels']==y['labels']
 if name!='2383-film':
  test(same[name],'unexpected edit '+name)
  continue
 test(not same[name],'f2383 not retested')
 before,after=(np.array(Image.open(f).convert('RGB'))for f in files)
 restored=after.copy()
 for key in ('D02','E14-SHIP','E14-CART'):
  n=(after==np.array(b['codes'][key],np.uint8)).all(2)
  counts[key]=int(n.sum())
  restored[n]=b['codes']['D02']
 test(np.array_equal(restored,before),'outside corrected set')
 test(sum(counts.values())==4002883 and min(counts.values())>0,'not separated')
 for x0,y0,k in [(2168,224,'E14-SHIP'),(1115,1433,'E14-CART'),(530,1247,'D02')]:
  p=before[y0,x0].tolist();u=after[y0,x0].tolist()
  test(p==a['codes']['D02']and u==b['codes'][k],k)
  witness[k]=dict(point=[x0,y0],before=p,after=u)
rejected=[];survived=[]
read=P.read_bytes;openim=Image.open
def case(name,func,oldMask=False):
 d=copy.deepcopy(b);func(d)
 def altered(p):
  if p.name=='label-manifest.json':return json.dumps(d).encode()
  if oldMask and p.name=='2383-film-ids.png':return read(q/p.name)
  return read(p)
 def image(p,*args,**opts):
  if oldMask and isinstance(p,P)and p.name=='2383-film-ids.png':p=q/p.name
  return openim(p,*args,**opts)
 try:
  with patch.object(P,'read_bytes',altered),patch.object(Image,'open',image):
   result=run()
 except (AssertionError,ValueError,KeyError,RuntimeError,IndexError):
  rejected.append(name);return
 survived.append(dict(test=name,transport=result['records'][2]['transport']))
case('empty list',lambda d:d.update(frames=[]))
case('duplicate request',lambda d:d['frames'].__setitem__(1,d['frames'][0]))
case('wrong mask palette',lambda d:d['codes'].update(D02=[219,54,42]))
case('missing dependency',lambda d:d['hashes'].pop('scene/cabin.js'))
case('wrong clock',lambda d:d['frames'][2].update(f=2384))
case('wrong sol',lambda d:d['frames'][2].update(sol=671))
case('missing resident',lambda d:d['frames'][1]['crew'].pop())
case('wrong actor array',lambda d:d['frames'][1]['crew'].reverse())
case('damaged digest',lambda d:d['frames'][0].update(picture='0'*64))
case('wrong camera target',lambda d:d['frames'][2]['rec']['views'][0].update(target='D01'))
case('wrong lens',lambda d:d['frames'][2]['rec']['views'][0]['preset'].update(mm=110.0))
case('empty camera coordinates',lambda d:d['frames'][2]['rec']['views'][0]['preset'].update(eye=[],at=[]))
case('first mask with updated digest',lambda d:d['frames'][2].update(labels=a['frames'][2]['labels']),True)
for x,y,k,bad in [(2168,224,'E14-SHIP','D02'),(1115,1433,'E14-CART','E14-SHIP'),(530,1247,'D02','E14-CART')]:
 original=Image.Image.getpixel
 def wrong(self,p):
  return tuple(b['codes'][bad]) if p==(x,y) else original(self,p)
 with patch.object(Image.Image,'getpixel',wrong):
  case('wrong witness '+k,lambda d:None)
print(json.dumps(dict(result='REVIEW' if survived else 'PASS',checker=sha(read(P('tools/label-check.py'))),before=sha(read(q/'label-manifest.json')),after=sha(read(v/'label-manifest.json')),normalImagesUnchanged=4,unchangedLabelMasks=same,counts=counts,witness=witness,rejected=rejected,survived=survived),indent=2))
