"""Open a saved Blender edit, inspect every section and mix down the actual sequencer."""
import sys,time
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vse import *
def media_info(base,path):
    return Path(B.path.abspath(path)).resolve()
def readback(s,root,native=None,except_test=False,overlay=None,live=False):
    tm=extract(root);active=s['mars_audio'];tracks=names(active);v0=len(tracks)+1
    expected=(3840,2160)if native else(1920,1080)
    require((s.frame_start,s.frame_end,s.render.fps,s.render.fps_base)==(0,3455,24,1.0),'Frame clock')
    require((s.render.resolution_x,s.render.resolution_y)==expected and s.render.resolution_percentage==100,'Raster')
    require(s.render.ffmpeg.audio_channels=='STEREO' and s.render.ffmpeg.audio_mixrate==48000 and s.audio_volume==1.0,'Audio project')
    require(s.render.use_sequencer and s.view_settings.view_transform=='Standard' and s.sequencer_colorspace_settings.name=='sRGB','Color')
    markers=sorted((x.frame,x.name)for x in s.timeline_markers)
    require(markers==[(m['start'],m['title'])for m in tm['chapters']],'Chapter markers')
    parts=[z for z in strips(s)if not(live and z.type=='TEXT')];audios={};groups={}
    for z in parts:
        require(z.type in ('MOVIE','SOUND'),'Unexpected strip')
        layer=z['mars_layer'];require(not z.mute or (except_test and z.type=='MOVIE' and z['mars_shot']=='40B' and layer=='ink'),'Muted strip '+z.name)
        url=source_path(z);require(url.startswith('//'),'Absolute reference '+z.name)
        p=media_info(root,url);require(p.is_file(),'Missing '+p.name)
        require(not s.sequence_editor.channels[z.channel].mute,'Muted channel '+z.name)
        if z.type=='MOVIE':
            require(layer in ('main','ink'),'Bad movie layer')
            groups.setdefault(layer,[]).append(z)
            expectedPath=(native if native else root/PROXY) if layer=='main' else (overlay or (root/UHD if native else root/HD))
            require(p==expectedPath.resolve(),'Wrong source path '+p.name)
            require(z.content_duration==FRAMES and z.fps==24,'Media duration '+z.name)
            el=z.elements[0]
            require((el.orig_width,el.orig_height)==expected,'Strip dimensions '+z.name+' '+str([el.orig_width,el.orig_height]))
            if layer=='ink':require(z.alpha_mode=='STRAIGHT'and z.blend_type=='ALPHA_OVER'and z.blend_alpha==1.0,'Wrong alpha mode')
            else:require(z.blend_type=='REPLACE','Picture blend')
            require(z.transform.scale_x==z.transform.scale_y==1 and z.transform.offset_x==z.transform.offset_y==0,'Unexpected transform')
        else:
            require(layer in tracks and layer not in audios,'Duplicate or unexpected audio')
            require(p==(root/wavefile(layer)).resolve(),'Sound path')
            require(z.sound.channels=='STEREO' and z.sound.samplerate==48000 and z.sound_offset==0,'Sound format')
            require(z.pan==0 and z.volume==(.5 if except_test and layer=='foley'else 1.0),'Mix gain')
            require(handles(z)==(0,FRAMES,0) and z.content_duration==FRAMES,'Audio shift')
            audios[layer]=dict(channel=z.channel,volume=z.volume,pan=z.pan,samples=NS,sha256=sha(p))
    require(sorted(tracks)==sorted(audios),'Wrong audio mode')
    rows=[]
    for j,k in enumerate(('main','ink')):
        g=sorted(groups[k],key=lambda z:z.left_handle)
        require(len(g)==92,'Missing clips')
        for z,shot in zip(g,tm['shots']):
            require(z['mars_shot']==shot['shot'] and z.channel==v0+j,'Shot order')
            l,r,o=handles(z)
            require((l,r,o)==(shot['start'],shot['end'],-4 if except_test and k=='main' and shot['shot']=='28A'else 0),'Clip timing '+z.name+' '+str([l,r,o]))
            rows.append([k,z['mars_shot'],l,r,int(l-o),z.channel])
    return dict(blender=B.app.version_string,raster=expected,frames=FRAMES,mode=active,tracks=audios,videoCounts=[len(groups[k])for k in ('main','ink')],
                markers=markers,trimDigest=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest(),
                matchedStrips=len(parts),relativeCount=len(parts),modifiedTest=except_test)
