from pathlib import Path, PurePosixPath
import subprocess,os,re,json,zipfile,sys,hashlib,base64,struct,math
import numpy as np
from scipy.signal import correlate
O=Path(os.environ['O']);A=O/'赤昼-完整归档';old=Path(os.environ.get('PREVIOUS_PICKUP','../pickup'))
K=Path('SOL1000-kit');T=K/'take';M=old/'opened/P07-edit/media';web=O/'赤昼-剪辑对照.html';pack=O/'赤昼-接片与复算.zip'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def need(ok,desc):
 if not ok:report['validationErrors'].append(desc)
files={k:v for v,k in (row.split('  ',1) for row in (A/'SHA256SUMS').read_text().splitlines())}
assert len(files)==600 and files['接片与复算.zip']==sha(pack)==sha(A/'接片与复算.zip')=='a39e3e09dbe934b75a89fdaca41dc0d1e033f7322d8252f2ea155e60114c30d6'
assert sha(web)=='b0bde483dd0498f40c85eb2d9fb4c61b44b2e889829cb8dbf314948a6c62e0cd'
if '--open' in sys.argv:
 with zipfile.ZipFile(pack) as z:
  assert all(not PurePosixPath(i).is_absolute() and '..' not in PurePosixPath(i).parts for i in z.namelist())
  z.extractall()
 subprocess.check_call([sys.executable,'-IBS','check-kit.py'],cwd=K);sys.exit()
report={'input':dict(sha256=sha(pack),bytes=pack.stat().st_size,web=sha(web),kit=sha(K/'index.html'),manifest=sha(A/'SHA256SUMS'),prior=sha(old/'checks.json')),'validationErrors':[],'observedIssues':[]}
unchanged=['take/Pickup.mov','take/frames.csv','take/Mars-Edit-Pickup.otio','take/Mars-Mix-Pickup.otio','install.py']
report['inheritedFiles']={n:sha(K/n) for n in unchanged}
assert all(sha(old/'opened'/K/n)==sha(K/n) for n in unchanged)
def ff(*args):
 return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-hide_banner',*map(str,args)])
