#!/usr/bin/env python3
"""Recover both P07 inserts from the three sealed offline packages and the supplied native tools."""
import argparse,hashlib,json,os,platform,re,shutil,subprocess,sys,zipfile
from pathlib import Path,PurePosixPath

SRC='red-day-source.zip'
DEPS='red-day-offline-deps.zip'
CAM='接片与复算.zip'
PACKS={
    SRC:('f437134dfcd7ef7c6a33f5580e0559713457ff574740e118e2df2411604eefad','mars-colony-1000-days'),
    DEPS:('47d1089fa1c49da20fb6f48579a74b2698825a37f3ba13f99e65a97c892df237','portable'),
    CAM:('a39e3e09dbe934b75a89fdaca41dc0d1e033f7322d8252f2ea155e60114c30d6','SOL1000-kit')}
SOURCE_REF='613cb53c0512df04dd1ce16c2a92846f26d250fc'
TRACK='12def4a12cbeaddddb3f8a2d32a128abaa859d1f73d893399b1e4af0cabcbb60'
CLEAN='ba092ac7f349f908e7dfd63f1c212761450d5999a69a15f5a300bb7728d4288a'
TITLED='7622c016d737d2daedb122581f02f2aac44896511c12a7d46a3cd3c05189e703'
NATIVE='post/guide/native'
RENDER_TOOLS={'print_insert.py': '72a8fc261676d794bc6b388138c7b968f104f6a7f3ca9bd5b96aa0019fdceb27', 'render.mjs': '59200f576eb0f4989a58d6ebd9f78dc8465f02abbc8b397c0e8e50f3d30a31dd', 'run.py': '5bd029c370d6d8f95ac8f5235a14fe2c0b466013992c06c97eb60a870de0e96a'}
CAMERA='../SOL1000-kit/take/take.camera.json'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def shafile(p):
    h=hashlib.sha256()
    with p.open('rb')as stream:
        for block in iter(lambda:stream.read(4194304),b''):h.update(block)
    return h.hexdigest()
def rawhash(data):return hashlib.sha256(data).hexdigest()
def read(p):return json.loads(p.read_bytes())
def extract(folder,base):
    report={}
    for n,(expected,top)in PACKS.items():
        p=folder/n
        need(p.is_file()and not p.is_symlink()and shafile(p)==expected,'Not the pinned package '+n)
        with zipfile.ZipFile(p)as z:
            if n==SRC:need(z.comment.decode()==SOURCE_REF,'Wrong archived commit')
            names=set();unpacked=0
            for entry in z.infolist():
                name=entry.filename;parts=PurePosixPath(name).parts
                need(parts and parts[0]==top and '..' not in parts and not set(parts)&{'.cache','node_modules'}
                     and name not in names and '\\'not in name and ':'not in name and entry.external_attr>>28 in (0,8)
                     and (not entry.is_dir() or entry.file_size==0),'Unexpected ZIP entry '+name)
                names.add(name);unpacked+=entry.file_size
            need(unpacked<700_000_000,'Unexpected archive size')
            z.extractall(base)
            report[n]=dict(sha256=expected,archiveBytes=p.stat().st_size,entries=len(names),files=sum(not q.is_dir() for q in z.infolist()),unpackedBytes=unpacked)
    return report