def print_sound(s,dest,what):
    tracks=[z for z in strips(s)if z.type=='SOUND']
    require(what=='sum' or what in [z['mars_layer']for z in tracks],'Missing solo channel')
    # One mix job per Blender invocation. The interactive job manager is absent in background mode.
    for k in [what]:
        for z in tracks:z.mute=k not in ('sum',z['mars_layer'])
        p=dest/(k+'.wav')
        B.context.view_layer.update();s.frame_set(0)
        if p.exists():p.unlink()
        r=B.ops.sound.mixdown('EXEC_DEFAULT',filepath=str(p),check_existing=False,relative_path=False,accuracy=256,container='WAV',codec='PCM',channels='STEREO',format='S24',mixrate=48000)
        require('FINISHED'in r,'Mixdown '+k)
        # The Blender 5.2 operator returns before its audio worker has finalized the RIFF header.
        limit=time.monotonic()+90
        while time.monotonic()<limit:
            if p.exists() and p.stat().st_size>=NS*6:
                with p.open('rb')as fd:head=fd.read(8)
                if head[:4]==b'RIFF' and int.from_bytes(head[4:8],'little')+8==p.stat().st_size:break
            time.sleep(.05)
        else:raise RuntimeError('Audio worker did not finish '+k)
        print('AUDIO',k,p.stat().st_size,flush=True)
    for z in tracks:z.mute=False
def render(s,dest,frames):
    s.render.image_settings.media_type='IMAGE';s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8';s.render.image_settings.compression=8;s.render.use_overwrite=True;s.render.use_file_extension=True
    for n in frames:
        s.frame_set(n);s.render.filepath=str(dest/('%04d.png'%n))
        r=B.ops.render.render(write_still=True)
        require('FINISHED'in r,'Unable to render '+str(n))
def assess(a):
    root=a.root.resolve();dest=a.scratch.resolve();dest.mkdir(exist_ok=True,parents=True)
    B.context.preferences.system.memory_cache_limit=768
    B.ops.wm.open_mainfile(filepath=str(a.input.resolve()),load_ui=False,use_scripts=False)
    s=B.context.scene;info=readback(s,root,a.native,a.modified,a.overlay)
    print('OPENED',info['matchedStrips'],info['mode'],flush=True)
    if a.audio!='none':print_sound(s,dest,a.audio)
    if a.frames=='cuts':
        tm=extract(root)
        frames=sorted(set([f for sh in tm['shots']for f in (sh['srcIn'],sh['srcOut']-1)]+[(q[0]+q[1])//2 for q in tm['speech']]+[0,10,22,43,976,1650,1987,2146,2240,2266,3024,3096,3125,3347,3378,3417,3455]))
    elif a.frames=='none':frames=[]
    else:frames=sorted(set(map(int,a.frames.split(','))))
    if frames:render(s,dest,frames)
    info['rendered']=frames;info['audioCheck']=a.audio
    write(dest/'reopen.json',info)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--root',type=Path,default=BASE);cli.add_argument('--input',type=Path,required=True)
    cli.add_argument('--native',type=Path);cli.add_argument('--modified',action='store_true')
    cli.add_argument('--scratch',type=Path,required=True);cli.add_argument('--audio',choices=['sum','none',*STEMS],default='none')
    cli.add_argument('--frames',default='none');cli.add_argument('--overlay',type=Path)
    assess(cli.parse_args(sys.argv[sys.argv.index('--')+1:]))
