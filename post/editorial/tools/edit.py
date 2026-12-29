"""Portable editor launcher. No downloads, media uploads or host-specific build paths."""
import sys
sys.dont_write_bytecode=True
import argparse,shutil,tempfile
from model import *
from validate import check as validate
from timeline import timeline
SELF=Path(__file__).resolve().parent
def manifest(root):
    allnames=sorted(p for p in root.rglob('*')if p.is_file() and p.name!='SHA256SUMS' and not p.name.startswith('.')and '__pycache__' not in p.parts)
    require(all(not p.is_symlink()for p in allnames),'No external symlinks allowed')
    (root/'SHA256SUMS').write_bytes(''.join(sha(p)+'  '+p.relative_to(root).as_posix()+'\n'for p in allnames).encode('utf8'))
def verify(root,native=None):
    listed=set()
    for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        h,name=line.split('  ',1);path=(root/name).resolve()
        require(path.is_relative_to(root) and name not in listed and path.is_file(),'Invalid or missing file '+name)
        require(sha(path)==h,'Changed file '+name)
        listed.add(name)
    require(all(p in listed for p in ('media/Colony-HD.mp4','Mars-Mix.blend','Mars-Edit.blend','Mars-Text-zh-Hans.blend','Mars-Text-en.blend','edit/sources.json')),'Incomplete package')
    if native:
        stamp=read(root/'edit/sources.json')['native']
        require(native.stat().st_size==stamp['bytes'] and sha(native)==stamp['sha256'],'4K source is not the matching print')
    info=validate(root)
    print('VERIFIED',len(listed),'files,',info['frames'],'frames,',len(info['faults']),'negative tests','+ 4K SHA256' if native else '',flush=True)
    return info
def call(args,env=None,log=None):
    if log:
        with log.open('wb')as dst:
            result=subprocess.run(list(map(str,args)),env=env,stdout=dst,stderr=subprocess.STDOUT)
        if result.returncode:
            print(log.read_text(encoding='utf8',errors='replace')[-2000:],file=sys.stderr)
            raise RuntimeError('See '+str(log))
    else:subprocess.run(list(map(str,args)),env=env,check=True)
def blender(command,script,*args,log=None):
    exe=command or os.environ.get('BLENDER_BIN')or shutil.which('blender')
    require(exe,'Set BLENDER_BIN or pass --blender with the executable filename')
    print('Blender',script,log.name if log else '',flush=True)
    # A process-local scratch profile keeps the editor settings and cache of normal users untouched.
    with tempfile.TemporaryDirectory(prefix='vse-',dir=str(log.parent)if log else None)as tmp:
        env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
        for k in ('TMPDIR','TMP','TEMP','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS','XDG_CACHE_HOME'):
            item=Path(tmp)/k;item.mkdir();env[k]=str(item)
        call([exe,'--background','--factory-startup','--offline-mode','--app-template','Video_Editing','--disable-autoexec',
              '-t','4','--python-exit-code','1','-P',SELF/script,'--',*args],env,log)
def scratch(p):
    p=p.resolve()
    require(not p.exists(),'Use an empty NEW output path instead of overwriting previous work')
    p.mkdir(parents=True);return p
def py(script,*args,exe=None):
    call([exe or sys.executable,'-B',SELF/script,*args])
