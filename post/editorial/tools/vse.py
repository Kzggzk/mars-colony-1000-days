"""OpenTimelineIO JSON to Blender Video Sequencer. Run in Blender's Video Editing template."""
import bpy as B,os,sys,urllib.parse,argparse
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import *
def val(t):
    require(t['rate']==FPS and int(t['value'])==t['value'],'Only integral 24p cuts')
    return int(t['value'])
def handles(z):
    return int(z.left_handle),int(z.right_handle),round(float(z.content_start),6)
def source_strip(z,path):
    if z.type=='MOVIE':z.filepath=path
    elif z.type=='SOUND':z.sound.filepath=path
def source_path(z):
    return z.filepath if z.type=='MOVIE' else z.sound.filepath
def strips(s):
    return list(s.sequence_editor.strips_all)
def sanitize(s):
    # Remove startup browser directories from the saved interface.
    for screen in B.data.screens:
        for area in screen.areas:
            for sp in area.spaces:
                if sp.type=='FILE_BROWSER' and sp.params:sp.params.directory=b'//source/film/'
                if sp.type=='SEQUENCE_EDITOR':
                    if hasattr(sp,'show_seconds'):sp.show_seconds=True
                    if hasattr(sp,'show_markers'):sp.show_markers=True
                    if hasattr(sp,'use_proxies'):sp.use_proxies=False
    s.render.filepath='//exports/Mars-1000'
    B.context.preferences.filepaths.save_version=0
def save(s,dest,paths):
    dest=dest.resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    os.chdir(dest.parent)
    for z,p in paths:
        rel='//'+Path(os.path.relpath(p,dest.parent)).as_posix()
        if source_path(z)!=rel:source_strip(z,rel)
    sanitize(s)
    s.frame_set(0)
    B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=False,relative_remap=False)
    print('SAVED',dest.name,'tracks',len(strips(s)),flush=True)
def setup(s,name,w,h):
    s.name=name;s.frame_start=0;s.frame_end=FRAMES-1;s.frame_step=1;s.use_preview_range=False
    s.render.fps=24;s.render.fps_base=1
    s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100
    s.render.pixel_aspect_x=s.render.pixel_aspect_y=1
    s.render.use_sequencer=True;s.render.use_file_extension=True;s.render.use_overwrite=False
    s.render.image_settings.media_type='VIDEO'
    s.render.image_settings.file_format='FFMPEG'
    s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264';s.render.ffmpeg.constant_rate_factor='HIGH'
    s.render.ffmpeg.audio_codec='AAC';s.render.ffmpeg.audio_bitrate=320;s.render.ffmpeg.audio_mixrate=48000;s.render.ffmpeg.audio_channels='STEREO'
    s.sequencer_colorspace_settings.name='sRGB';s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1
    s.audio_volume=1
def bring(src,dest):
    doc=read(src);s=B.context.scene
    dest.parent.mkdir(exist_ok=True,parents=True);os.chdir(dest.parent)
    s.sequence_editor_clear();s.timeline_markers.clear()
    require(doc['OTIO_SCHEMA']=='Timeline.1' and val(doc['global_start_time'])==0,'Timeline origin')
    data=doc['metadata']['mars'];setup(s,doc['name'],*data['raster'])
    t=s.sequence_editor_create();seq=t.strips;paths=[];seen=[]
    nm=names(data['audioMode']);vbase=len(nm)+1
    require(len(doc['tracks']['children'])==len(nm)+2,'Track count')
    for j,lane in enumerate(doc['tracks']['children']):
        ch=vbase+j if j<2 else vbase-(j-1)
        t.channels[ch].name=lane['name']
        cursor=0
        for clip in lane['children']:
            meta=clip['metadata']['mars']
            url=clip['media_references'][clip['active_media_reference_key']]['target_url']
            p=(src.parent/urllib.parse.unquote(url)).resolve()
            require(p.is_file(),'Missing media '+p.name)
            rel='//'+Path(os.path.relpath(p,dest.parent)).as_posix()
            f=val(clip['source_range']['start_time']);n=val(clip['source_range']['duration'])
            require(n>0 and 0<=f<f+n<=FRAMES,'Bad OTIO range')
            if j<2:
                z=seq.new_movie(clip['name'],rel,ch,cursor-f)
                require(z.content_duration==FRAMES and z.fps==24 and z.elements[0].orig_width==data['raster'][0],'Picture duration or size '+p.name)
                z.left_handle=cursor;z.right_handle=cursor+n
                if j==1:z.blend_type='ALPHA_OVER';z.alpha_mode='STRAIGHT';z.color_tag='COLOR_04'
                else:z.blend_type='REPLACE';z.color_tag='COLOR_05'
                z['mars_layer']=meta['layer'];z['mars_shot']=meta['shot']
            else:
                require(meta['track']==nm[j-2] and n==FRAMES and not f,'Audio mode')
                z=seq.new_sound(clip['name'],rel,ch,0)
                z.volume=1.0;z.pan=0;z.show_waveform=True;z.color_tag='COLOR_'+str(1+j).zfill(2)
                z['mars_layer']=meta['track']
                seen.append(meta['track'])
            require(z.channel==ch and handles(z)==(cursor,cursor+n,cursor-f),'Trim '+clip['name']+' '+str(handles(z)))
            z.select=False;z.mute=False
            paths.append((z,p));cursor+=n
        require(cursor==FRAMES,'Track length')
    require(tuple(seen)==nm,'Output audio modes must be mutually exclusive')
    for m in doc['tracks']['markers']:
        s.timeline_markers.new(m['name'],frame=val(m['marked_range']['start_time']))
    require(len(s.timeline_markers)==11,'Chapter count')
    first=paths[0][0];first.select=True;t.active_strip=first
    s['mars_origin']='f0 = 00:00:00:00 · 24 fps';s['mars_audio']=data['audioMode']
    s['mars_layer_note']='V2 = straight alpha · V1 = video only'
    save(s,dest,paths)
