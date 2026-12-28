"""python3 -B relay1000.py QA events-10 r1
Project independent coordinates through the archived camera, then read the decoded relay pixels.
The reflection test classifies the colour run in the real convex image and makes no assumption of a planar mirror.
"""
import csv,hashlib,json,math,subprocess,sys
from pathlib import Path
import numpy as np
q,stage,tag=Path(sys.argv[1]),sys.argv[2],sys.argv[3];proof=q/'audio-proof'/('sol1000-'+tag)
frameFile=proof/'frames.csv';finale=proof/'finale.json'
rows=list(csv.DictReader(frameFile.open()));rec=json.load(finale.open())
v=q/stage/'E18/review.mp4';j=json.load((v.parent/'review.json').open())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def check(flag,why):
 if not flag:raise ValueError(why)
check(j['sha256']==sha(v) and j['last']==3455 and rec['start']==3264,'edition')
def video(a,b):
 proc=subprocess.run(['ffmpeg','-v','error','-ss',str((a-j['first'])/24),'-i',str(v),'-an','-frames:v',str(b-a+1),'-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True,check=True)
 return np.frombuffer(proc.stdout,dtype='u1').reshape(-1,540,960,3)
def unit(q):return q/np.linalg.norm(q)
def project(f,point):
 c=rows[f];eye=np.array([float(c[k])for k in 'xyz']);at=np.array([float(c['t'+k])for k in 'xyz'])
 z=unit(at-eye);x=unit(np.cross(z,[0,1,0]));y=np.cross(x,z)
 delta=np.asarray(point)-eye;s=960*float(c['lens_mm'])/36/np.dot(delta,z)
 return np.array([480+s*np.dot(delta,x),270-s*np.dot(delta,y)])
frames=video(3264,3455)
def roi(f,p,reach=4,extra=0):
 x,y=map(int,np.floor(project(f,p)));a=frames[f-3264,y-reach:y+reach+1,x-reach-extra:x+reach+extra+1].astype('f4')
 r,g,b=a.transpose(2,0,1);l=.299*r+.587*g+.114*b
 return dict(x=x,y=y,amber=int(np.count_nonzero((r>235)&(g>192)&(g-b>21))),aqua=int(np.count_nonzero((b>203)&(g>213)&(g-r>16))),top=float(np.mean(np.sort(l.reshape(-1))[-9:])),max=float(l.max()))
lamps=[];issues=[]
for z in rec['relays']+[rec['reply']]:
 t=math.ceil(z['at']*24-1e-6);a=z['point'];ret=z==rec['reply'];tag='aqua'if ret else 'amber'
 scans=[roi(f,a,4,26 if ret else 0)for f in range(3264,3366)];k=t-3264
 before=max(x[tag]for x in scans[:k]);after=min(x[tag]for x in scans[k:]);beforelight=max(x['top']for x in scans[:k]);afterlight=min(x['top']for x in scans[k:])
 lamps.append(dict(name=z['id']+' '+tag,start=t,offMax=before,onMin=after,worstLightGain=afterlight-beforelight,prior=scans[k-1],first=scans[k],end=scans[-1]))
 if after<=before or afterlight<=beforelight:issues.append([tag,t,'hue or contrast overlap',before,after])
# Per-frame run of the coloured part of the reflected receiver bridge.
# An offset at the shot change is intentional. Use actual coloured pixel counts,
# not the video frame number, for the proportion of lit area.
mirror=[]
for f in range(3366,3456):
 if rows[f]['rig']=='crown':x,y,bw,bh=484,246,110,25
 else:x,y,bw,bh=260,239,53,24
 img=frames[f-3264,y-bh:y+bh,x-bw:x+bw].astype('f4')
 r,g,b=img.transpose(2,0,1)
 amber=(r>232)&(g>191)&(g-b>22)
 aqua=(b>199)&(g>207)&(g-r>16)
 def summary(mask):
  i,j=np.where(mask)
  if not len(i):return [0]
  return [int(len(i)),int(j.min()+x-bw),int(i.min()+y-bh),int(j.max()+x-bw),int(i.max()+y-bh)]
 mirror.append({'f':f,'amber':summary(amber),'aqua':summary(aqua)})
for h in rec['relays']:
 f=math.ceil(h['echoAt']*24-1e-6);i=f-3366
 if mirror[i]['aqua'][0]<=mirror[i-1]['aqua'][0] and mirror[i]['amber'][0]>=mirror[i-1]['amber'][0]:issues.append(['echo',f,mirror[i-1],mirror[i]])
out=dict(result='REVIEW' if issues else 'PASS',hashes={str(p.relative_to(q)):sha(p)for p in [frameFile,finale,v]},pixels=[960,540],direct=lamps,mirror=mirror,issues=issues)
print(json.dumps(out,ensure_ascii=False,indent=2))
