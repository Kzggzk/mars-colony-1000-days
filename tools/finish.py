"""Generate a single 24p print directly from the native, signed PNGs.
Example from the repository root
  python3 -B tools/finish.py --plates work/plates --output work/master.mov
Use --profile prores-sw on systems without Apple ProRes acceleration.
"""
from pathlib import Path as P
import argparse,csv,hashlib,json,os,shutil,subprocess as sp,sys,time
from datetime import datetime,timezone

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for part in iter(lambda:f.read(1024**2),b''):h.update(part)
    return h.hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def clock():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')
def run():
    k=argparse.ArgumentParser()
    k.add_argument('--plates',type=P,required=True)
    k.add_argument('--profile',choices=['prores','prores-sw','hevc','hd','phone','preview'],default='prores')
    k.add_argument('--conform',type=P,default=P('.cache/conform'))
    k.add_argument('--sound',type=P,default=P('.cache/sound'))
    k.add_argument('--first',type=int,default=0)
    k.add_argument('--last',type=int,default=3455,help='inclusive')
    k.add_argument('--output',required=True,type=P)
    k.add_argument('--receipt',type=P)
    k.add_argument('--clean',action='store_true')
    k.add_argument('--overwrite',action='store_true')
    k.add_argument('--reuse-video',type=P,help='Bit-exact remux of an already verified, uncaptioned 4K print')
    k.add_argument('--reuse-receipt',type=P,help='Use the receipt that belongs to --reuse-video')
    k.add_argument('--probe',default='ffprobe')
    o=k.parse_args()
    movie=o.output
    master=o.profile.startswith('prores')
    high=master or o.profile=='hevc'
    fmt='mov' if high else 'mp4'
    reuse=o.reuse_video
    need(bool(o.reuse_receipt)==bool(reuse) and (not reuse or (o.clean and high)), 'Remux needs both reference files, a clean video and a high quality profile')
    need(movie.suffix.lower()=='.'+fmt,'Unexpected container. Expected .'+fmt)
    movie.parent.mkdir(exist_ok=True,parents=True)
    receipt=o.receipt or movie.with_suffix('.print.json')
    need(o.overwrite or (not movie.exists() and not receipt.exists()),'Choose a new print path or provide --overwrite')
    need(shutil.which(o.probe) and shutil.which('ffmpeg'),'Set --probe to ffprobe and install FFmpeg')
    tmp=movie.with_name(movie.stem+'.'+str(os.getpid())+'.partial.'+fmt)
    w,h=(1080,1920) if o.profile=='phone' else (3840,2160)
    W,H={'hd':(1920,1080),'preview':(1280,720)}.get(o.profile,(w,h))
    first,last=o.first,o.last
    n=last-first+1
    need(0<=first<=last<3456,'outside picture lock')
    all_frames=first==0 and last==3455
    src=o.conform/'frames.csv'
    with src.open(encoding='utf8') as f:rows=list(csv.DictReader(f))
    need(len(rows)==3456,'missing frames in conform')
    t0=time.monotonic()
    rpt=dict(status='started',utcStart=clock(),first=first,last=last,frames=n,profile=o.profile,clean=o.clean,width=W,height=H,inputSize=[w,h],fps=24,bytesPerChannelSample=3 if high else None)
    receipt.parent.mkdir(exist_ok=True,parents=True)
    def mark(state):
        rpt.update(status=state,utcUpdated=clock(),elapsed=round(time.monotonic()-t0,3))
        alt=receipt.with_suffix('.inprogress')
        alt.write_text(json.dumps(rpt,ensure_ascii=False,indent=2)+'\n')
        alt.replace(receipt)
    mark('checking')
    def obj(name):
        return json.loads((o.conform/name).read_text(encoding='utf-8'))
    shifts={k['frame']:k['shiftX_mm'] for k in obj('lens-shift.json')}
    sections={k['frame']:(k['shot'],k['id']) for k in obj('sections.json')}
    with (o.conform/'portrait.csv').open(encoding='utf-8',newline='') as f:
        upright=list(csv.DictReader(f))
    need(len(upright)==3456,'mobile transfer incomplete')
    sequence=hashlib.sha256()
    for i in range(first,last+1):
        pic=o.plates/('%05d.png'%i)
        rec=json.loads((o.plates/'records'/('%05d.json'%i)).read_text())
        r=rows[i]
        need(rec['verified'] and (rec['width'],rec['height'],rec['f'],rec['sol'],rec['shot'])==(w,h,i,int(r['sol']),r['shot']),f'Clock or size mismatch at frame {i}')
        cam=rec['cam']
        u=upright[i]
        need((int(u['frame']),u['shot'],u['sol'])==(i,r['shot'],r['sol']),'mobile frame alignment')
        need((i in sections)==bool(int(u['section']))==bool(cam.get('section')) and
             (i not in sections or sections[i]==(r['shot'],r['id'])),f'cutaway flag f{i}')
        need(rec['target']==r['id'] and rec['frameTime']==r['tc'] and
             [rec['crew'],rec['modules']]==[int(r['people']),int(r['modules'])],f'Object clock f{i}')
        lens,shift=(float(u['lens_mm']),float(u['shiftX_mm'])) if o.profile=='phone' else (float(r['lens_mm']),shifts.get(i,0))
        need(abs(cam['mm']-lens)<1e-8 and abs((cam.get('shiftX') or 0)-shift)<1e-8,f'Optics f{i}')
        need(max(abs(a-float(r[b])) for a,b in zip(cam['eye']+cam['at']+[cam['focus'],cam['aperture'],rec['phase']],
             ['x','y','z','tx','ty','tz','focus_m','fstop','phase']))<.51e-6,f'Pose f{i}')
        need(pic.stat().st_size==rec['bytes'] and sha(pic)==rec['sha256'],f'Re-render damaged plate {i}')
        sequence.update((str(i)+' '+rec['sha256']+'\n').encode())
    mix=o.sound/'mix.wav'
    doc=json.loads((o.sound/'mix.json').read_text())
    need(doc['tracks']['mix']['sha256']==sha(mix) and doc['samples']==3456*2000 and doc['sample_rate']==48000,'Invalid mix')
    stamps=[P(__file__),src,o.conform/'chapters.ffmeta',mix, P('data/state.json')]
    stamps+=[o.conform/k for k in ('portrait.csv','lens-shift.json','sections.json')]
    if not o.clean:
        stamps+=list(map(P,['tools/titles.py','film/reading.json','film/type/SolSans-Bold.otf','film/type/SolSans-Regular.otf']))
        stamps+=[o.conform/'identities.json',o.conform/'water-pair.json']
        if P('film/graphics.json').exists():stamps.append(P('film/graphics.json'))
    rpt['source']={p.name:sha(p) for p in stamps}
    rpt['plateListSha256']=sequence.hexdigest()
    rpt['ffmpeg']=sp.check_output(['ffmpeg','-version'],text=True).splitlines()[0].split(' Copyright')[0]
    cmd=['ffmpeg','-hide_banner','-v','error','-xerror','-nostdin','-n','-framerate','24','-start_number',str(first),'-i',str(o.plates/'%05d.png'),'-i',str(mix)]
    plate='[0:v]trim=end_frame=%d,setpts=PTS-STARTPTS,format=rgb24[base];'%n
    if not o.clean:
        cmd+=['-f','rawvideo','-pixel_format','rgba','-video_size',f'{w}x{h}','-framerate','24','-i','pipe:0']
        plate+='[base][2:v]overlay=x=0:y=0:format=rgb:shortest=1:alpha=straight[print];[print]'
    else:plate+='[base]'
    if all_frames:cmd+=['-f','ffmetadata','-i',str(o.conform/'chapters.ffmeta')]
    # The browser produces display-referred RGB, sRGB primaries. Preserve the
    # code values on the Rec.709 display target. Convert full to limited only
    # once, AFTER rendering the antialiased type in RGB.
    pixel={'prores':'p210le','prores-sw':'yuv422p10le','hevc':'yuv420p10le'}.get(o.profile,'yuv420p')
    plate+=f'scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709,format={pixel},setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out];'
    plate+=f'[1:a]atrim=start_sample={first*2000}:end_sample={(last+1)*2000},asetpts=PTS-STARTPTS[aud]'
    cmd+=['-filter_complex',plate,'-map','[out]','-map','[aud]','-map_metadata:g','-1','-map_chapters',str(2 if o.clean else 3) if all_frames else '-1']
    if master:
        cmd+=['-c:v','prores_videotoolbox' if o.profile=='prores' else 'prores_ks','-profile:v','3','-tag:v','apch','-bsf:v','prores_metadata=color_primaries=bt709:color_trc=bt709:colorspace=bt709']
        if o.profile=='prores-sw':cmd+=['-vendor','apl0','-threads','8']
    elif high:
        cmd+=['-c:v','libx265','-crf','15','-preset','medium','-x265-params','keyint=48:min-keyint=12:aq-mode=3:log-level=error:repeat-headers=0:colorprim=bt709:transfer=bt709:colormatrix=bt709','-tag:v','hvc1']
    else:
        cmd+=['-c:v','libx264','-crf','15' if o.profile!='preview' else '19','-preset','slow' if o.profile!='preview' else 'fast','-g','48','-profile:v','high','-level:v','4.1']
    cmd+=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-r','24','-fps_mode','cfr','-ar','48000','-ac','2','-c:a','pcm_s24le' if high else 'aac']
    if not high:cmd+=['-b:a','288k']
    cmd+=['-metadata','title=赤昼 / SOL 1000'+(' · 无字' if o.clean else ''),'-metadata','comment=Original simulated reconstruction. Sol 1 to Sol 1000.','-movie_timescale','48000','-video_track_timescale','48000','-movflags','+faststart+write_colr',str(tmp)]
    def bitstream(v):
        return sp.check_output(['ffmpeg','-v','error','-xerror','-i',str(v),'-map','0:v:0','-c:v','copy','-f','hash','-hash','sha256','-'],text=True).strip().split('=')[-1]
    if reuse:
        old=json.loads(o.reuse_receipt.read_text())
        need(all(old[x]==rpt[x] for x in ('first','last','frames','profile','clean','width','height','plateListSha256','fps')), 'Video source does not match verified plates')
        need(old['status']=='PASS' and sha(reuse)==old['sha256'] and reuse.stat().st_size==old['bytes'] and reuse.resolve()!=movie.resolve() and all_frames, 'Refusing to reuse unsigned, incomplete or overwritten material')
        rpt['retained']={'receiptSha256':sha(o.reuse_receipt),'fileSha256':old['sha256'],'elementaryVideoSha256':bitstream(reuse)}
        cmd=['ffmpeg','-hide_banner','-v','error','-xerror','-nostdin','-n','-i',str(reuse),'-i',str(mix),'-f','ffmetadata','-i',str(o.conform/'chapters.ffmeta'),
            '-map','0:v:0','-map','1:a:0','-map_metadata:g','-1','-map_chapters','2','-c','copy']+cmd[cmd.index('-metadata'):]
    rpt['encode']=cmd[cmd.index('-map') if reuse else cmd.index('-filter_complex'):-1]
    mark('encoding')
    print('encoding',first,last,o.profile,W,H,flush=True)
    overlay=None
    try:
        if not o.clean:
            overlay=sp.Popen([sys.executable,'-B','tools/titles.py','--width',str(w),'--height',str(h),'--first',str(first),'--last',str(last),'--conform',str(o.conform)],stdout=sp.PIPE)
        p=sp.Popen(cmd,stdin=overlay.stdout if overlay else sp.DEVNULL)
        if overlay:overlay.stdout.close()
        code=p.wait()
        need((overlay is None or overlay.wait()==0) and code==0,'Compositor or encoder failed')
        mark('decoding')
        probing=[o.probe,'-v','error','-count_frames','-show_entries','stream=codec_name,profile,pix_fmt,codec_tag_string,channels,bits_per_raw_sample,sample_rate,width,height,duration,nb_read_frames,r_frame_rate,color_range,color_primaries,color_transfer,color_space,start_time:chapter=start_time,end_time:chapter_tags=title','-of','json',str(tmp)]
        info=json.loads(sp.check_output(probing))
        rpt['streams']=info['streams']
        v,a=rpt['streams'][:2]
        need(int(v['nb_read_frames'])==n and v['r_frame_rate']=='24/1' and [v['width'],v['height']]==[W,H], 'Decoded frame count / size')
        need(all(v.get(y)=='bt709' for y in ('color_space','color_transfer','color_primaries')),'Missing Rec.709 tags')
        with open(tmp,'rb') as media:
            head=media.read(1048576)
            atom=b'colrnclc' if high else b'colrnclx'
            need(atom+bytes([0,1,0,1,0,1]) in head,'Missing Rec.709 movie atom')
            rpt['colourAtom']=atom.decode()+':1-1-1'
        need(v['pix_fmt']==('yuv422p10le' if master else pixel) and v['color_range']=='tv','Wrong raster or range')
        need(int(a['sample_rate'])==48000 and a['channels']==2,'Audio format')
        for ch in [v,a]:
            need(abs(float(ch['start_time']))<1e-7 and abs(float(ch['duration'])-n/24)<.000002,'Track origin/duration')
        if high:
            need(a['codec_name']=='pcm_s24le','Master requires PCM24')
            with __import__('wave').open(str(mix),'rb') as f:
                f.setpos(first*2000)
                ref=hashlib.sha256(f.readframes(n*2000)).hexdigest()
            z=sp.check_output(['ffmpeg','-v','error','-xerror','-i',str(tmp),'-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256','-'],text=True).strip().split('=')[-1]
            need(z==ref,'Decoded sound and master differ')
            rpt['audioPCM24Sha256']=ref
        if all_frames:
            cs=info['chapters']
            need(len(cs)==11 and len(cs)==(o.conform/'chapters.txt').read_text().count('\n'),'Chapter count')
            expected=[]
            for z in (o.conform/'chapters.ffmeta').read_text(encoding='utf8').split('[CHAPTER]')[1:]:
                meta=dict(t.split('=',1) for t in z.splitlines() if '=' in t)
                need(meta['TIMEBASE']=='1/24','Chapter units')
                expected.append((int(meta['START']),int(meta['END']),meta['title']))
            need(len(cs)==len(expected) and expected[0][0]==0 and expected[-1][1]==n,'Chapter limits')
            deviations=[]
            for i,(ch,(a,b,title)) in enumerate(zip(cs,expected)):
                need(ch.get('tags',{}).get('title')==title and title.strip(),f'Chapter {i+1} name')
                need(a<b and (i==0 or a==expected[i-1][1]),'Chapter continuity')
                for tag,f in (('start_time',a),('end_time',b)):
                    dt=abs(float(ch[tag])-f/24)
                    need(round(float(ch[tag])*24)==f and dt<=.000501,f'Chapter clock {tag}: {i}')
                    deviations.append(dt)
            rpt['chapterMaxErrorMs']=round(max(deviations)*1000,6)
            rpt['chapters']=cs
        if reuse:need(bitstream(tmp)==rpt['retained']['elementaryVideoSha256'],'Remux changed video bytes')
        for p in stamps:need(sha(p)==rpt['source'][p.name],'source changed '+p.name)
        rpt.update(sha256=sha(tmp),bytes=tmp.stat().st_size,file=movie.name)
        tmp.replace(movie);mark('PASS')
        print('PASS',movie.name,rpt['bytes'],rpt['sha256'])
    except BaseException as err:
        if overlay and overlay.poll() is None:overlay.terminate();overlay.wait()
        rpt['problem']=str(err).replace(str(P.cwd()),'.')[:300]
        mark('FAIL')
        raise
if __name__=='__main__':run()
