#!/usr/bin/env python3
"""Integer null, waveform and EBU R128 checks. Python 3.9+, NumPy, FFmpeg.

python3 tools/soundcheck.py .cache/sound --frames 3456
python3 tools/soundcheck.py file.mp4 --frames 3456 [--auditions .cache/listen]
"""
import argparse, concurrent.futures, hashlib, json, re, subprocess as sp, wave
from pathlib import Path
import numpy as np

def need(test,where):
    if not test:
        raise ValueError(where)
def digest(f):
    h=hashlib.sha256()
    with f.open('rb') as src:
        for b in iter(lambda:src.read(4194304),b''):
            h.update(b)
    return h.hexdigest()
def unpack(file,frames):
    with wave.open(str(file),'rb') as w:
        n=w.getnframes()
        need(w.getparams()[:5]==(2,3,48000,frames*2000,'NONE'),file.name)
        b=w.readframes(n)
    need(len(b)==6*n,file.name+' truncated')
    u=np.frombuffer(b,np.uint8).reshape(-1,3)
    # Extend signed LE24 to LE32. No floating-point or time shifts in null test.
    v=np.zeros((len(u),4),'u1')
    v[:,1:]=u
    return (v.view('<i4')>>8).reshape(-1,2)
mono='pan=mono|c0=0.5*c0+0.5*c1'
profiles={
  'stereo':'anull',
  'arithmeticMono':mono,
  'equalPower':'pan=mono|c0=0.7071067812*c0+0.7071067812*c1',
  'smallSpeaker':mono+',highpass=f=180:p=2,lowpass=f=7700:p=2',
  'crossfeed':'pan=stereo|c0=0.88*c0+0.12*c1|c1=0.88*c1+0.12*c0',
}
def ff(path):
    return ['ffmpeg','-hide_banner','-nostdin','-nostats','-i',str(path),'-map','0:a:0','-vn','-sn','-dn']
def read_meter(path,key,preview=None):
    pre='aformat=sample_fmts=dbl,'+profiles[key]
    cmd=ff(path)+['-af',pre+',loudnorm=I=-18:TP=-1.0:LRA=11:print_format=json','-f','null','-']
    txt=sp.check_output(cmd,stderr=sp.STDOUT,text=True)
    s=json.loads(re.search(r'\{\s*"input_i"[^}]+}',txt).group())
    if preview:
        preview.mkdir(parents=True,exist_ok=True)
        sp.run(ff(path)+['-v','error','-y','-af',pre,'-ar','48000','-c:a','pcm_s24le',str(preview/(key+'.wav'))],check=True)
    return {k:float(s[y]) for k,y in zip(['LUFS','truePeak_dBTP','range_LU','threshold_LUFS'],['input_i','input_tp','input_lra','input_thresh'])}
def db(x):
    return round(20*np.log10(max(float(x),1e-12)),5)
def waveforms(buf):
    def corr(x):
        x=x-x.mean(axis=0)
        a,b=x.T
        return np.sum(a*b)/max(1e-11,np.sqrt(np.sum(a*a)*np.sum(b*b)))
    c=[]
    for i in range(0,len(buf)-19199,4800):
        view=buf[i:i+19200]
        if np.mean(view*view)>1e-6:c.append([i,float(corr(view))])
    need(len(c)>0,'silent input')
    p=np.array([x[1] for x in c])
    low=min(c,key=lambda x:x[1])
    return dict(samples=len(buf),channels=2,dc=[round(float(x),7) for x in buf.mean(0)],
        samplePeak_dBFS=db(np.max(np.abs(buf))),rms_dBFS=db(np.sqrt(np.mean(buf*buf))),
        correlation=round(float(corr(buf)),5),windowMs=400,stepMs=100,rmsGate_dBFS=-60,
        minCorrAt_s=low[0]/48000,windowCorrelation=[round(float(q),5) for q in np.percentile(p,[0,1,5,50,95,100])],
        percentiles=[0,1,5,50,95,100],belowMinusHalf=int((p<-.5).sum()),windows=len(c),
        equalPower_dBFS=db(np.max(np.abs(buf.sum(axis=1)/np.sqrt(2)))))
def run(source,frames,output=None):
    path=source
    out={'frames':frames,'rate':48000,'expectedSamples':frames*2000,'ffmpeg':sp.check_output(['ffmpeg','-version'],text=True).splitlines()[0].split(' Copyright')[0]}
    if source.is_dir():
        path=source/'mix.wav'
        m=json.loads((source/'mix.json').read_text())
        need((m['frame_count'],m['bits'],m['sample_rate'],m['samples'])==(frames,24,48000,frames*2000),'wrong manifest')
        x=unpack(path,frames)
        residual=x.copy()
        stems={}
        for label in ['mix','dialogue','foley','ambience','score']:
            f=source/(label+'.wav')
            h=digest(f)
            need(m['tracks'][label]['sha256']==h,'digest '+label)
            if label!='mix':
                stem=unpack(f,frames)
                need(np.any(stem) and np.abs(stem).max()<8388607,label+' empty or clipped')
                residual-=stem
            stems[label]=h
        out['nullPeakLSB']=int(np.abs(residual).max())
        need(out['nullPeakLSB']==0,'24-bit stems do not sum to mix')
        out.update(pcm24Sha256=stems)
        buf=x.astype('f8')/8388608.
    else:
        out['sha256']=digest(path)
        raw=sp.check_output(ff(path)+['-v','error','-ar','48000','-ac','2','-f','f32le','-'])
        buf=np.frombuffer(raw,'<f4').reshape(-1,2).astype('f8')
        out['decodedSamples']=len(buf)
        out['tailAfterEditSamples']=len(buf)-frames*2000
        # One padded terminal AAC packet is allowed in the decode, never missing programme.
        need(0<=out['tailAfterEditSamples']<1024,'wrong decoded length')
        buf=buf[:frames*2000]
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs={k:pool.submit(read_meter,path,k,output) for k in profiles}
        out['waveform']=waveforms(buf)
        out['meters']={k:t.result() for k,t in jobs.items()}
    out['auditionFilters']=profiles
    out['scope']='Digital playback simulations, no physical loudspeaker or headphone measurement.'
    need(out['waveform']['belowMinusHalf']==0,'destructive phase window')
    need(max(q['truePeak_dBTP'] for q in out['meters'].values())<0,'inter-sample clipping')
    need(-24<=out['meters']['stereo']['LUFS']<=-14,'programme loudness')
    return dict(result='PASS',**out)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--frames',type=int,required=True)
    p.add_argument('--auditions',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.source,args.frames,args.auditions),indent=2,allow_nan=False))
