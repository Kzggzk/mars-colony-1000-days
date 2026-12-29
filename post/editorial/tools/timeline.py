"""Write two mutually exclusive, lossless edit descriptions and CMX 3600 reels."""
import sys
sys.dont_write_bytecode=True
import argparse,urllib.parse,xml.etree.ElementTree as ET
from fractions import Fraction
from model import *
MODES={'stems':'Mars-Edit','mix':'Mars-Mix'}
SOUND={'dialogue':('对白','dialogue'), 'foley':('拟音','effects.Foley'), 'ambience':('环境','effects.Ambience'),'score':('音乐','music'),'mix':('混音','dialogue.Mix')}
def rt(n):return {'OTIO_SCHEMA':'RationalTime.1','value':float(n),'rate':24.}
def span(a,n):return {'OTIO_SCHEMA':'TimeRange.1','start_time':rt(a),'duration':rt(n)}
def item(schema,name,**kwargs):
    return {'OTIO_SCHEMA':schema,'metadata':{},'name':name,'source_range':None,'effects':[],'markers':[],'enabled':True,**kwargs}
def marker(ch):
    return dict(OTIO_SCHEMA='Marker.2',name=ch['title'],comment='SOL 1000',color='ORANGE',marked_range=span(ch['start'],ch['end']-ch['start']),metadata={'chapter':ch['index']})
def clip(name,url,a,n,fields):
    media=dict(OTIO_SCHEMA='ExternalReference.1',metadata={},target_url=url,available_range=span(0,FRAMES))
    return item('Clip.2',name,metadata={'mars':fields},source_range=span(a,n),media_references={'DEFAULT_MEDIA':media},active_media_reference_key='DEFAULT_MEDIA')
def make_otio(tm,mode,urls,native):
    tracks=[]
    for k,label in [('main','V1 · 原生画面' if native else 'V1 · 无字代理'),('ink','V2 · 透明图文')]:
        lis=[]
        for s in tm['shots']:
            rec=dict(reel='MARS4K'if k=='main' else'INK',shot=s['shot'],target=s['target'],layer=k,sol=[s['firstSol'],s['lastSol']],description=s['note'],onlyVideo=True)
            if k=='ink':rec['alpha']='straight'
            lis.append(clip(s['label'],urls[k],s['srcIn'],s['duration'],rec))
        tracks.append(item('Track.1',label,kind='Video',children=lis))
    for j,k in enumerate(names(mode)):
        n=f'A{j+1} · {SOUND[k][0]}'
        tracks.append(item('Track.1',n,kind='Audio',children=[clip(n,urls[k],0,FRAMES,dict(track=k,channels=2,sampleRate=48000,bitDepth=24))]))
    info={'fps':24,'raster':[3840,2160] if native else[1920,1080],'audioMode':mode,'clock':'non-drop','master':'video-only','source':'edit/shot-map.csv'}
    return dict(OTIO_SCHEMA='Timeline.1',name=MODES[mode],global_start_time=rt(0),
        metadata={'mars':info},tracks=item('Stack.1','SOL 1000',markers=[marker(c)for c in tm['chapters']],children=tracks))
def sec(f):
    t=Fraction(f,24)
    return str(t)+'s'
