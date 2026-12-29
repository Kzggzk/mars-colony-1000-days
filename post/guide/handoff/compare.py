"""Build a four-second, time-locked side-by-side proof from the decoded edit.
Usage: python3 -B compare.py OUTPUT_OF_RECONFORM EMPTY_DIRECTORY
Requires numpy and FFmpeg with libx264. Presentation copy only.
"""
from pathlib import Path
import argparse,csv,hashlib,json,subprocess,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal import need,digest
from timing import verify as timing
def cli(*argv):
    return subprocess.check_output(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-xerror',*map(str,argv)])
def bound(x):return round(float(x),6)
def build(edit,dest):
    proof=json.loads((edit/'proof.json').read_bytes())
    root=edit/'Mars-1000-Editorial'
    clean=root/'media/Colony-HD.mp4'
    cut=edit/'check.mov'
    mix=root/'media/mix.wav'
    need(proof['status']=='PASS' and proof['range']['start']==2252 and proof['range']['outExclusive']==2300,'P07 acceptance range')
    need(digest(cut)==proof['acceptanceMovie']['sha256'],'different check print')
    need(digest(clean)==proof['video']['sourceSHA256'],'different HD print')
    with (edit/'frames.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))[2228:2324]
    marks=[dict(frame=int(q['frame']),tc=q['tc'],sol=int(q['sol']),shot=q['shot'],target=q['id'],
                energy=float(q['energy_kWh']),people=int(q['people'])) for q in rows]
    need([q['frame'] for q in marks]==list(range(2228,2324)),'film clock')
    dest.mkdir(exist_ok=False,parents=True)
    out=dest/'compare.mp4'
    filters='trim=start_frame=44:end_frame=140,setpts=PTS-STARTPTS,scale=960:540:flags=lanczos,setsar=1'
    cli('-threads',4,'-ss',91,'-i',clean,'-threads',4,'-ss',91,'-i',cut,'-i',mix,'-filter_complex_threads',4,
        '-filter_complex',f'[0:v]{filters}[l];[1:v]{filters}[r];[l][r]hstack=inputs=2[v];[2:a:0]atrim=start_sample=4456000:end_sample=4648000,asetpts=PTS-STARTPTS[a]',
        '-map','[v]','-map','[a]','-map_metadata',-1,'-map_chapters',-1,'-r:v',24,'-fps_mode','cfr','-pix_fmt','yuv420p',
        '-threads:v',4,'-vcodec','libx264','-preset','slow','-crf',13,'-g',12,'-keyint_min',6,'-sc_threshold',0,'-video_track_timescale',48000,
        '-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-ar',48000,'-b:a','256k','-movflags','+faststart',out)
    tracks=timing(out)
    # Compare each half with single, independently decoded reference frames.
    def luma(name,w,opts):
        raw=cli('-threads',4,*opts[:2],'-i',name,*opts[2:],'-an','-fps_mode','passthrough','-pix_fmt','yuv420p','-f','rawvideo','-')
        return np.frombuffer(raw,'u1').reshape(96,810,w)[:,:540,:]
    pair=luma(out,1920,[])
    reference=[]
    for i,m in enumerate((clean,cut)):
        one=luma(m,960,['-ss',90,'-vf','trim=start_frame=68:end_frame=164,scale=960:540:flags=lanczos'])
        errors=[]
        for p,q in zip(one,pair[:,:,960*i:960*(i+1)]):
            errors.append(float(np.mean((p.astype('f4')-q)**2)))
        psnr=10*np.log10(255**2/np.maximum(errors,1.e-9))
        need(min(psnr)>33,'low luma match '+str(min(psnr)))
        reference.append(dict(side=['original','replacement'][i],minPSNR=bound(min(psnr)),meanPSNR=bound(np.mean(psnr)),pictures=len(psnr)))
    diff=np.mean(np.abs(pair[:,:,:960].astype('i2')-pair[:,:,960:].astype('i2')),axis=(1,2))
    same=np.r_[diff[:24],diff[-24:]]
    need(max(same)<3 and min(diff[24:72])>max(same)+4,'wrong insert boundary')
    def audio(f,*args):
        raw=cli('-i',f,'-vn',*args,'-ar',48000,'-ac',2,'-f','f32le','-')
        return np.frombuffer(raw,'<f4').reshape(-1,2)
    ref=audio(mix,'-af','atrim=start_sample=4456000:end_sample=4648000')
    signal=audio(out)
    need(192000<=len(signal)<193024 and len(ref)==192000,'wrong AAC duration')
    def correlation(a,b):
        v=a.astype('f8');w=b.astype('f8')
        c=np.fft.irfft(np.fft.rfft(v,524288)*np.conj(np.fft.rfft(w,524288)))
        j=int(np.argmax(c))
        return [j if j<=262144 else j-524288,bound(c[j]/np.sqrt(np.dot(v,v)*np.dot(w,w)))]
    cc=[correlation(ref[:,i],signal[:192000,i])for i in (0,1)]
    need(all(j==0 and val>.98 for j,val in cc),'AAC comparison '+str(cc))
    rec=dict(status='PASS',sha256=digest(out),timing=tracks,sourceFrames=[2228,2324],changedFrames=[2252,2300],
        compare=reference,meanLumaAbsoluteDifference=dict(maxHandles=bound(max(same)),minInsert=bound(min(diff[24:72]))),
        audio=dict(source=digest(mix),sampleInterval=[4456000,4648000],aacDecodedFrames=len(signal),lagAndCorrelation=cc),
        frames=marks)
    (dest/'compare.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in rec.items()if k!='frames'}))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('edit',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();build(a.edit,a.out)