def luma(path,first,N,width):
 scale='scale=960:540:flags=lanczos,format=yuv420p,extractplanes=y' if width==960 else 'format=yuv420p,extractplanes=y'
 data=ff('-ss',f'{max(first-.01,0)/24:.9f}','-i',path,'-map','0:v','-an','-frames:v',N,'-vf',scale,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','gray','-')
 return np.frombuffer(data,np.uint8).reshape(N,540,width)
def boxes(b,offset,end):
 while offset+8<=end:
  size,kind=struct.unpack_from('>I4s',b,offset);head=8
  if size==1:size=struct.unpack_from('>Q',b,offset+8)[0];head=16
  if size==0:size=end-offset
  assert head<=size<=end-offset
  yield kind,offset+head,offset+size
  offset+=size
def find(b,lo,hi,key):
 return next((a,e) for name,a,e in boxes(b,lo,hi) if name==key)
def timing(path):
 b=path.read_bytes();moov=find(b,0,len(b),b'moov')
 def val(st,i=1):return struct.unpack_from('>'+'I'*i,b,st)
 scale,=val(find(b,*moov,b'mvhd')[0]+12)
 tracks=[]
 for k,s,e in boxes(b,*moov):
  if k!=b'trak':continue
  mdia=find(b,s,e,b'mdia');hand=find(b,*mdia,b'hdlr')[0]
  kind=b[hand+8:hand+12].decode();timescale,dur=val(find(b,*mdia,b'mdhd')[0]+12,2)
  edits=find(b,s,e,b'edts');ed=find(b,*edits,b'elst')[0];n_edits,ed_dur,ed_start=val(ed+4,3)
  table=find(b,*find(b,*mdia,b'minf'),b'stbl');stts=find(b,*table,b'stts')[0];rows=val(stts+4)[0]
  blocks=[list(val(stts+8+j*8,2)) for j in range(rows)]
  samples=sum(m for m,_ in blocks)
  tracks.append(dict(kind=kind,unitsPerSecond=timescale,trackUnits=dur,movieUnits=scale,editUnits=ed_dur,mediaStart=ed_start,samples=samples,sampleDurations=blocks,averageRate=round(samples*timescale/dur,8)))
 return tracks
comp=T/'compare.mp4';cs=sha(comp)
for page in [O/'赤昼-剪辑对照.html',K/'index.html']:
 payload=re.search(r'data:video/mp4;base64,([a-zA-Z0-9+/=]+)',page.read_text()).group(1)
 need(hashlib.sha256(base64.b64decode(payload)).hexdigest()==cs,'embedded clip mismatch '+page.name)
tv=timing(comp);tp=timing(T/'Pickup.mov')
report['container']={'compareSha256':cs,'comparison':tv,'pickup':tp}
if tv[0]['sampleDurations']!=[[96,2000]] or tv[0]['trackUnits']*24!=tv[0]['unitsPerSecond']*96:
 report['observedIssues'].append('MP4_VIDEO_LAST_SAMPLE')
need(tp[0]['sampleDurations']==[[48,2000]] and all(t['kind']!='soun' for t in tp),'insert audio or duration')
info=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-i',str(comp),'-an','-vf','showinfo','-f','null','-'],capture_output=True,text=True).stderr
pts=[int(v) for v in re.findall(r'\bn:\s+\d+\s+pts:\s+(\d+)',info)];need(pts==list(range(0,192000,2000)),'nonuniform PTS')
report['container']['ptsCount']=len(pts)
orig=luma(M/'Colony-HD.mp4',2228,96,960);take=luma(M/'Pickup.mov',0,48,960);screen=luma(comp,0,96,1920)
def mse(x,y):return float(np.mean(np.square(np.subtract(x,y,dtype=np.float32))))
def quality(x,y):return round(10*math.log10(255**2/max(1e-9,mse(x,y))),4)
def best(x,arr,index):
 cand=range(max(index-2,0),min(index+3,len(arr)))
 return min(cand,key=lambda n:mse(x,arr[n]))
lq=[];rq=[];handles=[];insert=[];lr=[];edges=[]
for i in range(96):
 f=i+2228;x=screen[i,:,:960];y=screen[i,:,960:];p=24<=i<72
 ref=take[i-24] if p else orig[i];lq.append(quality(x,orig[i]));rq.append(quality(y,ref))
 dist=float(np.abs(np.subtract(x,y,dtype=np.int16)).mean());(insert if p else handles).append(dist)
 ml=best(x,orig,i)+2228;mr=best(y,take,i-24)+2252 if p else best(y,orig,i)+2228
 if ml!=f or mr!=f:lr.append([f,ml,mr])
 if f in [2250,2251,2252,2253,2255,2256,2265,2269,2270,2298,2299,2300,2301,2323]:
  edges.append(dict(frame=f,leftClosest=ml,rightClosest=mr,psnrLeft=lq[-1],psnrRight=rq[-1],sidesLumaDifference=round(dist,3)))
need(max(handles)<1 and min(insert)>50 and min(lq)>35 and min(rq)>35,'unexpected picture discrepancy')
report['pictures']=dict(leftMinPSNR=min(lq),rightMinPSNR=min(rq),maxHandlesMAD=round(max(handles),5),minInsertMAD=round(min(insert),5),edgeFrames=edges,otherNearest=lr)
def pcm(path):
 return np.frombuffer(ff('-i',path,'-map','0:a:0','-f','f32le','-ar',48000,'-ac','2','-'),np.float32).reshape(-1,2)
source=pcm(M/'mix.wav')[2228*2000:2324*2000];aac=pcm(comp)
res=[]
for c in range(2):
 x=source[:,c].astype(float);y=aac[:len(x),c].astype(float);lag=int(np.argmax(correlate(y,x,method='fft'))-len(x)+1);co=float(np.corrcoef(x,y)[0,1]);res.append([lag,round(co,7)]);need(lag==0 and co>.999,'AAC alignment')
report['audio']={'aacRaw':len(aac),'sourceSamples':[4456000,4648000],'lagAndCorrelation':res}
assert not lr and tv[0]['trackUnits']==192000 and tv[0]['averageRate']==24 and all(t['editUnits']==4*t['movieUnits'] for t in tv)
report['viewports']=[]
for key in ['web','kit']:
 for w in [320,390,1440]:
  id=key+'-'+str(w);b=load(id+'.json');state={p['name']:p for p in b['states']};assert not b['errors'] and not b['network'] and b['sourceSha256']==report['input'][key]
  for name,frame in [('jump',2270),('single',2270),('pair',2270),('meter',2270),('in',2252),('meterFrom2252',2270),('outOfMeter',2271),('handle',2251),('entry',2252),('last',2299),('rejoin',2300)]:
   a=state[name];need(a['width']==w and a['frame']=='f'+str(frame) and not a['warning'],id+' '+name)
   if name in ['meter','meterFrom2252','single','pair','jump','restore']:
    x,y,dx,dy=a['panel'];need(y>=0 and y+dy<=b['height'] and x>=0 and x+dx<=w,id+' clipped '+name)
   if name in ['meter','meterFrom2252']:
    need('7,474.6' in a['label'] and a['meterOn']=='true' and a['modeOn']=='true' and abs(a['image'][2]/dx-4)<0.001,id+' meter')
   elif name in ['pair','outOfMeter','restore']:need(a['meterOn']=='false',id+' stale crop')
  if 'pts' in b:need([round(24*v) for v in b['pts']]==list(range(96)) and state['end']['frame']=='f2323',id+' playback')
  report['viewports'].append(dict(page=key,viewport=[w,b['height']],chrome=b['chrome'],clicks=len(b['states']),singled=state['single']['panel'],meter=state['meter']['panel'],canvas=state['meter']['image'],label=state['meter']['label'],playedFrames=len(b.get('pts',[])),screenshotSHA256=sha(Path(id+'-meter.png'))))
report['result']='PASS' if not report['validationErrors'] and not report['observedIssues'] else 'REVIEW'
text=json.dumps(report,ensure_ascii=False,indent=2);assert '/Users/' not in text;Path('checks.json').write_text(text+'\n');print(report['result'],report['validationErrors'],report['observedIssues'],res,min(lq),min(rq),report['input'])
