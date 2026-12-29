"""Independent, offline structural verifier for three edit dialects, cues, paths, and deliberate faults."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,copy,xml.etree.ElementTree as E,urllib.parse as U
from fractions import Fraction
from model import *
def media_path(doc,url):
    r=U.urlsplit(url);require(r.scheme in ('','file')and not r.netloc and not r.query and not r.fragment,'Nonlocal media')
    return (doc.parent/U.unquote(r.path)).resolve()
def fr(t):
    require(t.endswith('s'),'FCP time base missing')
    x=Fraction(t[:-1])*24;require(x.denominator==1,'Subframe time');return int(x)
def expected(root,native):
    return [(native or root/PROXY).resolve(),(root/(UHD if native else HD)).resolve()]
def native_path(p):
    return p.resolve() if p else None
def num(t):
    require(t['OTIO_SCHEMA']=='RationalTime.1' and t['rate']==24 and t['value']==int(t['value']),'OTIO rate')
    return int(t['value'])
def xml(root,tm,path,x,mode,native=None):
    require(x.tag=='fcpxml' and x.get('version')=='1.11','XML dialect')
    attrs=x.find('resources/format').attrib
    w,h=('3840','2160')if native else('1920','1080')
    require((attrs['width'],attrs['height'],fr(attrs['frameDuration']))==(w,h,1),'FCPXML sequence format')
    total=FRAMES
    ids={}
    for ref in x.findall('resources/asset'):
        k=ref.get('id');media=ref.find('media-rep')
        require(k not in ids and media.get('kind')=='original-media','XML resource id or representation')
        require((fr(ref.get('start')),fr(ref.get('duration')))==(0,total),'Master range')
        ids[k]=media_path(path,media.get('src'))
        require(ids[k].is_file(),'XML broken media')
    sound=names(mode);clips=expected(root,native)+[(root/wavefile(k)).resolve()for k in sound]
    require(len(ids)==len(clips) and set(ids.values())==set(clips),'Foreign resource or missing layer')
    one=x.findall('library/event/project/sequence');require(len(one)==1,'Sequence count')
    seq=one[0];require((seq.get('audioRate'),seq.get('audioLayout'),fr(seq.get('duration')),fr(seq.get('tcStart')))==('48k','stereo',total,0),'Audio or timecode')
    spine=seq.find('spine');require(len(spine)==92,'Primary clip count')
    chapters=[];aud=[];cuts=[]
    for s,v in zip(tm['shots'],spine):
        require(v.tag=='asset-clip'and v.get('name')==s['label'] and v.get('srcEnable')=='video' and ids[v.get('ref')]==clips[0],'V1 asset or embedded sound')
        a,lo,n=[fr(v.get(k))for k in ['offset','start','duration']]
        require((a,lo,n)==(s['start'],s['srcIn'],s['duration']),'FCP picture slip')
        for m in v.findall('chapter-marker'):
            chapters.append((fr(m.get('start'))+a-lo,m.get('value')))
        for part in v.findall('asset-clip'):
            track=int(part.get('lane'));p=ids[part.get('ref')];dest=a+fr(part.get('offset'))-lo
            loc=(dest,fr(part.get('start')),fr(part.get('duration')))
            if track>0:
                require(track==1 and part.get('srcEnable')=='video' and p==clips[1]and loc==(a,lo,n),'V2 clip')
                cuts.append(a)
            else:
                require(part.get('srcEnable')=='audio'and loc==(0,0,total),'Audio placement')
                aud.append((track,p))
    require(len(cuts)==len(set(cuts))==92,'Missing connected graphics')
    require(aud==[(-i-1,p)for i,p in enumerate(clips[2:])],'Audio duplicates or changed mode')
    require(chapters==[(q['start'],q['title'])for q in tm['chapters']],'Chapters')
    return dict(picture=len(spine),overlay=len(cuts),chapters=len(chapters),sound=[p.stem for _,p in aud],fps=24)
def otio_json(root,tm,path,doc,mode,native=None):
    require(doc['OTIO_SCHEMA']=='Timeline.1'and num(doc['global_start_time'])==0,'OTIO origin')
    tracks=doc['tracks']['children']
    sound=names(mode);files=expected(root,native)+[(root/wavefile(k)).resolve()for k in sound]
    require(len(tracks)==len(files),'Unplanned track')
    for j,(lane,fp)in enumerate(zip(tracks,files)):
        require(lane['kind']==('Video' if j<2 else 'Audio') and lane.get('enabled',True),'Track kind or mute')
        require(len(lane['children'])==(92 if j<2 else 1),'OTIO count')
        at=0
        for i,clip in enumerate(lane['children']):
            require(clip['OTIO_SCHEMA']=='Clip.2' and clip.get('enabled',True) and not clip['effects'],'Speed, type, or enabled state')
            media=clip['media_references'][clip['active_media_reference_key']]
            require(media['OTIO_SCHEMA']=='ExternalReference.1'and media_path(path,media['target_url'])==fp and fp.is_file(),'Unresolved OTIO media')
            require(num(media['available_range']['start_time'])==0 and num(media['available_range']['duration'])==FRAMES,'Source availability')
            a,n=num(clip['source_range']['start_time']),num(clip['source_range']['duration'])
            if j<2:
                s=tm['shots'][i]
                require((at,a,n,clip['metadata']['mars']['shot'])==(s['start'],s['srcIn'],s['duration'],s['shot']),'OTIO source or transition')
                require(clip['metadata']['mars']['onlyVideo'],'Native audio duplication')
                if j:require(clip['metadata']['mars']['alpha']=='straight','Alpha interpretation')
            else:require((at,a,n,clip['metadata']['mars']['track'])==(0,0,FRAMES,sound[j-2]),'Sound source range')
            at+=n
        require(at==FRAMES,'Lane length')
    markers=[(z['name'],num(z['marked_range']['start_time']),num(z['marked_range']['duration']))for z in doc['tracks']['markers']]
    require(markers==[(ch['title'],ch['start'],ch['end']-ch['start'])for ch in tm['chapters']],'OTIO chapter metadata')
    return dict(lanes=len(tracks),V1=92,V2=92,stereo=list(sound),markers=len(markers))
def edl(root,tm,kind,text):
    video=kind in ('main','ink')
    url=PROXY if kind=='main'else HD if kind=='ink'else wavefile(kind)
    raw=[l.split()for l in text.splitlines()if l[:3].isdigit()]
    source=[l.split(': ',1)[1]for l in text.splitlines()if l.startswith('* FROM CLIP: ')]
    reel='MARS4K'if kind=='main'else'INK'if kind=='ink'else kind.upper()
    require('FCM: NON-DROP FRAME'in text and len(raw)==len(source)==(92 if video else 1),'CMX count')
    for j,(e,m)in enumerate(zip(raw,source)):
        require(e[:4]==[str(j+1).zfill(3),reel,'V'if video else'AA','C'],'Reel, media type or transition')
        require((root/'edit'/m).resolve()==(root/url).resolve(),'CMX media link')
        expected=[tm['shots'][j][k]for k in ('srcIn','srcOut','start','end')]if video else[0,FRAMES,0,FRAMES]
        require(list(map(frame,e[4:]))==expected,'EDL slip')
    return dict(events=len(raw),channel=raw[0][2],reel=reel)
def captions(tm,lang,ext,text):
    items=text.strip().split('\n\n')
    if ext=='vtt':require(items.pop(0)=='WEBVTT','Subtitle header')
    require(len(items)==30,'Subtitle count')
    for i,(item,ref)in enumerate(zip(items,tm['speech'])):
        rows=item.splitlines();a,b=ref[:2]
        require(len(rows)==3 and rows[0]==str(i+1) and rows[2]==ref[3 if lang=='en' else 4],'Cue order or words')
        left,right=rows[1].split(' --> ')
        for point,s in [(a,left),(b,right)]:
            m=re.fullmatch(r'(\d\d):(\d\d):(\d\d)([,.])(\d\d\d)',s)
            require(m and m[4]==('.' if ext=='vtt' else ','),'Timecode syntax')
            millis=(((int(m[1])*60+int(m[2]))*60+int(m[3]))*1000+int(m[5]))
            require(abs(millis*24-1000*point)<=12,'Cue shifted by more than half a millisecond')
    return len(items)
def faults(root,tm):
    cases=[]
    def fail(name,fn):
        try:fn()
        except (ValueError,IndexError,KeyError,AssertionError)as ex:
            cases.append(dict(case=name,detected=True,reason=str(ex)[:70]));return
        raise AssertionError('Undetected fault '+name)
    op=root/'Mars-Edit.otio';fp=root/'Mars-Edit.fcpxml'
    for title,edit in [
      ('V1 删除第 31 刀', lambda lanes:lanes[0]['children'].pop(30)),
      ('V2 图文早 1 帧',lambda lanes:lanes[1]['children'][8]['source_range']['start_time'].update(value=tm['shots'][8]['srcIn']-1)),
      ('时间基错设为 23.976',lambda lanes:lanes[0]['children'][0]['source_range']['duration'].update(rate=23.976)),
      ('轨道静音',lambda lanes:lanes[3].update(enabled=False)),
      ('多放一条混音',lambda lanes:lanes.append(read(root/'Mars-Mix.otio')['tracks']['children'][-1])),
      ('对白错接配乐',lambda lanes:lanes[2]['children'][0]['media_references']['DEFAULT_MEDIA'].update(target_url=wavefile('score'))),
      ('重复播放视频内嵌音频',lambda lanes:lanes[0]['children'][0]['metadata']['mars'].update(onlyVideo=False)),
      ('缺图文文件',lambda lanes:lanes[1]['children'][0]['media_references']['DEFAULT_MEDIA'].update(target_url='missing.mov'))]:
        doc=read(op);ls=doc['tracks']['children']
        edit(ls)
        fail(title,lambda:otio_json(root,tm,op,doc,'stems'))
    for title,selector,k,v in [('关闭视频独占选项','./library/event/project/sequence/spine/asset-clip','srcEnable','all'),('章点晚一帧','.//chapter-marker','start','1/24s'),
            ('主切点缺一帧','.//spine/asset-clip','duration','71/24s'),('字幕切点晚一帧','.//spine/asset-clip/asset-clip','offset','1/24s'),
            ('错误音频采样率','.//sequence','audioRate','44.1k')]:
        doc=E.parse(fp).getroot();doc.find(selector).set(k,v)
        fail(title,lambda:xml(root,tm,fp,doc,'stems'))
    c=(root/'edit/main.edl').read_text()
    fail('CMX 入点改变',lambda:edl(root,tm,'main',c.replace('00:00:00:00','00:00:00:01',1)))
    z=(root/'subtitles/zh-Hans.srt').read_text()
    fail('中文缺末句',lambda:captions(tm,'zh-Hans','srt',z.strip().rsplit('\n\n',1)[0]))
    fail('字幕晚约一帧',lambda:captions(tm,'zh-Hans','srt',z.replace('00:00:01,250','00:00:01,292')))
    fail('语种误放',lambda:captions(tm,'en','srt',z))
    return cases
def check(root):
    tm=extract(root)
    require(read(root/'edit/timeline.json')==tm,'Timeline authority mismatch')
    sources=read(root/'edit/sources.json')
    for name,h in sources['files'].items():require(sha(root/name)==h,'Changed original '+name)
    require(sha(root/PROXY)==sources['proxy']['sha256'],'Stale HD source')
    for mode,target in [('hd',HD),('uhd',UHD)]:require(sha(root/target)==read(root/'proof'/f'titles-{mode}.json')['sha256'],'Alpha changed')
    for mode,target in [('hd',LABEL_HD),('uhd',LABEL_UHD)]:
        label=read(root/'proof'/f'labels-{mode}.json')
        require(sha(root/target)==label['sha256'] and label['language']=='none','Graphic-only layer changed')
    result={}
    for name,mode in [('Mars-Edit','stems'),('Mars-Mix','mix')]:
        o=root/(name+'.otio');x=root/(name+'.fcpxml')
        result[name]=dict(otio=otio_json(root,tm,o,read(o),mode),fcpxml=xml(root,tm,x,E.parse(x).getroot(),mode))
    result['captions']={l+'.'+x:captions(tm,l,x,(root/'subtitles'/(l+'.'+x)).read_text(encoding='utf8'))
            for l in ('zh-Hans','en') for x in ('srt','vtt')}
    result['edl']={k:edl(root,tm,k,(root/'edit'/(k+'.edl')).read_text())for k in ['main','ink',*TRACKS]}
    result['faults']=faults(root,tm)
    return dict(result='PASS',frames=FRAMES,fps=24,**result)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE);p.add_argument('--out',type=Path)
    a=p.parse_args();doc=check(a.root.resolve())
    if a.out:write(a.out,doc)
    print(doc['result'],'92 cuts x 2 layers, 11 chapters, 30 x 4 subtitle entries,',len(doc['faults']),'faults detected')
