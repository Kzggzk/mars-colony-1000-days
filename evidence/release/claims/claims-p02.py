#!/usr/bin/env python3
"""Read both conform/sound caches, never alter the project. Run claims-archive.py first.
python3 -B tools/claims-p02.py . /some/dedicated/audit-output
"""
import argparse,csv,hashlib,io,json,math,re,subprocess,wave
from pathlib import Path
import numpy as np
RATE=48000
FPS=24
SPF=RATE//FPS
FRAMES=3456
N=FRAMES*SPF
def need(ok,why):
    if not ok:raise ValueError(str(why))
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
def load(path):return json.loads(path.read_bytes())
def decode(s):
    h,m,s,t=map(int,re.split('[:.,]',s))
    return ((h*60+m)*60+s)*1000+t
def cues(file):
    text=file.read_text(encoding='utf8').strip()
    if file.suffix=='.vtt':
        need(text.startswith('WEBVTT\n\n'),'Missing VTT header')
        text=text[8:]
    result=[]
    for i,block in enumerate(text.split('\n\n'),1):
        no,when,phrase=block.split('\n',2)
        need(int(no)==i,'Cue sequence')
        start,end=map(decode,when.split(' --> '))
        need(start<end and (i==1 or start>=result[-1][1]),'Subtitle overlap')
        result.append([start,end,phrase])
    return result
