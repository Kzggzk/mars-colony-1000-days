#!/usr/bin/env python3
"""Offline 24 fps picture replacement. Reads only a sealed handoff or a supplied take."""
from __future__ import annotations
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,copy,csv,hashlib,json,os,re,shutil,subprocess,wave,zipfile
# python -I omits the sibling directory. Load only our local helper.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import check,sha,dump,load,ready,cmd_env
from seal import baseline
FPS=24
N=3456
RATE=48000
BLOCK=2000
ORIGINAL='media/Colony-HD.mp4'
TITLE='media/Titles-HD.mov'
SOUND=['mix','dialogue','foley','ambience','score']
EDITS={'Mars-Edit':SOUND[1:],'Mars-Mix':SOUND[:1]}
PICTURE='colorspace=all=bt709:range=tv:format=yuv420p,scale=1920:1080:flags=lanczos,setsar=1'
ENCODE=['-c:v','libx264','-preset','fast','-qp','0','-threads:v','6','-pix_fmt','yuv420p','-fps_mode','passthrough','-video_track_timescale','48000','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709']
def tc(f):
 return '%02d:%02d:%02d:%02d'%(f//86400,(f//1440)%60,(f//24)%60,f%24)
def sha_values(vals):
 return hashlib.sha256(''.join(f'{i} {s}\n'for i,s in enumerate(vals)).encode()).hexdigest()
def table(p):
 with p.open('r',encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def target(q):
 return q['media_references'][q['active_media_reference_key']]
def frame(y):
 check(y['rate']==24 and int(y['value'])==y['value'],'non-integral 24p edit')
 return int(y['value'])
def limits(z):
 a=frame(z['start_time']);return a,a+frame(z['duration'])
def set_span(z,a,b):
 z['start_time']['value']=float(a);z['duration']['value']=float(b-a)
def count(folder):
 return sum(x.stat().st_size for x in folder.rglob('*')if x.is_file())
def cp(cmd,base):
 x=subprocess.run([str(s)for s in cmd],cwd=base,capture_output=True,env=cmd_env(base))
 check(x.returncode==0,x.stderr.decode(errors='replace')[-900:])
 return x.stdout
def movie(args,out):
 return cp(['ffmpeg','-nostdin','-v','error','-xerror','-filter_threads','4','-filter_complex_threads','4',*args],out)
def inspect_media(p,code,audio):
 r=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-i',str(p)],capture_output=True,text=True).stderr
 check(len(re.findall(r'Stream #\d+:\d+[^\n]*: Audio:',r))==audio,'unexpected audio stream count')
 check(re.search(r'timecode\s*:\s*'+re.escape(code),r) and 'tmcd /'in r and '1920x1080'in r and '24 fps'in r,'wrong timecode or format')
 if audio:
  streams=[line for line in r.splitlines() if line.strip().startswith('Stream #') and ': Audio:'in line]
  check(all('pcm_s24le' in line and '48000 Hz' in line and 'stereo' in line for line in streams),'unexpected reference audio encoding')
  check([i for i,line in enumerate(streams)if '(default)'in line]==[0],'more than one default soundtrack')
def resources(archive,out):
 verify=load(out/'inputs.json')
 archiveRows=baseline(archive)
 required=('red-day-source.zip','red-day-offline-deps.zip','red-day-editorial.zip','red-day-tracks.zip','赤昼-离线演示器.html')
 check(len(archiveRows)==599 and sha(archive/'SHA256SUMS')==verify['table'] and
       verify['files']=={k:archiveRows[k] for k in required} and
       all(sha(archive/k)==archiveRows[k] for k in required),'archive changed')
 root=out/'Mars-1000-Editorial'
 with zipfile.ZipFile(archive/'red-day-editorial.zip')as z:
  rows=z.read('Mars-1000-Editorial/SHA256SUMS').decode('utf8').splitlines()
  master={row.partition('  ')[2]:row.partition('  ')[0]for row in rows}
 requiredMedia=['Mars-Edit.otio','Mars-Mix.otio','edit/shot-map.csv','edit/timeline.json',ORIGINAL,TITLE]+['media/'+k+'.wav' for k in SOUND]
 check(all(sha(root/k)==master[k] for k in requiredMedia),'editorial inputs changed')
 with zipfile.ZipFile(archive/'red-day-tracks.zip')as tracks:
  check(tracks.read('frames.csv')==(out/'frames.csv').read_bytes(),'source clock changed')
  for name in SOUND:
   check(hashlib.sha256(tracks.read(name+'.wav')).hexdigest()==master['media/'+name+'.wav'],'source PCM differs')
 return root
def track_data(out):
 cam=load(out/'capture/take.camera.json')
 rows=table(out/'frames.csv')
 check(len(rows)==N and all(int(r['frame'])==i and r['tc']==tc(i)for i,r in enumerate(rows)),'archive frame table')
 a=cam['start'];b=cam['last']+1
 check(isinstance(a,int) and isinstance(b,int)and 0<=a<b<=N and b-a<=144,'outside film or track')
 check(cam['schema']=='sol1000.camera.1' and cam['fps']==FPS and cam['tc']==tc(a) and cam['seed']==240919 and cam['sol']==int(rows[a]['sol']),'take clock')
 check(cam['style']in ('orbit','lock','cabin'),'choose an alternative view')
 cap=out/'capture/take.json'
 if cap.is_file():
  live=load(cap)
  check(live['network']==[] and live['errors']==[] and live['entry']['preset']==cam['origin'],'unexpected network or camera change')
  check([ [i,r['tc'],int(r['sol']),r['shot'],r['id']] for i,r in enumerate(rows) if a-1<=i<=b ]==live['clock'],'browser versus tracks clock')
 return cam,rows,a,b
def remake(original,cut,insert,rows,a,b):
 ed=copy.deepcopy(original)
 main=ed['tracks']['children'][0];slices=[]
 for old in main['children']:
  u,v=limits(old['source_range']);bounds=sorted({u,v,*[f for f in (a,b)if u<f<v]})
  for lo,hi in zip(bounds,bounds[1:]):
   item=copy.deepcopy(old)
   if u!=lo or v!=hi:set_span(item['source_range'],lo,hi)
   meta=item['metadata']['mars'];meta['sol']=[int(rows[lo]['sol']),int(rows[hi-1]['sol'])]
   if a<=lo and hi<=b:
    item['name']='PICKUP • '+old['name'].split(' · ')[0]+' • '+cut['id']
    meta.update(reel='PICKUP',target=cut['id'],description='video only, original sound continues',style=cut['style'])
    ref=target(item);ref['target_url']=insert
    # This MOV has a real timecode track. Its first source frame is a,
    # while decoded packet index 0 is placed on program frame a.
    set_span(ref['available_range'],a,b)
   slices.append(item)
 main['children']=slices
 ed['name']=original['name']+' • PICKUP '+str(a)
 return ed
def validate_otio(root,insert,rows,a,b):
 cuts=table(root/'edit/shot-map.csv')
 check(len(cuts)==92 and int(cuts[0]['start'])==0 and int(cuts[-1]['end'])==N,'edit cuts')
 expected={int(o['start']) for o in cuts}|{N,a,b}
 paths=[];results={}
 for project,tracks in EDITS.items():
  src=load(root/(project+'.otio'));edited=load(root/(project+'-Pickup.otio'))
  check(frame(edited['global_start_time'])==0,'global time')
  ch=edited['tracks']['children'];orig=src['tracks']['children']
  check(len(ch)==2+len(tracks) and ch[1:]==orig[1:] and len(ch[1]['children'])==92,'changed titles or stems')
  check(len(orig[0]['children'])==92 and edited['tracks'].get('markers')==src['tracks'].get('markers'),'video or marker count')
  for i,item in enumerate(cuts):
   lo,hi=int(item['start']),int(item['end'])
   check((lo,hi)==(int(item['srcIn']),int(item['srcOut'])) and all(r['shot']==item['shot']for r in rows[lo:hi]),'shot list differs')
   for track,media in [(orig[0],ORIGINAL),(ch[1],TITLE)]:
    q=track['children'][i]
    check(limits(q['source_range'])==(lo,hi) and target(q)['target_url']==media and q['enabled'],'source or title route')
  pts=0;route=[];splices=[];boundaries={0}
  for q in ch[0]['children']:
   lo,hi=limits(q['source_range']);ref=target(q);offset,end=limits(ref['available_range']);url=ref['target_url']
   check(lo==pts and hi>lo and q['enabled'] and not q['effects'],'picture gap, speed or overlap')
   check(lo>=offset and hi<=end and q['metadata']['mars']['onlyVideo'],'out of media or duplicated sound')
   check((offset,end)==((a,b)if url==insert else(0,N)) and (root/url).is_file(),'timecode origin')
   if url==insert:splices.append(dict(shot=rows[lo]['shot'],record=[lo,hi],media=[lo-a,hi-a]))
   for f in range(lo,hi):route.append((url,f-offset))
   boundaries.add(hi);pts=hi
  check(pts==N and boundaries==expected,'incorrect edit boundary')
  check(route==[(insert,f-a)if a<=f<b else (ORIGINAL,f)for f in range(N)],'unrequested picture change')
  paths.append(route)
  for track,name in zip(ch[2:],tracks):
   check(track['kind']=='Audio' and len(track['children'])==1,'audio layout')
   q=track['children'][0];ref=target(q)
   check(q['enabled'] and not q['effects'] and limits(q['source_range'])==(0,N) and limits(ref['available_range'])==(0,N) and ref['target_url']=='media/'+name+'.wav','audio origin')
  results[project]=dict(V1clips=len(ch[0]['children']),originalCutsPreserved=92,V2clipsUnchanged=92,unchangedWAV=tracks,replacement=splices,sourceRate=24,durationFrames=pts)
 check(paths[0]==paths[1],'stems/mix video edit differs')
 return paths[0],results
def render(root,route,out):
 # Compact adjacent OTIO intervals before physically decoding. A new
 # decoder per range prevents buffering 144 seconds of uncompressed frames.
 spans=[]
 for f,(url,src)in enumerate(route):
  if spans and spans[-1][0]==url and spans[-1][2]==src:spans[-1][2]+=1
  else:spans.append([url,src,src+1])
 check(len(spans)<=3 and len(route)==N,'not a single continuous replacement')
 inputs=[];filters=[]
 for i,(url,a,b)in enumerate(spans):
  inputs+=['-threads','4','-i',root/url]
  filters.append(f'[{i}:v:0]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,setsar=1[v{i}]')
 filters.append(''.join(f'[v{i}]' for i in range(len(spans)))+f'concat=n={len(spans)}:v=1:a=0,settb=1/24,setpts=N[edited]')
 for name in SOUND:inputs+=['-i',root/'media'/(name+'.wav')]
 maps=['-map','[edited]'];flags=[]
 for i,name in enumerate(SOUND):
  maps+=['-map',f'{len(spans)+i}:a:0']
  flags+=['-metadata:s:a:'+str(i),'handler_name='+name,'-disposition:a:'+str(i),'default'if i==0 else'0']
 check(count(out)<950_000_000,'working directory unexpectedly large')
 fixed=ENCODE.copy();fixed[fixed.index('passthrough')]='cfr'
 movie([*inputs,'-filter_complex',';'.join(filters),*maps,'-map_metadata','-1','-map_chapters','-1','-r:v','24',*fixed,'-c:a','pcm_s24le',*flags,
     '-timecode',tc(0),'-fs','2820000000',out/'check.mov'],out)
 inspect_media(out/'check.mov',tc(0),len(SOUND))
 check(count(out)<4_000_000_000,'test over size budget')
def assemble(out):
 root=out/'Mars-1000-Editorial';cam,rows,a,b=track_data(out)
 insert='media/Pickup.mov'
 movie(['-i',out/'capture/take.mp4','-map','0:v:0','-an','-map_metadata','-1','-vf',PICTURE,*ENCODE,'-timecode',tc(a),root/insert],out)
 inspect_media(root/insert,tc(a),0)
 for name in EDITS:
  new=remake(load(root/(name+'.otio')),cam,insert,rows,a,b)
  dump(root/(name+'-Pickup.otio'),new)
 route,info=validate_otio(root,insert,rows,a,b)
 print('OTIO routes checked; rendering 144 s validation copy',flush=True)
 render(root,route,out)
 print('PASS • physical validation movie created',flush=True)
def raw_hashes(path,out,frames,channels=0,filter_v='format=yuv420p'):
 # Compare actual decoded timestamps as well as payload. No fps resampling
 # or retiming may occur in this readback.
 v=['-map','0:v:0','-an','-vf',filter_v,'-c:v','rawvideo','-pix_fmt','yuv420p','-fps_mode','passthrough','-enc_time_base:v','1:48000']
 a=['-map','0:a','-vn','-af','asetnsamples=n=2000:p=0','-c:a','pcm_s24le','-enc_time_base:a','1:48000']
 block=12000 if channels else 3110400
 rows=[[]for _ in range(channels or 1)]
 txt=movie(['-copyts','-threads','6','-i',path,*(a if channels else v),'-hash','sha256','-f','framehash','-'],out).decode()
 for i in range(len(rows)):check(f'#tb {i}: 1/48000'in txt,'inexact hash timebase')
 for line in txt.splitlines():
  if not line or line.startswith('#'):continue
  x,y,z,step,size,h=(s.strip()for s in line.split(','))
  row=rows[int(x)];i=len(row)
  check(int(y)==int(z)==i*BLOCK and int(step)==BLOCK and int(size)==block,
        'non-uniform timestamp or sample packet '+str((path.name,i,y,z,step,size)))
  row.append(h)
 check(all(len(r)==frames for r in rows),'incorrect decoded duration '+path.name)
 return rows if channels else rows[0]
def exact_packets(out,mov):
 # Check unfiltered demuxed timestamps too, before regrouping the PCM.
 text=movie(['-copyts','-i',mov,'-map','0:v:0','-map','0:a','-c','copy','-f','framecrc','-'],out).decode()
 acc=[0]*6;counts=[0]*6
 for n in range(6):check(f'#tb {n}: 1/48000'in text,'wrong MOV packet timescale')
 for line in text.splitlines():
  if not line or line.startswith('#'):continue
  track,dts,pts,dur,size=map(int,line.split(',')[:5])
  check(dts==pts==acc[track] and dur>0 and (size==6*dur if track else dur==BLOCK),'gap or drift in MOV at '+str((track,pts,dur)))
  counts[track]+=1;acc[track]+=dur
 check(acc==[N*BLOCK]*6 and counts[0]==N,'short/extra MOV packets')
 return dict(packetOrder=['picture',*SOUND],unfilteredCounts=counts,unfilteredEndExclusivePTS=acc,gapCount=0,overlapCount=0,timeBase='1/48000')
def compare_pcm(root,out,film,a,b):
 hashes=raw_hashes(film,out,N,len(SOUND));sums={}
 for name,found in zip(SOUND,hashes):
  path=root/'media'/(name+'.wav')
  with wave.open(str(path),'rb')as w:
   check(w.getnchannels()==2 and w.getsampwidth()==3 and w.getframerate()==RATE and w.getnframes()==N*BLOCK,'archive WAV contract')
   expected=[]
   for i in range(N):
    piece=w.readframes(BLOCK)
    check(len(piece)==BLOCK*6,'truncated audio')
    expected.append(hashlib.sha256(piece).hexdigest())
  missed=[i for i in range(N)if expected[i]!=found[i]]
  check(not missed,name+' PCM difference at '+str(missed[:4]))
  sums[name]=dict(wavSHA256=sha(path),sourceBlocksSHA256=sha_values(expected),movieBlocksSHA256=sha_values(found),wrongBlocks=len(missed),startPTS=0,endExclusivePTS=BLOCK*N,editBlocksSHA256=sha_values(found[a:b]))
 return sums
def evaluate(archive,out):
 root=resources(archive,out)
 cam,rows,a,b=track_data(out);take=out/'capture/take.mp4';filename='media/Pickup.mov';insert=root/filename
 route,timelines=validate_otio(root,filename,rows,a,b)
 for name,section in timelines.items():
  section['sourceSHA256']=sha(root/(name+'.otio'));section['reconformedSHA256']=sha(root/(name+'-Pickup.otio'))
 physical=out/'check.mov'
 inspect_media(insert,tc(a),0);inspect_media(physical,tc(0),5)
 packets=exact_packets(out,physical)
 orig=raw_hashes(root/ORIGINAL,out,N)
 print('PASS • read 3456 original pictures',flush=True)
 normal=raw_hashes(take,out,b-a,filter_v=PICTURE)
 placed=raw_hashes(insert,out,b-a)
 check(normal==placed,'normalized camera material differs from pickup')
 after=raw_hashes(physical,out,N)
 sequence={ORIGINAL:orig,filename:placed}
 expected=[sequence[medium][number]for medium,number in route]
 check(after==expected,'render does not follow OTIO at '+str([i for i in range(N) if after[i]!=expected[i]][:7]))
 wrong=[i for i in range(N) if not(a<=i<b) and orig[i]!=after[i]]
 changed=[i for i in range(a,b)if orig[i]!=after[i]]
 check(not wrong and changed,'no new camera or unwanted changes')
 outside=lambda h:sha_values(h[:a]+h[b:])
 print('PASS • exact replacement, retained',N-b+a,'original pictures',flush=True)
 sums=compare_pcm(root,out,physical,a,b)
 print('PASS • 5 x 3456 timestamped PCM blocks',flush=True)
 cut=[dict(f=i,tc=tc(i),sol=int(rows[i]['sol']),shot=rows[i]['shot'],source=route[i][0],decodedIndex=route[i][1],original=orig[i],actual=after[i])for i in sorted({i for i in (a-1,a,b-1,b)if 0<=i<N})]
 labels=load(out/'capture/take.json')if (out/'capture/take.json').is_file()else None
 if labels:labels.pop('clock',None)
 result=dict(status='PASS',source=load(out/'inputs.json'),networkUsed=False,ffmpeg=cp(['ffmpeg','-version'],out).decode().splitlines()[0].split(' Copyright')[0],
   camera=dict(track=cam,trackSHA256=sha(out/'capture/take.camera.json'),trackOriginTCFromJSON=True,webCodecs=labels,webExportSHA256=sha(take),browserFormat='1280x720 24p; browser audio intentionally omitted',replacementTMCD=tc(a),normalizedSHA256=sha(insert),normalizeFilter=PICTURE),
   range=dict(start=a,startTC=tc(a),last=b-1,outExclusive=b,outExclusiveTC=tc(b),firstAudioSample=a*BLOCK,endAudioSampleExclusive=b*BLOCK),
   timeline=timelines,unfilteredPackets=packets,video=dict(pictures=N,timeBase='1/48000',dtsEqualsPts=True,step=BLOCK,durationSeconds=144,width=1920,height=1080,pixelFormat='yuv420p',sourceSHA256=sha(root/ORIGINAL),titlesUnchangedSHA256=sha(root/TITLE),before=sha_values(orig),after=sha_values(after),otioPrediction=sha_values(expected),outsideCount=N-b+a,outsideChanged=len(wrong),outsideOriginal=outside(orig),outsideReturned=outside(after),newFrameCount=b-a,newFrameDeltaCount=len(changed),normalizedCameraPixels=sha_values(normal),insertPixels=sha_values(after[a:b]),mismatchCount=0,boundaryFrames=cut),
   sound=dict(rate=RATE,channels=2,bits=24,block=BLOCK,blocksPerTrack=N,samplesPerChannel=N*BLOCK,tracks=sums,clipAudioUsed=False,editMixModesMutuallyExclusive=True),
   acceptanceMovie=dict(name=physical.name,bytes=physical.stat().st_size,sha256=sha(physical),tmcd=tc(0),purpose='verification only, V1 rendered, V2 retained unflattened, five reference PCM tracks, mix default'),
   limits='HD proxy reconform. OTIO route read back from JSON; no DCC import or 4K relink. Source transfer is converted to Rec.709 for timeline comparison.',
   hashRecipe='SHA-256 of lines each containing decimal ordinal, ASCII space, SHA-256 of decoded packet and LF; all collections indexed locally from zero.')
 check(sha_values(expected)==sha_values(after),'OTIO discrepancy')
 existing=out/'proof.json'
 if existing.exists():check(load(existing)==result,'prior acceptance receipt differs')
 else:dump(existing,result)
 return result
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--archive',required=True,type=Path,help='Unpacked SOL 1000 archive (599 original entries plus optional kit)')
 parser.add_argument('--out',required=True,type=Path,help='New directory outside the archive')
 parser.add_argument('--start',type=int,default=2252)
 parser.add_argument('--id',default='P07')
 parser.add_argument('--view',default='inspection',choices=('whole','inspection','macro','section'))
 parser.add_argument('--style',default='orbit',choices=('orbit','lock'))
 parser.add_argument('--seconds',type=int,choices=(2,4,6),default=2)
 parser.add_argument('--camera',type=Path,help='Manually exported .camera.json')
 parser.add_argument('--take',type=Path,help='Matching browser MP4')
 parser.add_argument('--verify-only',action='store_true',help='Decode the existing local result without rendering')
 a=parser.parse_args()
 archive=a.archive.resolve();out=a.out.resolve()
 if a.verify_only:check((out/'proof.json').is_file(),'no prior proof to verify')
 check(not out.is_relative_to(archive)and not archive.is_relative_to(out),'separate input and output')
 check(bool(a.camera)==bool(a.take),'give both the camera JSON and the MP4')
 check(shutil.which('ffmpeg'),'FFmpeg required')
 if not a.verify_only:
  check(not out.exists(),'use a fresh output directory')
  settings=dict(frame=a.start,id=a.id,view=a.view,style=a.style,seconds=a.seconds)
  ready(archive,out,settings)
  run=out/'capture'
  if a.take:
   shutil.copyfile(a.camera,run/'take.camera.json');shutil.copyfile(a.take,run/'take.mp4')
  else:
   check(shutil.which('node'),'Node required for live capture')
   subprocess.run(['node',str(Path(__file__).with_name('capture.mjs').resolve())],cwd=run,env=cmd_env(out),check=True)
  assemble(out)
 result=evaluate(archive,out)
 print('PASS',result['range'],flush=True)
if __name__=='__main__':main()
