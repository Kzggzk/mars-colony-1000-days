"""Independent checks of a rendered P07 4K insert: source-clock projection, lamp and segment probes, caption matching. Read-only."""
import hashlib, argparse, csv, io, subprocess as sp, zipfile
from scipy.ndimage import map_coordinates

import json,math
import numpy as np
from pathlib import Path

def unit(a):return a/np.linalg.norm(a)
def projector(f,w,h):
 t=camera;p=t['origin'];at=np.array(p['at']);eye=np.array(p['eye'],dtype=float)
 q=(f-t['start'])/(t['last']-t['start']);rot=math.pi/15*q*q*(3-2*q);s,c=math.sin(rot),math.cos(rot)
 x,_,z=eye-at;eye[0]=at[0]+x*c+z*s;eye[2]=at[2]+z*c-x*s
 forward=unit(at-eye);right=unit(np.cross(forward,[0,1,0]));up=unit(np.cross(right,forward));origin=np.array([136.,0,33.22])
 def project(x,y,z=.089):
  v=origin+[x,y,z]-eye;fac=p['mm']*w/36/np.dot(v,forward)
  return np.array([w/2+fac*np.dot(v,right),h/2-fac*np.dot(v,up)])
 return project
def digits():
 for label,y,h,dx,cx in [('BAT',2.648,.396,.439,0),('GEN',1.027,.233,.276,.602),('LOAD',.63,.233,.276,.602)]:
  for i in range(6):
   x=3.56+cx+(i-2.5)*dx+(.39 if i==5 else -.13)*h
   for j,(u,v) in enumerate([(0,1),(1,.5),(1,-.5),(0,-1),(-1,-.5),(-1,.5),(0,0)]):
    flat=j in [0,3,6];rx=(1.687*.265 if flat else .114)*h/2;ry=(.114 if flat else .391)*h/2
    yield label,i,j,x+u*.265*h,y+v*h/2,rx,ry
def corners(p,x,y,rx,ry,z=.089):
 return np.array([p(x+a*rx,y+b*ry,z)for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]])