def make(a):
    root=BASE
    original=bool(a.project)
    require(original==bool(a.proxy and a.native) and (original or not a.proxy and not a.native),'Pass --project, --proxy and --native together')
    dest=scratch(a.out)
    # Only the working project is rebuilt. Delivery proof belongs to the tested release, not a variant.
    (dest/'tools').mkdir();(dest/'proof').mkdir()
    for p in SELF.glob('*.py'):shutil.copyfile(p,dest/'tools'/p.name)
    for name in ['README.md','REBUILD.md','requirements.txt','checks-optional.txt']:
        if (root/name).is_file():shutil.copyfile(root/name,dest/name)
    if original:
        from stage import stage
        stamp=read(root/'edit/sources.json')
        stage(dest,a.project,a.proxy,a.native,a.conform or a.project/'.cache/conform-p05',a.sound or a.project/'.cache/sound-p04',
              stamp['proxy']['sourceSHA256'],stamp['native']['sha256'],stamp.get('sourceSequenceSHA256'))
        require(read(dest/'edit/sources.json')['files']==stamp['files'],'Project, type or audio changed')
    else:
        for name in ['source','subtitles','edit']:
            shutil.copytree(root/name,dest/name,ignore=shutil.ignore_patterns('__pycache__','.DS_Store'))
        (dest/'media').mkdir()
        for item in [PROXY,*[wavefile(k)for k in TRACKS]]:shutil.copyfile(root/item,dest/item)
    for kind,media in [('hd',HD),('uhd',UHD),('hd',LABEL_HD),('uhd',LABEL_UHD)]:
        labels=media in (LABEL_HD,LABEL_UHD)
        record=('proof/labels-' if labels else 'proof/titles-')+kind+'.json'
        if original or a.redraw:
            py('titles.py','--root',dest,'--size',kind,'--speech','none'if labels else'zh-Hans','--out',dest/media,'--record',dest/record)
            require(read(root/record)['rawSHA256']==read(dest/record)['rawSHA256'],'Redrawn graphics differ from release pixels')
        else:
            for path in (media,record):shutil.copyfile(root/path,dest/path)
    timeline(dest,dest)
    for stem in ['Mars-Edit','Mars-Mix']:
        blender(a.blender,'vse.py','--root',dest,'--input',dest/(stem+'.otio'),'--out',dest/(stem+'.blend'))
    for lang in ('zh-Hans','en'):
        blender(a.blender,'live.py','--root',dest,'--input',dest/'Mars-Edit.blend','--language',lang,'--out',dest/('Mars-Text-'+lang+'.blend'))
    write(dest/'proof/structure.json',validate(dest))
    (dest/'proof/README.md').write_text('# 本次复建\n\n见 [结构校验](structure.json)。可按 [复建说明](../REBUILD.md) 运行实机复验。\n',encoding='utf8')
    manifest(dest);verify(dest)
def review(a):
    """Forensic checks write only to a new scratch directory, never to the distributed package."""
    root=BASE;tmp=scratch(a.out);proof=tmp/'proof';proof.mkdir()
    report=verify(root)
    write(proof/'structure.json',report)
    native=a.native.resolve()if a.native else None
    require(not a.proxy or native,'--proxy requires the matching --native')
    def B(name,script,*args):
        blender(a.blender,script,'--root',root,*args,log=tmp/(name+'.log'))
    edit=root/'Mars-Edit.blend';mix=root/'Mars-Mix.blend'
    def reopen(path,folder,*,audio='none',frames='none',master=None,modified=False):
        options=['--native',master]if master else []
        if modified:options+=['--modified']
        B(folder.replace('/','-'),'vse_test.py','--input',path,'--scratch',tmp/folder,'--frames',frames,'--audio',audio,*options)
    def live(lang,mode,master=None):
        tag='uhd' if master else 'hd'
        path=root/('Mars-Text-'+lang+'.blend')
        if master:
            output=tmp/('Mars-Text-'+lang+'-UHD.blend')
            B('native-'+lang,'vse.py','--input',path,'--out',output,'--native',master)
            path=output
        opt=['--native',master]if master else []
        target=tmp/'live'/(lang+'-'+tag)
        B('live-'+lang+'-'+tag,'live.py','--language',lang,'--test',mode,'--input',path,'--out',target,*opt)
        return target
    # Reopen all 809 strips in four independent sessions.
    if a.quick:
        for n,path in [('edit',edit),('mix',mix)]:
            reopen(path,n,frames='0,2136,3455')
            write(proof/(n+'.json'),read(tmp/n/'reopen.json'))
        for lang in ('zh-Hans','en'):
            q=live(lang,'probe');write(proof/('text-'+lang+'.json'),read(q/'reopen.json'))
        print('QUICK PASS • four Blender projects reopened',flush=True)
        return
    if a.proxy:
        py('media_test.py','--scope','everything','--native',native,'--proxy',a.proxy,'--out',proof)
    else:py('media_test.py','--scope','alpha','--out',proof)
    py('title_test.py','--scratch',tmp/'language','--report',proof/'language.json')
    for key in ['sum',*STEMS,'mix']:
        reopen(mix if key=='mix' else edit,'stems/'+key,audio='sum'if key=='mix'else key,frames='0,2136,3455'if key=='mix'else'none')
    py('vse_compare.py','--audio','--scratch',tmp/'stems','--report',proof/'vse-audio.json')
    for key in ['hd','uhd']:
        master=native if key=='uhd' else None
        if key=='uhd' and not master:continue
        path=edit;extra=[]
        if master:
            path=tmp/'Mars-Edit-UHD.blend'
            B('relink','vse.py','--input',edit,'--out',path,'--native',master)
            extra=['--native',master]
        reopen(path,key,frames='cuts',master=master)
        py('vse_compare.py','--scratch',tmp/key,'--report',proof/('vse-'+key+'.json'),*extra)
    sub=tmp/'change';sub.mkdir();altered=sub/'altered.blend'
    B('change','vse_change.py','--input',edit,'--out',altered,'--record',sub/'edit.json')
    reopen(altered,'change/hd',frames='2136,3218',audio='sum',modified=True)
    if native:
        path=sub/'altered-UHD.blend'
        B('change-relink','vse.py','--input',altered,'--out',path,'--native',native)
        reopen(path,'change/uhd',frames='2136,3218',audio='sum',master=native,modified=True)
        py('change_compare.py','--scratch',sub,'--native',native,'--report',proof/'modification.json')
    en=tmp/'language/en.mov';enproject=tmp/'English.blend'
    B('replace','vse.py','--input',altered,'--overlay',en,'--size','hd','--out',enproject)
    B('replace-check','vse_test.py','--input',enproject,'--overlay',en,'--modified','--frames','29,30,55,80,81,2136,2137,3218','--scratch',tmp/'newplate')
    py('overlay_test.py','--scratch',tmp/'newplate','--title',en,'--edit',sub/'edit.json','--out',proof/'overlay.json')
    for lang in ('zh-Hans','en'):
        live(lang,'all')
        if native:live(lang,'cues',native)
    extra=['--native',native]if native else []
    py('live_compare.py','--scratch',tmp/'live','--report',proof/'live.json',*extra)
    for tag,master in [('',None),('native-',native)]:
        if tag and not master:continue
        extra=[]
        if master:
            target=tmp/'online'
            timeline(root,target,master,True)
            extra=['--folder',target,'--native',master]
        if a.otio_python:py('interop.py','--out',proof/(tag+'otio.json'),*extra,exe=a.otio_python)
        if a.dtd:py('interop.py','--out',proof/(tag+('xml'if tag else'fcpxml')+'.json'),'--dtd',a.dtd,*extra)
    print('PROOF PASS •',', '.join(sorted(x.name for x in proof.glob('*.json'))),flush=True)