def make_fcp(tm,mode,urls,native,masterSound=True):
    el=ET.SubElement
    doc=ET.Element('fcpxml',version='1.11');res=el(doc,'resources')
    w,h=('3840','2160') if native else('1920','1080')
    el(res,'format',id='r1',width=w,height=h,frameDuration='1/24s',fieldOrder='progressive',
       name='FFVideoFormat3840x2160p24' if native else 'FFVideoFormat1080p24',colorSpace='1-1-1 (Rec. 709)')
    ids={}
    for j,k in enumerate(['main','ink',*names(mode)]):
        ids[k]='r'+str(j+2);base=dict(id=ids[k],name=Path(urllib.parse.unquote(urls[k])).stem,start='0s',duration='144s')
        if k in ('main','ink'):base.update(hasVideo='1',videoSources='1',format='r1')
        if k not in ('main','ink')or(k=='main'and native and masterSound):base.update(hasAudio='1',audioSources='1',audioChannels='2',audioRate='48000')
        el(el(res,'asset',**base),'media-rep',kind='original-media',src=urls[k])
    ev=el(el(doc,'library',colorProcessing='standard'),'event',name='赤昼 · 1,000 个火星日')
    seq=el(el(ev,'project',name=MODES[mode]+(' 4K'if native else' HD')),'sequence',format='r1',duration='144s',tcStart='0s',tcFormat='NDF',audioLayout='stereo',audioRate='48k')
    spine=el(seq,'spine')
    for j,s in enumerate(tm['shots']):
        label=s['label'];start=sec(s['srcIn']);duration=sec(s['duration'])
        v=el(spine,'asset-clip',name=label,ref=ids['main'],start=start,offset=sec(s['start']),duration=duration,srcEnable='video',format='r1',tcFormat='NDF')
        el(v,'note').text='SOL {}–{}  {}'.format(s['firstSol'],s['lastSol'],s['note'])
        el(v,'asset-clip',name='图文 '+s['shot'],ref=ids['ink'],lane='1',offset=start,start=start,duration=duration,srcEnable='video',format='r1',videoRole='titles')
        if j==0:
            for lane,k in enumerate(names(mode)):
                el(v,'asset-clip',ref=ids[k],name=SOUND[k][0],lane=str(-1-lane),offset='0s',start='0s',duration='144s',srcEnable='audio',audioRole=SOUND[k][1])
        for ch in tm['chapters']:
            if s['start']<=ch['start']<s['end']:
                el(v,'chapter-marker',start=sec(ch['start']-s['start']+s['srcIn']),duration='1/24s',value=ch['title'])
    return doc
def write_xml(path,doc):
    ET.indent(doc,space='  ')
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n'+ET.tostring(doc,encoding='unicode')+'\n',encoding='utf8')
def edl(tm,kind):
    vid=kind in ('main','ink')
    reel=('MARS4K'if kind=='main' else 'INK') if vid else kind.upper()
    media=Path((PROXY if kind=='main' else HD) if vid else wavefile(kind)).name
    lines=['TITLE: SOL 1000 '+reel,'FCM: NON-DROP FRAME','']
    parts=tm['shots']if vid else [dict(srcIn=0,srcOut=FRAMES,start=0,end=FRAMES,shot='')]
    for i,s in enumerate(parts):
        typ='V'if vid else'AA'
        points=' '.join(tc(s[k])for k in ('srcIn','srcOut','start','end'))
        lines.extend([f'{i+1:03d}  {reel:<8} {typ:<5} C        '+points,'* FROM CLIP NAME: '+media,'* FROM CLIP: ../media/'+media])
        if vid:lines.append('* SHOT '+s['shot']+' SOL '+str(s['firstSol'])+'-'+str(s['lastSol']))
        lines.append('')
    return ('\r\n'.join(lines)+'\r\n').encode('ascii')
def timeline(root,target,native=None,absolute=False):
    tm=extract(root);target.mkdir(parents=True,exist_ok=True)
    paths=dict(main=(native if native else root/PROXY),ink=(root/UHD if native else root/HD),**{k:root/wavefile(k)for k in TRACKS})
    if native:
        stamp=read(root/'edit/sources.json')['native']
        require(native.stat().st_size==stamp['bytes'] and sha(native)==stamp['sha256'],'Different native master. Refresh approval first.')
    for k,p in paths.items():require(p.exists(),'Missing '+k)
    relative={k:urllib.parse.quote(Path(os.path.relpath(p,target)).as_posix(),safe='/._-')for k,p in paths.items()}
    urls={k:p.resolve().as_uri()for k,p in paths.items()}if absolute else relative
    for mode,base in MODES.items():
        title=base+('-UHD'if native else'')
        write(target/(title+'.otio'),make_otio(tm,mode,relative,bool(native)))
        write_xml(target/(title+'.fcpxml'),make_fcp(tm,mode,urls,bool(native)))
    if not native and target.resolve()==root.resolve():
        for k in ('main','ink',*TRACKS):
            (root/'edit'/(k+'.edl')).write_bytes(edl(tm,k))
if __name__=='__main__':
    p=argparse.ArgumentParser(description='生成剪辑时间线。加入 --local-urls 可生成仅供本机导入的绝对路径 FCPXML。')
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--native',type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--local-urls',action='store_true')
    a=p.parse_args()
    if a.native or a.local_urls:require(a.out and a.out.resolve()!=a.root.resolve(),'Choose --out outside the distribution root for a local project')
    timeline(a.root.resolve(),(a.out or a.root).resolve(),a.native.resolve()if a.native else None,a.local_urls)
