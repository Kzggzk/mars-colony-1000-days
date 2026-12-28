"""30-second frame conform. All intervals are half-open; all sources are local."""
import argparse,csv,hashlib,io,json,math,os,runpy,subprocess,sys,wave
from pathlib import Path
from collections import Counter
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image,ImageDraw
from assembly import assembly
HERE=Path(__file__).resolve().parent
def workspace():
 for f in HERE.parents:
  if (f/'outputs/mars-colony-1000-days/film/reading.json').is_file():return f
 return Path.cwd()
HOME=workspace()
DEFAULT_PROJECT=next((p for p in HERE.parents if (p/'film/reading.json').is_file()),HOME/'outputs/mars-colony-1000-days')
read=lambda p:json.loads(Path(p).read_text(encoding='utf-8'))
write=lambda p,obj:Path(p).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def digest(path):
 h=hashlib.sha256()
 with open(path,'rb')as src:
  for b in iter(lambda:src.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def need(ok,why):
 if not ok:raise ValueError(why)
def csvout(p,data):
 with open(p,'w',encoding='utf-8',newline='')as fh:
  out=csv.DictWriter(fh,list(data[0]));out.writeheader();out.writerows(data)
def db(x):return round(float(20*np.log10(max(x,1e-10))),4)
def tc(f):
 sec,frame=divmod(int(f),24);m,s=divmod(sec,60);h,m=divmod(m,60)
 return f'{h:02d}:{m:02d}:{s:02d}:{frame:02d}'
def time_ms(f,point=','):
 t=round(f*1000/24);s,d=divmod(t,1000);m,s=divmod(s,60);h,m=divmod(m,60)
 return f'{h:02d}:{m:02d}:{s:02d}{point}{d:03d}'
def pcm(p):
 with wave.open(str(p),'rb') as src:
  need(src.getparams()[:3]==(2,3,48000),'48k 24-bit stereo required')
  b=np.frombuffer(src.readframes(src.getnframes()),np.uint8).reshape(-1,3)
 vals=np.zeros((len(b),4),np.uint8)
 vals[:,1:]=b
 return (vals.view('<i4').reshape(-1,2)>>8)
def save_pcm(p,x):
 need(x.shape==(1440000,2),'Wrong track duration')
 need(np.max(np.abs(x))<2**23,'PCM clip')
 with wave.open(str(p),'wb') as dst:
  dst.setparams((2,3,48000,len(x),'NONE','not compressed'))
  dst.writeframes(np.ascontiguousarray(x.astype('<i4').reshape(-1).view('u1').reshape(-1,4)[:,:3]).tobytes())
 return dict(samples=len(x),channels=2,rate=48000,bits=24,peakDB=db(np.max(np.abs(x))/2**23),rmsDB=db(np.sqrt(np.mean((x/2**23)**2))),sha256=digest(p))
def arguments(check=False):
 p=argparse.ArgumentParser()
 p.add_argument('--project',type=Path,default=DEFAULT_PROJECT)
 p.add_argument('--plates',type=Path,default=DEFAULT_PROJECT/'.cache/plates')
 p.add_argument('--conform',type=Path)
 p.add_argument('--sound',type=Path)
 p.add_argument('--edit',type=Path,default=HERE/'edit.json')
 p.add_argument('--out',type=Path,default=DEFAULT_PROJECT/'.cache/brief')
 if check:
  p.add_argument('--archive-titles',action='store_true',help='Inspect a preserved pilot rendered before tools/titles.py changed')
 if not check:
  p.add_argument('--plan-only',action='store_true')
  p.add_argument('--audio-only',action='store_true')
  p.add_argument('--alpha-only',action='store_true')
  p.add_argument('--use-existing-alpha',action='store_true')
  p.add_argument('--use-existing-audio',action='store_true')
 a=p.parse_args()
 a.project=a.project.resolve();a.plates=a.plates.resolve();a.out=a.out.resolve()
 a.conform=(a.conform or a.project/'.cache/conform').resolve()
 a.sound=(a.sound or a.project/'.cache/sound').resolve()
 need(a.out not in [HERE,a.project,a.plates,a.conform,a.sound],'Select a separate output directory')
 return a
class Cut:
 def __init__(self,a):
  self.a=a;self.ed=ed=read(a.edit);self.out=out=a.out
  self.state=read(a.project/'data/state.json');self.days=self.state['days']
  self.frames=list(csv.DictReader((a.conform/'frames.csv').read_text(encoding='utf8').splitlines()))
  self.reading=read(a.project/ed['sourceReading'])
  # Keep conform-p04, the word-for-word reading and the two language outputs in lockstep.
  for lang,field in [('zh-Hans',4),('en',3)]:
   texts=(a.conform/('read-'+lang+'.srt')).read_text(encoding='utf8').strip().split('\n\n')
   need(len(texts)==len(self.reading),'Conform cue count')
   for n,(b,q) in enumerate(zip(texts,self.reading)):
    lines=b.splitlines();need(lines==[str(n+1),time_ms(q[0])+' --> '+time_ms(q[1]),q[field]],'Subtitle source mismatch')
    q[field]=lines[2]
  self.indices=[];self.parts={};self.rows=[];self.shots=[]
  need((ed['fps'],ed['frames'],ed['sampleRate'],len(self.frames),len(self.days))==(24,720,48000,3456,1000),'Clock or archive mismatch')
  for seg in ed['cuts']:
   key=seg['key'];l,r=seg['in'],seg['out'];at=len(self.indices)
   need(0<=l<r<=len(self.frames)and key not in self.parts and (not at or self.indices[-1]<l),'Unordered edit')
   self.parts[key]={**seg,'at':at,'end':at+r-l,'delta':at-l}
   for f in range(l,r):
    d=self.frames[f];sol=int(d['sol']);day=self.days[sol-1];i=len(self.indices);self.indices.append(f)
    need(int(d['frame'])==f and d['tc']==tc(f) and sol==day['sol'] and int(d['people'])==day['population'] and int(d['modules'])==day['moduleCount'],'Bad conform '+str(f))
    row=dict(outFrame=i,outTC=tc(i),part=key,srcFrame=f,srcTC=d['tc'],sol=sol,shot=d['shot'],id=d['id'],phase=d['phase'],people=int(d['people']),modules=int(d['modules']),event=d['event'])
    self.rows.append(row)
    if not self.shots or self.shots[-1]['shot']!=d['shot'] or self.shots[-1]['part']!=key:
     self.shots.append(dict(part=key,shot=d['shot'],target=d['id'],srcIn=f,dstIn=i,solIn=sol))
    self.shots[-1].update(srcOut=f+1,dstOut=i+1,solLast=sol)
  need(len(self.indices)==720 and self.indices[-1]==3455,'Expected 720 frames including the reply')
  self.caps=[]
  for q in ed['speech']:
   srcIn,srcOut,voice,en,zh=self.reading[q['reading']-1]
   part=self.parts[q['clip']];delta=part['delta']+part.get('dialogueShiftFrames',0)
   l=q.get('start',srcIn)+delta;r=q.get('end',srcOut)+delta
   need((not self.caps or self.caps[-1]['out']<=l) and 0<=l<r<=720,'Captions overlap')
   self.caps.append({'reading':q['reading'],'voice':voice,'part':q['clip'],'in':l,'out':r,'sourceIn':srcIn,'sourceOut':srcOut,'zh-Hans':zh,'en':en})
  self.activeText={i:q['zh-Hans'] for q in self.caps for i in range(q['in'],q['out'])}
  for i,d in enumerate(self.rows):d['caption']=self.activeText.get(i,'')
  self.archive=self.verify_archive()
  self.validate_story()
 def verify_archive(self):
  folder=self.a.plates
  versions={'delivery':'33402e4f9d8bb6eea2adc0eb07c6617441dabfeb0f6a38b2dfc5b6135eac53ea',
            'reel-v1':'dbf40f439d4e274abb0d14efc62da7192787534d732176373847f2f39a19ae31'}
  version='delivery' if (folder/'delivery.json').exists() else 'reel-v1'
  receipt=folder/(version+'.json')
  if not receipt.exists():return None
  ar=read(receipt);m=ar['settings']
  need(ar['status']=='PASS' and ar['uniqueImages']==ar['requested']==len(ar['rows'])==3456,'Incomplete reel')
  need((m['w'],m['h'],m['portrait'],m['clock'])==(3840,2160,False,24),'Incorrect master type')
  sig=[]
  for i,r in enumerate(ar['rows']):
   d=self.frames[i];check=read(folder/'records'/('%05d.json'%i))
   need(r[:3]==[i,int(d['sol']),d['shot']],'Master frame mismatch '+str(i))
   need(r[:5]==[check['f'],check['sol'],check['shot'],check['sha256'],check['bytes']] and check['verified'],'Reel receipt mismatch '+str(i))
   sig.append([i,r[3],check['key']])
  computed=hashlib.sha256(json.dumps(sig,separators=(',',':')).encode()).hexdigest()
  need(computed==ar['sequenceSHA256'],'Archive signature changed')
  need(computed==versions[version],'Different '+version)
  return dict(id=version,sequenceSHA256=computed,receiptCount=len(sig),uniqueImages=ar['uniqueImages'])
 def validate_story(self):
  # Documentary claims are taken from the dated ledger, not from the title text.
  first,last=self.days[0],self.days[999];event={e['id']:e for e in self.state['events']}
  need(first['population']==4 and first['moduleCount']==1 and first['active']==['T01'],'First day')
  need((last['population'],last['moduleCount'],last['mature'])==(128,62,12),'Final population')
  need(event['E13']['start']==631 and event['E13']['end']==636 and event['E13']['targets']==['P04','P05','P06'],'E13')
  for d in self.days[630:636]:
   p=d['ledger']['energy']
   need(d['offline']==event['E13']['targets'] and p['shortfall']==0 and p['close']<p['open'] and p['close']>0,'Battery support')
  e637,e638=[d['ledger']['energy']for d in self.days[636:638]]
  need(not self.days[636]['offline'] and e637['open']<e637['close']<e637['cap'] and e638['close']==e638['cap'],'Battery recovery')
  need(event['E18']['start']==967 and event['E18']['people']==16 and event['E18']['food']==3000 and self.days[966]['ledger']['food']['delivered']==3000,'Last landing')
  for d in self.days[979:]:
   f=d['ledger']['food'];need(d['mature']==12 and abs(f['produced']/f['demand']-.1875)<1e-12,'Food fraction')
  for f in (21,2137,2266,3080,3125,3269,3346,3417):need(f in self.indices,'Missing an action')
 def export(self):
  o=self.out;e=o/'edit';e.mkdir(parents=True,exist_ok=True)
  write(o/'assembly.otio',assembly(self))
  write(e/'decision.json',self.ed);write(e/'dialogue.json',self.caps)
  write(e/'timeline.json',dict(fps=24,frameCount=720,convention='zero-based inclusive in / exclusive out',cuts=list(self.parts.values()),shots=self.shots))
  csvout(e/'source.csv',self.rows);csvout(e/'shots.csv',self.shots)
  edl=['TITLE: SOL1000 REPORT 30S','FCM: NON-DROP FRAME','']
  for j,s in enumerate(self.shots):
   line=f'{j+1:03d}  MARS4K   V     C        '+ ' '.join(tc(s[k])for k in ('srcIn','srcOut','dstIn','dstOut'))
   edl.extend([line,'* FROM CLIP NAME: SOL1000_MASTER',f"* SHOT {s['shot']}  SOL {s['solIn']}-{s['solLast']}  FRAME {s['srcIn']}..{s['srcOut']-1}",''])
  (e/'picture.edl').write_bytes(('\r\n'.join(edl)+'\r\n').encode('ascii'))
  for lang in ('zh-Hans','en'):
   for ext in ('srt','vtt'):
    texts=['WEBVTT','']if ext=='vtt' else []
    point='.'if ext=='vtt'else ','
    for i,q in enumerate(self.caps):
     texts.extend([str(i+1),time_ms(q['in'],point)+' --> '+time_ms(q['out'],point),q[lang],''])
    (e/(lang+'.'+ext)).write_text('\n'.join(texts)+'\n',encoding='utf8')
  meta=[';FFMETADATA1']
  for i,(n,label) in enumerate(self.ed['chapters']):
   stop=(self.ed['chapters']+[[720,'']])[i+1][0]
   meta+=['[CHAPTER]','TIMEBASE=1/24',f'START={n}',f'END={stop}',f'title={label}']
  (e/'chapters.ffmeta').write_text('\n'.join(meta)+'\n',encoding='utf8')
  print('cuts',[(x['key'],x['in'],x['out'],x['at'],x['end']) for x in self.parts.values()],flush=True)
 def audio(self):
  sr=48000;spf=2000;n=1440000;cfg=self.ed['mix'];dest=self.out/'tracks';dest.mkdir(exist_ok=True)
  parts=list(self.parts.values()); log={'sampleRate':sr,'spf':spf,'frames':720,'samples':n,'basis':'stereo signed 24-bit little endian PCM','windows':{},'sources':{},'tracks':{}}
  stem={};srcmeta=read(self.a.sound/'mix.json')
  for kind in ('dialogue','foley','ambience','score'):
   path=self.a.sound/(kind+'.wav'); fingerprint=digest(path)
   need(fingerprint==srcmeta['tracks'][kind]['sha256'],'Source checksum '+kind)
   x=pcm(path);need(len(x)==3456*spf,'Track length')
   y=np.zeros((n,2),np.float64)
   log['sources'][kind]=fingerprint;steps=[]
   for j,p in enumerate(parts):
    a,b=p['in']*spf,p['out']*spf; left=right=0;shape='unity'
    if kind=='dialogue':
     a,b=[f*spf for f in p['dialogue']]
    elif kind=='foley':
     left=round(sr*cfg['foleyJoinMs']/1000) if j else 0;right=round(sr*cfg['foleyJoinMs']/1000)if j<3 else 0;shape='cosine fade in/out inside trim'
    elif kind in ('score','ambience'):
     handles=cfg['musicHalfFrames'if kind=='score'else'roomHalfFrames']
     x0=handles[j-1]*spf if j else 0;x1=handles[j]*spf if j<3 else 0
     a-=x0;b+=x1;left=x0*2;right=x1*2;shape='equal-power crossfade'
    shift=p['delta']+(p.get('dialogueShiftFrames',0) if kind=='dialogue' else 0)
    start=a+shift*spf;end=b+shift*spf
    need(0<=start<end<=n and 0<=a<b<=len(x),'Invalid handles')
    seg=x[a:b].astype('f8')
    for length,where in ((left,0),(right,1)):
     if not length:continue
     weight=np.sin(np.linspace(0,np.pi*.5,length))
     if kind=='foley':weight=weight**2
     if where:seg[-length:]*=weight[::-1,None]
     else:seg[:length]*=weight[:,None]
    y[start:end]+=seg
    steps.append({'part':p['key'],'sourceIn':a,'sourceOut':b,'outIn':start,'outOut':end,'fadeIn':left,'fadeOut':right,'shape':shape})
   stem[kind]=np.rint(y).astype('i4');log['windows'][kind]=steps
  master=sum(stem.values());peak=float(np.abs(master).max()/8388608)
  need(peak<.85,'Review high peak before print')
  log['gainDB']=0
  for kind,x in list(stem.items())+[('mix',master)]:log['tracks'][kind]=save_pcm(dest/(kind+'.wav'),x)
  cue=[]
  for s in read(self.a.sound/'sound-cues.json'):
   voice=s['name'].startswith('VO')
   i=int(s.get('emissionSample',round(s['t']*sr)))
   for p in parts:
    z0,z1=p['dialogue']if voice else (p['in'],p['out'])
    if not z0*spf<=i<z1*spf:continue
    d=p['delta']+(p.get('dialogueShiftFrames',0) if voice else 0);outAt=i+d*spf
    row={'name':s['name'],'part':p['key'],'track':'dialogue' if voice else 'foley','sourceSample':i,'sequenceSample':outAt,'frame':outAt//spf,'sampleOffset':outAt%spf}
    if voice:row['words']=' '.join(v['en']for v in self.caps if int(s['name'][2:])==v['voice'])
    else:
     if 'firstExposure'in s:row['firstExposure']=s['firstExposure']+d
     for key in ('sol','emitter','air_delay_s','shape'):
      if key in s:row[key]=s[key]
    cue.append(row)
  log['cues']=cue;write(self.out/'edit/audio.json',log)
  print('audio',[(k,v['peakDB']) for k,v in log['tracks'].items()],flush=True)
 def stages(self):
  tmp=HERE/'.cache'/self.out.name
  tmp.mkdir(parents=True,exist_ok=True)
  return tmp
 def graphic(self):
  # Load only the project's existing typefaces, dial, frame data and pictorial labels.
  lib=runpy.run_path(str(self.a.project/'tools/titles.py'))
  p=lib['Plates'](self.a.conform,*self.ed['raster']);normal=p.graphic
  cfg=self.ed['labels'];ease=lib['ease'];white=lib['white'];mint=lib['frost'];orange=lib['amber']
  def special(d,f,g):
   if g['type']=='greenhouses':
    q=self.days[int(d['sol'])-1];need(d['shot']=='40B' and q['mature']==12,'Greenhouse angle')
    text=str(q['mature'])+' '+cfg['greenhouses'];x,y=p.ml,130
    t=ease(min(f-3189,3219-f)/3);alpha=round(t*255)
    if not t:return
    p.boxfill(x,y,lib['face'](36,True).getlength(text)+46,73,(11,23,24,round(202*t)))
    p.boxfill(x,y,4,73,(*bytes.fromhex(mint[1:]),alpha))
    p.words(x+22,y+50,text,36,True,col=white,a=alpha,shadow=False)
    return
   if g['type']!='total':return normal(d,f,g)
   q=self.days[int(d['sol'])-1];food=q['ledger']['food'];need(q['sol']==1000,'Final card date')
   t=ease(min(f-3264,3366-f)/5)
   if not t:return
   alpha=round(t*255)
   count=f"{q['population']} 人   /   {q['moduleCount']} 个模块"
   metric=cfg['endDetail'];share=format(food['produced']/food['demand'],'.2%')
   x,y=p.ml,130
   width=max(lib['face'](48,True).getlength(count),lib['face'](31,True).getlength(metric)+lib['face'](41,True).getlength(share)+14)+50
   p.boxfill(x,y,width,148,(11,23,24,round(211*t)))
   p.boxfill(x,y,4,148,(*bytes.fromhex(mint[1:]),alpha))
   p.words(x+23,y+62,count,48,True,col=white,a=alpha,shadow=False)
   p.words(x+24,y+118,metric,31,True,col=white,a=alpha,shadow=False)
   p.words(x+width-23,y+119,share,41,True,'rs',col=orange,a=alpha,shadow=False)
  p.graphic=special
  for f in range(2156,2196):
   p.cues[f]={'in':2156,'out':2196,'type':'battery','label':cfg['battery'],'where':'top','station':'P07','event':'E13'}
  # Keep the greenhouse tally on G12. H12 has its own cutaway label and no farming overlay.
  for f in range(3189,3219):p.cues[f]={'in':3189,'out':3219,'type':'greenhouses'}
  for f in range(3219,3264):p.cues.pop(f,None)
  p.cues[3365]={**p.cues[3364],'out':3366}
  return p
 def title(self,p,i):
  f=self.indices[i]; caption=self.activeText.get(i)
  if 2116<=f<2305:
   # The feed numbers and the lower LOAD digits both remain uncovered.
   d=p.frames[f];p.rgba=Image.new('RGBA',p.size,(0,0,0,0));p.draw=ImageDraw.Draw(p.rgba)
   x=63;y=763 if d['rig']!='busBank' else 827
   w=377; h=138 if caption else 64
   tint='#FFA570' if 2137<=f<2266 else '#8BF1D4'
   p.boxfill(x,y,w,h,(10,22,23,216))
   p.boxfill(x,y,4,h,(*bytes.fromhex(tint[1:]),255))
   p.words(x+22,y+44,'SOL',23,True,col=tint,shadow=False)
   p.words(x+75,y+45,str(int(d['sol'])).zfill(4),36,True,shadow=False)
   p.words(x+w-19,y+43,'火星  /  模拟重建',22,False,'rs',shadow=False)
   if f in p.cues:p.graphic(d,f,p.cues[f])
   if caption:
    p.boxfill(x+22,y+65,w-41,1,(181,209,200,130))
    width=p.words(x+21,y+117,caption,36,False,shadow=False)
    need(width<=w-32,'Inset overflow')
   return p.rgba
  p.captions=[[f,f+1,None,'',caption]] if caption else []
  return p.frame(f)
 def alpha(self):
  p=self.graphic();tmp=self.stages();seq=tmp/'titles';seq.mkdir(exist_ok=True)
  records=[];h=hashlib.sha256()
  for i,f in enumerate(self.indices):
   img=self.title(p,i)
   dest=seq/('%05d.png'%i)
   img.save(dest,compress_level=2)
   raw=img.tobytes();h.update(raw)
   records.append(dict(f=i,source=f,section=f in p.sections,sol=int(p.frames[f]['sol']),sha256=digest(dest),text=self.activeText.get(i,''),label=p.cues[f]['type'] if f in p.cues else '',identity=p.tags.get(f,{}).get('id','')))
  p.check()
  write(self.out/'edit/overlay.json',{'mode':'straight RGBA','width':p.w,'height':p.h,'source':'film/type/SolSans','frames':records,'glyphCount':len(p.glyphs),'streamSHA256':h.hexdigest()})
  print('alpha',len(records),len(p.glyphs),flush=True)
 def source(self,i):
  f=self.indices[i];row=self.rows[i];stem='%05d'%f;src=self.a.plates/(stem+'.png')
  b=src.read_bytes();need(b[:8]==b'\x89PNG\r\n\x1a\n' and b[-8:-4]==b'IEND','PNG file '+stem)
  dims=[int.from_bytes(b[k:k+4],'big')for k in (16,20)]
  need(dims==[3840,2160],'Not native UHD '+stem)
  sha=hashlib.sha256(b).hexdigest();archive=self.a.plates/'records'/(stem+'.json')
  verified=False
  if archive.exists():
   a=read(archive)
   need((a['width'],a['height'],a['f'],a['sol'],a['shot'])==(3840,2160,f,row['sol'],row['shot']),'Receipt mismatch '+stem)
   need(a['verified'] and a['sha256']==sha and a['bytes']==len(b),'Archive changed '+stem)
   verified=True
  return b,dict(outFrame=i,srcFrame=f,sol=row['sol'],shot=row['shot'],sha256=sha,bytes=len(b),verified=verified)
 def picture(self):
  tmp=self.stages(); out=self.out
  audio=read(out/'edit/audio.json'); need(digest(out/'tracks/mix.wav')==audio['tracks']['mix']['sha256'],'Mix changed')
  titles=read(out/'edit/overlay.json')['frames'];seq=tmp/'titles'
  for n,q in enumerate(titles):
   need(q['source']==self.indices[n] and q['sha256']==digest(seq/('%05d.png'%n)),'Overlay mismatch at '+str(n))
  w,h=self.ed['raster']
  # No interpolated frames. One opaque image plus one transparent title at the same output index.
  prep=f'scale={w}:{h}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=full,format=rgb24,setsar=1'
  yuv=f'scale={w}:{h}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709'
  graph=f'[0:v]format=rgb24,{prep},split=2[base][clean];[1:v]format=rgba,split=2[ink][alpha];[base][ink]overlay=format=rgb:alpha=straight:eof_action=endall,format=rgb24,{yuv}[full];[clean]{yuv}[plain];[alpha]format=argb[letters]'
  cmd=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-nostdin','-y','-filter_complex_threads','4','-f','image2pipe','-framerate','24','-vcodec','png','-i','pipe:0','-framerate','24','-i',str(seq/'%05d.png'),'-i',str(out/'tracks/mix.wav'),'-f','ffmetadata','-i',str(out/'edit/chapters.ffmeta'),'-filter_complex',graph]
  files=['brief-30s.mp4','brief-clean.mp4','titles-alpha.mov']
  for name,key in zip(files[:2],('full','plain')):
   cmd+=['-map','['+key+']','-map','2:a:0','-map_metadata:g','-1','-map_chapters','3','-metadata','title='+self.ed['title'],'-c:v','libx264','-preset','slow','-crf','15','-profile:v','high','-level:v','4.1','-threads:v','6','-g','48','-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-pix_fmt','yuv420p','-r','24','-fps_mode','cfr','-c:a','aac','-b:a','320k','-ac','2','-ar','48000','-metadata:s:a','language=eng','-movflags','+faststart',str(tmp/name)]
  cmd+=['-map','[letters]','-an','-map_metadata:g','-1','-map_chapters','-1','-c:v','qtrle','-pix_fmt','argb','-r','24','-fps_mode','cfr','-movflags','+faststart',str(tmp/files[2])]
  child=subprocess.Popen(cmd,stdin=subprocess.PIPE)
  saved=[]
  try:
   for i in range(720):
    b,details=self.source(i);saved.append(details);child.stdin.write(b)
    if (i+1)%96==0:print('picture',i+1,flush=True)
   child.stdin.close()
   need(child.wait()==0,'FFmpeg output failed')
  except BaseException:
   if child.poll()is None:child.kill()
   child.wait();raise
  for name in files:os.replace(tmp/name,out/name)
  sourceSummary=hashlib.sha256(''.join(v['sha256']for v in saved).encode()).hexdigest()
  write(out/'edit/plates.json',dict(verified=sum(x['verified']for x in saved),size=[3840,2160],shaSequence=sourceSummary,frames=saved))
  inputs={name:digest(self.a.project/name) for name in ['film/reading.json','film/graphics.json','film/type/SolSans-Bold.otf','film/type/SolSans-Regular.otf','data/state.json','tools/titles.py']}
  inputs.update({'conform/frames.csv':digest(self.a.conform/'frames.csv'),'sound/mix.json':digest(self.a.sound/'mix.json'),'sound/sound-cues.json':digest(self.a.sound/'sound-cues.json'),'edit.json':digest(self.a.edit)})
  for name in ['read-zh-Hans.srt','read-en.srt','sections.json','water-pair.json','identities.json','bus.json','lock.json','finale.json','last-permit.json','landings.json']:
   inputs['conform/'+name]=digest(self.a.conform/name)
  write(out/'build.json',dict(reel=self.archive,fps=24,frames=720,seconds=30,sourceSamplesPerFrame=2000,audioSamples=1440000,shaSequence=sourceSummary,inputs=inputs,files={n:{'sha256':digest(out/n),'bytes':(out/n).stat().st_size}for n in files},ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0]))
  print('output',files,flush=True)
def main():
 a=arguments(); cut=Cut(a);cut.export()
 if a.plan_only:return
 if not a.use_existing_audio and not a.alpha_only:cut.audio()
 if a.audio_only:return
 if not a.use_existing_alpha:cut.alpha()
 if a.alpha_only:return
 cut.picture()
if __name__=='__main__':main()
