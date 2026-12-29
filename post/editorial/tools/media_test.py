"""Decode both picture sources, the two straight-alpha layers and the complete audio clock."""
import sys
sys.dont_write_bytecode=True
import argparse, tempfile, wave, struct
import numpy as np
from model import *
def wav(p):
    with wave.open(str(p),'rb')as fd:
        require(fd.getparams()[:4]==(2,3,48000,NS),'WAV dimensions '+p.name)
        raw=fd.readframes(NS)
    y=np.frombuffer(raw,'u1').reshape(-1,3);v=np.zeros((len(y),4),'u1');v[:,1:]=y
    return v.view('<i4').reshape(-1,2)>>8,hashlib.sha256(raw).hexdigest()
def waves(root):
    data=read(root/'edit/mix.json')
    total=np.zeros((NS,2),np.int32);tracks={}
    for k in TRACKS:
        path=root/wavefile(k);x,h=wav(path)
        require(data['tracks'][k]['sha256']==sha(path),'WAV checksum '+k)
        require(abs(x).max()<8388607 and np.count_nonzero(x)>0,'Silent or clipping track')
        if k!='mix':total+=x
        else:require(np.array_equal(total,x),'Four stems differ from printed PCM')
        tracks[k]=dict(samplesPerChannel=len(x),bits=24,channels=2,Hz=48000,payloadSHA256=h,max=int(abs(x).max()))
    return dict(tracks=tracks,stemSummationMaxLSB=0)
def probe(p):
    log=ff(['-i',p,'-map','0:v:0','-frames:v','1','-c:v','copy','-f','null','-'],True)[1].split('Output #')[0]
    require('Duration: 00:02:24.00, start: 0.000000' in log and '24 fps' in log,'Source timing '+p.name)
    ch=[(round(float(a)*24),round(float(b)*24),n.strip())for a,b,n in re.findall(r'Chapter #0:\d+: start ([\d.]+), end ([\d.]+)\s*Metadata:\s*title\s*:\s*([^\n]+)',log)]
    dims=next((v for v in ['3840x2160','1920x1080']if v in log),None)
    require(dims,'Unexpected raster')
    return log,ch,dims
def inspect_clock(p,tm,kind):
    info,ch,dims=probe(p)
    expected=[(q['start'],q['end'],q['title'])for q in tm['chapters']]
    if kind in ['native','source']:require(ch==expected,'Source chapter merge or label mismatch '+kind+str(ch[:2]))
    else:require('Audio:' not in info and not ch,'Embedded audio or chapter track in '+p.name)
    require(('3840x2160' if kind in ('native','title-uhd') else '1920x1080')==dims,'Source dimensions '+kind)
    if kind=='native':require('apch' in info and 'yuv422p10le' in info and 'pcm_s24le' in info,'Native format')
    elif kind.startswith('title'):require('qtrle' in info and 'argb' in info,'Alpha codec')
    else:require('h264' in info and 'bt709' in info,'Proxy format')
    b=ff(['-i',p,'-map','0:v:0','-c:v','copy','-f','framecrc','-']).decode()
    num,den=map(int,re.search(r'#tb 0: (\d+)/(\d+)',b).groups())
    packets=[x.split(',')for x in b.splitlines()if x and x[0]!='#']
    require(len(packets)==FRAMES,'Packet count '+kind)
    ticks=sorted(int(x[2])*num*FPS for x in packets)
    require(ticks==[f*den for f in range(FRAMES)] and all(int(a[3])*num*FPS==den for a in packets),'PTS or hold '+kind)
    return dict(resolution=dims,packetCount=len(packets),presentationStart=0,lastFrame=FRAMES-1,clock=[num,den],
                measuredFPS=24,chapterCount=len(ch),audio='Audio:' in info)