def native_hash(path):
    # Some embedded Python builds omit hardware-accelerated hashlib.
    import shutil,subprocess
    exe=shutil.which('openssl')
    if exe:
        b=subprocess.check_output([exe,'dgst','-sha256','-binary',str(path)])
        if len(b)==32:return b.hex()
    return sha(path)
def reletter(src,dest,overlay,size):
    """Replace the *source* of each existing V2 strip, retaining its edits and mute state."""
    B.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=B.context.scene
    require(not s.get('mars_speech'),'Use Mars-Edit for full V2 replacements. The Text project already has spoken captions.')
    require((s.render.resolution_x,s.render.resolution_y)==((1920,1080)if size=='hd' else (3840,2160)),'Title and timeline raster mismatch')
    dest.parent.mkdir(exist_ok=True,parents=True)
    old=[];new=B.path.relpath(str(overlay))
    for z in strips(s):
        if z.type!='MOVIE' or z.get('mars_layer')!='ink':continue
        saved=(z.name,z.channel,handles(z),z.mute)
        z.filepath=new
        require(saved==(z.name,z.channel,handles(z),z.mute),'Editorial trim would change')
        old.append(saved)
    require(old,'No editable V2 strips')
    sanitize(s)
    B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=False,relative_remap=True)
    print('REPLACED V2',len(old),flush=True)
def reconnect(src,dest,root,native):
    # Work only on a new copy. Imported picture and overlay strips keep their own editorial handles.
    stamp=read(root/'edit/sources.json')['native']
    require(native and native.stat().st_size==stamp['bytes'] and native_hash(native)==stamp['sha256'],'Unapproved native media')
    B.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=B.context.scene
    require((s.render.resolution_x,s.render.resolution_y)==(1920,1080),'Select an HD project')
    live=s.get('mars_speech') in ('zh-Hans','en')
    ink=LABEL_UHD if live else UHD
    label='labels-uhd.json' if live else 'titles-uhd.json'
    require(sha(root/ink)==read(root/'proof'/label)['sha256'],'Native typography mismatch')
    before={z.name:(z.channel,handles(z),z.mute,z.volume if z.type=='SOUND'else None) for z in strips(s)}
    dest.parent.mkdir(exist_ok=True,parents=True)
    s.render.resolution_x=3840;s.render.resolution_y=2160
    seq=s.sequence_editor.strips
    counts={'main':0,'ink':0}
    for i,z in enumerate(strips(s)):
        layer=z.get('mars_layer')
        if z.type=='TEXT' and layer=='speech' and live:
            z.font_size*=2
            z.transform.offset_x*=2;z.transform.offset_y*=2
        if z.type!='MOVIE' or layer not in counts:continue
        expected=root/(PROXY if layer=='main' else (LABEL_HD if live else HD))
        require(Path(B.path.abspath(z.filepath)).resolve()==expected.resolve(),'Replaced source: relink before installing a new V2 or keep custom media on an independent channel')
        target=native if layer=='main' else root/ink
        attrs={k:getattr(z,k)for k in ('name','mute','color_tag','blend_type','alpha_mode','blend_alpha','color_multiply','color_saturation','select','lock')}
        custom={k:z[k]for k in z.keys()};transform={k:getattr(z.transform,k)for k in ('scale_x','scale_y','offset_x','offset_y','rotation')}
        crop={k:getattr(z.crop,k)for k in ('min_x','max_x','min_y','max_y')}
        if len(z.modifiers)or len(z.retiming_keys):
            raise RuntimeError('Conform before adding speed changes or strip modifiers.')
        # A path assignment alone leaves cached 1080 metadata in Blender 5.2.
        # Load an actual new decoder and swap its source data into the existing timed strip.
        peer=seq.new_movie('UHD source',B.path.relpath(str(target)),32,20000)
        require(peer.content_duration==FRAMES and peer.elements[0].orig_width==3840,'Native source length or size')
        z.swap(peer)
        for k,v in custom.items():z[k]=v
        for k,v in attrs.items():setattr(z,k,v)
        for k,v in transform.items():setattr(z.transform,k,v*2 if k.startswith('offset')else v)
        for k,v in crop.items():setattr(z.crop,k,v*2)
        seq.remove(peer)
        counts[layer]+=1
        if i%24==0:print('NATIVE',i+1,flush=True)
    require(min(counts.values())>0,'No editable picture strips')
    for z in strips(s):
        require(before[z.name]==(z.channel,handles(z),z.mute,z.volume if z.type=='SOUND'else None),'Changed trim or gain '+z.name)
    sanitize(s)
    B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=False,relative_remap=True)
    print('RELINK',counts,flush=True)
def arguments():
    cli=argparse.ArgumentParser()
    cli.add_argument('--input',type=Path,required=True);cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--root',type=Path,default=BASE);cli.add_argument('--native',type=Path)
    cli.add_argument('--overlay',type=Path);cli.add_argument('--size',choices=['hd','uhd'])
    a=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    for k in ['input','out','root','native']:
        if getattr(a,k):setattr(a,k,getattr(a,k).resolve())
    require(a.out.suffix=='.blend' and a.out!=a.input and not a.out.exists(),'Choose a new .blend project path')
    return a
if __name__=='__main__':
    a=arguments()
    if a.overlay:reletter(a.input,a.out,a.overlay.resolve(),a.size)
    elif a.input.suffix=='.blend':reconnect(a.input,a.out,a.root,a.native)
    else:bring(a.input,a.out)
