"""Add editable native Blender Text strips to a copy of the four-stem edit."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vse import *
from vse_test import readback,render
def prepare(root,src,dest,lang):
    B.ops.wm.open_mainfile(filepath=str(src),use_scripts=False)
    s=B.context.scene
    require(not dest.exists() and not s.get('mars_speech'),'Select an unmodified template and a new destination')
    require(s.get('mars_audio')=='stems','Select the four-stem timeline')
    label=B.path.relpath(str(root/LABEL_HD));q=s.sequence_editor
    for z in strips(s):
        if z.type=='MOVIE'and z.get('mars_layer')=='ink':z.filepath=label
        z.select=False
    font=B.data.fonts.load(B.path.relpath(str(root/FACE)),check_existing=False)
    font.name='Sol Sans · Regular'
    q.channels[6].name='V2 · 日期和数据'
    q.channels[7].name='V3 · 口播字幕' if lang=='zh-Hans' else 'V3 · English captions'
    s['mars_speech']=lang;s.name='Mars-Text-'+lang
    cues=extract(root)['speech']
    for i,(a,b,n,en,zh) in enumerate(cues):
        line=en if lang=='en' else zh
        t=q.strips.new_effect('S%02d · '%(i+1)+line,'TEXT',7,a,length=b-a)
        t.font=font;t.text=line;t.font_size=44
        t.color=(1,.976,.918,1);t.color_tag='COLOR_06'
        t.use_shadow=True;t.shadow_color=(.02,.045,.05,.64);t.shadow_offset=.055;t.shadow_blur=.03
        t.use_outline=True;t.outline_color=(.027,.055,.07,.91);t.outline_width=.068
        t.alignment_x='CENTER';t.anchor_x='CENTER';t.anchor_y='CENTER';t.location=(.173 if i==0 else .5,.093)
        t.blend_type='ALPHA_OVER';t.select=i==0;t['mars_layer']='speech';t['cue']=i+1;t['utterance']=n
        if i==0:q.active_strip=t
        require(handles(t)[:2]==(a,b)and t.channel==7,'Subtitle placement '+str(i))
    s['mars_layer_note']='V3 = editable speech · V2 = graphics · V1 = video only'
    dest.parent.mkdir(parents=True,exist_ok=True)
    sanitize(s)
    B.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False,compress=False,relative_remap=True)
    print('Created live captions',lang,len(cues),flush=True)
def test(root,src,tmp,lang,master,option):
    B.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=B.context.scene;tmp.mkdir(exist_ok=True,parents=True)
    base=readback(s,root,master,overlay=root/(LABEL_UHD if master else LABEL_HD),live=True)
    require(s['mars_speech']==lang and s['mars_audio']=='stems','Speech mode')
    cues=extract(root)['speech'];items=sorted([z for z in strips(s)if z.type=='TEXT'],key=lambda z:z.left_handle)
    require(len(items)==30 and not s.sequence_editor.channels[7].mute,'Text track')
    points=set()
    for i,(z,record) in enumerate(zip(items,cues)):
        a,b,n,en,zh=record
        require(z['cue']==i+1 and z['utterance']==n and handles(z)[:2]==(a,b)and z.channel==7 and not z.mute,'Title timing')
        require(z.text==(en if lang=='en' else zh),'Words')
        require(z.font.filepath.startswith('//')and Path(B.path.abspath(z.font.filepath)).resolve()==root/FACE,'Font link '+z.font.filepath)
        require(abs(z.font_size-(44)*(2 if master else 1))<.001,'Text scale')
        points.add((a+b)//2)
    if option=='all':
        for q in cues:points.update((q[0]-1,q[0],q[1]-1,q[1]))
    elif option=='probe':points={29,30,55,81,2137,3228}
    elif option=='none':points=set()
    if points:render(s,tmp,sorted(points))
    if option!='none':
        target=tmp/'changed';target.mkdir(exist_ok=True)
        items[0].text='确认密封。'if lang=='zh-Hans'else 'Confirmed.'
        render(s,target,[55])
    base.update(language=lang,liveTextCount=len(items),totalStrips=len(strips(s)),font=(root/FACE).name,
                typeSize=items[0].font_size,rendered=sorted(points),modifiedFirstCue=option!='none')
    write(tmp/'reopen.json',base)
    print('Live subtitle readback',len(items),lang,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE);p.add_argument('--input',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--language',choices=('zh-Hans','en'),required=True)
    p.add_argument('--test',choices=('probe','cues','all','none'));p.add_argument('--native',type=Path)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=a.root.resolve();src=a.input.resolve();dest=a.out.resolve()
    if a.test:test(root,src,dest,a.language,a.native,a.test)
    else:prepare(root,src,dest,a.language)
