"""Audit the 30 second edit, starting from the archived inputs and encoded files."""
import sys
sys.dont_write_bytecode=True
import csv, hashlib, itertools, json, re, subprocess, struct
from pathlib import Path
import numpy as np
from brief import arguments, Cut, pcm, read, write, digest, need, tc, db, csvout, time_ms

FPS=24
RATE=48000
SPF=2000
NS=1440000
N=720
LANES=['dialogue','foley','ambience','score']
GRAY='scale=160:90:flags=area+accurate_rnd+full_chroma_int:in_range=limited:in_color_matrix=bt709:out_range=full,format=rgb24'

def run(args,err=False):
    r=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-nostats','-xerror','-loglevel','info' if err else 'error',*map(str,args)],stdout=subprocess.PIPE,check=True,stderr=subprocess.PIPE)
    return (r.stdout,r.stderr.decode()) if err else r.stdout

def boxes(b):
    """Read ISO BMFF boxes in the known, nonfragmented editorial files."""
    at=0
    while at+8<=len(b):
        size,typ=struct.unpack_from('>I4s',b,at);hlen=8
        if size==1: size=struct.unpack_from('>Q',b,at+8)[0];hlen=16
        if size==0: size=len(b)-at
        need(hlen<=size<=len(b)-at,'Invalid BMFF box size')
        yield typ.decode('ascii'),b[at+hlen:at+size]
        at+=size
def one(b,key):
    return next(v for k,v in boxes(b) if k==key)
def u(b,at,length=4):
    return int.from_bytes(b[at:at+length],'big')
def duration(b):
    t=20 if b[0]==1 else 12
    return u(b,t),u(b,t+4,8 if b[0] else 4)
