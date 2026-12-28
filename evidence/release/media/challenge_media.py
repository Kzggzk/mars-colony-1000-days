#!/usr/bin/env python3
"""Real negative controls. Only writes in a private directory under --out's parent.
Uses archived preview camera exposures f24..71 and their supplied master PCM.
"""
import json, sys, subprocess, tempfile
from pathlib import Path
import numpy as np
import audit_media as qa

# Keep these controls fixed. A rejection is valid only for its own expected signal.
CASE={
 'clean':('PASS',None),
 'lossy_clean':('PASS',None),
 'black':('BLACK_FRAME',44),
 'repeat':('DUPLICATE_FRAME',44),
 'freeze':('FREEZE',44),
 'swap':('SWAPPED_PAIR',44),
 'flash':('FLASH',44),
 'patch':('LOCAL_FLASH',44),
 'hue':('YUV_DRIFT',44),
 'matrix':('COLOR_MATRIX',24),
 'pts':('FRAME_PTS',44),
 'loss':('POOLED_QUALITY',None),
 'silence':('AUDIO_DROPOUT',44),
 'lag':('AUDIO_SHIFT',None),
 'right_lag':('AUDIO_SHIFT',None),
 'swap_lr':('STEREO_FIELD',None),
 'missing_frame':('frame count 47 vs 48',None)
}
def inject(tmp,a,case,raw,master):
    x=raw.copy()
    y=x[:,:a.w*a.h].reshape(a.n,a.h,a.w)
    uv=x[:,a.w*a.h:].reshape(a.n,2,a.h//2,a.w//2)
    sound=master.copy()
    i=20
    if case=='black': y[i]=16; uv[i]=128
    if case=='repeat': x[i]=x[i-1]
    if case=='freeze': x[i:i+6]=x[i-1]
    if case=='swap': x[[i,i+1]]=x[[i+1,i]]
    if case=='flash': y[i]=np.clip(y[i].astype(int)+64,16,235)
    if case=='patch': y[i,240:480,80:480]=235
    if case=='hue': uv[i:i+3,0]=np.clip(uv[i:i+3,0].astype(int)+42,16,240)
    if case=='silence': sound[i*qa.SPF:i*qa.SPF+960]=0
    if case=='lag': sound[qa.SPF:]=master[:-qa.SPF]; sound[:qa.SPF]=0
    if case=='right_lag': sound[96:,1]=master[:-96,1]; sound[:96,1]=0
    if case=='swap_lr': sound=master[:,::-1]
    if case=='missing_frame': x=np.delete(x,i,axis=0)
    audio=tmp/'reference.f32'
    audio.write_bytes(sound.astype('<f4').tobytes())
    target=tmp/(case+'.mov')
    vf='setsar=1'
    mutate=['-bsf:v',r'setts=ts=TS+if(eq(N\,20)\,1000\,0)'] if case=='pts' else []
    cmd=[qa.FF,'-nostdin','-loglevel','error','-xerror','-f','rawvideo','-pixel_format','yuv420p','-video_size',f'{a.w}x{a.h}','-framerate','24','-i','pipe:0',
         '-f','f32le','-ac','2','-ar','48000','-i',str(audio),'-map','0:v:0','-map','1:a:0','-vf',vf,'-c:v','libx264','-threads','3','-preset','ultrafast',
         '-qp','51' if case=='loss' else '16' if case=='lossy_clean' else '0','-colorspace','smpte170m' if case=='matrix' else 'bt709','-video_track_timescale','48000','-movie_timescale','48000','-enc_time_base:v','1/48000',
         '-fps_mode','passthrough',*mutate,*(['-c:a','aac','-b:a','256k'] if case=='lossy_clean' else ['-c:a','pcm_s24le']),str(target)]
    subprocess.run(cmd,check=True,input=x.tobytes())
    return target
def challenge(a):
    a.first,a.last=24,71
    if a.manifest is None: a.manifest=a.source/'previz.json'
    info,ref,master,clock=qa.base(a)
    qa.check((a.w,a.h)==(1280,720),'controls require the 720p release preview camera')
    pixels,_=qa.ff([*a.ref,'-vf',a.norm,'-frames:v',a.n,'-f','rawvideo','-'])
    raw=np.frombuffer(pixels,np.uint8).reshape(a.n,a.w*a.h*3//2)
    results=[]
    with tempfile.TemporaryDirectory(prefix='controls-',dir=a.out.parent) as d:
        for case,(code,expected) in CASE.items():
            path=inject(Path(d),a,case,raw,master)
            try:
                result=qa.analyse(a,ref,master,clock,path,False)
                matched=[r for r in result['issues'] if r['code']==code and (expected is None or r['frame']==expected)]
                proof=matched[0] if matched else None
                if case=='swap' and proof: proof=proof if result['counts'].get('ORDER_MISMATCH')==result['counts'].get('NATIVE_ORDER')==2 else None
                if case=='lag' and proof: proof=proof if proof['detail']['lag_samples']==2000 else None
                if case=='right_lag' and proof: proof=proof if proof['detail']['channel']==1 and proof['detail']['lag_samples']==96 else None
                ok=result['status']=='PASS' if code=='PASS' else result['status']=='FAIL' and proof is not None
                if case=='lossy_clean':
                    proof=dict(padding_samples=result['audio']['tail_padding'],movie=result['iso_tracks'])
                    ok=ok and result['audio']['tail_padding']==(-a.n*qa.SPF)%1024
                signal=dict(status=result['status'],flags=result['counts'],proof=proof)
            except ValueError as ex:
                ok=case=='missing_frame' and str(ex)==code
                signal=dict(status='FAIL',reason=str(ex))
            print(case,ok,signal.get('flags',signal.get('reason')),flush=True)
            results.append(dict(case=case,expected=code,frame=expected,as_expected=ok,encoded_sha256=qa.sha(path),**signal))
            path.unlink()
    return dict(status='PASS' if all(r['as_expected'] for r in results) else 'FAIL',
                script=qa.sha(__file__),checker=qa.sha(qa.__file__),source=info,format='720p24 MOV H264 PCM24, AAC for lossy_clean',controls=results)
if __name__=='__main__':
    opt=qa.options();opt.description=__doc__; a=opt.parse_args()
    qa.check(a.out.suffix=='.json' and not a.out.exists(),'choose a new --out JSON path')
    out=challenge(a)
    with a.out.open('x',encoding='utf-8') as f: f.write(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    sys.exit(0 if out['status']=='PASS' else 1)