def verify_movie(ffprobe,video,expected,receipt):
    d=read(receipt);digest=shafile(video)
    need(d['sha256']==digest==expected and d['bytes']==video.stat().st_size,'Unexpected video bytes '+video.name)
    need(d['range']==[2252,2300] and d['status']=='PASS'and d['cameraSHA256']==TRACK,'Source range or camera')
    q=json.loads(subprocess.check_output([ffprobe,'-v','error','-show_streams','-show_packets',
              '-show_data_hash','sha256','-of','json',str(video)]))
    v,t=q['streams']
    wanted=dict(codec_name='prores',profile='HQ',codec_tag_string='apch',width=3840,height=2160,pix_fmt='yuv422p10le',
        color_range='tv',color_space='bt709',color_primaries='bt709',color_transfer='bt709',avg_frame_rate='24/1',
        time_base='1/48000',start_pts=0,duration_ts=96000,nb_frames='48')
    need(all(v.get(k)==val for k,val in wanted.items()),'Native 4K profile changed')
    need(t['codec_tag_string']=='tmcd' and v['tags']['timecode']==t['tags']['timecode']=='00:01:33:20','Wrong timecode')
    packets=[pkt for pkt in q['packets']if pkt['stream_index']==v['index']]
    need(len(packets)==len(d['packets'])==48,'Video packet count')
    payload=[]
    for i,(packet,rec)in enumerate(zip(packets,d['packets'])):
        need(packet['pts']==packet['dts']==i*2000 and packet['duration']==2000,'Video packet grid')
        need(rec['f']==2252+i and packet['data_hash'].lower()=='sha256:'+rec['sha256'],'Video packet hash')
        payload.append(rec['sha256'])
    tm=[pkt for pkt in q['packets']if pkt['stream_index']==t['index']]
    need(len(tm)==1 and tm[0]['data_hash'].lower()=='sha256:'+rawhash((2252).to_bytes(4,'big')),'Timecode payload')
    return dict(file=video.name,sha256=digest,bytes=d['bytes'],profile=wanted,videoPackets=len(payload),audioStreams=0,
          timecode=v['tags']['timecode'],packetSequenceSHA256=rawhash(''.join(payload).encode()),receiptSHA256=shafile(receipt)),payload
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archives',type=Path,required=True)
    p.add_argument('--native',type=Path,default=Path(__file__).resolve().parent/'../../../..'/NATIVE)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--node',default='node');p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    p.add_argument('--ffmpeg',default='ffmpeg');p.add_argument('--chrome',default=os.environ.get('CHROME'))
    o=p.parse_args()
    src=o.native.resolve();archives=o.archives.resolve();base=o.out.resolve()
    need(src.is_dir() and not base.exists()and not base.is_relative_to(src) and not base.is_relative_to(archives),'Use an empty new work path outside all inputs')
    for key in ['ffmpeg','probe','node']:
        path=shutil.which(getattr(o,key));need(path,'Missing executable --'+key);setattr(o,key,str(Path(path).resolve()))
    base.mkdir(parents=True)
    temp=base/'temp';temp.mkdir()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temp),TMP=str(temp),TEMP=str(temp),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    for k in ('NODE_OPTIONS','NODE_PATH','PYTHONPATH','PYTHONSTARTUP','FFREPORT'):env.pop(k,None)
    if o.chrome:env['CHROME']=str(Path(o.chrome).resolve())
    report=dict(status='WORKING',sourceCommit=SOURCE_REF,scriptSHA256=shafile(Path(__file__)),
                inputs=extract(archives,base),network=dict(installation='portable archive, no npm download',browser='offline context'))
    root=base/PACKS[SRC][1];kit=base/PACKS[CAM][1]
    clean=base/'P07-native';titles=base/'P07-titles';second=base/'P07-reprint'
    need(not(root/'node_modules').exists()and not(root/'.cache').exists()and not(root/NATIVE).exists(),'Expected pristine tree')
    need(shafile(root/CAMERA)==TRACK,'Wrong archived browser camera')
    report['cameraSHA256']=TRACK
    def run(name,argv,cwd=root):
        print(name,flush=True)
        proc=subprocess.run(argv,cwd=cwd,env=env,capture_output=True)
        if proc.returncode:
            raise ValueError(name+' failed: '+(proc.stderr or proc.stdout).decode('utf8','replace')[-1150:])
        return proc.stdout.decode('utf8')
    py=[sys.executable,'-IBS']
    sourceProof=json.loads(run('Check original release',py+['tools/verify-release.py','--json']))
    need(sourceProof['status']=='PASS','Source verification')
    report['sourceChecks']={k:sourceProof[k]for k in ['status','accountFields','mutationCount','verifiedLabCases']}
    run('Verify camera package',py+['check-kit.py'],kit)
    versions=json.loads(run('Read type dependencies',[sys.executable,'-B','-c',
        'import sys,json,numpy,PIL,fontTools;from PIL import features; print(json.dumps(dict(numpy=numpy.__version__,Pillow=PIL.__version__,fonttools=fontTools.__version__,FreeType=features.version("freetype2"))))']))
    versions.update(python=platform.python_version(),os=sys.platform,architecture=platform.machine())
    for name,exe,param in [('ffmpeg',o.ffmpeg,'-version'),('ffprobe',o.probe,'-version'),('node',o.node,'--version')]:
        versions[name]=run(name+' version',[exe,param]).splitlines()[0].split(' Copyright')[0]
    report['tools']=versions
    deps=[o.node,'../portable/recover.mjs']
    installed=json.loads(run('Restore locked dependencies',deps+['install','.']))
    checked=json.loads(run('Check installed tree',deps+['check','.']))
    need(installed['result']==checked['result']=='PASS' and installed['verifiedPackageFiles']==checked['verifiedPackageFiles'],'Dependencies')
    report['install']={k:installed[k]for k in ('manifestSHA256','verifiedPackageFiles','target')}
    target=root/NATIVE
    need(all(p.is_file()and not p.is_symlink()and p.suffix in ('.py','.mjs','.md','.in') for p in src.iterdir()),'Use the clean native distribution directory')
    original={p.name:shafile(p)for p in sorted(src.iterdir())}
    required=RENDER_TOOLS
    need(all(original.get(k)==v for k,v in required.items()),'Unexpected version of one of the three production tools')
    shutil.copytree(src,target)
    need(all(shafile(target/k)==v for k,v in original.items()),'Private tool copy differs')
    report['nativeFiles']=original
    need(not(root/'.cache').exists(),'Unexpected pre-existing cache')
    options=['--node',o.node,'--ffmpeg',o.ffmpeg,'--probe',o.probe]
    driver=py+[NATIVE+'/run.py','--camera',CAMERA,'--out','../P07-native',*options]
    rendering=run('Render all 48 camera frames and print clean 4K',driver)
    def parse_frame_events(text):
        return [json.loads(line)for line in text.splitlines()if line.startswith('{')]
    gen=parse_frame_events(rendering)
    need(gen[0]['reused']==0 and gen[-2]['made']==48 and gen[-1]['status']=='PASS','Clean run reused existing plates')
    frames=read(clean/'frames.json')
    need(frames['distinctImages']==frames['count']==48 and len(frames['records'])==48,'Duplicate or missing frames')
    settings=frames['settings']
    need([settings[k]for k in ('w','h','clock','samples','cinema')]==[3840,2160,24,4,True],'Wrong aperture pipeline')
    for i,row in enumerate(frames['records'],2252):
        need(row['plan']['f']==i and row['sha256']==shafile(clean/'plates'/('%05d.png'%i)),'Bad PNG frame')
        need(row['networkRequests']==0 and row['gl']['msaa']==4 and row['gl']['finish']=='B','GPU profile or requests')
    versions['chrome']=frames['records'][0]['browser']
    versions['gpu']=frames['records'][0]['renderer']
    versions['three']=settings['three']
    report['network']['reportedBrowserRequests']=sum(row['networkRequests']for row in frames['records'])
    report['render']=dict(freshFrames=48,reusedFrames=0,sequenceSHA256=frames['sequenceSHA256'],
             firstPNG=frames['records'][0]['sha256'],lastPNG=frames['records'][-1]['sha256'])
    baseline=shafile(clean/'receipt.json')
    verify=parse_frame_events(run('Reopen and decode with --check',driver+['--check']))
    need(verify[0]['needed']==[] and verify[0]['reused']==48 and verify[-1]['status']=='PASS'and
         shafile(clean/'receipt.json')==baseline,'--check altered the proof or failed')
    report['cleanCheck']=dict(status='PASS',decodedFrames=verify[-1]['count'],receiptUnchanged=True,
                     minimumLumaPSNR=verify[-1]['minimumLumaPSNR'])
    printer=py+[NATIVE+'/print_insert.py','--native','../P07-native',*options]
    run('Print original typography in a fresh title process',printer+['--out','../P07-titles'])
    report['clean'],a=verify_movie(o.probe,clean/'Pickup-4K.mov',CLEAN,clean/'receipt.json')
    report['titles'],b=verify_movie(o.probe,titles/'Pickup-4K-Titles.mov',TITLED,titles/'titles.json')
    difference=sum(left!=right for left,right in zip(a,b))
    need(difference==48,'Expected 48 printed frames')
    # Independent title pass. No reused conform directory, audio, or pre-rendered type.
    con=base/'regenerated'
    run('Rebuild separate conform tables',[o.node,'tools/conform.mjs','../regenerated'])
    tables=read(titles/'titles.json')['conform']
    need(all(shafile(con/k)==v for k,v in tables.items()),'Title table mismatch')
    layers=[sys.executable,'-B','tools/titles.py','--width','3840','--height','2160','--first','2252','--last','2299','--conform','../regenerated']
    h=hashlib.sha256();pixels=[];size=3840*2160*4
    print('Check every generated RGBA layer without storing a raw movie',flush=True)
    with subprocess.Popen(layers,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)as process:
        try:
            for f in range(2252,2300):
                rgba=process.stdout.read(size)
                need(len(rgba)==size,'Short title layer')
                h.update(rgba);alpha=rgba[3::4];pixels.append(len(alpha)-alpha.count(0))
            need(process.stdout.read(1)==b''and process.wait()==0 and min(pixels)>0,'Layer count, alpha or type validation')
            log=process.stderr.read().decode('utf8')
            glyphs=re.search(r'(\d+) glyphs . PASS',log)
            need(glyphs,'Missing font coverage proof')
        except BaseException:
            process.kill();raise
    run('Reprint titles from the independent conform tables',printer+['--out','../P07-reprint','--conform','../regenerated'])
    secondProof,secondPayload=verify_movie(o.probe,second/'Pickup-4K-Titles.mov',TITLED,second/'titles.json')
    need(secondProof==report['titles'] and b==secondPayload,'Reprint differs')
    need(shafile(clean/'receipt.json')==baseline and shafile(clean/'Pickup-4K.mov')==CLEAN,'Print changed clean movie')
    report['titleLayers']=dict(status='PASS',conform=tables,rgbaSequenceSHA256=h.hexdigest(),layers=len(pixels),
        nontransparentPixels=pixels,glyphs=int(glyphs.group(1)),changedVideoPackets=difference,secondPrintIdentical=True)
    need(not(root/'.cache').exists(),'Unexpected generated source-tree cache')
    report['retainedBytesBeforeReceipt']=sum(q.stat().st_size for q in base.rglob('*')if q.is_file())
    report['status']='PASS'
    with (base/'receipt.json').open('x',encoding='utf8')as f:json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
    print('PASS',CLEAN,TITLED)
if __name__=='__main__':main()
