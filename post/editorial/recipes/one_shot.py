#!/usr/bin/env python3
"""Read-only source, editable fork, one lossless shot with source timecode, and an actual Blender return."""
from __future__ import annotations
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,datetime,hashlib,json,os,shutil,subprocess,time,wave
HERE=Path(__file__).resolve().parent
FPS=24
SPF=2000
DEFAULT='2 号取冰泵已停机。'
SOURCE='Mars-Text-zh-Hans.blend'
def need(x,s):
    if not x:raise ValueError(s)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def tc(n):return '%02d:%02d:%02d:%02d'%(n//86400,n//1440%60,n//24%60,n%24)
def digest(b):return hashlib.sha256(b).hexdigest()
def ff(*args):
    return subprocess.check_output(['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror',*map(str,args)])
def source(root):
    files={}
    for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        h,k=line.split('  ',1);p=root/k
        need(p.resolve().is_relative_to(root) and p.is_file() and not p.is_symlink(),'Incomplete archive or unexpected link')
        files[k]=sha(p);need(files[k]==h,'Changed input '+k)
    need(len(files)>10 and SOURCE in files,'Choose the extracted Mars-1000-Editorial folder')
    files['SHA256SUMS']=sha(root/'SHA256SUMS')
    return files
def stage():
    import bpy as B
    p=sys.argv.index('--');root=Path(sys.argv[p+1]);job=Path(sys.argv[p+2]);task=sys.argv[p+3]
    plan=read(job/'cut.json');a,b=plan['range'];s0,s1=plan['cueRange'];num=plan['cue'];name=plan['shot']
    def load(path):
        B.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
        B.context.preferences.filepaths.save_version=0
        B.context.preferences.system.memory_cache_limit=768
        scene=B.context.scene
        need((scene.frame_start,scene.frame_end,scene.render.fps,scene.render.fps_base)==(0,3455,24,1),'Timeline settings')
        need(scene['mars_audio']=='stems' and scene['mars_speech']=='zh-Hans','Expected a Chinese text project')
        need((scene.render.resolution_x,scene.render.resolution_y)==(1920,1080),'HD template only')
        return scene
    def write_copy(dest):
        need(not dest.exists(),'Choose a new destination')
        B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=False,relative_remap=True)
    def strips(scene):return list(scene.sequence_editor.strips_all)
    def cue(scene):
        z=next(x for x in strips(scene)if x.type=='TEXT' and x.get('cue')==num)
        need((z.left_handle,z.right_handle,z.channel)==(s0,s1,7)and not z.mute,'Wrong cue handles')
        return z
    def fingerprint(s,patched=False):
        parts=strips(s);need(len(parts)==218+int(patched),'Unexpected strips')
        row=[]
        for z in parts:
            if z.channel==8 and patched:continue
            if z.type=='TEXT':
                f=z.font.filepath
                extra=[z.get('cue'),z.text if z.get('cue')!=num else '*',z.font_size,list(z.location)]
            elif z.type=='MOVIE':f=z.filepath;extra=[z.blend_type,z.get('mars_shot')]
            else:
                need(z.type=='SOUND' and z.volume==1 and not z.mute,'Unexpected audio')
                f=z.sound.filepath;extra=[z.volume,z.pan]
            media=Path(B.path.abspath(f)).resolve()
            need(media.is_file() and media.is_relative_to(root),'Missing original media')
            row.append([z.name,z.type,z.channel,z.left_handle,z.right_handle,float(z.content_start),z.mute,media.relative_to(root).as_posix(),extra])
        need(sum(z.type=='SOUND'for z in parts)==4,'Embedded sound would be duplicated')
        need(sum(z.type=='TEXT'for z in parts)==30,'Intro or outro text lost')
        need(sum(z.get('mars_shot')==name and z.left_handle==a and z.right_handle==b for z in parts)==2,'Picture or graphic cut does not match')
        return digest(json.dumps(sorted(row),ensure_ascii=False).encode())
    def images(s,key):
        dest=job/'tests'/key;dest.mkdir(exist_ok=True,parents=True)
        s.render.image_settings.media_type='IMAGE';s.render.image_settings.file_format='PNG'
        s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8';s.render.image_settings.compression=5
        s.render.use_overwrite=True
        for f in range(max(0,a-1),min(3456,b+1)):
            s.frame_set(f);s.render.filepath=str(dest/('%04d.png'%f))
            need('FINISHED'in B.ops.render.render(write_still=True),'Cannot render frame '+str(f))
    def sound(s,key):
        target=job/'tests'/(key+'.wav')
        s.frame_start=a;s.frame_end=b-1;s.frame_set(a);B.context.view_layer.update()
        ok=B.ops.sound.mixdown('EXEC_DEFAULT',filepath=str(target),check_existing=False,relative_path=False,accuracy=256,
                       container='WAV',codec='PCM',channels='STEREO',format='S24',mixrate=48000)
        need('FINISHED'in ok,'Blender audio worker')
        end=time.monotonic()+90
        while time.monotonic()<end:
            if target.exists() and target.stat().st_size>=(b-a)*SPF*6:
                with target.open('rb')as f:head=f.read(8)
                if head[:4]==b'RIFF' and int.from_bytes(head[4:8],'little')+8==target.stat().st_size:return
            time.sleep(.05)
        raise ValueError('No complete mixdown')
    original=root/SOURCE
    if task=='change':
        s=load(original);old=fingerprint(s)
        need(cue(s).text==plan['before'],'Locked wording changed')
        # Fork before editing. The original is only ever opened and rendered.
        write_copy(job/'edit.blend')
        s=load(job/'edit.blend');need(fingerprint(s)==old,'Copy changed clock')
        z=cue(s);z.text=plan['after']
        for x in strips(s):x.select=x==z
        s.sequence_editor.active_strip=z;s.frame_set((s0+s1)//2)
        B.ops.wm.save_as_mainfile(filepath=str(job/'edit.blend'),check_existing=False,compress=False,relative_remap=False)
        s=load(job/'edit.blend');need(fingerprint(s)==old and cue(s).text==plan['after'],'Changed more than the selected caption')
        save(job/'tests/edited.json',dict(blender=B.app.version_string,unchangedLayout=old,words=cue(s).text,otherStrips=217))
        images(s,'new');sound(s,'new')
    elif task=='return':
        old=read(job/'tests/edited.json')['unchangedLayout']
        s=load(original);need(fingerprint(s)==old and cue(s).text==plan['before'],'Original was touched')
        write_copy(job/'return.blend')
        s=load(job/'return.blend')
        images(s,'old')
        # Reopen after the test render so PNG settings are never saved into either editable project.
        s=load(job/'return.blend')
        patch=s.sequence_editor.strips.new_movie('V4 · '+name+' · 回套','//insert.mov',8,a)
        patch.blend_type='REPLACE';patch.color_tag='COLOR_03'
        s.sequence_editor.channels[8].name='V4 · 局部回套'
        for x in strips(s):x.select=x==patch
        s.sequence_editor.active_strip=patch;s.frame_set((s0+s1)//2)
        B.ops.wm.save_as_mainfile(filepath=str(job/'return.blend'),check_existing=False,compress=False,relative_remap=False)
        s=load(job/'return.blend')
        patch=next(x for x in strips(s)if x.channel==8)
        need((patch.left_handle,patch.right_handle,patch.fps,patch.blend_type)==(a,b,24,'REPLACE'),'Reinserted cut shifted')
        need(fingerprint(s,True)==old and cue(s).text==plan['before'],'Original strips changed')
        save(job/'tests/reopen.json',dict(unchangedLayout=old,returnedChannel=patch.channel,range=[patch.left_handle,patch.right_handle],activeSounds=4))
        images(s,'return');sound(s,'return')
    else:raise ValueError('Unknown operation')
def launch(a,task):
    base=a.out/'tests';env=os.environ.copy()
    for key in ('TMPDIR','TEMP','TMP','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS','XDG_CACHE_HOME'):
        folder=base/'runtime'/key;folder.mkdir(parents=True,exist_ok=True);env[key]=str(folder)
    args=[a.blender,'--background','--factory-startup','--offline-mode','--app-template','Video_Editing','--disable-autoexec','-t','4',
          '--python-exit-code','1','-P',str(Path(__file__).resolve()),'--',str(a.package),str(a.out),task]
    print('Blender •',task,flush=True)
    with (base/(task+'.log')).open('wb')as f:
        r=subprocess.run(args,env=env,stdout=f,stderr=subprocess.STDOUT)
    need(not r.returncode,'Blender failed. Inspect tests/'+task+'.log')
def compare_pcm(job,key,reference):
    actual=ff('-i',job/'tests'/(key+'.wav'),'-map','0:a:0','-f','s24le','-')
    extra=actual[len(reference):]
    # A partial Blender mix can include samples beyond the out point in its final worker block.
    # They are not assumed silent. Discard only after the complete intended range matches exactly.
    need(actual[:len(reference)]==reference and len(extra)<1024*6 and len(extra)%6==0,'Difference in stem mixdown '+key)
    return dict(samplesPerChannel=len(extra)//6,nonzero=any(extra),discardedSHA256=digest(extra))
def frames(job,plan):
    import numpy as np
    from PIL import Image
    a,b=plan['range'];i,j=plan['cueRange']
    changed=[];raw=hashlib.sha256();above=0;rows=[]
    def get(role,f):
        with Image.open(job/'tests'/role/('%04d.png'%f))as im:return np.asarray(im.convert('RGB'))
    for n in range(max(0,a-1),min(3456,b+1)):
        ref=get('old',n);new=get('new',n);ret=get('return',n)
        need(ref.shape==(1080,1920,3) and np.array_equal(new,ret),'Patch mismatch at frame '+str(n))
        if a<=n<b:raw.update(new.tobytes())
        y,x=np.where((ref!=new).any(axis=2))
        if len(x):
            need(y.min()>875 and y.max()<1050 and x.min()>80 and x.max()<1840,'Text outside safe area')
            changed.append(n);above=max(above,len(x))
        rows.append([n,len(x),digest(ret.tobytes())])
    need(changed==list(range(i,j)),'A frame outside the selected cue was modified')
    decoded=ff('-i',job/'insert.mov','-map','0:v','-f','hash','-hash','sha256','-c:v','rawvideo','-pix_fmt','rgb24','-').decode().split('=')[-1].strip()
    need(decoded==raw.hexdigest(),'Lossless master did not round-trip')
    return dict(changedFrames=len(changed),changedRange=[i,j],unchangedWithinShot=(b-a)-len(changed),
        unchangedNeighbors=[n for n in [a-1,b]if 0<=n<3456],peakChangedPixels=above,allOutsideCaptionUnchanged=True,
        matchedReturnFrames=len(rows),rgbSHA256=decoded,frameAudit=rows)
def main(a):
    root=a.package=a.package.resolve();job=a.out=a.out.resolve()
    need(not job.exists()and not job.is_relative_to(root),'Use a new output folder outside the source package')
    need(a.blender and shutil.which(a.blender)and shutil.which('ffmpeg')and shutil.which(a.probe),'Set --blender, ffmpeg on PATH and --probe')
    import numpy
    from PIL import ImageFont
    from fontTools.ttLib import TTFont
    stamp=source(root);data=read(root/'edit/timeline.json')
    s=next((q for q in data['shots']if q['shot']==a.shot),None)
    need(s is not None,'Unknown shot')
    first,last=s['start'],s['end'];n=last-first
    need(1<=a.cue<=30,'Choose one of the 30 cues')
    start,stop,_,_,old=data['speech'][a.cue-1]
    need(first<=start<stop<=last,'The single caption must fit inside the selected shot')
    text=a.text.strip();need(text and text!=old and '\n'not in text,'Enter a different single line')
    font=root/'source/film/type/SolSans-Regular.otf'
    missing=set(text)-set(map(chr,TTFont(font).getBestCmap()))
    need(not missing,'Missing glyphs '+''.join(sorted(missing)))
    need(ImageFont.truetype(str(font),44).getlength(text)<1610,'Shorten the new line')
    job.mkdir(parents=True);(job/'tests').mkdir()
    plan=dict(shot=a.shot,range=[first,last],exclusiveEnd=True,tcIn=tc(first),tcOut=tc(last),fps=24,cue=a.cue,
              cueRange=[start,stop],before=old,after=text,sourceSOL=[s['firstSol'],s['lastSol']],samples=[first*SPF,last*SPF])
    save(job/'cut.json',plan)
    launch(a,'change')
    with wave.open(str(root/'media/mix.wav'),'rb')as w:
        w.setpos(first*SPF);pcm=w.readframes(n*SPF)
    need(len(pcm)==6*n*SPF,'Truncated source audio')
    extra=compare_pcm(job,'new',pcm)
    ff('-n','-framerate','24','-start_number',first,'-i',job/'tests/new/%04d.png','-i',job/'tests/new.wav',
       '-filter_complex',f'[0:v]trim=end_frame={n},setpts=PTS-STARTPTS,format=rgb24[v];[1:a]atrim=end_sample={n*SPF},asetpts=PTS-STARTPTS[a]',
       '-map','[v]','-map','[a]','-map_metadata','-1','-r','24','-fps_mode','cfr','-c:v','qtrle','-g','12','-pix_fmt','rgb24','-c:a','pcm_s24le','-ar','48000',
       '-video_track_timescale','48000','-movie_timescale','48000','-timecode',tc(first),'-movflags','+faststart',job/'insert.mov')
    record=json.loads(subprocess.check_output([a.probe,'-v','error','-count_frames','-show_entries','stream=codec_type,codec_name,width,height,r_frame_rate,start_time,duration,sample_rate,channels,nb_read_frames:stream_tags=timecode','-of','json',str(job/'insert.mov')]))
    v,aud=record['streams'][:2]
    need((v['width'],v['height'],v['r_frame_rate'],int(v['nb_read_frames']))==(1920,1080,'24/1',n),'Decoded shot count')
    need((aud['codec_name'],aud['sample_rate'],aud['channels'])==('pcm_s24le','48000',2),'Unexpected audio format')
    need(all(abs(float(t['duration'])-n/24)<.000002 and float(t['start_time'])==0 for t in (v,aud)),'Trim mismatch')
    need(any(z.get('tags',{}).get('timecode')==tc(first)for z in record['streams']),'Missing original source timecode')
    need(ff('-i',job/'insert.mov','-map','0:a','-f','s24le','-')==pcm,'Embedded PCM altered')
    launch(a,'return')
    extra2=compare_pcm(job,'return',pcm)
    test=frames(job,plan)
    ff('-n','-i',job/'insert.mov','-map','0:v:0','-map','0:a:0','-map_metadata','-1','-map_chapters','-1',
       '-vf','scale=1280:720:flags=lanczos:out_color_matrix=bt709:in_range=full:out_range=limited,format=yuv420p',
       '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-write_tmcd','0',
       '-c:v','libx264','-preset','fast','-crf','16','-maxrate','5000k','-bufsize','5000k','-c:a','aac','-b:a','224k',
       '-video_track_timescale','48000','-movflags','+faststart',job/'preview.mp4')
    need(source(root)==stamp,'Original package was touched')
    evidence=dict(status='PASS',plan=plan,sourceManifest=stamp['SHA256SUMS'],sourceBlend=stamp[SOURCE],originalFilesRechecked=len(stamp),
         edited=read(job/'tests/edited.json'),reopen=read(job/'tests/reopen.json'),pictures=test,decoded=record,
         audio=dict(samplesPerChannel=n*SPF,peakErrorLSB=0,pcm24SHA256=digest(pcm),discardedOutsideRange=[extra,extra2]),
         outputs={p:dict(bytes=(job/p).stat().st_size,sha256=sha(job/p))for p in ['insert.mov','preview.mp4','edit.blend','return.blend']})
    save(job/'verified.json',evidence)
    print('PASS',n,'frames',test['changedFrames'],'caption changes, source and return verified')
if __name__=='__main__':
    if '--python-exit-code'in sys.argv and '--'in sys.argv:stage()
    else:
        p=argparse.ArgumentParser();p.add_argument('--package',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
        p.add_argument('--blender',default=os.environ.get('BLENDER_BIN')or shutil.which('blender'))
        p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
        p.add_argument('--shot',default='13B');p.add_argument('--cue',type=int,default=12);p.add_argument('--text',default=DEFAULT)
        main(p.parse_args())