def packet_hash(p,kind='v'):
    return ff(['-i',p,'-map','0:'+kind+':0','-c:'+kind,'copy','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
def rgba(root,mode,tm,labels=False):
    standard=UHD if mode=='uhd' else HD
    plain=LABEL_UHD if mode=='uhd' else LABEL_HD
    p=root/(plain if labels else standard)
    proof=read(root/'proof'/(('labels-' if labels else 'titles-')+mode+'.json'))
    require(sha(p)==proof['sha256'],'Alpha file signature')
    clock=inspect_clock(p,tm,'title-'+mode)
    sig=ff(['-threads','2','-i',p,'-filter_threads','3','-map','0:v:0','-c:v','rawvideo','-pix_fmt','rgba','-fps_mode','passthrough','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
    require(sig==proof['rawSHA256'],'Alpha decode not lossless '+mode)
    require([r['lastFrame']for r in proof['shotHashes']]==[x['end']-1 for x in tm['shots']],'Alpha coverage')
    return dict(**clock,rgbaBytes=FRAMES*4*proof['width']*proof['height'],streamSHA256=sig,shotCount=len(proof['shotHashes']))
def small(p):
    b=ff(['-threads','6','-i',p,'-map','0:v:0','-filter_threads','3','-vf','scale=160:90:flags=area+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=limited:out_range=full,format=rgb24','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    require(len(b)==160*90*3*FRAMES,'Actual decoded frame count')
    return np.frombuffer(b,'u1').reshape(FRAMES,90,160,3)
def reference(prox,native,tm,folder):
    print('Decoding all HD frames',flush=True);a=small(prox)
    print('Decoding all native frames',flush=True);b=small(native)
    mae=np.abs(a.astype(np.int16)-b.astype(np.int16)).mean(axis=(1,2,3))
    changes=np.abs(np.diff(a.astype('i2'),axis=0)).mean((1,2,3))
    print('Source match: mean %.5f, worst %.5f at %d'%(mae.mean(),mae.max(),mae.argmax()),flush=True)
    group=[]
    for seg in tm['shots']:
        lo,hi=seg['start'],seg['end']; ids=list(range(lo,hi));x=mae[lo:hi]
        group.append(dict(shot=seg['shot'],frameIn=lo,frameLast=hi-1,frames=len(ids),
                         hdIn=round(float(changes[lo-1]),6)if lo else 0,
                         nativeVsProxyRGB8Mean=round(float(np.mean(x)),7),maxFrameError=round(float(x.max()),7)))
    csvwrite(folder/'source-shots.csv',group)
    require(float(mae.max())<2.5 and float(mae.mean())<1.25,'Native and proxy visual mismatch')
    return dict(sampleRaster=[160,90],decodedFrames=FRAMES,meanRGB8=round(float(mae.mean()),7),maxFrameMAE=round(float(mae.max()),7),
                worstFrame=int(mae.argmax()),cutsChecked=len(tm['shots']),nativeHash=hashlib.sha256(b).hexdigest(),proxyHash=hashlib.sha256(a).hexdigest())
def original_sound(root,p,mode,pcm_hash):
    if mode=='native':
        h=ff(['-i',p,'-map','0:a:0','-c:a','pcm_s24le','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
        require(h==pcm_hash,'Native audio differs from mixed source')
        return dict(samples=NS,pcmSHA256=h)
    orig=wav(root/wavefile('mix'))[0].astype('f8')/(1<<23)
    samples=np.frombuffer(ff(['-i',p,'-map','0:a:0','-c:a','pcm_f32le','-f','f32le','-']),'<f4').reshape(-1,2)
    need=int(len(samples)-NS);require(0<=need<1024,'AAC duration')
    ys=samples[:NS].astype('f8').reshape(-1,RATE*2);xs=orig.reshape(-1,RATE*2)
    groups=(np.sum(xs*ys,1)/np.sqrt(np.sum(xs**2,1)*np.sum(ys**2,1)))
    require(float(groups.min())>.98,'AAC offset or mix error')
    return dict(samples=NS,padding=need,seconds=len(groups),minimumCorrelation=round(float(groups.min()),7))
def check(root,native,source,scope,folder=None):
    folder=folder or root/'proof';folder.mkdir(parents=True,exist_ok=True)
    tm=extract(root);meta=read(root/'edit/sources.json')
    require(tm==read(root/'edit/timeline.json'),'Timeline changed')
    if scope in ('everything','alpha'):
        report={}
        for mode in ['hd','uhd']:
            print('Verifying transparent movie',mode,flush=True)
            report[mode]=rgba(root,mode,tm)
        write(folder/'alpha.json',dict(result='PASS',**report))
    if scope in ('everything','alpha','labels'):
        report={}
        for mode in ['hd','uhd']:
            print('Verifying graphic-only movie',mode,flush=True)
            report[mode]=rgba(root,mode,tm,labels=True)
        write(folder/'labels.json',dict(result='PASS',**report))
    if scope in ('everything','relink'):
        sound=waves(root)
        require(native and source,'Select both the original HD proxy and the 4K negative')
        rep={}
        for p,kind,sha0 in [(root/PROXY,'proxy',meta['proxy']['sha256']),(source,'source',meta['proxy']['sourceSHA256']),(native,'native',meta['native']['sha256'])]:
            print('Clock and source',kind,flush=True)
            h=sha(p);require(h==sha0,'Stale input '+kind)
            row=inspect_clock(p,tm,kind);row['sha256']=h
            if kind=='native' or kind=='source':row['embeddedSound']=original_sound(root,p,kind,sound['tracks']['mix']['payloadSHA256'])
            if kind in ('proxy','source'):require(packet_hash(p)==meta['proxy']['videoPacketsSHA256'],'Unexpected video recompression')
            rep[kind]=row
        ref=reference(root/PROXY,native,tm,folder)
        write(folder/'media.json',dict(result='PASS',sound=sound,streams=rep,sourceConform=ref))
    print('Media check PASS',scope,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--native',type=Path);p.add_argument('--proxy',type=Path)
    p.add_argument('--scope',choices=('everything','alpha','relink','labels'),default='everything')
    p.add_argument('--out',type=Path)
    a=p.parse_args();check(a.root,a.native,a.proxy,a.scope,a.out)
