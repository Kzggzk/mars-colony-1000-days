"""Audit a controlled render comparison. Both directories must contain original PNGs.
Never edits the frames. With --full read both original files even if their receipts agree.
"""
import argparse, hashlib, io, json, sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('before', type=Path)
p.add_argument('after', type=Path)
p.add_argument('--change',action='append',required=True,help='Allowed changed dependency, give once per file')
p.add_argument('--workers',type=int,default=3)
p.add_argument('--full',action='store_true')
o=p.parse_args()
def check(test, note):
    if not test: raise ValueError(note)
def filehash(b):
    return hashlib.sha256(b).hexdigest()
before,after=[json.loads(x.read_bytes()) for x in (o.before,o.after)]
check(before['settings']==after['settings'],'camera gate or sampling changed')
check(before['status']==after['status']=='PASS','unsealed source')
check(len(before['rows'])==len(after['rows'])==3456,'incomplete sequence')
versions=[x['inputSha256'] for x in (before,after)]
changes={k:[x.get(k) for x in versions] for k in sorted(set(versions[0])|set(versions[1])) if versions[0].get(k)!=versions[1].get(k)}
check(set(o.change)==set(changes),f'input mismatch {changes}')
w,h=after['settings']['w'],after['settings']['h']
def one(f):
    x,y=before['rows'][f],after['rows'][f]
    check(x[:3]==y[:3] and x[0]==f,'cut or time changed at '+str(f))
    if not o.full and x[3]==y[3]: return None
    def raw(path,row):
        data=(path.parent/f'{f:05d}.png').read_bytes()
        check(len(data)==row[4] and filehash(data)==row[3],'altered source at '+str(f))
        return data
    old,new=raw(o.before,x),raw(o.after,y)
    if x[3]==y[3]:
        check(old==new,'mismatch at '+str(f))
        return None
    def decoded(b):
        with Image.open(io.BytesIO(b)) as img:
            check(img.size==(w,h) and img.format=='PNG','bad dimensions')
            return np.asarray(img.convert('RGB'),dtype='int16')
    diff=decoded(old)-decoded(new)
    np.abs(diff,out=diff)
    any_channel=np.maximum(np.maximum(diff[:,:,0],diff[:,:,1]),diff[:,:,2])
    peak=int(any_channel.max())
    hist=np.bincount(any_channel.ravel(),minlength=256)
    chg=int(w*h-hist[0])
    above=int(hist[3:].sum())
    bbox=[]
    if above:
        j,i=np.nonzero(any_channel>2)
        bbox=[int(i.min()),int(j.min()),int(i.max()),int(j.max())]
    return [f,y[1],y[2],chg,above,peak,int(diff.sum()),bbox]
with ThreadPoolExecutor(max_workers=max(1,o.workers)) as pool:
    rows=[r for r in pool.map(one,range(3456)) if r is not None]
count=sum(r[3] for r in rows)
substantial=sum(r[4] for r in rows)
total=w*h*3456
report=dict(status='PASS',scope='Decoded RGB8. Independent input files and aligned time keys. Deltas attributed to a one-file controlled change, including shadows and reflections. No claim of object identity from color.',
            frames=3456,full_rehash=o.full,settings=after['settings'],manifests=[filehash(x.read_bytes()) for x in (o.before,o.after)],
            source_delta=changes,sequences=[x['sequenceSHA256'] for x in (before,after)],
            file_changes=len(rows),identical_files=3456-len(rows),pixel_identical=3456-sum(r[3]>0 for r in rows),
            pixel_positions=total,changed_positions=count,changed_pct=100*count/total,
            over_2=substantial,mean_absolute=sum(r[6] for r in rows)/(3*total),max_changed=max(rows,key=lambda r:r[3],default=None),
            changed_by_shot=Counter(r[2] for r in rows),
            columns=['frame','sol','shot','changed_positions','over_2','max_delta','sum_abs_rgb','bbox_over_2_inclusive_xyxy'],rows=rows)
json.dump(report,sys.stdout,ensure_ascii=False,indent=None)
print()
