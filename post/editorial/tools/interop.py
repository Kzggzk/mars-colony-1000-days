"""Read the generated assets in official OpenTimelineIO and in the locally installed Apple DTD."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,hashlib
from model import *
from validate import xml,otio_json,media_path
def in_otio(o,tm,root,folder,native):
    def integer(t):
        require(t.rate==24 and t.value==round(t.value),'External reader rate')
        return round(t.value)
    def lane(t,i,url,audio):
        windows=[]
        for j,c in enumerate(t):
            s=c.source_range;r=c.range_in_parent()
            q=(integer(r.start_time),integer(r.duration),integer(s.start_time),integer(s.duration))
            need=(0,FRAMES,0,FRAMES)if audio else tuple(tm['shots'][j][k]for k in ('start','duration','srcIn','duration'))
            require(q==need,'Read-back trim')
            require(media_path(i,c.media_reference.target_url)==url.resolve(),'Read-back media link')
            windows.append(q)
        require(len(windows)==(1 if audio else 92),'Interchange clip count')
        return windows
    info={}
    for mode,name in [('stems','Mars-Edit'),('mix','Mars-Mix')]:
        path=folder/(name+('-UHD'if native else'')+'.otio')
        otio_json(root,tm,path,read(path),mode,native)
        timeline=o.adapters.read_from_file(str(path))
        data=o.adapters.write_to_string(timeline,adapter_name='otio_json')
        second=o.adapters.read_from_string(data,adapter_name='otio_json')
        media=[native or root/PROXY,root/(UHD if native else HD),*[root/wavefile(k)for k in names(mode)]]
        for ver in (timeline,second):
            require(integer(ver.duration())==FRAMES and integer(ver.global_start_time)==0 and len(ver.tracks)==len(media),'Round-trip clock')
            for j,v in enumerate(ver.tracks):
                require(v.kind==('Video'if j<2 else'Audio'),'Track order')
                lane(v,path,media[j],j>=2)
            m=[(integer(x.marked_range.start_time),x.name)for x in ver.tracks.markers]
            require(m==[(ch['start'],ch['title'])for ch in tm['chapters']],'Round-trip chapters')
        info[path.name]={'frames':FRAMES,'layers':[len(k)for k in second.tracks],'markers':len(second.tracks.markers),
                          'mediaResolved':len(media),'inputHash':sha(path),'readWriteRead':True}
    return info
def in_edl(o,tm,root):
    out={}
    for k in ('main','ink',*TRACKS):
        p=root/'edit'/(k+'.edl')
        media=PROXY if k=='main' else HD if k=='ink' else wavefile(k)
        video=k in ('main','ink')
        doc=o.adapters.read_from_file(str(p),rate=24)
        versions=[doc]
        if video:
            text=o.adapters.write_to_string(doc,adapter_name='cmx_3600',rate=24)
            versions.append(o.adapters.read_from_string(text,adapter_name='cmx_3600',rate=24))
        for timeline in versions:
            require(timeline.duration().value==3456 and timeline.duration().rate==24 and len(timeline.tracks)==(1 if video else 2),'CMX clock or channels')
            for t in timeline.tracks:
                require(len(t)==(92 if video else 1)and t.kind==('Video' if video else 'Audio'),'EDL clip count')
                for j,c in enumerate(t):
                    s=c.source_range;r=c.range_in_parent()
                    resolved=media_path(p,c.media_reference.target_url)
                    require(resolved==(root/media).resolve(),'CMX source link')
                    expected=tuple(tm['shots'][j][q]for q in ('srcIn','duration','start','duration'))if video else (0,3456,0,3456)
                    require((s.start_time.value,s.duration.value,r.start_time.value,r.duration.value)==expected,'CMX round-trip ranges')
        out[p.name]=dict(tracks=len(doc.tracks),clipsPerTrack=len(doc.tracks[0]),clock='24 NDF',roundTrip=video,read=True)
    return out
def dtd_check(dtd,tm,root,folder,native):
    from lxml import etree
    schema=etree.DTD(str(dtd))
    parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False)
    cells={}
    for name,mode in [('Mars-Edit','stems'),('Mars-Mix','mix')]:
        path=folder/(name+('-UHD'if native else'')+'.fcpxml')
        tree=etree.parse(str(path),parser)
        schema.assertValid(tree)
        cell=xml(root,tm,path,tree.getroot(),mode,native)
        cells[path.name]={**cell,'DTDValid':True,'inputSHA256':sha(path) if folder==root else 'generated-locally'}
        # A DTD violation must fail even if its timing can be inferred by the receiver.
        tree.find('.//spine/asset-clip').attrib.pop('ref')
        require(not schema.validate(tree),'Apple DTD should reject a missing media reference')
    return dict(validator='lxml '+' . '.join(map(str,etree.LXML_VERSION[:3])).replace(' ',''),schema=dtd.name,sha256=sha(dtd),rejectedMissingReferences=2,templates=cells)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--native',type=Path);p.add_argument('--folder',type=Path);p.add_argument('--dtd',type=Path)
    a=p.parse_args();root=a.root.resolve();tm=extract(root)
    folder=(a.folder or root).resolve();native=a.native.resolve()if a.native else None
    if a.dtd:
        result=dtd_check(a.dtd,tm,root,folder,native)
    else:
        import opentimelineio as otio
        from importlib.metadata import version
        result=dict(library='OpenTimelineIO '+otio.__version__,outputs=in_otio(otio,tm,root,folder,native))
        if not native:
            result['CMXplugin']=version('otio-cmx3600-adapter')
            result['CMX']=in_edl(otio,tm,root)
    write(a.out,dict(result='PASS',**result))
    print('INTEROP PASS',a.out.name)
if __name__=='__main__':main()