def read_rgb(path,first,count,w,h):
 proc=sp.Popen(['ffmpeg','-nostdin','-v','error','-ss',f'{max(0,first-.001)/24:.9f}','-i',str(path),'-frames:v',str(count),'-an','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE)
 try:
  for n in range(count):
   frame=proc.stdout.read(h*w*3);assert len(frame)==h*w*3
   yield np.frombuffer(frame,np.uint8).reshape(h,w,3)
 finally:
  proc.stdout.close();returncode=proc.wait()
  if returncode:raise Exception('decoder failed')
def hashfile(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for z in iter(lambda:f.read(2<<20),b''):h.update(z)
 return h.hexdigest()

def display(f,w,h,frames,shiftMm):
 fr=frames[f];eye=np.array([float(fr[k]) for k in ('x','y','z')]);at=np.array([float(fr[k]) for k in ('tx','ty','tz')]);mm=float(fr['lens_mm'])
 forward=unit(at-eye);right=unit(np.cross(forward,[0,1,0]));up=unit(np.cross(right,forward))
 # Three.js PerspectiveCamera with aspect > 1 applies near * offset / filmWidth to left.
 # This is not the same as shifting picture coordinates by offset / filmWidth.
 filmWidth=36.
 dx=-w*mm*shiftMm/(filmWidth*filmWidth)
 def coord(x,y,z):
  v=np.array([136.,0,33.22])+[x,y,z]-eye
  return np.array([w/2+dx,h/2])+[1,-1]*np.array([np.dot(v,right),np.dot(v,up)])*(mm*w/filmWidth/np.dot(v,forward))
 return coord

def centers(pr):
 return np.array([pr(-4.98+i*1.02,2.776,.052) for i in range(7)])

def in_frame(pts,w,h):
 return np.all(np.isfinite(pts),axis=1)&(pts[:,0]>=.5)&(pts[:,0]<=w-.5)&(pts[:,1]>=.5)&(pts[:,1]<=h-.5)

def sample_points(img,pts,legacy=False):
 if not legacy and not in_frame(pts,img.shape[1],img.shape[0]).all():
  raise ValueError('Off-frame lamp center')
 xy=pts[:,::-1].T-.5
 return np.array([map_coordinates(img[:,:,k],xy,order=1,mode='constant',cval=0) for k in range(3)]).T.astype(float)

def samples(img,pr):
 return sample_points(img,centers(pr))

def emitter_spans(img,row):
 # Locate long, saturated, illuminated strips on a scan line based on the actual frame.
 # The horizontal order is P01 through P07. No expected x coordinates are fed into this search.
 red,green,blue=img[row].astype(int).T
 mask=((red>220)&(green>100)&(blue<90))|((red>120)&(green>200)&(blue>175))
 d=np.diff(np.r_[0,mask.astype(int),0]);starts=np.flatnonzero(d==1);ends=np.flatnonzero(d==-1)
 spans=[(int(a),int(b)) for a,b in zip(starts,ends) if b-a>100]
 if len(spans)!=7:raise ValueError('Could not distinguish seven indicator bars')
 return spans

def assignments(pts,spans):
 return [next(('P0'+str(i+1) for i,(lo,hi) in enumerate(spans) if lo<=x<hi),None) for x,y in pts]

def validate(pts,spans,w,h):
 if not in_frame(pts,w,h).all():raise ValueError('outside')
 if assignments(pts,spans)!=['P0'+str(i+1) for i in range(7)]:raise ValueError('wrong lamp')
 if any(abs(x-(lo+hi)/2)>.1*(hi-lo) for (x,y),(lo,hi)in zip(pts,spans)):
  raise ValueError('outside central fifth')

def reference(r,frames,matrix):
 assert (matrix['width'],matrix['height'])==(3840,2160)
 raw=[];rows=[];legacy=[]
 for i,img in enumerate(read_rgb(r,2265,2,3840,2160)):
  f=2265+i;row=matrix['frames'][i];fr=frames[f]
  assert f==row['frame']==int(fr['frame']) and row['shot']==fr['shot']=='29A'
  assert fr['rig']=='tripBank' and row['filmWidth']==36 and row['shiftXmm']==-6.55
  assert float(fr['lens_mm'])==row['focalMm']==24.1
  old=centers(display(f,3840,2160,frames,0))
  fixed=centers(display(f,3840,2160,frames,row['shiftXmm']))
  native=np.array([q['corrected']for q in row['pixels']])
  drift=np.linalg.norm(native-fixed,axis=1)
  if max(drift)>.005:raise ValueError('Calibration differs from camera matrix')
  scanY=int(np.median(fixed[:,1]));spans=emitter_spans(img,scanY);validate(fixed,spans,3840,2160)
  rgb=sample_points(img,fixed);oldrgb=sample_points(img,old,True)
  expected=np.array([int(not (f==2265 and 3<=n<=5))for n in range(7)])
  if any((rgb[:,1]>rgb[:,0]).astype(int)!=expected):raise ValueError('Reference state mismatch')
  # Bad calibration records must fail on their geometry even if the palette median survives.
  rejected={}
  swapped=fixed.copy();swapped[[1,2]]=swapped[[2,1]]
  for key,case in [('legacy',old),('reversed',old-(fixed-old)),('directFraction',old+[3840*6.55/36,0]),('swappedSameColor',swapped)]:
   try:validate(case,spans,3840,2160)
   except ValueError as err:rejected[key]=str(err)
   else:raise ValueError('Accepted incorrect projection: '+key)
  raw.append(rgb);legacy.append(oldrgb)
  rows.append(dict(frame=f,scanY=scanY,oldXY=np.round(old,5).tolist(),oldRGB=oldrgb.astype(int).tolist(),
    oldAssignment=assignments(old,spans),oldOutside=np.flatnonzero(~in_frame(old,3840,2160)).tolist(),
    correctedXY=np.round(fixed,5).tolist(),correctedRGB=rgb.astype(int).tolist(),correctedAssignment=assignments(fixed,spans),
    emitterSpans=spans,maxMatrixErrorPx=round(float(max(drift)),7),
    maxCenterErrorPx=round(max(abs(float(x)-(lo+hi)/2)for (x,y),(lo,hi) in zip(fixed,spans)),4),
    minEdgeDistancePx=round(min(min(float(x)-lo,hi-float(x))for (x,y),(lo,hi) in zip(fixed,spans)),4),
    rejected=rejected))
 def palette(colors):
  colors=np.array(colors)
  return np.stack([np.median(colors[0,3:6],axis=0),np.median(colors[1],axis=0)])
 return rows,palette(raw),palette(legacy)

def patch(file,offset,x,y,w,h):
 data=sp.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(max(0,offset-.001)/24),'-i',str(file),'-frames:v','48','-an','-vf',f'crop={w}:{h}:{x}:{y},format=yuv420p,extractplanes=y','-pix_fmt','gray','-f','rawvideo','-'])
 return np.frombuffer(data,np.uint8).reshape(48,h,w)

def marks(source,print_reference,clock):
 results={}
 for name,x,y,w,h,classes in [
    ('date',370,126,200,80,[int(row['sol']) for row in clock[2252:2300]]),
    ('caption',1510,1880,814,140,['reserve' if i<4 else ('clear' if i<14 else 'restored') for i in range(48)])]:
  base=patch(print_reference,2252,x,y,w,h)
  actual=patch(source,0,x,y,w,h)
  patterns={k:np.mean(base[np.array(classes)==k],axis=0)>205 for k in set(classes)}
  errors=[];gaps=[]
  for i,pic in enumerate(actual):
   pixels=pic>205
   target=min(patterns,key=lambda u:int(np.count_nonzero(pixels^patterns[u])))
   if target!=classes[i]:errors.append(i+2252)
   if name=='caption' and pixels.any():
    project=projector(2252+i,3840,2160)
    low=max(p[1]for _,_,_,xx,yy,rx,ry in digits()for p in corners(project,xx,yy,rx,ry))
    gaps.append((round(float(y+min(np.where(pixels)[0])-low),3),2252+i))
  results[name+'Errors']=errors
  if gaps:results['clearancePxAndFrame']=min(gaps)
 return results

def main():
 global camera
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('source',type=Path,help='ProRes insert, 48 frames of 3840x2160 at 24 fps')
 ap.add_argument('kit',type=Path,help='camera supplement ZIP')
 ap.add_argument('ledger',type=Path,help='daily ledger CSV')
 ap.add_argument('clean',type=Path,help='original HEVC 4K clean movie for contact colors')
 ap.add_argument('--printed',type=Path,help='original HEVC 4K captioned movie, for inspection of a titled insert')
 ap.add_argument('--receipt',type=Path,help='optional insert-checks.json')
 ap.add_argument('--matrix',type=Path,default=Path(__file__).with_name('reference-projection.json'),help='Two frame projections produced by probe-reference.mjs')
 q=ap.parse_args()
 if not __debug__:raise SystemExit('Run without -O to keep assertions active')
 with zipfile.ZipFile(q.kit) as package:
  camera=json.loads(package.read('SOL1000-kit/take/take.camera.json'))
  clock=list(csv.DictReader(io.StringIO(package.read('SOL1000-kit/take/frames.csv').decode('utf-8-sig'))))
  cameraSHA=hashlib.sha256(package.read('SOL1000-kit/take/take.camera.json')).hexdigest()
  frameSHA=hashlib.sha256(package.read('SOL1000-kit/take/frames.csv')).hexdigest()
 assert not camera['origin'].get('shiftX',0)
 assert camera['id']=='P07' and camera['start']==2252 and camera['last']==2299 and camera['style']=='orbit'
 with q.ledger.open(encoding='utf-8-sig') as f: days=list(csv.DictReader(f))
 witness,swatches,legacyPalette=reference(q.clean,clock,json.loads(q.matrix.read_text('utf-8')))
 records=[]
 codes=[63,6,91,79,102,109,125,7,127,111]
 discrepancies=[];lampErrors=[];minSeparation=np.full(3,255.);maxDeviation=0.;n=0
 sampler=list(digits())
 for i,img in enumerate(read_rgb(q.source,0,48,3840,2160)):
  n+=1;f=2252+i;proj=projector(f,3840,2160)
  rgb=samples(img,proj)
  distances=np.linalg.norm(rgb[:,None,:]-swatches[None,:,:],axis=2)
  maxDeviation=max(maxDeviation,float(distances.min(axis=1).max()))
  nearest=np.argmin(distances,axis=1);byHue=(rgb[:,1]>rgb[:,0]).astype(int)
  expected=np.array([int(k<3 or k>5 or f>=2266)for k in range(7)])
  if any(nearest!=expected) or any(nearest!=byHue):lampErrors.append(f)
  xy=np.array([proj(x,y)for _,_,_,x,y,*_ in sampler])[:,::-1].T-.5
  px=np.array([map_coordinates(img[:,:,k],xy,order=1,mode='nearest')for k in range(3)],float).T
  panels=(px@np.array([.2126,.7152,.0722])).reshape(3,6,7)
  today=days[int(clock[f]['sol'])-1]
  values=[]
  for j,key in enumerate(['energy_close','energy_produced','energy_demand']):
   panel=panels[j];ranked=np.sort(panel.ravel());diff=np.diff(ranked);cut=int(np.argmax(diff))
   edge=(ranked[cut]+ranked[cut+1])/2
   masks=np.sum((panel>edge)*(1<<np.arange(7))[None,:],axis=1)
   decoded=''.join(str(codes.index(v))if v in codes else (' 'if v==0 else '?')for v in masks)
   if decoded!=f'{round(float(today[key])*10):6d}':discrepancies.append([f,key,decoded])
   values.append(decoded.strip())
   minSeparation[j]=min(minSeparation[j],diff[cut])
  records.append(dict(frame=f,sol=int(today["sol"]),connected=nearest.tolist(),hue=byHue.tolist(),readingsTenths=values))
 assert n==48
 data=dict(sha256=hashfile(q.source),frames=n,lights=n*7,rows=n*3,numberErrors=discrepancies,lampErrors=lampErrors,
    referenceRGB=swatches.astype(int).tolist(),maxLampDistance=round(maxDeviation,5),minSegmentGap=np.round(minSeparation,3).tolist())
 data.update(referenceProbe=witness,details=records,legacyMedianRGB=legacyPalette.astype(int).tolist(),
   sourceHashes=dict(camera=cameraSHA,frames=frameSHA,clean=hashfile(q.clean),printed=hashfile(q.printed) if q.printed else None,
   ledger=hashfile(q.ledger),matrix=hashfile(q.matrix),script=hashfile(Path(__file__))))
 if q.printed:data.update(marks(q.source,q.printed,clock))
 if q.receipt:
  ref=json.loads(q.receipt.read_text(encoding='utf-8'))
  assert frameSHA==ref['inputs']['frames'] and cameraSHA==ref['inputs']['camera']
  assert data['sourceHashes']['clean']==ref['inputs']['originals']['赤昼-4K无字版.mov']
  if q.printed:assert data['sourceHashes']['printed']==ref['inputs']['originals']['赤昼-4K正片.mov']
  supplied=ref['files'][int(bool(q.printed))]
  if supplied['sha256']!=data['sha256']:raise SystemExit('Different insert from receipt')
  data['oldReceipt']=hashfile(q.receipt)
  data['samePaletteAsOldReceipt']=data['referenceRGB']==supplied['referenceColors']
  data['sameLampAndNumericResults']=all(
    r['frame']==z['frame'] and r['connected']==z['lamps'] and
    all(int(v)==round(10*z['readings'][k]) for k,v in zip(['BAT','GEN','LOAD'],r['readingsTenths']))
    for r,z in zip(records,supplied['details'])) and len(supplied['details'])==48
 ok=not any(data.get(k) for k in ('numberErrors','lampErrors','dateErrors','captionErrors'))
 if q.printed:ok &= data.get('clearancePxAndFrame',[-1])[0]>0
 data['result']='PASS' if ok else 'REVIEW'
 print(json.dumps(data,indent=2))
 if not ok:raise SystemExit(1)
if __name__=='__main__':main()
