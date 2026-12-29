"""Rebuild just the two-cut picture reference from installed proxies. Never writes media."""
from pathlib import Path
import json,csv,os,re,struct,hashlib,subprocess,base64,math
import numpy as np
from PIL import Image
from scipy.signal import correlate
from open_archives import sha
D=Path('opened');I=D/'P07-edit';M=I/'media';K=D/'SOL1000-kit';T=K/'take';O=Path(os.environ['O'])
J=lambda file:json.loads(Path(file).read_text())
report={'input':J('packages.json'),'install':J('install.json'),'timeline':[],'validationErrors':[],'observedIssues':[]}
def need(ok,desc):
 if not ok:report['validationErrors'].append(desc)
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
def route(track):
 out=[];parts=[]
 for item in track['children']:
  assert item['enabled'] and not item['effects']
  src=item['media_references'][item['active_media_reference_key']]
  local=src['target_url'];p=I/local
  assert p.is_file() and p.resolve().is_relative_to(I.resolve())
  st=item['source_range']['start_time'];du=item['source_range']['duration'];base=src['available_range']['start_time'];avail=src['available_range']['duration']
  assert all(x['rate']==24 and int(x['value'])==x['value'] for x in [st,du,base,avail])
  pos=int(st['value']-base['value']);duration=int(du['value']);assert 0<=pos and pos+duration<=avail['value']
  if local.endswith('Pickup.mov'):parts.append([len(out),len(out)+duration,pos,pos+duration])
  out.extend((local,k) for k in range(pos,pos+duration))
 assert len(out)==3456
 return out,parts
for name in ['Mars-Edit','Mars-Mix']:
 prev=J(I/(name+'.otio'))['tracks']['children'];new=J(I/(name+'-Pickup.otio'))['tracks']['children']
 need(prev[1:]==new[1:],name+' V2 audio track changes')
 a,_=route(prev[0]);b,segments=route(new[0])
 for ch in new[1:]:route(ch)
 assert a==[('media/Colony-HD.mp4',f)for f in range(3456)]
 assert b==[('media/Pickup.mov',f-2252)if 2252<=f<2300 else a[f] for f in range(3456)]
 assert segments==[[2252,2256,0,4],[2256,2270,4,18],[2270,2300,18,48]]
 report['timeline'].append(dict(name=name,originalClips=len(prev[0]['children']),newClips=len(new[0]['children']),v2=len(new[1]['children']),audio=len(new)-2,unchanged=sum(i==j for i,j in zip(a,b)),segments=segments))
assert sha(T/'Pickup.mov')==sha(M/'Pickup.mov')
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
meta=J(T/'compare.json')['frames'];frames=list(csv.DictReader((T/'frames.csv').open()));days={int(r['sol']):r for r in csv.DictReader((O/'赤昼-完整归档/research/data/ledger.csv').open())}
report['clock']=[]
for i,line in enumerate(meta):
 n=i+2228;src=frames[n];d=days[int(src['sol'])];val=float(d['energy_close'])
 assert n==line['frame'] and line['tc']==src['tc'] and line['target']==src['id'] and line['sol']==int(src['sol']) and line['shot']==src['shot'] and abs(val-line['energy'])<1e-5
 if i==0 or line['sol']!=meta[i-1]['sol'] or n in [2251,2252,2256,2270,2299,2300]:
  report['clock'].append([n,src['tc'],line['sol'],line['shot'],val])
report['browser']=[]
for tag in ['web1440','kit390','web320','kit1280']:
 j=J(tag+'.json');need(not j['issues'] and not j['requests'],tag+' exceptions')
 for item in j['clicks']:
  f=int(item['frame'][1:]);m=meta[f-2228];expected=f"Sol {m['sol']}　日末储电 {m['energy']:,.1f} kWh"
  need(item['energy']==expected and item['tc']==m['tc'] and item['shot']==m['shot'] and not item['warning'] and item['doc'][0]==item['doc'][1],tag+' label '+item['label'])
 for fstr,energy,cut,offset in j['range']:
  f=int(fstr[1:]);m=meta[f-2228];need(energy==f"Sol {m['sol']}　日末储电 {m['energy']:,.1f} kWh" and offset==(f"{f-2251} / 48" if 2252<=f<2300 else 'V1'),tag+' stepped '+fstr)
 if j['played']:
  pts=[round(x[0]*24) for x in j['played']];need(pts==list(range(96)),tag+' dropped frames')
 pairs={x['label']:x for x in j['clicks']};shown=[int(x['frame'][1:]) for x in j['clicks'] if x['label'].startswith('tap')]
 need(shown==[2251,2252,2256,2270,2299,2300],tag+' jump frame')
 for name,id in [('back',2299),('forward',2300),('leftKey',2299),('rightKey',2300)]:
  if name in pairs:need(pairs[name]['frame']=='f'+str(id),tag+' step '+name)
 for f in shown:
  im=Path(tag)/('tap%d.png'%f)
  if (Path(tag)/(str(f)+'.png')).exists():need(sha(im)==sha(Path(tag)/(str(f)+'.png')),tag+' direct vs seek '+str(f))
 if j['played']:need(sha(Path(tag)/'endPlay.png')==sha(Path(tag)/'2323.png'),tag+' last frame')
 report['browser'].append(dict(tag=tag,viewport=[j['w'],j['h']],jumpFrames=shown,manual=len(j['range']),replayFrames=len(j['played']),labelChecks=len(j['clicks']),browser=j['browser']))
report['modeChange']=[]
for z in J('zoom.json'):
 states={s['k']:s for s in z['states']}
 bef=(states.get('jump') or states['before'])['plate'];aft=(states.get('enlarged') or states['after'])['plate']
 report['modeChange'].append(dict(width=z['width'],before=[round(bef[k]) for k in ['width','top','bottom']],after=[round(aft[k]) for k in ['width','top','bottom']]))
 if z['width']<600 and bef['width']==aft['width'] and aft['bottom']<0:report['observedIssues'].append('MOBILE_OFFSCREEN_'+str(z['width']))
report['result']='REVIEW' if report['observedIssues'] or report['validationErrors'] else 'PASS'
out=json.dumps(report,ensure_ascii=False,indent=2);assert '/Users/' not in out
Path('checks.json').write_text(out+'\n')
print(report['result'],report['observedIssues'],report['validationErrors'][:4],len(report['validationErrors']));print('PSNR',min(lq),min(rq),'unresolved',len(lr),lr[:5],res)
