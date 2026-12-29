#!/usr/bin/env python3
"""Native 4K pickup. Read only the original stage and a saved camera, no media input."""
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
MOV='Pickup-4K.mov'
TEMP='Pickup-4K.partial.mov'
WIDTH,HEIGHT=3840,2160
SCALE='scale=3840:2160:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709'
TAGS='setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709'
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(4194304),b''): h.update(block)
    return h.hexdigest()
def load(p): return json.loads(p.read_bytes())
def write(p,d):
    tmp=p.with_name(p.name+'.partial')
    tmp.unlink(missing_ok=True)
    with tmp.open('x',encoding='utf-8') as f:
        json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')
    tmp.replace(p)
def version(exe):
    return subprocess.check_output([exe,'-version'],text=True).splitlines()[0].split(' Copyright')[0]
def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parents[2])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--camera',type=Path,required=True)
    p.add_argument('--profile',choices=['prores','prores-sw'],default='prores' if sys.platform=='darwin' else 'prores-sw')
    p.add_argument('--chrome',default=os.environ.get('CHROME'))
    p.add_argument('--node',default='node')
    p.add_argument('--ffmpeg',default='ffmpeg')
    p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    p.add_argument('--check',action='store_true',help='Audit the entire sequence and decode the MOV. No repair.')
    p.add_argument('--stop-after',type=int,default=0,metavar='N',help='Exercise a recoverable interruption after N new frames.')
    o=p.parse_args()
    need(0<=o.stop_after<=144 and not(o.stop_after and o.check),'Invalid stop point')
    for name in ['root','out','camera']:setattr(o,name,getattr(o,name).resolve())
    for name in ['node','ffmpeg','probe']:
        exe=shutil.which(getattr(o,name));need(exe,'Missing executable. Set --'+name)
        setattr(o,name,str(Path(exe).resolve()))
    if o.chrome:
        chrome=Path(o.chrome).resolve();need(chrome.is_file(),'Missing browser');o.chrome=str(chrome)
    need((o.root/'film/track.js').is_file(),'Set --root to the extracted project')
    need(o.camera.is_file()and not o.camera.is_relative_to(o.out),'Keep camera input outside the output directory')
    need(o.root!=o.out and not o.root.is_relative_to(o.out),'Use a separate output directory')
    return o
def stage(o):
    env=dict(os.environ)
    if o.chrome:env['CHROME']=o.chrome
    if not o.check:
        o.out.mkdir(parents=True,exist_ok=True)
        for k in ['TEMP','TMP','TMPDIR']:env[k]=str(o.out)
    for p in ['session.json','camera.json','plates','records','frames.json',MOV,'receipt.json']:
        need(not (o.out/p).is_symlink(),'Redirected output '+p)
    command=[o.node,str(HERE/'render.mjs'),'--root',str(o.root),'--camera',str(o.camera),'--out',str(o.out)]
    if o.check:command+=['--check']
    if o.stop_after:command+=['--stop-after',str(o.stop_after)]
    rc=subprocess.call(command,env=env)
    if rc==3:raise SystemExit(3)
    need(rc==0,'Native plates did not pass')
    frames=load(o.out/'frames.json')
    need(frames['cameraSHA256']==sha(o.camera)and frames['count']==frames['last']-frames['start']+1,'Wrong render time base')
    return frames
def ff(o,args):
    return subprocess.check_output([o.ffmpeg,'-nostdin','-hide_banner','-v','error','-xerror',*map(str,args)],cwd=o.out)
def ffprobe(o,name):
    return json.loads(subprocess.check_output([o.probe,'-v','error','-show_streams','-show_packets',
        '-show_data_hash','sha256','-of','json',name],cwd=o.out))
def codec_plan(o,m):
    # Match tools/finish.py clean RGB -> legal levels exactly, including the
    # single conversion from full-range cinema RGB into the display matrix.
    hw=o.profile=='prores'
    pixel='p210le' if hw else 'yuv422p10le'
    base=f"[0:v]trim=end_frame={m['count']},setpts=PTS-STARTPTS,format=rgb24[base];[base]"
    graph=base+SCALE+',format='+pixel+','+TAGS+'[out]'
    args=['-n','-filter_complex_threads','2','-threads','2','-framerate','24','-start_number',str(m['start']),
        '-i','plates/%05d.png','-filter_complex',graph,'-map','[out]','-map_metadata:g','-1','-map_chapters','-1',
        '-an','-c:v','prores_videotoolbox' if hw else 'prores_ks','-profile:v','3','-tag:v','apch',
        '-bsf:v','prores_metadata=color_primaries=bt709:color_trc=bt709:colorspace=bt709']
    if not hw:args+=['-vendor','apl0','-threads:v','2']
    args+=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
        '-r','24','-fps_mode','cfr','-timecode',m['firstTC'],'-movie_timescale','48000','-video_track_timescale','48000',
        '-movflags','+faststart+write_colr',TEMP]
    return args
