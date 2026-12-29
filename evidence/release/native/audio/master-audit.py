#!/usr/bin/env python3
"""Read-only native ProRes audit. Neither creates nor changes media.
Input order: ORIGINAL [INSERT RESULT]. See README.md for evidence and limits.
Python 3.9+, ffprobe, ffmpeg. No third-party Python packages.
"""
import argparse, csv, hashlib, json, os, re, struct, subprocess, sys
from pathlib import Path
from fractions import Fraction as F
from copy import deepcopy
from base64 import b64encode,b64decode
import io,zlib

FIRST, END, FULL = 2252,2300,3456
FPS, HZ, SPF = 24,48000,2000
DUR=FULL*SPF
PAGE='赤昼 / SOL 1000'
PINS={'master':'b356b1cc3ec7cba49f93388850ce3e6a07d649b2fae4ef6f6d56f822b6c7953b',
      'clean':'3e1d091c66856a6d0318f876c22cdac893c152dd8f72cffabee0c50b8517b9b7'}
PICKUPS={'master':'7622c016d737d2daedb122581f02f2aac44896511c12a7d46a3cd3c05189e703',
         'clean':'ba092ac7f349f908e7dfd63f1c212761450d5999a69a15f5a300bb7728d4288a'}
AUDIO_SHA='ea35b2c5316a82af239ddaec1623ae9ebee771b24223d98488acb67d838db48d'
REFERENCE_PINS={'master':'6aa8c5bab0da4cc2a4fe982bfe8648ec16e3e8095b748e3f71d411e2509be538','clean':'9afde9b8d2a66c02e4230ad3ff8f2271fb861a650ab77c756a7d0ed3133f3376'}
CHAP=[(0,'第一顶帐篷'),(384,'先耗电的温室'),(720,'熔岩管与水罐'),(1224,'失去阳光'),(1512,'制氧冗余'),
      (1872,'第二发射坪'),(2136,'六天储电试验'),(2590,'水回收率'),(2828,'第二次尘暴'),(3048,'最后一船'),(3264,'第 1000 日')]
READING='795a2f5149d6378b2e8abe0a4f61c31b9544ab3ae44a591ec28cbd0f86b1e3c6'
LINES=[(2205,2256,'基地正在用储备电。'),(2266,2301,'供电恢复了。')]
START,STOP=FIRST-2,END+3
COLOR={'codec_name':'prores','codec_tag_string':'apch','profile':'HQ','width':3840,'height':2160,'pix_fmt':'yuv422p10le',
       'color_range':'tv','color_primaries':'bt709','color_transfer':'bt709','color_space':'bt709','field_order':'progressive',
       'sample_aspect_ratio':'1:1','display_aspect_ratio':'16:9','has_b_frames':0}
AUDIO={'codec_name':'pcm_s24le','codec_type':'audio','codec_tag_string':'in24','sample_rate':'48000','channels':2,
       'channel_layout':'stereo','bits_per_sample':24,'time_base':'1/48000','duration_ts':DUR,'start_pts':0}
VIDEO_BYTES=3840*2160*4
class AuditError(ValueError):pass
def need(ok,why):
    if not ok:raise AuditError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def chain(rows):
    return sha(''.join(str(i)+' '+str(row)+'\n' for i,row in enumerate(rows)).encode())
