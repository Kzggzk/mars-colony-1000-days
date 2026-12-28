"""Compare paired MP4 explicitly with unlabelled MP4, audio sample and frame clock.
python3 -B paired0900.py QA/events-09-r4/E16 REPO
"""
import json,hashlib,re,sys,subprocess,csv
from pathlib import Path
import numpy as np
q,r=map(Path,sys.argv[1:3])
def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else b.read_bytes()).hexdigest()
def check(x,m):
 if not x:raise RuntimeError(m)
def ff(p,*args):
 return subprocess.check_output(['ffmpeg','-loglevel','error','-xerror','-i',str(p),*args,'-'])
p=q/'paired.mp4';b=q/'review.mp4'
check(sha(p)=='d13eb88f5b4dd35bafe6a59cf4b33d91c7d867c91494f9b619edb51e0e24dc6c' and sha(b)=='124077de9ab84779aa69cd50b6bdb471bf98dd5be3a0f784c1f3c16d369e3a4a','source')
check(sha(r/'evidence/09/paired.mp4')==sha(p),'archived copy')
clock=list(csv.DictReader((r/'.cache/conform/frames.csv').open()))[2611:2800]
cards=json.loads((r/'evidence/09/water-pair.json').read_bytes())
out={}
for name,src in [('paired',p),('unlabelled',b)]:
 aud=ff(src,'-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256').decode().split('=')[1].strip()
 pcm=ff(src,'-vn','-f','f32le')
 prob=subprocess.run(['ffmpeg','-xerror','-hide_banner','-i',str(src),'-vf','showinfo,blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-an','-f','framemd5','-'],text=True,capture_output=True,check=True)
 sigs=[line.split(',')[-1].strip()for line in prob.stdout.splitlines()if line and line[0]!='#']
 pts=[int(k)for k in re.findall(r'n:\s*\d+\s+pts:\s*(\d+)\s+pts_time:',prob.stderr)]
 check(pts==list(range(0,378000,2000)) and len(set(sigs))==len(sigs)==189 and len(pcm)//8==378880,'duration')
 check(all(x not in prob.stderr for x in ['black_start','freeze_start']),'unintended still')
 out[name]=dict(file=sha(src),aac=aud,pcm=sha(pcm),frames=len(pts),unique=len(set(sigs)),ptsStep=2000,decodedPerChannel=len(pcm)//8)
for key in ['aac','pcm']:check(out['paired'][key]==out['unlabelled'][key],'sound '+key)
def greys(src):return np.frombuffer(ff(src,'-pix_fmt','gray','-an','-f','rawvideo'),np.uint8).reshape(189,540,960)
a,z=greys(p),greys(b)
# Compare in middle strip excluding all lettered areas, then isolate graphics independently.
delta=[];match=[];subtitle=[];contrast=[];letter=[]
for i,(m,n,c)in enumerate(zip(a,z,clock)):
 f=i+2611
 d=np.abs(m.astype(float)-n)
 delta.append(float(d[151:420].mean()))
 card=m[65:124,47:234]
 light=(card>136)
 panelRef=a[24,65:124,47:234]>136
 iou=((light&panelRef).sum())/((light|panelRef).sum())
 if iou>.74:match.append(f)
 mask=d[479:501,262:687]>34
 bright=m[479:501,262:687]>172
 if (mask&bright).sum()>260:subtitle.append(f)
 if 2635<=f<=2681:
  l=[float(np.quantile(x,.975))-float(np.median(x))for x in [card[:23,:84],card[:23,96:178],card[25:,6:85],card[25:,99:136]]]
  contrast.append(min(l));letter.append(float(iou))
check(match==[c['frame']for c in cards]==list(range(2635,2682)),'card timing '+str(match))
check(max(delta)<2,'core shift')
print(json.dumps(dict(result='PASS',media=out,card=[match[0],match[-1]],samples=len(match),cardMaskMinIoU=min(letter),weakestLabelContrast=min(contrast),subtitle=[min(subtitle),max(subtitle)],subtitleCount=len(subtitle),missingSubtitles=sorted(set(range(min(subtitle),1+max(subtitle)))-set(subtitle)),maxMeanAbsDifferenceCore=max(delta)),indent=2))
