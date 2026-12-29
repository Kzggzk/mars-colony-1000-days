#!/usr/bin/env python3
"""Create a new editable SOL 1000 4K timeline with one replacement and continuous PCM.
Run with regular Python. Blender is launched in a private offline profile twice.
"""
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,time
from pathlib import Path

HERE=Path(__file__).resolve().parent
IN,OUT,TOTAL=2252,2300,3456
CUTS={
 'master':{
    'source':(12199141366,'b356b1cc3ec7cba49f93388850ce3e6a07d649b2fae4ef6f6d56f822b6c7953b'),
    'insert':(181270459,'7622c016d737d2daedb122581f02f2aac44896511c12a7d46a3cd3c05189e703'),
    'reference':(12200236390,'d9ec23cf03131794de39e512d5d5fb640350119f1de05c70fc35396a314eb7ac'),
    'file':'Pickup-4K-Titles.mov'},
 'clean':{
    'source':(12192311856,'3e1d091c66856a6d0318f876c22cdac893c152dd8f72cffabee0c50b8517b9b7'),
    'insert':(181593627,'ba092ac7f349f908e7dfd63f1c212761450d5999a69a15f5a300bb7728d4288a'),
    'reference':(12188885968,'e6adb0f456e9e8f909a8fc514530ca15b49a92656f74a1f5193f1b7d5e6af7b7'),
    'file':'Pickup-4K.mov'}}
PCM='ea35b2c5316a82af239ddaec1623ae9ebee771b24223d98488acb67d838db48d'
CHAPTERS=[(0,'第一顶帐篷'),(384,'先耗电的温室'),(720,'熔岩管与水罐'),(1224,'失去阳光'),
          (1512,'制氧冗余'),(1872,'第二发射坪'),(2136,'六天储电试验'),(2590,'水回收率'),
          (2828,'第二次尘暴'),(3048,'最后一船'),(3264,'第 1000 日')]
LANES=['A1  原片 PCM · 48 kHz','V1  4K · 24p']
SEGMENTS=[('source',0,IN,0),('insert',IN,OUT,IN),('source',OUT,TOTAL,0)]
PROBES=[0,2250,2251,2252,2253,2265,2266,2276,2298,2299,2300,2301,3455]
def need(flag,reason):
    if not flag:raise ValueError(reason)
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb')as fp:
        for chunk in iter(lambda:fp.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def save(path,obj):
    with Path(path).open('x',encoding='utf-8')as fp:json.dump(obj,fp,ensure_ascii=False,indent=2,allow_nan=False);fp.write('\n')
def read(path):return json.loads(Path(path).read_bytes())
def relative(p,dest):
    return '//'+Path(os.path.relpath(p,dest.parent)).as_posix()
def path_of(strip):
    return strip.sound.filepath if strip.type=='SOUND' else strip.filepath
def limits(strip):return (strip.left_handle,strip.right_handle,strip.content_start)
def select_parts(s):
    lanes=list(s.sequence_editor.strips_all)
    shots=sorted((z for z in lanes if z.type=='MOVIE'),key=lambda x:x.left_handle)
    audio=[z for z in lanes if z.type=='SOUND']
    need(len(lanes)==4 and len(shots)==3 and len(audio)==1,'Unexpected number of strips')
    return shots,audio[0]
def make(B,s,paths,kind,dest):
    s.name='赤昼 · P07 · '+('有字' if kind=='master'else '无字')
    s.sequence_editor_clear();s.timeline_markers.clear()
    s.frame_start=0;s.frame_end=TOTAL-1;s.frame_step=1;s.use_preview_range=False
    r=s.render;r.fps=24;r.fps_base=1;r.resolution_x=3840;r.resolution_y=2160;r.resolution_percentage=100
    r.pixel_aspect_x=r.pixel_aspect_y=1;r.use_sequencer=True;r.use_overwrite=False;r.use_file_extension=True
    r.image_settings.media_type='VIDEO';r.image_settings.file_format='FFMPEG'
    enc=r.ffmpeg;enc.format='QUICKTIME';enc.codec='PRORES';enc.ffmpeg_prores_profile='422_HQ'
    enc.audio_codec='PCM';enc.audio_mixrate=48000;enc.audio_channels='STEREO'
    s.sequencer_colorspace_settings.name='sRGB'
    s.view_settings.view_transform='Standard';s.view_settings.look='None'
    s.view_settings.exposure=0;s.view_settings.gamma=1;r.dither_intensity=0;s.audio_volume=1
    s['edition']=kind;s['source_tc']='00:00:00:00';s['insert_tc']='00:01:33:20'
    s['insert_range']='[2252,2300) at 24 fps'
    t=s.sequence_editor_create()
    for i,name in enumerate(LANES,1):t.channels[i].name=name
    for f,title in CHAPTERS:s.timeline_markers.new(title,frame=f)
    edits=[]
    for i,(role,start,end,origin) in enumerate(SEGMENTS):
        p=paths[role]
        z=t.strips.new_movie(['原镜 0000–2251','P07  2252–2299','原镜 2300–3455'][i],str(p),2,origin)
        need(Path(z.filepath).is_absolute(),'Movie was not loaded from the selected file')
        z.left_handle=start;z.right_handle=end;z.channel=2
        z.blend_type='REPLACE';z.color_tag='COLOR_03' if role=='insert'else 'COLOR_05'
        z.colorspace_settings.name='sRGB';z.use_proxy=False;z.mute=False;z.select=(role=='insert')
        z['role']=role;edits.append((z,p))
    a=t.strips.new_sound('原混音 0000–3455',str(paths['source']),1,0)
    need(Path(a.sound.filepath).is_absolute(),'Sound was not loaded from the original movie')
    a.volume=1;a.pan=0;a.mute=False;a.select=False;a.show_waveform=True;a.color_tag='COLOR_04'
    a['role']='pcm';edits.append((a,paths['source']))
    t.active_strip=edits[1][0]
    # Re-link before saving. A fresh process will resolve all four against
    # the saved main file and independently verify the absolute destinations.
    for z,p in edits:
        rel=relative(p,dest)
        if z.type=='SOUND':z.sound.filepath=rel
        else:z.filepath=rel
        need(path_of(z)==rel,'Relative path exceeds the Blender field')
    s.frame_set(IN)
    for screen in B.data.screens:
        for area in screen.areas:
            for sp in area.spaces:
                if sp.type=='FILE_BROWSER' and sp.params:sp.params.directory=b'//'
                if sp.type=='SEQUENCE_EDITOR':
                    for prop,val in [('show_seconds',False),('show_markers',True),('use_proxies',False)]:
                        if hasattr(sp,prop):setattr(sp,prop,val)
    r.filepath='//exports/P07-'+kind
    need(not dest.exists(),'Output exists')
    result=B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=True,relative_remap=False)
    need('FINISHED'in result,'File was not saved')

