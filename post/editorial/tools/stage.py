"""Build the portable proxy, text sources and metadata from the approved local project."""
import sys
sys.dont_write_bytecode=True
import shutil,argparse,wave
from model import *
def stage(root,project,proxy,master,conform,sound,expect_proxy=None,expect_native=None,sequence=None):
    psha=sha(proxy);nsha=sha(master)
    if expect_proxy:require(psha==expect_proxy,'Unexpected HD source')
    if expect_native:require(nsha==expect_native,'Unexpected UHD source')
    if sequence:require(re.fullmatch(r'[a-f0-9]{64}',sequence),'Sequence SHA256 format')
    for s in ['media','source/conform','source/film/type','source/tools','source/data','edit','subtitles','proof']:
        (root/s).mkdir(exist_ok=True,parents=True)
    origins={}
    def cp(source,name):
        target=root/name;shutil.copyfile(source,target);origins[name]=sha(source)
        require(sha(target)==origins[name],'Copy failed '+name)
    for part in ['tools/titles.py','film/reading.json','film/graphics.json','data/state.json',
                 *['film/type/'+q for q in ('SolSans-Bold.otf','SolSans-Regular.otf','OFL.txt','type.json')]]:
        cp(project/part,'source/'+part)
    for part in ['frames.csv','shots.csv','chapters.ffmeta','chapters.txt','identities.json','sections.json','water-pair.json']:
        cp(conform/part,'source/conform/'+part)
    for lang in ('zh-Hans','en'):
        for ext in ('srt','vtt'):
            name=lang+'.'+ext
            cp(conform/('read-'+name),'subtitles/'+name)
    cp(sound/'mix.json','edit/mix.json');cp(sound/'sound-cues.json','edit/sound-cues.json')
    mixes=read(sound/'mix.json')['tracks']
    for name in TRACKS:
        path=sound/(name+'.wav')
        cp(path,wavefile(name));require(origins[wavefile(name)]==mixes[name]['sha256'],'Sound checksum '+name)
        with wave.open(str(path),'rb')as wav:require(wav.getparams()[:4]==(2,3,48000,NS),'Wave format')
    tm=extract(root);write(root/'edit/timeline.json',tm);csvwrite(root/'edit/chapters.csv',tm['chapters']);csvwrite(root/'edit/shot-map.csv',tm['shots'])
    ff(['-y','-i',proxy,'-map','0:v:0','-an','-sn','-dn','-map_metadata:g','-1','-map_chapters','-1','-c:v','copy','-video_track_timescale','48000','-movflags','+faststart',root/PROXY])
    def pkt(p):return ff(['-i',p,'-map','0:v:0','-c:v','copy','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
    h=pkt(proxy);require(h==pkt(root/PROXY),'Source picture packet stream must remain untouched')
    print('HD picture packets and source hashes checked.',flush=True)
    write(root/'edit/sources.json',dict(project='mars-colony-1000-days',sourceSequenceSHA256=sequence,conform='conform-p05',sound='sound-p04',files=origins,
        proxy=dict(file=PROXY,sha256=sha(root/PROXY),sourceSHA256=psha,sourceBytes=proxy.stat().st_size,videoPacketsSHA256=h,width=1920,height=1080),
        native=dict(name=NATIVE,sha256=nsha,bytes=master.stat().st_size,width=3840,height=2160,codec='apch')))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--project',type=Path,required=True);p.add_argument('--proxy',type=Path,required=True)
    p.add_argument('--native',type=Path,required=True);p.add_argument('--conform',type=Path);p.add_argument('--sound',type=Path)
    p.add_argument('--expect-proxy');p.add_argument('--expect-native');p.add_argument('--sequence',help='Producer-supplied picture sequence SHA256')
    a=p.parse_args();stage(a.root,a.project,a.proxy,a.native,a.conform or a.project/'.cache/conform-p05',a.sound or a.project/'.cache/sound-p04',a.expect_proxy,a.expect_native,a.sequence)