def main():
    parser=argparse.ArgumentParser(description='《赤昼》离线剪辑工程')
    sub=parser.add_subparsers(dest='cmd',required=True)
    for name,desc in [('verify','校验原包、时间线和字幕，可加 4K 文件'),('local','为本机生成 FCPXML 和 OTIO'),('relink','对已剪的 Blender 副本回套原生画面'),('overlay','按既有切点替换透明字层'),('build','从套装或锁定项目复建四份剪辑工程'),('proof','实际打开、渲染、混出与故障测试')]:
        p=sub.add_parser(name,help=desc)
        if name!='verify':p.add_argument('--out',type=Path,required=True)
        if name in ['relink','overlay','build','proof']:p.add_argument('--blender',help='Blender 5.2 executable or use BLENDER_BIN')
        if name!='overlay':p.add_argument('--native',type=Path,required=name=='relink')
        else:p.add_argument('--title',type=Path,required=True)
        if name in ['build','proof']:p.add_argument('--proxy',type=Path,help='Original clean-hd.mp4 with chapter track and AAC')
        if name=='build':
            p.add_argument('--redraw',action='store_true')
            p.add_argument('--project',type=Path);p.add_argument('--conform',type=Path);p.add_argument('--sound',type=Path)
        if name=='proof':
            p.add_argument('--quick',action='store_true')
            p.add_argument('--dtd',type=Path,help='Local Apple FCPXML 1.11 DTD, not included')
            p.add_argument('--otio-python',help='Interpreter with OpenTimelineIO + CMX adapter')
        if name in ['relink','overlay']:p.add_argument('--input',type=Path,default=BASE/'Mars-Edit.blend')
    a=parser.parse_args()
    if a.cmd=='verify':verify(BASE,a.native)
    elif a.cmd=='local':timeline(BASE,scratch(a.out),a.native.resolve()if a.native else None,True)
    elif a.cmd=='overlay':
        from media_test import inspect_clock,probe
        require(a.input.suffix=='.blend' and a.input.is_file(),'Select a Blender HD or UHD timeline')
        mode='uhd' if probe(a.title)[2]=='3840x2160' else 'hd'
        inspect_clock(a.title,extract(BASE),'title-'+mode)
        blender(a.blender,'vse.py','--input',a.input,'--out',a.out,'--overlay',a.title,'--size',mode)
    elif a.cmd=='relink':
        require(a.input.suffix=='.blend' and a.input.is_file(),'Select an existing .blend')
        blender(a.blender,'vse.py','--input',a.input,'--out',a.out,'--native',a.native)
    elif a.cmd=='build':make(a)
    elif a.cmd=='proof':review(a)
if __name__=='__main__':main()