def inspect(B,s,paths,kind):
    r=s.render;t=s.sequence_editor
    need((s.frame_start,s.frame_end,s.frame_step,r.fps,r.fps_base)==(0,3455,1,24,1),'Changed frame clock')
    need((r.resolution_x,r.resolution_y,r.resolution_percentage,r.pixel_aspect_x,r.pixel_aspect_y)==(3840,2160,100,1,1),'Shifted pixel grid')
    need(r.use_sequencer and s['edition']==kind and r.filepath.startswith('//'),'Wrong scene or render path')
    need((r.ffmpeg.format,r.ffmpeg.codec,r.ffmpeg.ffmpeg_prores_profile)==('QUICKTIME','PRORES','422_HQ'),'Output profile')
    need((r.ffmpeg.audio_codec,r.ffmpeg.audio_mixrate,r.ffmpeg.audio_channels,s.audio_volume)==('PCM',48000,'STEREO',1),'Audio preset')
    need([t.channels[i].name for i in [1,2]]==LANES,'Track names')
    need(s.view_settings.view_transform=='Standard' and s.sequencer_colorspace_settings.name=='sRGB','Color transform')
    need(sorted((m.frame,m.name)for m in s.timeline_markers)==CHAPTERS,'Chapter marks')
    shots,audio=select_parts(s);records=[]
    for z,(role,start,end,origin)in zip([*shots,audio],[*SEGMENTS,('source',0,TOTAL,0)]):
        url=path_of(z);p=Path(B.path.abspath(url))
        need(url.startswith('//') and p.is_file()and p.samefile(paths[role]),'Broken relative path '+z.name)
        need(not(z.mute or t.channels[z.channel].mute)and z.channel==(2 if z.type=='MOVIE'else 1),'Track assignment')
        need(limits(z)==(start,end,origin),'Moved source '+z.name+' '+str(limits(z)))
        need(z.content_duration==(48 if role=='insert'else TOTAL),'Wrong media duration')
        if z.type=='MOVIE':
            shape=z.elements[0];tr=z.transform
            need((shape.orig_width,shape.orig_height,z.fps)==(3840,2160,24),'Wrong movie size or rate')
            need((tr.scale_x,tr.scale_y,tr.offset_x,tr.offset_y,tr.rotation)==(1,1,0,0,0),'Strip transform')
            need(z.blend_type=='REPLACE' and z.blend_alpha==1 and not z.use_proxy and z.colorspace_settings.name=='sRGB','Picture blending or proxy')
        else:
            need((z.sound.channels,z.sound.samplerate,z.sound_offset,z.pan,z.volume)==('STEREO',48000,0,0,1),'Changed sound')
        records.append(dict(name=z.name,type=z.type,channel=z.channel,role=role,left=start,right=end,
                         sourceIn=start-origin,sourceOut=end-origin,relative=True))
    route=[]
    for f in range(TOTAL):
        z,=[q for q in shots if q.left_handle<=f<q.right_handle]
        index=int(f-z.content_start)
        expect=IN<=f<OUT
        need(index==(f-IN if expect else f) and z['role']==('insert' if expect else 'source'),'Wrong frame mapping')
        route.append([f,z['role'],index])
    return dict(version=B.app.version_string,frameCount=len(route),raster=[3840,2160],fps=24,chapters=CHAPTERS,
        tracks=LANES,strips=records,relativeMediaCount=4,sourceFrames=3408,insertFrames=48,
        mapSHA256=hashlib.sha256(json.dumps(route,separators=(',',':')).encode()).hexdigest(),
        display=s.display_settings.display_device,view=s.view_settings.view_transform,sequencer=s.sequencer_colorspace_settings.name,
        audioLane=dict(reference='source',frames=[0,TOTAL],sampleRate=48000,channels=2,volume=1,pan=0,sampleCount=6912000))

