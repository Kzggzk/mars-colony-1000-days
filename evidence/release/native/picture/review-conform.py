"""Offline post-review, no encoding. Compare clock, packed picture, decoded sound, instant cuts."""
from pathlib import Path
from fractions import Fraction
import re,numpy as np,os,subprocess as sp,hashlib,json,argparse
def hashfile(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for z in iter(lambda:f.read(2<<20),b''):h.update(z)
 return h.hexdigest()
def window(p,start,count):
 args=['ffmpeg','-nostdin','-v','error','-ss',str(max(0,start-0.001)/24),'-i',str(p),'-an','-frames:v',str(count),'-vf','scale=640:360:flags=area,format=yuv420p,extractplanes=y','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-']
 y=np.frombuffer(sp.check_output(args),np.uint8).reshape(count,360,640)
 return y

def call(file,*args):
 return sp.check_output(['ffmpeg','-v','error','-nostdin','-i',str(file),*args]).decode()
def pictures(file):
 lines=call(file,'-map','0:v:0','-c:v','copy','-f','framehash','-')
 tb=Fraction(re.search(r'#tb 0:\s*(\d+/\d+)',lines).group(1))
 info=re.search(r'#dimensions 0:\s*(\d+x\d+)',lines).group(1)
 codec=re.search(r'#codec_id 0:\s*(\w+)',lines).group(1)
 d=[]
 for row in lines.splitlines():
  if row.startswith('#'):continue
  sid,dts,pts,dur,n,sha=map(str.strip,row.split(','))
  assert int(n)>0 and int(dur)*24*tb==1 and sid=='0'
  d.append((int(dts)*24*tb,int(pts)*24*tb,sha))
 assert all(a[0]<b[0] for a,b in zip(d,d[1:]))
 p=sorted(d,key=lambda q:q[1])
 assert all(pos==i for i,(_,pos,hash) in enumerate(p))
 return [h for _,_,h in p],dict(codec=codec,dimensions=info,packets=len(p),timebase=str(tb),clock='24/1')
def audio(file):
 return call(file,'-map','0:a:0','-c:a','pcm_s24le','-f','hash','-').strip().partition('=')[2]
def runs(ids):
 out=[]
 for n in sorted(ids):
  if out and out[-1][1]==n:out[-1][1]+=1
  else:out.append([n,n+1])
 return out
def audit(old,insert,edition,side):
 a,origin=pictures(old);b,now=pictures(edition);c,source=pictures(insert)
 assert len(a)==len(b)==3456 and len(c)==48
 oldmix=audio(old);newmix=audio(edition)
 changed=[i for i,(v,w) in enumerate(zip(a,b))if v!=w]
 clip=window(edition,2228,96);record=window(old,2228,96);native=window(insert,0,48)
 records=[]
 for i,q in enumerate(clip):
  f=i+2228;inside=2252<=f<2300;target=native if inside else record;match=i-24 if inside else i
  err=lambda x:float(np.mean((x.astype(np.float32)-q)**2))
  ref=err(target[match]);best=min(range(max(0,match-2),min(len(target),match+3)),key=lambda n:err(target[n]))
  decibels=-10*np.log10(max(1.e-10,ref/255**2))
  records.append(dict(frame=f,match=best==match,psnr=round(float(decibels),4)if ref else None,mse=round(ref,5),other=round(err(record[i]),3)))
 doc=dict(name=edition.name,bytes=edition.stat().st_size,sha256=hashfile(edition),side=side,baseline=old.name,baselineSha256=hashfile(old),insert=insert.name,insertSha256=hashfile(insert),oldClock=origin,clock=now,insertClock=source,
  changedPackets=len(changed),changedIntervalsExclusive=runs(changed),sameOldOutside=sum(a[i]==b[i]for i in range(3456)if not 2252<=i<2300),identicalInsertPackets=sum(c[i]==b[i+2252]for i in range(48)),
  pcm24Ref=oldmix,pcm24=newmix,hasOldAudio=oldmix==newmix,window=records,misaligned=[q['frame']for q in records if not q['match']],unique=len({hashlib.sha256(x).digest()for x in clip}))

 return doc

def confirm(doc):
 expect=doc['changedIntervalsExclusive']==[[2252,2300]] and doc['changedPackets']==48
 expect &= doc['sameOldOutside']==3408 and doc['identicalInsertPackets']==48
 expect &= doc['hasOldAudio'] and not doc['misaligned'] and doc['unique']==96
 expect &= all(x['mse']==0 for x in doc['window'])
 expect &= all(doc[k]['dimensions']=='3840x2160' and doc[k]['codec']=='prores' for k in ('oldClock','clock','insertClock'))
 return expect
def main():
 parser=argparse.ArgumentParser(description='Read-only, zero-based assessment of an actual P07 ProRes edit. Requires FFmpeg and NumPy.')
 parser.add_argument('old',type=Path,help='Original full-length ProRes MOV')
 parser.add_argument('insert',type=Path,help='Matched 48-frame ProRes MOV (same title option)')
 parser.add_argument('edition',type=Path,help='Full-length ProRes MOV with that insert')
 parser.add_argument('label',choices=['master','clean'])
 parser.add_argument('--receipt',type=Path,help='Optional matching *-conform.json for this edition')
 args=parser.parse_args()
 if not __debug__: raise SystemExit('Run without -O to keep assertions active')
 doc=audit(args.old,args.insert,args.edition,args.label)
 docOk=confirm(doc)
 if args.receipt:
  prev=json.loads(args.receipt.read_text('utf-8'))
  for field in ['side','sha256','insertSha256','baselineSha256','pcm24','pcm24Ref','bytes','changedIntervalsExclusive']:
   if doc[field]!=prev.get(field):raise SystemExit('Receipt mismatch: '+field)
 summary={k:v for k,v in doc.items() if k!='window'}
 summary['result']='PASS' if docOk else 'REVIEW'
 print(json.dumps(summary,ensure_ascii=False,indent=2))
 if not docOk:raise SystemExit(1)
if __name__=='__main__':main()