def packed(obj):
    return sha(json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf8'))
def timecode(f):return f'{f//86400:02}:{(f//1440)%60:02}:{(f//24)%60:02}:{f%24:02}'
def checkkeys(data,expected,context):
    for k,v in expected.items():need(data.get(k)==v,f'{context}.{k} differs')
def run(cmd):
    res=subprocess.run([str(x) for x in cmd],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if res.returncode!=0 or res.stderr.strip():
        raise AuditError('probe or decode failed: '+res.stderr.decode('utf8','replace')[-350:])
    return res.stdout
def ffquery(args,path,options):
    return json.loads(run([args.probe,'-v','error','-protocol_whitelist','file,pipe',*options,'-of','json',path]))
def metadata(args,path):
    q=ffquery(args,path,['-show_format','-show_streams','-show_chapters','-show_data_hash','sha256'])
    q['format'].pop('filename',None)
    return q
def check_meta(q,n,edition):
    src=q['streams'];fmt=q['format'];ch=q.get('chapters',[])
    short=n!=FULL
    need(len(src)==fmt['nb_streams'] and src[0]['codec_type']=='video','stream count/order')
    checkkeys(src[0],COLOR,'video')
    v=src[0]
    need(F(v['avg_frame_rate'])==F(v['r_frame_rate'])==24 and int(v['nb_frames'])==n,'frame rate/count')
    if 'bits_per_raw_sample' in v:need(int(v['bits_per_raw_sample'])==10,'video depth')
    need(v['start_pts']==0 and F(v['time_base'])*v['duration_ts']==F(n,FPS),'video origin/duration')
    need(F(fmt['duration'])==F(n,FPS) and F(fmt['start_time'])==0,'container origin/duration')
    if short:
        need(not ch and (len(src)==1 or (len(src)==2 and src[1].get('codec_tag_string')=='tmcd' and src[1].get('codec_type')=='data')),'insert has auxiliary or audio track')
        for s in [fmt,*src]:
            if 'timecode' in s.get('tags',{}):need(s['tags']['timecode']==timecode(FIRST),'insert timecode')
        return
    need(len(src)==3 and [s['codec_type'] for s in src]==['video','audio','data'],'unexpected full-length track')
    need(v['time_base']=='1/48000','full-length video time base')
    checkkeys(src[1],AUDIO,'audio')
    checkkeys(src[2],dict(codec_tag_string='text',codec_name='bin_data',start_pts=0,duration_ts=DUR,time_base='1/48000'),'chapter track')
    need(int(src[1]['nb_frames'])==DUR and int(src[2]['nb_frames'])==len(CHAP),'sample count')
    need(fmt['tags']['title']==PAGE+(' · 无字' if edition=='clean' else ''),'wrong original edition')
    need(all('timecode' not in s.get('tags',{}) for s in [fmt,*src]),'new timecode')
    need(len(ch)==len(CHAP),'chapter count')
    for j,((f,name),row) in enumerate(zip(CHAP,ch)):
        edge=CHAP[j+1][0] if j+1<len(CHAP) else FULL
        need(row['tags']['title']==name and row['start']==f*SPF and row['end']==edge*SPF and row['time_base']=='1/48000','chapter '+str(j))
def stable_meta(q):
    def fixed(d):return {k:v for k,v in d.items()if k not in ('bit_rate','size','filename','probe_score')}
    return {'format':fixed(q['format']),'streams':[fixed(s) for s in q['streams']],'chapters':q.get('chapters',[])}
def be(fmt,b,at=0):return struct.unpack_from('>'+fmt,b,at)
def u32(b,at=0):return be('I',b,at)[0]
def boxes(b):
    out=[];off=0
    while off<len(b):
        need(off+8<=len(b),'partial atom')
        size,name=be('I4s',b,off);width=8
        if size==1:size=be('Q',b,off+8)[0];width=16
        need(width<=size<=len(b)-off,'atom size')
        out.append((name,b[off+width:off+size]));off+=size
    return out
def one(b,name):
    l=[data for k,data in boxes(b) if k==name]
    need(len(l)==1,'expected one '+str(name));return l[0]
def top(f):
    # Never read mdat into memory. All original samples must be accounted for.
    length=os.fstat(f.fileno()).st_size;at=0;outside={};ranges=[]
    while at<length:
        f.seek(at);raw=f.read(8);need(len(raw)==8,'truncated movie')
        size,k=be('I4s',raw);width=8
        if size==1:size=be('Q',f.read(8))[0];width=16
        need(width<=size<=length-at,'top-level atom size')
        if k==b'mdat':ranges.append((at+width,at+size))
        else:
            need(k not in outside and size<16*1024*1024,'unknown top-level structure')
            outside[k]=f.read(size-width)
        at+=size
    need(len(ranges)==1 and b'ftyp' in outside and b'moov' in outside,'expected one movie and one contiguous mdat')
    return outside,ranges[0]
def scale(b):
    need(b[0] in (0,1),'clock box version')
    return be('IQ' if b[0] else 'II',b,20 if b[0] else 12)
def entry(b,fmt):
    size=struct.calcsize('>'+fmt)
    need(len(b)==8+u32(b,4)*size,'table length')
    return list(struct.iter_unpack('>'+fmt,b[8:]))
def movie_tables(outside,piece):
    moov=outside[b'moov'];hz,dur=scale(one(moov,b'mvhd'));frames=48 if piece else FULL
    need(hz>0 and dur*FPS==hz*frames,'movie clock')
    if not piece:need(hz==HZ,'original movie timescale')
    chunks=[];descriptors=[];sizesByType={}
    immutable={'top':{k.hex():sha(v)for k,v in outside.items()if k!=b'moov'},'moov':[]}
    for k,t in boxes(moov):
        if k!=b'trak':immutable['moov'].append([k.hex(),sha(t)]);continue
        md=one(t,b'mdia');handler=one(md,b'hdlr')[8:12].decode('ascii')
        need(handler not in descriptors,'repeated track')
        descriptors.append(handler)
        scale_,ticks=scale(one(md,b'mdhd'))
        need(scale_>0 and ticks*FPS==scale_*frames,'track clock '+handler)
        if not piece:need(scale_==HZ,'track timescale '+handler)
        tk=one(t,b'tkhd');tkdur=be('Q'if tk[0]else'I',tk,28 if tk[0]else 20)[0]
        need(tkdur==dur,'track presentation window')
        if b'edts' in dict(boxes(t)):
            ed=one(one(t,b'edts'),b'elst')
            need(u32(ed,4)==1 and be('QqHH'if ed[0]else'IiHH',ed,8)==(dur,0,1,0),'edit window '+handler)
        mn=one(md,b'minf');st=one(mn,b'stbl')
        parts=dict(boxes(st))
        need(len(parts)==len(boxes(st)) and not {b'ctts',b'stss'}&set(parts),'composition delay or non-keyframes')
        sc=entry(parts[b'stsc'],'III');ts=entry(parts[b'stts'],'II')
        z=parts[b'stsz'];constant,count=be('II',z,4)
        need(len(z)==12+(0 if constant else 4*count) and count>0,'sample sizes '+handler)
        need(sum(n for n,t in ts)==count and sum(n*t for n,t in ts)==ticks,'duration table '+handler)
        if handler=='vide':need(count==frames and ts==[(frames,scale_//24)],'video clock table')
        if handler=='soun':need(count==DUR and constant==6 and ts==[(DUR,1)],'PCM clock table')
        if handler=='text':
            need(count==11 and ts==[(1,(right-left)*SPF) for left,right in zip([f for f,l in CHAP],[f for f,l in CHAP[1:]]+[FULL])],'chapter durations')
        if handler=='tmcd':need(piece and count==1,'timecode count')
        need(bool(b'stco'in parts)^bool(b'co64'in parts),'one offset table')
        offsets=entry(parts[b'co64'],'Q')if b'co64'in parts else entry(parts[b'stco'],'I')
        need(sc and sc[0][0]==1 and all(a<b for a,b in zip([i for i,_,_ in sc],[i for i,_,_ in sc[1:]]+[len(offsets)+1])),'sample-to-chunk runs')
        idx=0;sample=0
        for j,(offset,)in enumerate(offsets,1):
            if idx+1<len(sc) and j==sc[idx+1][0]:idx+=1
            _,number,description=sc[idx];need(number>0 and sample+number<=count and description==1,'chunk bounds')
            if handler=='soun':
                chunks.append((offset,number*6,handler,sample));sample+=number
            else:
                for _ in range(number):
                    n=constant or u32(z,12+4*sample)
                    chunks.append((offset,n,handler,sample));offset+=n;sample+=1
        need(sample==count,'sample coverage')
        sizesByType[handler]=count
        # Preserve every metadata atom apart from storage layout (validated above).
        extras=lambda b,skip:[[k.hex(),sha(v)]for k,v in boxes(b)if k not in skip]
        immutable['moov'].append([handler,extras(t,[b'mdia']),extras(md,[b'minf']),extras(mn,[b'stbl']),
                                  extras(st,[b'stco',b'co64',b'stsc',b'stsz'])])
    need(descriptors in ([['vide'],['vide','tmcd']]if piece else [['vide','soun','text']]),'physical track layout')
    return sorted(chunks),dict(movieHz=hz,ticks=dur,physicalTrackOrder=descriptors,counts=sizesByType,
                               metadataSHA256=packed(immutable),immutable=immutable)

def header_signature(raw,moov):
    # This edition has exactly one fast-start movie with a final 64-bit mdat.
    # Normalize ONLY values the proposed replacement can move. Every such
    # value is separately checked by the sample-table parser and raw reads.
    need(raw[-16:-8]==b'\x00\x00\x00\x01mdat','64-bit mdat header')
    buf=bytearray(raw)
    def clear(part,start,n):
        need(raw.count(part)==1 and 0<start<=len(part)-n,'ambiguous mutable range')
        at=raw.index(part)+start;buf[at:at+n]=bytes(n)
    buf[-8:]=bytes(8)
    for name,t in boxes(moov):
        if name!=b'trak':continue
        md=one(t,b'mdia');k=one(md,b'hdlr')[8:12]
        table=one(one(md,b'minf'),b'stbl')
        if k in (b'vide',b'soun'):
            offsets=one(table,b'co64');clear(offsets,8,len(offsets)-8)
        if k==b'vide':
            sizes=one(table,b'stsz')
            need(be('II',sizes,4)==(0,FULL),'indexed frame lengths')
            clear(sizes,12+FIRST*4,(END-FIRST)*4)
    return sha(buf)

def check_video_clock(p,i,tb):
    need(p['pts']==p['dts'] and p['pts']*tb==F(i,FPS) and p['duration']*tb==F(1,FPS),'video clock f'+str(i))
    need(p['flags'].startswith('K') and not set('DC')&set(p['flags']),'non-random-access or damaged video')

def check_prores(b,frame):
    need(len(b)>28 and len(b)==u32(b) and b[4:8]==b'icpf','invalid ProRes frame '+str(frame))
    need(be('HH',b,16)==(3840,2160) and b[20]&0xcc==0x80,'not 3840x2160 4:2:2 progressive f'+str(frame))
    need(b[22:25]==bytes([1,1,1]),'ProRes header BT.709 mismatch f'+str(frame))

def count_bits(n):
    return n.bit_count() if hasattr(int,'bit_count') else bin(n).count('1')
NX,NY=1024,160
NPIX=NX*NY
def decode_window(args,path,piece):
    a,z=(0,END-FIRST)if piece else(START,STOP)
    head=[args.ffmpeg,'-v','error','-nostdin','-xerror','-copyts','-ss',f'{a/24:.9f}',
          '-threads','3','-protocol_whitelist','file,pipe','-i',path,'-map','0:v:0',
          '-frames:v',str(z-a),'-threads','1','-an','-sn','-dn','-fps_mode','passthrough']
    framehash=run(head+['-c:v','rawvideo','-pix_fmt','+yuv422p10le','-f','framehash','-hash','sha256','pipe:1']).decode()
    need('#tb 0: 1/24' in framehash,'decoded frame clock')
    decoded={}
    for line in framehash.splitlines():
        if not line or line.startswith('#'):continue
        s,d,p,dur,n,h=[k.strip() for k in line.split(',')]
        i=len(decoded)+a
        need([int(x) for x in [s,d,p,dur,n]]==[0,i,i,1,VIDEO_BYTES] and re.fullmatch('[0-9a-f]{64}',h),'decoded PTS or native byte count')
        decoded[i+FIRST if piece else i]=h
    need(len(decoded)==z-a,'short window')
    crops=run(head+['-vf','crop=1024:160:1408:1860,extractplanes=y,format=gray','-f','rawvideo','pipe:1'])
    need(len(crops)==len(decoded)*NPIX,'crop byte count')
    table=bytes(int(v>210) for v in range(256))
    masks={j:int.from_bytes(crops[i*NPIX:(i+1)*NPIX].translate(table),'big')for i,j in enumerate(decoded)}
    return decoded,masks

def inspect(args,path,edition,piece=False,pinned=False):
    n=END-FIRST if piece else FULL
    stat=path.stat()
    meta=metadata(args,path);check_meta(meta,n,edition)
    need(int(meta['format']['size'])==stat.st_size,'reported file size')
    tb=F(meta['streams'][0]['time_base'])
    packets=ffquery(args,path,['-show_packets','-show_entries','packet=stream_index,pts,dts,duration,size,pos,flags'])['packets']
    vp=[p for p in packets if p['stream_index']==0]
    ap=[p for p in packets if not piece and p['stream_index']==1]
    need(len(vp)==n,'video packet count')
    ap_i=0;pcm=bytearray();texts=[];vid=[];physical=[];chapterTimes=[];timecodeSample=None
    with path.open('rb') as f:
        outside,(first,last)=top(f);chunks,mov=movie_tables(outside,piece)
        f.seek(0);prefix=f.read(first);fullhash=hashlib.sha256(prefix)
        if not piece:
            need(last==stat.st_size,'data after mdat')
            mov['headerBytes']=first
            mov['maskedHeaderSHA256']=header_signature(prefix,outside[b'moov'])
            mov['sequenceSHA256']=packed([[0 if k=='vide' and FIRST<=i<END else size,k,i] for pos,size,k,i in chunks])
        for pos,size,k,i in chunks:
            need(f.tell()==pos and 0<size<=64*1024*1024 and pos+size<=last,'missing or overlapping mdat payload')
            raw=f.read(size);fullhash.update(raw)
            physical.append([pos,size,k,i])
            if k=='vide':
                need(len(vid)==i,'video storage order')
                p=vp[i]
                need((int(p['pos']),int(p['size']))==(pos,size),'video sample table vs demux f'+str(i))
                check_video_clock(p,i,tb);check_prores(raw,i)
                vid.append(dict(frame=i,pos=pos,size=size,pts=p['pts'],dts=p['dts'],duration=p['duration'],flags=p['flags'],sha256=sha(raw)))
            elif k=='soun':
                need(i*6==len(pcm) and size%6==0,'audio storage order')
                pcm.extend(raw)
                j=0
                while j<size:
                    need(ap_i<len(ap),'missing PCM packets')
                    p=ap[ap_i];ap_i+=1
                    b=int(p['size'])
                    need(0<b<=size-j and int(p['pos'])==pos+j and b==6*p['duration'] and (p['pts']==p['dts']==i+j//6),'PCM position/time')
                    j+=b
            elif k=='text':
                need(len(texts)==i and raw[2:2+be('H',raw)[0]].decode('utf8')==CHAP[i][1],'chapter payload')
                texts.append(sha(raw));chapterTimes.append(CHAP[i][0])
            elif k=='tmcd':
                need(size==4 and u32(raw)==FIRST,'raw insert timecode')
                timecodeSample=u32(raw)
            else:raise AuditError('unknown track payload')
        need(f.tell()==last,'unindexed media')
        fullhash.update(f.read())
    digest=fullhash.hexdigest()
    if pinned:need(digest==PINS[edition],'original fingerprint mismatch')
    ah=None;blocks=[]
    if not piece:
        need(len(pcm)==6*DUR and ap_i==len(ap) and len(texts)==len(CHAP),'missing PCM or chapter samples')
        decoded=run([args.ffmpeg,'-v','error','-nostdin','-xerror','-protocol_whitelist','file,pipe','-i',path,
                     '-map','0:a:0','-vn','-sn','-dn','-c:a','pcm_s24le','-f','s24le','pipe:1'])
        need(pcm==decoded,'decoded s24le differs from PCM track')
        ah=sha(decoded);need(ah==AUDIO_SHA,'original PCM identity')
        blocks=[sha(decoded[t:t+SPF*6])for t in range(0,len(pcm),SPF*6)]
    window,masks=decode_window(args,path,piece)
    after=path.stat()
    need((stat.st_mtime_ns,stat.st_size,stat.st_ino)==(after.st_mtime_ns,after.st_size,after.st_ino),'input changed while checking')
    return dict(sha256=digest,bytes=stat.st_size,meta=stable_meta(meta),mov=mov,video=vid,pcmSHA256=ah,pcmBlocks=blocks,
                videoTimeBase=str(tb),pcmPackets=len(ap),pcmSamplesPerChannel=len(pcm)//6,
                pcmTimingSHA256=packed([[p['pts'],p['dts'],p['duration'],int(p['size'])] for p in ap]),
                chapterSamplesSHA256=texts,timecodeSample=timecodeSample,
                physicalLayoutSHA256=packed(physical),window=window,masks=masks)

def caption_scores(masks,ref,edition):
    # Measured on these specific two shots. This threshold is not OCR.
    scores={}
    for f,v in sorted(masks.items()):
        expected=next((j for j,(a,b,_) in enumerate(LINES) if a<=f<b and edition=='master'),None)
        count=count_bits(v)
        record={'expected':None if expected is None else LINES[expected][2],'pixels':count}
        if expected is None:
            need(count==0,'unexpected subtitle or bright background f'+str(f))
        else:
            pattern=ref[(FIRST,2266)[expected]]
            n=count_bits(pattern)
            need(8000<=n<=15100 and count>0,'missing subtitle f'+str(f))
            overlap=count_bits(pattern&v)
            union=count+n-overlap
            need(overlap*1000>=995*union,'unexpected caption mask f'+str(f))
            record.update(intersection=overlap,union=union,IoU=round(overlap/union,9))
        scores[f]=record
    return scores

def capsule(d):
    out={k:v for k,v in d.items() if k!='masks'}
    out['masks']={str(f):b64encode(zlib.compress(v.to_bytes(NPIX,'big'),9)).decode()for f,v in d['masks'].items()}
    return json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()+b'\n'
def load_capsule(path,edition):
    raw=path.read_bytes()
    need(sha(raw)==REFERENCE_PINS[edition],'reference file fingerprint')
    data=json.loads(raw)
    need(data['sha256']==PINS[edition] and data['pcmSHA256']==AUDIO_SHA,'foreign reference')
    data['masks']={int(f):int.from_bytes(zlib.decompress(b64decode(v)),'big')for f,v in data['masks'].items()}
    data['window']={int(f):v for f,v in data['window'].items()}
    return data

def video_key(p):
    return p['sha256'],p['size']
def time_key(p):
    return p['pts'],p['dts'],p['duration'],p['flags']
def weigh(old,clip):
    return sum(p['size'] for p in clip['video'])-sum(p['size']for p in old['video'][FIRST:END])
def check_insert(old,clip):
    need(len(clip['video'])==END-FIRST and clip['pcmSHA256']is None,'incorrect insert stream')
    need(clip['timecodeSample']==FIRST,'insert must carry original-position tmcd')
    need(clip['videoTimeBase']==old['videoTimeBase'],'different clock units')
    def decoder(s):
        require=sorted(set(COLOR)|{'codec_type','extradata_hash','bits_per_raw_sample','time_base','avg_frame_rate','r_frame_rate'})
        return {k:s['meta']['streams'][0].get(k) for k in require}
    need(decoder(old)==decoder(clip),'different decoder metadata')
    for j,p in enumerate(clip['video']):
        f=FIRST+j
        need(time_key(p)[:3]==(j*SPF,j*SPF,SPF) and p['frame']==j,'misaligned insert f'+str(f))
        need(old['video'][f]['sha256']!=p['sha256'],'insert equals old packet f'+str(f))
        need(old['window'][f]!=clip['window'][f],'insert equals old pixels f'+str(f))

def same_audio(old,new):
    need(old['pcmSHA256']==new['pcmSHA256']==AUDIO_SHA,'PCM payload changed')
    need(old['pcmBlocks']==new['pcmBlocks'] and len(new['pcmBlocks'])==FULL,'PCM alignment changed')
    need(old['pcmTimingSHA256']==new['pcmTimingSHA256'],'demux PCM packet timing changed')
def same_header(old,new,from_record=False):
    need(old['mov']==new['mov'],'MOV header or physical sample order changed')
    need(old['chapterSamplesSHA256']==new['chapterSamplesSHA256'],'chapter payload changed')
    if not from_record:need(old['meta']==new['meta'],'ffprobe semantically stable metadata changed')
    # In reference mode ffprobe versions can add fields. MOV atoms and sample
    # bytes are still checked exactly. Independent parsing covers all clocks.
    need(old['meta']['format']['tags']==new['meta']['format']['tags'],'format tags changed')
    need(old['meta']['chapters']==new['meta']['chapters'],'chapter clock or tags changed')
def compare(old,clip,new,from_record=False):
    check_insert(old,clip);same_audio(old,new);same_header(old,new,from_record)
    delta=weigh(old,clip)
    need(old['bytes']+delta==new['bytes'],'unexpected total byte count')
    need(len(new['video'])==len(old['video'])==FULL,'video count')
    shift=0
    for f,(o,n) in enumerate(zip(old['video'],new['video'])):
        inside=FIRST<=f<END
        ref=clip['video'][f-FIRST] if inside else o
        need(f==o['frame']==n['frame'] and time_key(o)==time_key(n),'clock mismatch f'+str(f))
        need(n['pos']==o['pos']+shift,'unexplained sample relocation f'+str(f))
        need(video_key(n)==video_key(ref),('insert mismatch'if inside else 'outside changed')+' f'+str(f))
        shift+=n['size']-o['size']
        if START<=f<STOP:
            need(new['window'][f]==(clip if inside else old)['window'][f],'decoded image mismatch f'+str(f))
    need(shift==delta,'wrong cumulative size change')
    return dict(unchangedVideoPackets=FULL-END+FIRST,replacedFromInsertPackets=END-FIRST,
                nativeDecodedCompared=STOP-START,unchangedPCMFramesPerChannel=DUR,unchangedPCMBlocks=FULL,
                unchangedChapters=len(CHAP),sizeDeltaBytes=delta,expectedResultBytes=old['bytes']+delta,
                allowedHeaderFields=['mdat.size64','vide.stsz[2252..2299]','vide.co64','soun.co64'],
                rawOutsideIntervalsInclusive=[[0,FIRST-1],[END,FULL-1]],verifiedResult=True)

def fixture(old,clip):
    # Comparator regression records only. Never write or synthesize any media.
    d=deepcopy(old)
    d['bytes']+=weigh(old,clip)
    shift=0
    for f,v in enumerate(d['video']):
        v['pos']+=shift
        if FIRST<=f<END:
            new=clip['video'][f-FIRST]
            shift+=new['size']-v['size']
            v.update(sha256=new['sha256'],size=new['size'])
    d['window'].update(clip['window']);d['masks'].update(clip['masks'])
    return d

def negative_tests(old,clip,edition,path,part,record):
    failures=[]
    def reject(name,fn,wanted):
        try:fn()
        except AuditError as e:
            need(wanted in str(e),name+' failed for the wrong reason: '+str(e))
            failures.append({'alteration':name,'rejectedBy':str(e)})
        else:raise AuditError('accepted negative control '+name)
    meta=old['meta']
    def meta_fault(name,mutate,why):
        m=deepcopy(meta);mutate(m)
        reject(name,lambda:check_meta(m,FULL,edition),why)
    meta_fault('144 s plus one millisecond',lambda q:q['format'].update(duration='144.001'),'container origin/duration')
    meta_fault('display primaries',lambda q:q['streams'][0].update(color_primaries='bt2020'),'video.color_primaries')
    meta_fault('4:2:0',lambda q:q['streams'][0].update(pix_fmt='yuv420p10le'),'video.pix_fmt')
    meta_fault('additional track',lambda q:q['streams'].append(q['streams'][1]),'stream count/order')
    meta_fault('inserted timecode tag',lambda q:q['format']['tags'].update(timecode='00:00:00:00'),'new timecode')
    meta_fault('chapter 7 starts one frame late',lambda q:q['chapters'][6].update(start=2137*SPF),'chapter 6')
    meta_fault('16-bit PCM',lambda q:q['streams'][1].update(bits_per_sample=16),'audio.bits_per_sample')
    meta_fault('delay PCM one sample',lambda q:q['streams'][1].update(start_pts=1),'audio.start_pts')
    packet=dict(old['video'][2300]);packet['pts']+=1
    reject('change one PTS tick',lambda:check_video_clock(packet,2300,F(1,HZ)),'video clock')
    audio=dict(old,pcmSHA256=sha(b'changed PCM'))
    reject('wrong PCM digest',lambda:same_audio(old,audio),'PCM payload')
    blocks=old['pcmBlocks'].copy();blocks[2252]=blocks[2251]
    reject('repeat a 2,000-sample block',lambda:same_audio(old,dict(old,pcmBlocks=blocks)),'PCM alignment')
    altered=deepcopy(old['mov']);altered['maskedHeaderSHA256']=sha(b'changed title')
    reject('nonmutable MOV header field',lambda:same_header(old,dict(old,mov=altered)),'MOV header')
    chapter=old['chapterSamplesSHA256'].copy();chapter[6]=sha(b'text')
    reject('changed chapter payload',lambda:same_header(old,dict(old,chapterSamplesSHA256=chapter)),'chapter payload')
    masks=old['masks'].copy()
    if edition=='master':
        masks[2256]=masks[2255]
        reject('carry caption into silence',lambda:caption_scores(masks,old['masks'],edition),'f2256')
        masks[2256]=0;masks[2266]=0
        reject('caption starts one frame late',lambda:caption_scores(masks,old['masks'],edition),'f2266')
        masks[2266]=old['masks'][2252]
        reject('wrong glyphs at restoration',lambda:caption_scores(masks,old['masks'],edition),'caption mask')
    else:
        masks[2266]=1
        reject('light pixel in clean subtitle region',lambda:caption_scores(masks,old['masks'],edition),'f2266')
    source=part if part else path
    if source is not None and (part or not record):
        with source.open('rb') as f:
            outside,span=top(f)
            video=one(one(one(next(data for k,data in boxes(outside[b'moov'])if k==b'trak'),b'mdia'),b'minf'),b'stbl')
            stts=one(video,b'stts');moov=outside[b'moov']
            need(moov.count(stts)>=1,'missing stts')
            fault=bytearray(moov);fault[moov.index(stts)+len(stts)-1]^=1
            bad=dict(outside);bad[b'moov']=bytes(fault)
            reject('flip one bit in original stts bytes',lambda:movie_tables(bad,part is not None),'duration table vide')
            pkt=(clip or old)['video'][0]
            f.seek(pkt['pos']);raw=bytearray(f.read(pkt['size']));raw[22]^=1
            reject('flip one bit in original ProRes primaries byte',lambda:check_prores(raw,0),'BT.709')
            raw[22]^=1;raw[4]^=1
            reject('corrupt actual icpf marker',lambda:check_prores(raw,0),'invalid ProRes frame')
    if clip:
        bad=deepcopy(clip['meta']);bad['streams'].append(meta['streams'][1]);bad['format']['nb_streams']+=1
        reject('insert carries sound',lambda:check_meta(bad,48,edition),'auxiliary or audio')
        reject('insert tmcd late',lambda:check_insert(old,dict(clip,timecodeSample=FIRST+1)),'tmcd')
        reject('insert off by one frame',lambda:check_insert(old,dict(clip,video=clip['video'][1:])),'insert stream')
        ok=fixture(old,clip);compare(old,clip,ok,record)
        for f in (2251,2252,2299,2300):
            vid=ok['video'].copy()
            vid[f]=dict(vid[f],sha256=sha(b'one changed frame'))
            reject('replace unexpected packet f'+str(f),lambda:compare(old,clip,dict(ok,video=vid),record),'f'+str(f))
        vid=ok['video'].copy();vid[2299]=dict(vid[2299],pos=vid[2299]['pos']+1)
        reject('co64 drifts by one byte',lambda:compare(old,clip,dict(ok,video=vid),record),'sample relocation')
        pix=ok['window'].copy();pix[2300]=pix[2299]
        reject('decode drifts over cut',lambda:compare(old,clip,dict(ok,window=pix),record),'decoded image')
        reject('one trailing byte',lambda:compare(old,clip,dict(ok,bytes=ok['bytes']+1),record),'total byte count')
    return dict(rejected=len(failures),controls=failures,
                scope='In-memory record changes and selected raw byte mutations only. No derived movies.')

def tools_version(binary):
    return run([binary,'-version']).decode('utf-8','replace').splitlines()[0].split()[2]
def receipt(d):
    keep=('sha256','bytes','meta','videoTimeBase','pcmSHA256','pcmTimingSHA256','pcmPackets','pcmSamplesPerChannel',
          'physicalLayoutSHA256','chapterSamplesSHA256','timecodeSample','window')
    return {**{k:d[k]for k in keep},'mov':{k:v for k,v in d['mov'].items()if k!='immutable'},
            'videoPackets':len(d['video']),'videoDigestListSHA256':chain(p['sha256']for p in d['video']),
            'videoPacketTimeAndSizeSHA256':packed([[p['pts'],p['dts'],p['duration'],p['size']] for p in d['video']]),
            'pcmBlockDigestListSHA256':chain(d['pcmBlocks'])if d['pcmBlocks']else None}
def csv_body(old,clip,new,scores):
    out=io.StringIO(newline='')
    w=csv.writer(out,lineterminator='\n')
    fields=['frame0','display24','pts48000','dts48000','duration48000','expectedSource','pcmFirst0','pcmEndExclusive','pcmSHA256',
            'originalOffset','originalBytes','originalProResSHA256','insertFrame0','insertOffset','insertBytes','insertProResSHA256',
            'resultOffset','resultBytes','resultProResSHA256','resultOffsetDelta','oldDecodedSHA256','insertDecodedSHA256','resultDecodedSHA256',
            'expectedCaption','brightPixels','maskIoU']
    w.writerow(fields)
    for f,p in enumerate(old['video']):
        i=clip['video'][f-FIRST] if clip and FIRST<=f<END else None
        r=new['video'][f]if new else None
        shown=scores.get(f,{})
        row=[f,timecode(f),p['pts'],p['dts'],p['duration'],'insert'if i else'original',f*SPF,(f+1)*SPF,old['pcmBlocks'][f],
             p['pos'],p['size'],p['sha256'],*( [i['frame'],i['pos'],i['size'],i['sha256']]if i else ['']*4 ),
             *( [r['pos'],r['size'],r['sha256'],r['pos']-p['pos']]if r else ['']*4 ),
             old['window'].get(f),clip['window'].get(f)if clip else None,new['window'].get(f)if new else None,
             shown.get('expected'),shown.get('pixels'),shown.get('IoU')]
        need(len(row)==len(fields),'CSV columns')
        w.writerow(row)
    return out.getvalue().encode()
def verify_reading(path):
    b=path.read_bytes()
    need(sha(b)==READING,'incorrect reading.json fingerprint')
    need([(a,b,text)for a,b,_,__,text in json.loads(b)if a<STOP and b>START]==LINES,'subtitle schedule')

def audit(args):
    files=[p for p in (args.original,args.insert,args.result,args.reading) if p]
    need(all(p.is_file()for p in files),'missing input file')
    outputs=[p for p in (args.json,args.csv,args.save_reference) if p]
    need(not args.reference or not args.save_reference,'cannot save a reference from a reference')
    need(len(set(p.resolve()for p in outputs))==len(outputs),'output names must differ')
    need(all(not p.exists() and p.parent.is_dir() for p in outputs),'choose new output names in an existing folder')
    mode='full-replacement' if args.result else 'insertion-only'if args.insert else 'baseline'
    if args.reading:verify_reading(args.reading)
    edition=args.edition
    old=load_capsule(args.original,edition)if args.reference else inspect(args,args.original,edition,pinned=True)
    captions={'original':caption_scores(old['masks'],old['masks'],edition)}
    report=dict(status='PASS',mode=mode,edition=edition,referenceMode='pinned record'if args.reference else 'read original MOV',
                frameIntervalInclusive=[FIRST,END-1],timeline24=[timecode(FIRST),timecode(END-1)],endExclusive24=timecode(END),
                referenceFileSHA256=REFERENCE_PINS[edition],auditorSHA256=sha(Path(__file__).read_bytes()),
                probe=tools_version(args.probe),decoder=tools_version(args.ffmpeg),original=receipt(old),
                reading={'expectedSHA256':READING,'fileVerified':bool(args.reading),'overlapCuesEndExclusive':LINES},
                glyphProbe={'rectangle':[1408,1860,NX,NY],'thresholdGray8Exclusive':210,'minimumIoU':0.995,
                            'masterReferenceFrames':[FIRST,2266],'data':captions},
                resultVerified=False,scope='Video packets, clock, physical MOV structure, full PCM, 53 native decoded frames, 2 caption masks. No semantic camera attribution.')
    clip=new=None
    if args.insert:
        clip=inspect(args,args.insert,edition,piece=True)
        check_insert(old,clip)
        captions['insert']=caption_scores(clip['masks'],old['masks'],edition)
        need(clip['sha256']==PICKUPS[edition],'insert fingerprint mismatch')
        report.update(insert=receipt(clip),predictedBytes=old['bytes']+weigh(old,clip))
    if args.result:
        new=inspect(args,args.result,edition)
        report['comparison']=compare(old,clip,new,args.reference)
        captions['result']=caption_scores(new['masks'],old['masks'],edition)
        report.update(result=receipt(new),resultVerified=True)
    if args.negative_tests:
        report['negativeTests']=negative_tests(old,clip,edition,args.original,args.insert,args.reference)
    data=csv_body(old,clip,new,captions.get('result',captions['original']))
    report['ledger']=dict(sha256=sha(data),rows=FULL,encoding='UTF-8',saved=bool(args.csv))
    if args.save_reference:
        snapshot=capsule(old)
        need(sha(snapshot)==REFERENCE_PINS[edition],'reference serialization differs from fixed release (use original probe/decoder versions)')
        with args.save_reference.open('xb')as stream:stream.write(snapshot)
    if args.csv:
        with args.csv.open('xb')as stream:stream.write(data)
    if args.json:
        content=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
        with args.json.open('xb')as stream:stream.write(content)
    return dict(status='PASS',edition=edition,mode=mode,originalEvidence=report['referenceMode'],
                resultSHA256=new['sha256'] if new else None,resultVerified=bool(new),
                negativeTestsRejected=report.get('negativeTests',{}).get('rejected'),ledgerSHA256=sha(data))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path,help='original MOV or historical reference JSON with --reference')
    p.add_argument('insert',nargs='?',type=Path,help='48-frame pickup MOV with source tmcd')
    p.add_argument('result',nargs='?',type=Path,help='resulting MOV')
    p.add_argument('--edition',choices=sorted(PINS),required=True)
    p.add_argument('--reference',action='store_true',help='original is the pinned historical reference, NOT a new MOV measurement')
    p.add_argument('--save-reference',type=Path,help='export the original record (must match pinned reference bytes)')
    p.add_argument('--negative-tests',action='store_true')
    p.add_argument('--reading',type=Path,help='add source film/reading.json identity and schedule check')
    p.add_argument('--json',type=Path,help='new receipt path')
    p.add_argument('--csv',type=Path,help='new 3456-row ledger path')
    p.add_argument('--ffmpeg',default=os.environ.get('FFMPEG','ffmpeg'))
    p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    try:
        print(json.dumps(audit(p.parse_args()),ensure_ascii=False))
    except (AuditError,ValueError,KeyError,IndexError,struct.error,OSError,ZeroDivisionError,TypeError)as e:
        print('FAIL: '+str(e),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