def prove(B,s,cfg,paths,tmp):
    import numpy as np
    def ff(*args):
        return subprocess.check_output([cfg['ffmpeg'],'-nostdin','-hide_banner','-v','error','-xerror',
            '-threads','2','-filter_threads','2',*map(str,args)])
    def sample(file,f):
        sec,offset=divmod(f,24)
        filt=(f'trim=start_frame={offset}:end_frame={offset+1},scale=3840:2160:flags=lanczos+accurate_rnd+full_chroma_int:'
              'in_color_matrix=bt709:in_range=limited:out_range=full,format=rgb24')
        b=ff('-ss',sec,'-i',file,'-map','0:v:0','-an','-vf',filt,'-frames:v',1,'-f','rawvideo','-')
        return np.frombuffer(b,'u1').reshape(2160,3840,3)
    def picture(f):
        stub=tmp/'probe.png'
        s.frame_set(f);s.render.filepath=str(stub)
        need('FINISHED'in B.ops.render.render(write_still=True),'Render failure')
        b=ff('-i',stub,'-pix_fmt','rgb24','-f','rawvideo','-')
        stub.unlink()
        return np.frombuffer(b,'u1').reshape(2160,3840,3)
    def marks(left,right):
        delta=left.astype('i2')-right
        # 16x16 area average: 3840x2160 -> 240x135, used only for the
        # tolerance metric. Every source pixel contributes to both measures.
        area=delta.reshape(135,16,240,16,3).mean((1,3),dtype='f4')
        mae=np.abs(area)
        return dict(nativeMAE=round(float(np.abs(delta).mean()),6),maxCodeError=int(np.max(np.abs(delta))),
           biasRGB=[round(float(v),6)for v in delta.mean((0,1))],areaMAE=round(float(mae.mean()),6),
           lowerBandMAE=round(float(mae[-35:].mean()),6),upperBandMAE=round(float(mae[:35].mean()),6))
    def audio():
        samples=TOTAL*2000
        dest=tmp/'mix.wav'
        B.context.view_layer.update();s.frame_set(0)
        op=B.ops.sound.mixdown('EXEC_DEFAULT',filepath=str(dest),check_existing=False,relative_path=False,
             accuracy=256,container='WAV',codec='PCM',channels='STEREO',format='S24',mixrate=48000)
        need('FINISHED'in op,'Blender mixdown')
        until=time.monotonic()+100
        while time.monotonic()<until:
            if dest.is_file()and dest.stat().st_size>=samples*6:
                with dest.open('rb')as fp:head=fp.read(8)
                if head[:4]==b'RIFF' and int.from_bytes(head[4:8],'little')+8==dest.stat().st_size:break
            time.sleep(.1)
        else:raise ValueError('Incomplete WAV')
        originals=[]
        for role in ['source','reference']:
            raw=ff('-i',paths[role],'-map','0:a:0','-c:a','copy','-f','s24le','-')
            need(len(raw)==samples*6 and hashlib.sha256(raw).hexdigest()==PCM,'Original / reference PCM mismatch')
            originals.append(hashlib.sha256(raw).hexdigest())
        def signed24(data):
            q=np.frombuffer(data,'u1').reshape(-1,3)
            return ((q[:,2].view('i1').astype('i4')<<16)|(q[:,1].astype('i4')<<8)|q[:,0]).reshape(-1,2)
        a=signed24(raw)
        wave=ff('-i',dest,'-map','0:a:0','-c:a','pcm_s24le','-f','s24le','-')
        b=signed24(wave);dest.unlink()
        need(samples<=len(b)<=samples+1024 and not np.any(b[samples:]),'Length or audible PCM tail')
        diff=b[:samples]-a
        peak=int(np.max(np.abs(diff)))
        lag=[]
        for frame in [0,IN,OUT,TOTAL-1]:
            start=max(16,min(samples-48016,frame*2000-24000))
            best=[]
            for channel in [0,1]:
                x=a[start:start+48000,channel].astype('f8')
                scores=[float(np.mean((x-b[start+i:start+i+48000,channel])**2)) for i in range(-8,9)]
                best.append(int(np.argmin(scores))-8)
            lag.append([frame,*best])
        print('PCM',peak,lag,flush=True)
        need(peak<=1 and all(l==r==0 for f,l,r in lag),'Mixdown peak or whole-sample shift')
        return dict(originalSHA256=originals[0],assembledSHA256=originals[1],blenderS24SHA256=hashlib.sha256(wave[:samples*6]).hexdigest(),
                    checkedSamplesPerChannel=samples,channels=2,mixPeakLSB=peak,mismatchedValues=int(np.count_nonzero(diff)),
                    extraSilentSamples=len(b)-samples,lagAtFrameLeftRight=lag)
    sound=audio()
    settings=s.render.image_settings
    settings.media_type='IMAGE';settings.file_format='PNG';settings.color_mode='RGB';settings.color_depth='8';settings.compression=12
    s.render.use_overwrite=True
    records=[]
    for f in PROBES:
        ref=sample(paths['reference'],f)
        image=picture(f)
        rec=marks(image,ref)
        rec.update(frame=f,role='insert' if IN<=f<OUT else 'source',sourceFrame=f-IN if IN<=f<OUT else f)
        if f in [IN-1,IN,OUT-1,OUT]:
            direct=sample(paths[rec['role']],rec['sourceFrame'])
            need(np.array_equal(ref,direct),'Assembly and selected source differ at '+str(f))
            rec['assemblyMatchesSelectedSource']=True
        if f==IN:original_render=image
        records.append(rec)
        print('FRAME',f,rec['nativeMAE'],rec['areaMAE'],flush=True)
    # Exercise an actual one-frame roll on reopened strips. Never save it.
    shots,pcm=select_parts(s)
    pcm_before=limits(pcm)
    shots[1].left_handle=IN+1;shots[0].right_handle=IN+1
    need(limits(shots[1])==(IN+1,OUT,IN) and limits(shots[0])==(0,IN+1,0),'Roll edit refused')
    modified=picture(IN)
    moved=marks(modified,sample(paths['source'],IN))
    contrast=marks(modified,original_render)
    need(contrast['areaMAE']>15 and moved['areaMAE']<1.25,'Roll failed to expose the original frame')
    shots[0].right_handle=IN;shots[1].left_handle=IN
    need(pcm_before==limits(pcm) and limits(shots[1])==(IN,OUT,IN),'Edit changed the audio')
    restored=picture(IN)
    need(np.array_equal(restored,original_render),'Restoring the edit did not restore the picture')
    high=max(z['areaMAE']for z in records);low=max(z['lowerBandMAE']for z in records);top=max(z['upperBandMAE']for z in records)
    need(high<1.25 and max(low,top)<2,f'Display mismatch area {high} top {top} bottom {low}')
    return dict(audioProof=sound,images=records,nativePixelsPerFrame=3840*2160,displayCodeBits=8,
             maxNativeMAE=max(z['nativeMAE']for z in records),worstAreaMAE=high,areaResolution=[240,135],
             worstUpperMAE=top,worstLowerMAE=low,
             rollTest=dict(changedCut=[IN,IN+1],newSource='source',holdAudio=True,revertedByteIdentical=True,
                           versusSource=moved,versusPickup=contrast))