def packets(o,m,name):
    data=ffprobe(o,name)
    vids=[s for s in data['streams']if s.get('codec_type')=='video']
    tc=[s for s in data['streams']if s.get('codec_tag_string')=='tmcd']
    need(len(data['streams'])==2 and len(vids)==len(tc)==1,'Require one video, one tmcd, no audio')
    v=vids[0];n=m['count']
    tags=dict(codec_name='prores',profile='HQ',codec_tag_string='apch',width=WIDTH,height=HEIGHT,pix_fmt='yuv422p10le',
        color_range='tv',color_space='bt709',color_transfer='bt709',color_primaries='bt709',
        r_frame_rate='24/1',avg_frame_rate='24/1',time_base='1/48000',start_pts=0,duration_ts=n*2000,nb_frames=str(n))
    for k,value in tags.items():need(v.get(k)==value,f'Wrong {k}: {v.get(k)}')
    stamp=m['firstTC']
    for s in (v,tc[0]):need(s.get('tags',{}).get('timecode')==stamp,'Wrong timecode tag')
    raw=ff(o,['-i',name,'-map','0:d:0','-c','copy','-f','data','-'])
    need(len(raw)==4 and int.from_bytes(raw,'big')==m['start'],'Wrong tmcd binary value')
    rows=[]
    for p in data['packets']:
        if p['stream_index']!=v['index']: continue
        j=len(rows)
        need((p['pts'],p['dts'],p['duration'])==(2000*j,2000*j,2000) and 'K' in p['flags'],'Wrong video packet stamp')
        digest=p.get('data_hash','').lower()
        need(re.fullmatch('sha256:[a-f0-9]{64}',digest),'Missing packet fingerprint')
        rows.append(dict(f=m['start']+j,pts=p['pts'],ticks=p['duration'],bytes=int(p['size']),sha256=digest[7:]))
    need(len(rows)==n,'Missing or extra picture packet')
    with (o.out/name).open('rb')as f:
        need(b'colrnclc'+bytes([0,1,0,1,0,1]) in f.read(2**20),'Missing 1-1-1 colour atom')
    return dict(stream=tags,tmcd=stamp,tmcdBinary=raw.hex(),audioTracks=0,colourAtom='nclc 1-1-1',packets=rows)
def quality(o,m,name):
    # Decode the complete MOV, compare each picture against its own native
    # plate in a matched ten-bit reference space, never against an upscaled proxy.
    graph=('[0:v]format=rgb24,'+SCALE+',format=yuv422p10le,'+TAGS+
           '[ref];[1:v][ref]psnr=stats_file=-:shortest=1:repeatlast=0[diff]')
    text=ff(o,['-filter_complex_threads','2','-threads','2','-framerate','24','-start_number',m['start'],
        '-i','plates/%05d.png','-threads','2','-i',name,'-filter_complex',graph,'-map','[diff]','-an','-f','null','-']).decode('ascii')
    measured=[]
    for line in text.splitlines():
        if not line.startswith('n:'):continue
        d=dict(z.split(':',1)for z in line.split())
        j=len(measured)
        need(int(d['n'])==j+1,'Out-of-order PSNR')
        def score(k):return min(120.0,float(d[k]))
        measured.append(dict(f=j+m['start'],y=score('psnr_y'),u=score('psnr_u'),v=score('psnr_v'),avg=score('psnr_avg')))
    need(len(measured)==m['count'],'Full decode did not return every frame')
    minimum=min(q['y']for q in measured)
    need(minimum>35,'Insufficient luma agreement; wrong frame or encode')
    return dict(reference='native RGB to Rec.709 limited 10-bit 4:2:2',unit='dB',minY=minimum,
                meanY=round(sum(x['y']for x in measured)/len(measured),4),perFrame=measured)
def finish(o,m):
    stamp=o.out/'receipt.json';movie=o.out/MOV;part=o.out/TEMP
    plan=codec_plan(o,m)
    prior=None
    if stamp.exists():
        try: prior=load(stamp)
        except ValueError:
            if o.check:raise
    if prior:
        need(prior.get('profile')==o.profile,'Encoder profile changed. Use a new directory.')
    match=bool(prior and prior.get('framesSHA256')==sha(o.out/'frames.json') and movie.is_file() and sha(movie)==prior.get('sha256'))
    if o.check:need(match,'Missing or mismatched MOV receipt')
    if not match:
        print('Encoding',MOV,flush=True)
        part.unlink(missing_ok=True)
        ff(o,plan)
    name=MOV if match else TEMP
    details=packets(o,m,name)
    print('Checking decoded pictures',flush=True)
    checks=quality(o,m,name)
    result=dict(schema='sol1000.native.prores.1',status='PASS',name=MOV,profile=o.profile,source='plates/%05d.png',
        width=WIDTH,height=HEIGHT,start=m['start'],last=m['last'],fps=24,count=m['count'],tc=m['firstTC'],lastTC=m['lastTC'],
        range=m['range'],cameraSHA256=m['cameraSHA256'],framesSHA256=sha(o.out/'frames.json'),sequenceSHA256=m['sequenceSHA256'],
        bytes=(o.out/name).stat().st_size,sha256=sha(o.out/name),driverSHA256=sha(Path(__file__)),
        encoder=version(o.ffmpeg),probe=version(o.probe),encode=plan,quality=checks,**details)
    if o.check:
        need(prior==result,'Changed source, packet list, toolchain or decoded result')
    else:
        if not match: part.replace(movie)
        write(stamp,result)
    print(json.dumps(dict(status='PASS',video=MOV,sha256=result['sha256'],count=m['count'],tmcd=m['firstTC'],minimumLumaPSNR=checks['minY'])))
def main():
    o=parse()
    finish(o,stage(o))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError)as e:
        print('FAILED',str(e),file=sys.stderr)
        sys.exit(2)