def conform(root,out,a,b,sa,sb,archive):
    before=load(out/'history-p01/reading.json')
    after=load(root/'film/reading.json')
    voice=load(root/'film/voice.json')
    need(len(before)==len(after)==30 and len(voice)==17,'Cue count')
    need([i for i,(x,y) in enumerate(zip(before,after),1) if x!=y]==[21] and before[20][2:]==after[20][2:],'One wording-preserving edit')
    need(before[20][:2]==[2211,2262] and after[20][:2]==[2205,2256],'Expected retiming')
    need(sha(root/'film/reading.json')==archive['afterSha256'] and sha(out/'history-p01/reading.json')==archive['beforeSha256'],'Archived reading identity')
    source=load(root/'data/state.json')
    rows=source['days']
    js="""
import {readFileSync} from 'node:fs';
import {atFrame,FRAMES} from './film/timeline.js';
import {waterPair} from './film/water.js';
import {cameraLabel} from './film/identity.js';
const state=JSON.parse(readFileSync('data/state.json'));
const data=Array.from({length:FRAMES},(_,i)=>atFrame(i));
console.log(JSON.stringify([data.map(x=>x.sol),data.map(x=>cameraLabel(state,x)).filter(Boolean),data.map(x=>waterPair(state,x)).filter(Boolean)]));
"""
    clock,ids,water=json.loads(subprocess.run(['node','--input-type=module','-e',js],cwd=root,
                             check=True,capture_output=True,timeout=60).stdout)
    need(load(b/'identities.json')==ids and len(ids)==99 and load(b/'water-pair.json')==water and len(water)==47,'Cached label mismatch')
    records=list(csv.DictReader(io.StringIO((b/'frames.csv').read_text(encoding='utf8'))))
    need(len(records)==FRAMES==len(clock),'Frame count')
    worst=0
    for i,q in enumerate(records):
        s=int(q['sol']);day=rows[s-1]
        need(i==int(q['frame']) and clock[i]==s and int(q['people'])==day['population'] and int(q['modules'])==day['moduleCount'],'Frame correspondence')
        need(q['id']in day['active'] and q['event']=='|'.join(day['eventIds']),('Subject status',i))
        for key,resource in [('oxygen_kg','oxygen'),('water_kg','water'),('food_kg','food'),('energy_kWh','energy')]:
            err=abs(float(q[key])-day['ledger'][resource]['close'])
            need(err<=5.001e-7,(i,key,err))
            worst=max(worst,err)
    bus=load(b/'bus.json')
    cuts=['first','open','bottom','reset','seats','full']
    need([bus[k]for k in cuts]==[2136,2137,2146,2256,2266,2288],'Bus frames')
    for key,s in [('first',631),('reset',637),('full',638)]:
        need(clock.index(s)==bus[key] and clock[bus[key]-1]==s-1,'Bus recovery frame')
    need(clock[bus['seats']]==637,'Mechanical contact day')
    sfx=load(sb/'sound-cues.json');site=load(sb/'site.json')
    arrival=[]
    for j,name in enumerate(bus['generatorIds']):
        tag=name+' seated'
        cueset=[r for r in sfx if r['name']==tag];origin=[r for r in site if r[-1]==tag]
        need(len(cueset)==len(origin)==1,'Contact trigger count')
        q=cueset[0];p=origin[0]
        need(q['frame']==bus['seats']==p[0]//SPF and p[0]==bus['seats']*SPF and q['sol']==637 and
             q['source_xyz_m']==bus['contacts'][j]==p[3] and q['emitter']==bus['id']==p[1],'Contact source')
        arrival.append(dict(emitter=q['emitter'],name=tag,frame=q['frame'],originSample=p[0],delaySeconds=q['air_delay_s']))
    answer=[]
    for label,folder,edit in [('p01',a,before),('p02',b,after)]:
        for language,idx in [('en',3),('zh-Hans',4)]:
            for ext in ['srt','vtt']:
                actual=cues(folder/f'read-{language}.{ext}')
                expected=[[(q[0]*1000+12)//24,(q[1]*1000+12)//24,q[idx]]for q in edit]
                need(actual==expected,(language,ext,'Read clock'))
                original=cues(folder/f'{language}.{ext}')
                to_ms=lambda x:math.floor(1000*x+.5)
                expected=[[to_ms(v[2]-.06),to_ms(min(144,v[2]+v[1]-v[0]+.18)),v[idx]]for v in voice]
                need(original==expected and actual[20][:2]==([92125,94250]if label=='p01'else [91875,94000])
                    and original[11][1]==94330,(language,ext,'Source clock'))
        start,end=edit[20][:2]
        selected=[]
        for i in range(start,end):
            e=rows[clock[i]-1]['ledger']['energy']
            if e['close']>=e['open']:selected.append(i)
        need(selected==(list(range(2256,2262))if label=='p01'else []),'Battery wording vs energy')
        answer.append(dict(revision=label,readCue21=edit[20],inMs=actual[20][0],outMs=actual[20][1],frames=end-start,
                           firstSol=clock[start],lastSol=clock[end-1],sourceCue12OutMs=original[11][1],
                           conflicts=selected,seconds=len(selected)/FPS))
    return dict(actions=answer,unchangedBus={k:bus[k]for k in cuts},mechanicalTrigger=arrival,frames=FRAMES,
        comparedLedgerValues=4*FRAMES,worstRoundedError=worst,matchedIdentityFrames=len(ids),matchedWaterFrames=len(water),
        dailyEnergy=[dict(sol=s,openKWh=rows[s-1]['ledger']['energy']['open'],closeKWh=rows[s-1]['ledger']['energy']['close'],
                    capKWh=rows[s-1]['ledger']['energy']['cap'])for s in (636,637,638)],
        captionsChecked=2*2*2*(30+17),warning='read-*.srt/vtt 为逐帧显示版。17 整句语音参考轨第 12 条仍出于 94.330 秒，不能替代显示轨。')

def pcm(f):
    with wave.open(str(f),'rb')as w:
        need((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())==(2,3,RATE,N,'NONE'),'PCM contract')
        raw=w.readframes(N)
        need(len(raw)==N*6,'PCM length')
    a=np.frombuffer(raw,'u1').reshape(-1,2,3)
    buf=a[:,:,2].astype('i1').astype('i4')
    buf<<=8;buf|=a[:,:,1];buf<<=8;buf|=a[:,:,0]
    return buf
def corr(a,b):
    a=a.astype('f8').ravel();b=b.astype('f8').ravel()
    a-=a.mean();b-=b.mean()
    return float((a*b).sum()/math.sqrt((a*a).sum()*(b*b).sum()))
def audio(a,b):
    head=2195*SPF;tail=2269*SPF
    names=['dialogue','foley','ambience','score','mix']
    totals=[np.zeros((N,2),dtype='i4'),np.zeros((N,2),dtype='i4')]
    windows=[{},{}];diff={}
    for name in names:
        aa,bb=files=[pcm(f/(name+'.wav'))for f in [a,b]]
        for j,buf in enumerate(files):
            if name=='mix':need(np.array_equal(buf,totals[j]),'Master must equal the integer sum of the four stems')
            else:totals[j]+=buf
            windows[j][name]=buf[head:tail].copy()
        d=np.flatnonzero((aa!=bb).any(axis=1))
        need(len(d)>0,'Unexpected identical stem '+name)
        first,last=int(d[0]),int(d[-1])
        diff[name]=dict(firstDifferentSample=first,lastDifferentSampleInclusive=last,
              firstChangedFrame=first//SPF,lastChangedFrame=last//SPF,stereoInstantsChanged=len(d))
        need((2197*SPF<=first<=last<2266*SPF) if name in ('dialogue','mix')else
             (2212*SPF<=first<=last<2244*SPF),'WAV difference escaped the clause '+name)
        del files,aa,bb,buf
    del totals
    x,y=[np.hstack([d[k] for k in ['foley','score','ambience']]).astype('f8')for d in windows]
    denom=(x*x).sum(axis=1)
    g=np.divide((x*y).sum(axis=1),denom,out=np.ones_like(denom),where=denom>0)
    residual=float(np.max(np.abs(x*g[:,None]-y)))
    need(residual<2,('Non-common stem change',residual))
    old,new=[q['dialogue']for q in windows]
    def seg(x,f1,f2,lag=0):return x[f1*SPF-head+lag:f2*SPF-head+lag]
    shifts=[]
    for lo,hi in [(2205,2220),(2220,2240),(2240,2256),(2205,2256)]:
        values={k:corr(seg(new,lo,hi),seg(old,lo,hi,k)) for k in range(11997,12004)}
        need(max(values,key=values.get)==12000 and values[12000]>.9999,('Speech alignment',lo,hi,values))
        shifts.append(dict(start=lo,endExclusive=hi,lagSamples=12000,correlation=values[12000],
            bestAdjacentCorrelation=max(v for k,v in values.items()if k!=12000),
            maxAbsolutePcmDifference=int(abs(seg(new,lo,hi)-seg(old,lo,hi,12000)).max())))
    need(shifts[2]['maxAbsolutePcmDifference']==0,'Tail samples')
    def peak(x):
        top=int(np.max(abs(x)))
        return None if not top else round(20*math.log10(top/8388608),3)
    frame_peaks=[dict(frame=i,beforeDbFS=peak(seg(old,i,i+1)),afterDbFS=peak(seg(new,i,i+1)))for i in range(2249,2269)]
    late=peak(seg(new,2256,2266))
    need(late is not None and late< -70,('Unexpected dialogue at close',late))
    return dict(rateHz=RATE,seconds=N//RATE,channels=2,bits=24,frameSamples=SPF,
        samplesPerChannel=N,exactMasterEqualToFourStems=True,mixCheckedChannelSamples=2*2*N,
        differences=diff,constantShiftTests=shifts,offsetSampleConvention='新版 t 与原版 t + 12000 对齐。仅限回应从句。',
        commonAmplitudeModel=dict(channels=6,minFactor=float(g.min()),maxFactor=float(g.max()),worstResidualLsb=residual,
          description='按同一时点的拟音、环境、配乐共 6 声道拟合一个增益。幅值差异与共用增益和整数量化相容。'),
        dialoguePeakDbFS=frame_peaks,tail2256Through2265PeakDbFS=late,
        caveat='比较 PCM，不替代听感审查。回充至机械触点之间的对白分轨仍有微小尾音或底噪。其余各分轨并非全程逐样本相同。')
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path);ap.add_argument('output',type=Path)
    p=ap.parse_args();root=p.project.resolve();out=p.output.resolve()
    need(root not in (out,*out.parents),'Use an external audit directory')
    archive=load(out/'archive.json')
    need(sha(out/'claims.json')==archive['afterReportSha256'] and
         sha(out/'history-p01/claims.json')==archive['beforeReportSha256'],'Report identity')
    report=load(out/'claims.json')
    for rel,h in report['sourceHashes'].items():need(sha(root/rel)==h,'Input drift '+rel)
    ca,cb,sa,sb=[root/'.cache'/k for k in ('conform-p01','conform-p02','site-sound','sound-p02')]
    signatures={}
    for folder in [ca,cb,sa,sb]:
        signatures[folder.name]={q.name:sha(q)for q in sorted(folder.iterdir())if q.is_file() and not q.name.startswith('.')}
    def changes(a,b):
        x=signatures[a.name];y=signatures[b.name]
        need(x.keys()==y.keys(),('Cache layout',a.name,b.name))
        return sorted(k for k in x if x[k]!=y[k])
    diff=changes(ca,cb);changed_sound=changes(sa,sb)
    need(diff==sorted('read-'+locale+'.'+ext for locale in ['en','zh-Hans'] for ext in ['srt','vtt']),'Unexpected visual change')
    need(changed_sound==sorted(['foley.wav','dialogue.wav','ambience.wav','mix.wav','score.wav','mix.json']),'Altered sound cues')
    for folder in (sa,sb):
        meta=load(folder/'mix.json')
        for k,v in meta['tracks'].items():need(v['sha256']==signatures[folder.name][k+'.wav'],'WAV receipt')
    film=conform(root,out,ca,cb,sa,sb,archive)
    sound=audio(sa,sb)
    outdata=dict(schema='claims-p02-v1',before='conform-p01 + site-sound',after='conform-p02 + sound-p02',
        sourceChecks=signatures,changedConform=diff,changedSound=changed_sound,film=film,sound=sound,
        archiveSha256=sha(out/'archive.json'),newMixerSha256=sha(root/'tools/mix.py'),scriptSha256=sha(Path(__file__)),
        scope='原生编辑清单、逐帧日账、字幕和 WAV 分轨。未检查发行编码、播放器切换、最终画面像素或听感。')
    for folder in (ca,cb,sa,sb):
        for k,h in signatures[folder.name].items():need(sha(folder/k)==h,'Cache drift '+k)
    (out/'claims-p02.json').write_text(json.dumps(outdata,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print('Checked',film['frames'],'frames,',film['captionsChecked'],'cues,',sound['mixCheckedChannelSamples'],'channel samples.')
if __name__=='__main__':main()