def inside(file,action):
    import bpy as B
    cfg=read(file);paths={k:Path(v)for k,v in cfg['paths'].items()};dest=Path(cfg['dest']);scratch=Path(cfg['tmp'])
    need(B.app.version>=(5,2,0) and not B.app.online_access,'Use Blender 5.2+ in offline mode')
    os.chdir(dest.parent)
    if action=='create':
        make(B,B.context.scene,paths,cfg['kind'],dest)
        return
    B.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
    s=B.context.scene
    info=inspect(B,s,paths,cfg['kind'])
    if action=='proof':info.update(prove(B,s,cfg,paths,scratch))
    save(scratch/(action+'.json'),info)

def launch(exe,tmp,action):
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    for k in ('TMPDIR','TMP','TEMP','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS','XDG_CACHE_HOME'):
        item=tmp/k;item.mkdir(exist_ok=True);env[k]=str(item)
    cmd=[exe,'--background','--factory-startup','--offline-mode','--app-template','Video_Editing',
         '--disable-autoexec','--threads','2','--python-exit-code','5','--python',str(Path(__file__).resolve()),
         '--','__inside__',str(tmp/'job.json'),action]
    result=subprocess.run(cmd,cwd=tmp,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Blender '+action+' failed\n'+result.stdout[-2000:])
def identify(path,entry):
    need(path.is_file()and path.stat().st_size==entry[0] and sha(path)==entry[1],'Wrong input file or edition: '+path.name)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--kind',choices=('master','clean'),required=True)
    p.add_argument('--original',type=Path,required=True)
    p.add_argument('--insert',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--blender',default=os.environ.get('BLENDER_BIN'))
    p.add_argument('--check',action='store_true',help='Reopen an unmodified generated timeline. Save nothing to it.')
    p.add_argument('--reference',type=Path,help='Also render, mix and test the VSE against the locked assembled movie.')
    p.add_argument('--ffmpeg',default='ffmpeg')
    p.add_argument('--report',type=Path,help='Write a new portable JSON receipt')
    a=p.parse_args()
    recipe=CUTS[a.kind]
    exe=a.blender or shutil.which('blender')
    if not exe and sys.platform=='darwin':exe='/Applications/Blender.app/Contents/MacOS/Blender'
    need(exe and shutil.which(exe),'Set --blender to the Blender 5.2 executable')
    exe=str(Path(shutil.which(exe)).resolve())
    need(not a.out.is_symlink() and a.out.suffix=='.blend','Choose a .blend file')
    dest=a.out.resolve()
    need(dest.parent.is_dir(),'Create the output folder first')
    if a.check:need(dest.is_file(),'Missing blend')
    else:need(not dest.exists(),'Refusing to replace an existing project')
    if a.report:need(a.report.parent.is_dir()and not a.report.exists()and not a.report.is_symlink(),'New report path required')
    paths={'source':a.original.resolve(),'insert':(a.insert or HERE/recipe['file']).resolve()}
    if a.reference:paths['reference']=a.reference.resolve()
    for name in ['insert','source','reference']:
        if name in paths:identify(paths[name],recipe[name])
    if a.reference:need(shutil.which(a.ffmpeg),'Set --ffmpeg for the optional pixel and PCM proof')
    with tempfile.TemporaryDirectory(prefix='vse-work-',dir=dest.parent) as q:
        tmp=Path(q)
        cfg=dict(kind=a.kind,paths={k:str(v) for k,v in paths.items()},tmp=str(tmp),dest=str(dest),
                 ffmpeg=str(Path(shutil.which(a.ffmpeg)).resolve()) if a.reference else '')
        save(tmp/'job.json',cfg)
        if not a.check:launch(exe,tmp,'create')
        before=sha(dest)
        action='proof' if a.reference else 'open'
        launch(exe,tmp,action)
        need(sha(dest)==before,'Reopening changed the project')
        evidence=read(tmp/(action+'.json'))
        result=dict(status='PASS',kind=a.kind,mode='reopen' if a.check else 'create-reopen',
                    inputs={k:recipe[k][1]for k in paths},offline=True,blenderFileUnchanged=True,
                    verifierSHA256=sha(__file__),**evidence)
        if a.report:save(a.report,result)
        print('PASS',a.kind,'3456 frames / 11 chapters / original PCM / four relative media paths')
if __name__=='__main__':
    if '--' in sys.argv and sys.argv[sys.argv.index('--')+1]=='__inside__':
        _,job,action=sys.argv[sys.argv.index('--')+1:]
        inside(job,action)
    else:
        try:main()
        except (OSError,ValueError,RuntimeError) as e:
            print('FAILED',e,file=sys.stderr);sys.exit(2)
