"""Optical movement and count of visible EXIT lamps in decoded E16 playback.
Usage: python3 -B window0900.py QA/events-09-r2/E16 QA/events-09/E16 ...
"""
import json,hashlib,subprocess,sys
from pathlib import Path
import numpy as np
def read(d,first,last,rgb=False):
 p=d/'paired.mp4'
 j=json.loads((d/'review.json').read_bytes())
 if 'd13eb88f5b4dd35bafe6a59cf4b33d91c7d867c91494f9b619edb51e0e24dc6c'!=hashlib.sha256(p.read_bytes()).hexdigest():raise ValueError('MP4 hash')
 n=last-first+1
 buf=subprocess.check_output(['ffmpeg','-v','error','-xerror','-ss','%.6f'%((first-j['first'])/24),'-i',str(p),'-frames:v',str(n),'-vf','scale=960:540','-pix_fmt','rgb24' if rgb else 'gray','-f','rawvideo','-'])
 return np.frombuffer(buf,np.uint8).reshape((n,540,960,3)if rgb else(n,540,960)).astype(np.int16)
def track(images,x,y,w,h):
 crop=images[0,y:y+h,x:x+w]
 result=[]
 for f,frame in enumerate(images):
  candidates=[(float(np.mean(abs(frame[y+dy:y+dy+h,x+dx:x+dx+w]-crop))),dx,dy)for dx in range(-24,25)for dy in range(-24,25)]
  a,b,c=min(candidates)
  result.append(dict(f=2702+f,x=b,y=c,absError=a))
 return result
reports={}
for arg in sys.argv[1:]:
 d=Path(arg);j=json.loads((d/'review.json').read_bytes())
 idx=[a[0]for a in j['records']if a[2]==872]
 targets=read(d,2702,2715)
 data={name:track(targets,*area)for name,area in [('windowFrame',(693,366,64,74)),('bolt',(800,319,76,60)),('rock',(514,297,54,34)),('horizon',(335,176,122,57))]}
 # Count physically separate high-saturation connected patches in 3 non-overlapping, nameplate-free areas.
 def lamps(pic):
  r,g,b=pic.transpose(2,0,1)
  green=(b>158)&(g>183)&(b-r>35)
  orange=(r>185)&(r-b>130)&(b<72)&(g>74)&(g<168)
  def blobs(q):
   coords=set(map(tuple,np.argwhere(q)))
   parts=[]
   while coords:
    count=1;stack=[coords.pop()]
    while stack:
     x,y=stack.pop()
     for point in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]:
      if point in coords:stack.append(point);coords.remove(point);count+=1
    if count>=46:parts.append(count)
   return len(parts)
  return [[blobs(a[y0:y1,x0:x1])for x0,y0,x1,y1 in [(317,199,417,289),(133,204,285,286),(688,204,844,288)]]for a in [orange,green]]
 pts={str(f):lamps(pic)for f,pic in enumerate(read(d,2735,idx[-1],True),2735)}
 cyan=[int(f)for f,(a,b)in pts.items()if b==[16,8,8] and a==[0,0,0]]
 if not cyan or cyan!=list(range(min(cyan),idx[-1]+1))or any(pts[str(f)]!=[[16,8,8],[0,0,0]]for f in range(2735,min(cyan))):raise ValueError('lamp state')
 if data['rock'][8]['y']>=data['windowFrame'][8]['y']-10: raise ValueError('window parallax')
 reports[d.parent.name]={'result':'PASS','firstCyan':min(cyan),'finalCyan':max(cyan),'countCyan':len(cyan),'sha256':hashlib.sha256((d/'paired.mp4').read_bytes()).hexdigest(),'motion':data,'lamps':pts}
print(json.dumps(reports,indent=2))