def atoms(path):
    movie=one(memoryview(path.read_bytes()),'moov')
    scale,ticks=duration(one(movie,'mvhd'))
    need(ticks==scale*30,'Movie duration')
    out={}
    for k,track in boxes(movie):
        if k!='trak':continue
        media=one(track,'mdia')
        handler=bytes(one(media,'hdlr')[8:12]).decode()
        if handler not in ('soun','vide'):continue
        scale1,duration1=duration(one(media,'mdhd')); tk=one(track,'tkhd')
        length=u(tk,28,8) if tk[0] else u(tk,20)
        need(length==ticks,'Track length')
        stbl=one(one(media,'minf'),'stbl')
        count=u(one(stbl,'stsz'),8)
        stts=one(stbl,'stts')
        times=[struct.unpack_from('>II',stts,8+8*i) for i in range(u(stts,4))]
        need(sum(c for c,t in times)==count and sum(c*t for c,t in times)==duration1,'Decode timestamp table')
        elst=next((one(v,'elst') for k,v in boxes(track) if k=='edts'),None)
        delay=0
        if elst is not None:
            need(u(elst,4)==1,'Multiple edits')
            length=8 if elst[0] else 4
            delay=u(elst,8+length,length)
            need(u(elst,8,length)==ticks,'Edit list duration')
        if handler=='vide':
            need(count==720 and duration1==30*scale1 and times==[(720,scale1//24)],'Video count or cadence')
        else:
            need(scale1==48000 and duration1-delay==1440000,'Audio stream duration')
        out[handler]=dict(sampleCount=count,timebase=scale1,mediaDuration=duration1,mediaStart=delay,
                          presentedSeconds=30,decodeRuns=times)
    return out

def picture_pts(path):
    atoms1=atoms(path)
    alpha=path.name.endswith('.mov')
    filters='scale=100:56:flags=area,format=gray'
    b,info=run(['-i',path,'-map','0:v:0','-vf',filters,'-fps_mode','passthrough','-c:v','rawvideo','-f','framemd5','-'],True)
    need('Duration: 00:00:30.00, start: 0.000000' in info,'No zero start')
    need('1920x1080' in info and '24 fps' in info,'Raster or rate')
    if alpha:
        need('Video: qtrle' in info and 'argb' in info and 'soun' not in atoms1,'Overlay format')
    else:
        need('Video: h264 (High)' in info and 'yuv420p(tv, bt709, progressive)' in info,'Picture format')
        need('Audio: aac (LC)' in info and '48000 Hz, stereo' in info,'Sound format')
        need('soun' in atoms1,'Audio track required')
    text=b.decode().splitlines()
    need('#tb 0: 1/24' in text,'Frame timebase')
    tab=[l.split(',') for l in text if not l.startswith('#')]
    need(len(tab)==N and all(list(map(int,t[:4]))==[0,n,n,1]for n,t in enumerate(tab)),'Video PTS sequence')
    heads=info.split('Output #')[0]
    chapters=[(round(float(a)*24),round(float(b)*24))for a,b in re.findall(r'Chapter #0:\d+: start ([.\d]+), end ([.\d]+)',heads)]
    if not alpha: need(chapters==[(0,168),(168,357),(357,528),(528,720)],'Chapters')
    else: need(not chapters,'Alpha chapter collision')
    codec='qtrle argb straight' if alpha else 'AVC High 4.1 · Rec.709 · yuv420p · AAC LC 48 kHz stereo'
    return dict(codec=codec,frames=N,seconds=30,raster=[1920,1080],firstPTS=0,lastPTS=719,ptsRate=24,atoms=atoms1,chapters=chapters)

def metadata(c):
    out=c.out; ed=out/'edit';a=c.a
    build=read(out/'build.json')
    verified={};archived={}
    for name,sha in build['inputs'].items():
        if name.startswith('conform/'):path=a.conform/name[8:]
        elif name.startswith('sound/'):path=a.sound/name[6:]
        elif name=='edit.json':path=a.edit
        else:path=a.project/name
        if a.archive_titles and name=='tools/titles.py' and digest(path)!=sha:
            archived[name]={'build':sha,'current':digest(path)}
        else:
            need(digest(path)==sha,'Source hash '+name)
            verified[name]=sha
    for name in ['read-zh-Hans.srt','read-en.srt','water-pair.json','identities.json','bus.json','lock.json','finale.json','last-permit.json','landings.json']:
        verified['conform/'+name]=digest(a.conform/name)
    for n,v in build['files'].items():
        need((out/n).stat().st_size==v['bytes'] and digest(out/n)==v['sha256'],'Review file changed '+n)
    need(read(ed/'decision.json')==c.ed and read(ed/'dialogue.json')==c.caps,'EDL spine changed')
    rows=list(csv.DictReader((ed/'source.csv').read_text(encoding='utf8').splitlines()))
    shots=list(csv.DictReader((ed/'shots.csv').read_text(encoding='utf8').splitlines()))
    for found,expected,name in [(rows,c.rows,'source.csv'),(shots,c.shots,'shots.csv')]:
        need(found==[{k:str(v) for k,v in r.items()}for r in expected],name+' drift')
    need(len(rows)==len(set(c.indices))==N and len(shots)==16,'Source selection')
    need(all(t['sol']<=z['sol'] for t,z in zip(c.rows,c.rows[1:])),'Days out of order')
    need([i for i in range(1,720) if c.indices[i]!=c.indices[i-1]+1]==[168,357,453],'Time jumps')
    overlay=read(ed/'overlay.json')
    need(len(overlay['frames'])==720,'Alpha records missing')
    for i,(v,r) in enumerate(zip(overlay['frames'],c.rows)):
        need((v['f'],v['source'],v['sol'],v['text'])==(i,r['srcFrame'],r['sol'],r['caption']),'Overlay time or date')
    cmx=[l.split()for l in (ed/'picture.edl').read_text().splitlines()if l[:3].isdigit()]
    need(len(cmx)==len(shots),'CMX event count')
    for n,(entry,t) in enumerate(zip(cmx,c.shots)):
        need(entry==[str(n+1).zfill(3),'MARS4K','V','C',*[tc(t[k])for k in ('srcIn','srcOut','dstIn','dstOut')]],'CMX source or record timecode')
    for language in ('en','zh-Hans'):
        for ext in ('srt','vtt'):
            lines=(ed/(language+'.'+ext)).read_text().strip().split('\n\n')
            if ext=='vtt': need(lines.pop(0)=='WEBVTT','Subtitle header')
            need(len(lines)==len(c.caps)==9,'Utterances')
            point='.' if ext=='vtt' else ','
            for i,(q,s) in enumerate(zip(c.caps,lines)):
                need(s.splitlines()==[str(i+1),time_ms(q['in'],point)+' --> '+time_ms(q['out'],point),q[language]],'Subtitle text or time')
    timeline=read(out/'assembly.otio')
    tracks=timeline['tracks']['children']
    need(len(tracks)==6 and timeline['global_start_time']=={'OTIO_SCHEMA':'RationalTime.1','value':0,'rate':24},'Assembly origin')
    for j,(track,target) in enumerate(zip(tracks,['brief-clean.mp4','titles-alpha.mov',*['tracks/'+k+'.wav'for k in LANES]])):
        need(track['kind']==('Video' if j<2 else 'Audio'),'Assembly type')
        need(len(track['children'])==(16 if j<2 else 1),'Assembly clip count')
        cursor=0
        for n,cl in enumerate(track['children']):
            ref=cl['media_references'][cl['active_media_reference_key']]
            need(ref['target_url']==target and (out/target).is_file(),'Broken relative reference')
            win=cl['source_range'];start=win['start_time'];dur=win['duration']
            need(start['rate']==dur['rate']==24 and start['value']==cursor,'Assembly gap')
            if j<2:
                p=c.shots[n]
                need(cursor==p['dstIn'] and dur['value']==p['dstOut']-p['dstIn'],'Assembly clip trim')
            cursor+=dur['value']
        need(cursor==720,'Assembly duration')
    return dict(shots=len(shots),discontinuousEdits=[168,357,453],perFrameDates=len(rows),
                sourceHashes=verified,historicalRendererChange=archived,cmxEvents=len(cmx),subtitleSentences=9,subtitleFiles=4,
                assembly={'relativeReferences':6,'videoTracks':2,'stereoTracks':4,'validated':'JSON structure, paths and frame ranges only'})

def original_sound(c,log):
    """Recalculate every printed sample, including equal-power handles and effects tapers."""
    mix=np.zeros((NS,2),np.int64);captionMask=np.zeros(NS,bool)
    for q in c.caps:captionMask[q['in']*SPF:q['out']*SPF]=True
    full=read(c.a.sound/'mix.json'); report={}
    for name in LANES:
        path=c.a.sound/(name+'.wav')
        need(digest(path)==full['tracks'][name]['sha256']==log['sources'][name],'Original stem '+name)
        src=pcm(path);dest=c.out/'tracks'/(name+'.wav');x=pcm(dest)
        need(digest(dest)==log['tracks'][name]['sha256'],'Edited stem '+name)
        need(x.shape==(NS,2) and len(src)==3456*SPF,'Stereo duration')
        expected=np.zeros((NS,2),np.float64);power=np.zeros(NS,np.float64);counts=np.zeros(NS,np.int8)
        for j,win in enumerate(log['windows'][name]):
            part=c.parts[win['part']];lo,hi,left,right,fin,fout=[win[k]for k in ['sourceIn','sourceOut','outIn','outOut','fadeIn','fadeOut']]
            shift=part['delta']+(part.get('dialogueShiftFrames',0)if name=='dialogue' else 0)
            need(0<=left<right<=NS and left-lo==right-hi==SPF*shift,'Sound window placement')
            if name=='dialogue':
                need([lo,hi]==[q*SPF for q in part['dialogue']]and fin==fout==0,'VO edits')
            if name=='foley':
                need([lo,hi]==[part[k]*SPF for k in ('in','out')]and fin==(384 if j else 0)and fout==(384 if j!=3 else 0),'Effects taper')
            weights=np.ones(hi-lo)
            if fin: weights[:fin]=np.sin(np.pi/2*np.arange(fin)/(fin-1))
            if fout: weights[-fout:]=np.cos(np.pi/2*np.arange(fout)/(fout-1))
            if name=='foley':weights*=weights
            expected[left:right]+=src[lo:hi]*weights[:,None];power[left:right]+=weights**2
            if name=='dialogue':
                counts[left:right]+=(np.abs(src[lo:hi]).max(1)>0).astype(np.int8)
        difference=int(np.abs(np.rint(expected).astype(np.int64)-x).max())
        need(difference<=1,'Sound reconstruction '+name)
        if name in ('ambience','score'):
            need(float(abs(power-1).max())<1e-12,'Crossfade power '+name)
        report[name]={'samplesPerChannel':len(x),'rebuildMaxLSB':difference,'sourceSHA256':log['sources'][name],
                      'stemSHA256':log['tracks'][name]['sha256'],'peakDBFS':db(np.max(np.abs(x))/8388608)}
        if name=='dialogue':
            active=np.abs(x).max(axis=1)/8388608
            bleed=int((counts>1).sum())
            need(bleed==0,'Overlapping words')
            report[name]['nonzeroVoiceOverlapSamples']=bleed
            need(not (active[~captionMask]>.0075).any(),'Voice outside caption')
            report[name]['maxOutsideCaptionDBFS']=db(active[~captionMask].max())
            speech=[]
            for q in c.caps:
                l,r=q['in']*SPF,q['out']*SPF; ix=np.flatnonzero(active[l:r]>.0075)+l
                need(len(ix)>1000,'Absent line')
                part=c.parts[q['part']]
                shift=(part['delta']+part.get('dialogueShiftFrames',0))*SPF
                need(np.array_equal(x[l:r],src[l-shift:r-shift]),'Word waveform changed')
                speech.append(dict(reading=q['reading'],voice=q['voice'],en=q['en'],zh=q['zh-Hans'],
                                   caption=[q['in'],q['out']],voicedSamples=[int(ix[0]),int(ix[-1])+1],
                                   leadMS=round((int(ix[0])-l)/48,2),tailMS=round((r-int(ix[-1])-1)/48,2)))
            report[name]['speech']=speech
        mix+=x
        del src,x,expected
    printed=c.out/'tracks/mix.wav'
    need(digest(printed)==log['tracks']['mix']['sha256'] and np.array_equal(pcm(printed),mix),'Mix differs from the 4-channel-pair sum')
    report['mix']=dict(sha256=digest(printed),samplesPerChannel=len(mix),peakDBFS=db(np.abs(mix).max()/8388608),summationErrorLSB=0)
    return report,mix/8388608

def sound_timing(c,log):
    cues=log['cues']; key={s['name']:s for s in cues if s['name']!='bus cycle'}
    originals=read(c.a.sound/'sound-cues.json')
    src={(s['name'],int(s.get('emissionSample',round(s['t']*RATE)))):s for s in originals}
    for q in cues:
        n=q['name']; o=src[n,q['sourceSample']]; p=c.parts[q['part']]
        off=(p['delta']+(p.get('dialogueShiftFrames',0)if n.startswith('VO') else 0))
        need(q['sequenceSample']==q['sourceSample']+off*SPF==q['frame']*SPF+q['sampleOffset'],'Cue drift')
        if 'sol' in q:need(q['sol']==o['sol']==c.rows[q['frame']]['sol'],'Cue day')
        if 'firstExposure' in q:need(o['firstExposure']+off==q['firstExposure'],'Exposure shift')
    seq=lambda f:c.indices.index(f)
    for q in read(c.a.conform/'lock.json'):
        row=key[q['name']]
        need(row['sourceSample']==q['sample'] and row['firstExposure']==seq(q['visible']),'Lock timing')
    bus=read(c.a.conform/'bus.json')
    for station in bus['generatorIds']:
        for suffix,at in [('disconnected','open'),('seated','seats')]:
            row=key[station+' '+suffix]
            need(row['frame']==seq(bus[at]) and row['sampleOffset']==0,'Power contacts')
    landing=read(c.a.conform/'landings.json')['E18'];permit=read(c.a.conform/'last-permit.json')
    for k,f in [('strut 1',landing['touch']),('front wheels',landing['axles'][0]['f']),('rear wheels',landing['axles'][1]['f']),('pallet',landing['stop']),('exit permit',permit['exit'])]:
        need(key['E18 '+k]['frame']==seq(f),'Arrival cue '+k)
    finale=read(c.a.conform/'finale.json')
    for q in finale['cues']:
        row=key[q['name']]
        need(row['sourceSample']==q['emissionSample'] and row['firstExposure']==seq(q['firstExposure']),'Finale cue '+q['name'])
    need(len([q for q in cues if q['track']=='dialogue'])==6,'VO blocks')
    return dict(totalCues=len(cues),voiceBlocks=6,airDelayRetained=True,lockFirstExposure=key['T01 contact']['firstExposure'],
        battery=dict(generators=bus['generatorIds'],open=seq(bus['open']),resetBegin=seq(bus['reset']),seated=seq(bus['seats']),full=seq(bus['full'])),
        landing=dict(touch=seq(landing['touch']),front=seq(landing['axles'][0]['f']),rear=seq(landing['axles'][1]['f']),stop=seq(permit['stop']),release=seq(permit['exit'])),
        response=dict(cues=len(finale['cues']),answer=key['P10 array answer']['firstExposure'],repeatLast=key['I07 repeat']['firstExposure'],
                      finalLock=key['T01 final contact']['firstExposure'],settle=key['T01 final settle']['firstExposure']))

def encoded_sound(c,mix):
    out=c.out
    def decode(path):
        b=run(['-i',path,'-map','0:a:0','-c:a','pcm_f32le','-f','f32le','-'])
        return np.frombuffer(b,'<f4').reshape(-1,2)
    a=decode(out/'brief-30s.mp4')
    need(np.array_equal(a,decode(out/'brief-clean.mp4')),'Viewing copy audio mismatch')
    need(NS<=len(a)<NS+1024,'Unexpected AAC tail')
    original=mix.reshape(30,48000,2);decoded=a[:NS].astype(np.float64).reshape(30,48000,2)
    per=[]
    for sec,(x,y) in enumerate(zip(original,decoded)):
        corr=float((x*y).sum()/np.sqrt((x*x).sum()*(y*y).sum()))
        nfft=131072
        xy=np.fft.irfft(np.fft.rfft(y.mean(1),nfft)*np.fft.rfft(x.mean(1),nfft).conj(),nfft)
        lag=int(np.argmax(np.r_[xy[-2048:],xy[:2049]]))-2048
        need(corr>.985 and lag==0,'AAC correlation or sample lag at s'+str(sec))
        per.append(dict(second=sec,rmsDBFS=db(np.sqrt((x*x).mean())),peakDBFS=db(np.abs(y).max()),lagSamples=lag,correlation=round(corr,6)))
    _,log=run(['-i',out/'brief-30s.mp4','-map','0:a:0','-af','ebur128=peak=true','-f','null','-'],True)
    v=log.split('Summary:')[-1]
    fields={key:float(re.search(p,v)[1]) for key,p in [('integratedLUFS',r'I:\s+([-\d.]+) LUFS'),('rangeLU',r'LRA:\s+([-\d.]+) LU'),('peakDBTP',r'Peak:\s+([-\d.]+) dBFS')]}
    need(fields['peakDBTP']<=-1,'Encoded peak')
    return dict(presentedSamplesPerChannel=NS,decodedBeforeEndTrim=len(a),aacTailPadding=len(a)-NS,
        identicalCleanDecode=True,minCorrelation=min(q['correlation'] for q in per),maxAbsoluteLagSamples=max(abs(q['lagSamples'])for q in per),**fields),per

def tiny(raw):
    need(len(raw)==N*160*90*3,'Decoded proxy length')
    return np.frombuffer(raw,np.uint8).reshape(N,90,160,3)
def reference(c):
    """Load the actual camera raster. Recompute all PNG receipts and compare the decoded clean edit."""
    b=read(c.out/'build.json');e=read(c.out/'edit/plates.json')
    need(b.get('reel')==c.archive,'Different source archive')
    need(len(e['frames'])==N,'Plate count')
    out=c.stages()/'check-input.rgb'
    command=['ffmpeg','-v','error','-nostdin','-xerror','-y','-threads','4','-framerate','24','-vcodec','png',
             '-f','image2pipe','-i','pipe:0','-filter_threads','2','-vf','format=rgb24,scale=160:90:flags=area,format=rgb24',
             '-fps_mode','passthrough','-f','rawvideo',str(out)]
    child=subprocess.Popen(command,stdin=subprocess.PIPE)
    h=hashlib.sha256()
    try:
        for i in range(N):
            data,d=c.source(i)
            need(e['frames'][i]==d,'Plate receipt '+str(i))
            child.stdin.write(data);h.update(d['sha256'].encode())
        child.stdin.close();need(child.wait()==0,'Source proxy decode')
    except BaseException:
        if child.poll() is None:child.kill()
        child.wait();raise
    need(h.hexdigest()==e['shaSequence']==b['shaSequence'],'Selected plate sequence')
    qr=tiny(out.read_bytes());out.unlink()
    return qr,dict(checkedNativeFrames=N,matchedReceipts=e['verified'],verifiedSequenceSHA256=h.hexdigest(),archive=c.archive)

def measures(a,b):
    diff=np.abs(a.astype(np.int16)-b.astype(np.int16)); frame=diff.mean((1,2,3))
    return dict(meanAbsolute8bit=round(float(frame.mean()),6),maxFrameMean=round(float(frame.max()),6),
                worstFrame=int(np.argmax(frame)),rms8bit=round(float(np.sqrt(np.mean(diff.astype('f8')**2))),6)),frame

def alpha_integrity(c):
    report=read(c.out/'edit/overlay.json')
    secPath=c.a.conform/'sections.json'; expected=[]
    if secPath.exists():
        sections={v['frame']:v for v in read(secPath)}
        for i,row in enumerate(c.rows):
            q=sections.get(row['srcFrame']);on=bool(q)
            need(report['frames'][i]['section']==on,'Cutaway label mismatch')
            if on:
                need((q['shot'],q['id'])==(row['shot'],row['id']),'Cutaway identity')
                expected.append(i)
        need(expected==list(range(483,528)),'Expected H12 cutaway')
    if not c.a.archive_titles:
        p=c.graphic();h=hashlib.sha256()
        for i in range(N):h.update(c.title(p,i).tobytes())
        p.check()
        need(h.hexdigest()==report['streamSHA256'],'Live title raster mismatch')
    ff=run(['-threads','2','-i',c.out/'titles-alpha.mov','-map','0:v:0','-filter_threads','2','-pix_fmt','rgba','-c:v','rawvideo','-f','hash','-hash','sha256','-']).decode().strip()
    need(ff.lower()=='sha256='+report['streamSHA256'],'Alpha decode mismatch')
    return dict(decodedRGBABytes=1920*1080*4*N,decodedRgbaSHA256=report['streamSHA256'],fontGlyphs=report['glyphCount'],
                comparedToLiveTypography=not c.a.archive_titles,verifiedCutawayFrames=len(expected))

def proxy(p):
    return tiny(run(['-threads','4','-i',p,'-map','0:v:0','-filter_threads','2','-vf',GRAY,
        '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']))

def fidelity(c):
    src,plates=reference(c);out=c.out
    clean=proxy(out/'brief-clean.mp4');full=proxy(out/'brief-30s.mp4')
    graph='[0:v]scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int:in_range=limited:in_color_matrix=bt709:out_range=full,format=rgb24[b];[1:v]format=rgba[a];[b][a]overlay=format=rgb:alpha=straight,format=rgb24,scale=160:90:flags=area,format=rgb24[q]'
    rebuilt=tiny(run(['-threads','4','-i',out/'brief-clean.mp4','-threads','2','-i',out/'titles-alpha.mov',
       '-filter_complex_threads','4','-filter_complex',graph,'-map','[q]','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']))
    cleanError,err=measures(src,clean);stackError,stk=measures(rebuilt,full)
    print('Proxy comparison',cleanError,stackError,flush=True)
    need(err.max()<1.75 and stk.max()<1.75,'Incorrect source/overlaid proxy')
    # A locked shot may quantize to the same small proxy. These are diagnostic values only.
    d=np.abs(np.diff(full.astype('i2'),axis=0)).mean((1,2,3))
    discontinuities=[dict(record=i,fromSource=c.indices[i-1],toSource=c.indices[i],
                          priorDay=c.rows[i-1]['sol'],nextDay=c.rows[i]['sol'],meanJump8bit=round(float(d[i-1]),5))
                      for i in range(1,N) if c.indices[i]!=c.indices[i-1]+1]
    frames=[dict(frame=i,src=c.indices[i],sol=c.rows[i]['sol'],sourceMAE=round(float(err[i]),6),recomposeMAE=round(float(stk[i]),6),
                 previousMAE=round(float(d[i-1]),6)if i else '')for i in range(N)]
    return dict(**plates,proxy=[160,90],cleanVsPlates=cleanError,viewVsCleanAndTitles=stackError,sourceCuts=discontinuities),frames

def sheets(c):
    qa=c.out/'qa';qa.mkdir(exist_ok=True)
    selection=[22,35,100,167,168,189,198,228,300,318,330,341,356,357,389,409,434,452,453,465,505,548,612,631,678,681,685,719]
    tasks=[('seconds.jpg','eq(mod(n,24),12)',420,'5x6'),
           ('details.jpg','+'.join('eq(n,%s)'%i for i in selection),500,'4x7'),
           ('joins.jpg','+'.join('eq(n,%s)'%(i+j)for i in [168,357,453]for j in [-2,-1,0,1]),460,'4x3')]
    for name,expr,dim,tiling in tasks:
        filt=f"select='{expr}',scale={dim}:-2:flags=lanczos+accurate_rnd+full_chroma_int,tile={tiling}:padding=2:margin=2:color=0x203330"
        run(['-y','-threads','4','-i',c.out/'brief-30s.mp4','-filter_threads','3','-vf',filt,'-frames:v','1','-q:v','2',qa/name])
    return {'seconds.jpg':list(range(12,720,24)),'details.jpg':selection,'joins.jpg':[i+j for i in (168,357,453)for j in (-2,-1,0,1)]}

def review_seconds(c,log,seconds,frames):
    observations=read(Path(__file__).with_name('observations.json'))
    need(len(observations)==30,'Per-second viewing guide')
    rows=[]
    for t in range(30):
        l,r=t*24,(t+1)*24;chunk=c.rows[l:r]
        src=[];shots=[];sols=[]
        for key,g in itertools.groupby(chunk,key=lambda q:q['part']):
            aa=list(g);src.append(str(aa[0]['srcFrame'])+'..'+str(aa[-1]['srcFrame']))
        for shot,g in itertools.groupby(chunk,key=lambda q:q['shot']):shots.append(shot)
        for sol,g in itertools.groupby(chunk,key=lambda q:q['sol']):sols.append(str(sol))
        speech=[q['zh-Hans'] for q in c.caps if q['in']<r and q['out']>l]
        sound=['%s@%s+%s'%(q['name'],q['frame'],q['sampleOffset'])for q in log['cues']if l<=q['frame']<r]
        rows.append(dict(second=t,dstIn=l,dstOut=r,srcInclusive=' / '.join(src),shots=' / '.join(shots),sols=' / '.join(sols),
                         captions=' '.join(speech),audioEvents=' | '.join(sound),guide=observations[t],
                         peakFrameSourceMAE=max(q['sourceMAE'] for q in frames[l:r]),peakFrameStackMAE=max(q['recomposeMAE']for q in frames[l:r]),
                         **{k:v for k,v in seconds[t].items() if k!='second'}))
    csvout(c.out/'qa/seconds.csv',rows)

def ledger(c):
    days=c.days
    power=[]
    for day in days[629:638]:
        q=day['ledger']['energy'];delta=q['close']-q['open']
        need(abs(q['open']+q['produced']-q['used']-q['spill']-q['close'])<1e-7,'Energy balance')
        if 631<=day['sol']<=636:
            need(abs(delta+716.2074212)<1e-6 and q['shortfall']==0,'Reserve draw')
        power.append(dict(sol=day['sol'],offline=day['offline'],open=q['open'],close=q['close'],netChange=round(delta,9),
                          generated=q['produced'],load=q['demand'],spill=q['spill'],unmet=q['shortfall']))
    event={e['id']:e for e in c.state['events']}
    mature=days[-1];food=mature['ledger']['food']
    need(mature['sol']==1000 and mature['mature']==12 and food['demand']>0,'Last-day ledger')
    need(days[966]['population']-days[965]['population']==16 and days[966]['ledger']['food']['delivered']==3000,'Last ship')
    out=dict(origin='data/state.json',sha256=digest(c.a.project/'data/state.json'),
             dayIndex='days[sol - 1]',model='模拟重建。机械动作按帧，人口、储量和供给占比按对应火星日的日结账。',
             first=dict(sol=1,active=days[0]['active'],population=days[0]['population']),
             E13=dict(event=event['E13'],unit='kWh',days=power),
             E18=dict(event=event['E18'],openingPeople=days[965]['population'],closingPeople=days[966]['population'],dryKg=days[966]['ledger']['food']['delivered']),
             sol1000=dict(people=mature['population'],modules=mature['moduleCount'],matureGreenhouses=mature['mature'],
                          producedKg=food['produced'],demandKg=food['demand'],localShare=food['produced']/food['demand'],shortfallKg=food['shortfall']))
    home0,home1=days[986:988]
    need(home1['commissioned']==['H12'] and home1['beds']-home0['beds']==12,'H12 inventory')
    out['housing']=dict(confirmedMatureOn983=days[982]['mature'],bedsSol987=home0['beds'],bedsSol988=home1['beds'],
                        commissionedSol988=home1['commissioned'],increasedBeds=home1['beds']-home0['beds'])
    write(c.out/'qa/ledger.json',out)
    return out['sol1000']

def write_hashes(out):
    text=[]
    for file in sorted(out.rglob('*')):
        if not file.is_file() or file.name.startswith('.') or file.name=='SHA256SUMS':continue
        if file.suffix in {'.json','.css','.js','.xml','.edl','.txt','.csv','.srt','.vtt','.ffmeta','.md','.otio','.html'}:
            raw=file.read_text(encoding='utf8')
            need(not any(('/'+t+'/') in raw for t in ['Users','home']) and 'file:'+'///' not in raw,'Nonportable path in '+file.name)
        text.append(digest(file)+'  '+file.relative_to(out).as_posix())
    (out/'SHA256SUMS').write_text('\n'.join(text)+'\n',encoding='utf8')

def main():
    a=arguments(True);c=Cut(a);out=c.out;qa=out/'qa';qa.mkdir(exist_ok=True)
    print('Checking sources, assembly and ledger',flush=True)
    doc=dict(runtime='30 s / 24p',frames=N,edit=metadata(c),sol1000=ledger(c))
    print('Checking original 24-bit stems, exported WAVs and AAC timing',flush=True)
    log=read(out/'edit/audio.json');doc['timing']=sound_timing(c,log)
    doc['stems'],mix=original_sound(c,log)
    doc['aac'],seconds=encoded_sound(c,mix)
    print('Checking every timestamp and the alpha channel',flush=True)
    doc['streams']={name:picture_pts(out/name)for name in ['brief-clean.mp4','brief-30s.mp4','titles-alpha.mov']}
    doc['typography']=alpha_integrity(c)
    print('Checking all 720 source images and 720 decoded composites',flush=True)
    doc['picture'],frames=fidelity(c);csvout(qa/'frames.csv',frames)
    review_seconds(c,log,seconds,frames);doc['contactSheets']=sheets(c)
    doc['limits']=['画面全帧逐张重算来源哈希，转码后的画面以 160 × 90 像素代理比对。','每句用 −42.5 dBFS 门限检查，另外逐句试听。','时间线核对结构、媒体、切点与轨长，未在商业剪辑软件中试导入。']
    doc['status']='PASS';write(qa/'accept.json',doc);write_hashes(out)
    print('PASS',doc['runtime'],doc['aac'],flush=True)
if __name__=='__main__':main()
