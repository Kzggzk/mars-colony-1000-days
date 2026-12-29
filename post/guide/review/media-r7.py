"""Supplementary direct decodes, offline. Syntax: python3 -B media-r7.py ROOT LOCAL POCKET [SOUND]."""
import pathlib,sys,json,re,subprocess,hashlib,os
for key in ['VECLIB_MAXIMUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS']:os.environ[key]='1'
import numpy as np
if not __debug__:raise RuntimeError('Do not run with -O')
root,local,pocket=map(pathlib.Path,sys.argv[1:4])
sound=pathlib.Path(sys.argv[4]) if len(sys.argv)>4 else root/'.cache/sound'
def digest(p):
    with p.open('rb') as stream:
        h=hashlib.sha256()
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
        return h.hexdigest()
def page(p):
    info=json.loads(re.search(r'const M=(.*);',p.read_text('utf8'))[1])['links']
    return [p.parent/info[k] for k in ['wide','short']]
def data(p):return json.loads(p.read_text('utf8'))
def ff(p,cmd):
    return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-threads','2','-filter_threads','1','-i',str(p),*cmd,'pipe:1'])
def audio(p):return np.frombuffer(ff(p,['-map','0:a:0','-vn','-ac','1','-ar','48000','-f','f32le']),'<f4')
def pixels(p):
    raw=ff(p,['-map','0:v:0','-an','-vf','scale=96:54:flags=area,format=gray','-vsync','0','-f','rawvideo'])
    return np.frombuffer(raw,np.uint8).reshape(-1,54,96)
def cc(x,y):
    def dot(u,v):return np.sum(np.multiply(u,v,dtype=np.float64))
    assert np.isfinite(x).all() and np.isfinite(y).all()
    den=np.sqrt(dot(x,x)*dot(y,y));assert den>0
    return float(dot(x,y)/den)
def stat(p,q):
    err=np.abs(p.astype(np.int16)-q).mean(axis=(1,2))
    return dict(mean=round(float(err.mean()),5),worst=round(float(err.max()),5),worstFrame=int(err.argmax()),frames=int(len(err)))
tr=data(root/'evidence/release/audio/mix.json')['tracks']
for k in ('dialogue','mix'):assert digest(sound/(k+'.wav'))==tr[k]['sha256']
dialog=audio(sound/'dialogue.wav')
mix=audio(sound/'mix.wav')
assert len(dialog)==len(mix)==3456*2000
long1,short=page(local)
long2,short2=page(pocket)
assert digest(short)==digest(short2)
reading=data(root/'film/reading.json')
expected_short=[1,2,20,21,22,27,28,29,30]
speech=data(root/'evidence/release/brief/accept.json')['stems']['dialogue']['speech']
assert [s['reading'] for s in speech]==expected_short
speechFull=[(idx,t[0],t[1],0) for idx,t in enumerate(reading,1)]
speechShort=[(t['reading'],*t['caption'],reading[t['reading']-1][0]-t['caption'][0]) for t in speech]
assert [r[3] for r in speechShort]==[0,0,1948,1948,1948,2685,2685,2736,2736]
out=dict(scope='Offline MP4 decode; no claim of a manual listen, ASR, 4K pixel identity or browser playback.',pageSHA256=[digest(local),digest(pocket)],dialogueSHA256=tr['dialogue']['sha256'],mixSHA256=tr['mix']['sha256'],shortIdentical=True,films={})
pics=[]
for n,p,phrases,L in [('local',long1,speechFull,3456),('pocket',long2,speechFull,3456),('brief',short,speechShort,720)]:
    wav=audio(p);cnt=len(wav);assert L*2000<=cnt<L*2000+2048
    wav=wav[:L*2000]
    phrasesOut=[]
    for idx,a,b,delta in phrases:
        x=dialog[(a+delta)*2000:(b+delta)*2000];y=wav[a*2000:b*2000]
        assert len(x)==len(y)>0
        corr=cc(x,y)
        z=wav[max(0,a*2000-2000):min(len(wav),b*2000+2000)]
        assert len(z)==len(x)+4000
        # Cross correlation via FFT for the full +/- one frame interval.
        N=1<<(len(x)+len(z)-1).bit_length()
        cv=np.fft.irfft(np.fft.rfft(z,N)*np.fft.rfft(x[::-1],N),N)[len(x)-1:len(z)]
        lag=int(cv.argmax())-2000
        assert abs(lag)<=1 and corr>.40,(n,idx,lag,corr)
        phrasesOut.append([idx,a,b,round(corr,6),lag])
    v=pixels(p);pics.append(v);assert len(v)==L
    row=dict(sha256=digest(p),decodedFrames=L,audioSamples=cnt,audioPadding=cnt-L*2000,voiceMinCorr=min(t[3] for t in phrasesOut),voiceFields=['reading','in','out_exclusive','normalized_correlation','peakOffset_samples_48k'],voice=phrasesOut)
    if L==3456:
        row['mixCorrelation']=round(cc(mix,wav),6)
        assert row['mixCorrelation']>.98
    out['films'][n]=row
a,b,c=pics
source=[*range(168),*range(2116,2305),*range(3048,3144),*range(3189,3456)]
out['grayscaleMAE96x54']={'localVSpreview':stat(a,b),'briefVSsource':stat(c,a[source]),'briefVSsourceCentral':stat(c[:,10:42,12:84],a[source,10:42,12:84])}
assert out['grayscaleMAE96x54']['localVSpreview']['worst']<6
assert out['grayscaleMAE96x54']['briefVSsourceCentral']['worst']<10
out['status']='PASS'
print(json.dumps(out,ensure_ascii=False,indent=2))
