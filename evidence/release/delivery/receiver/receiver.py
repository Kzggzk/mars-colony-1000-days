#!/usr/bin/env python3
"""Offline receiving check for the 600-entry SOL 1000 final. Requires Python 3.9+, FFmpeg and NumPy for the short sample."""
from pathlib import Path,PurePosixPath
import struct,base64,argparse,collections,hashlib,io,json,os,re,runpy,shutil,subprocess,sys,tempfile,unicodedata,zipfile

INDEX='red-day-archive-index.zip'
EXTRA='接片与复算.zip'
SPLIT='red-day-clean-4k.mov'
PIN='893ed4365546baa93f9b9309344c46af1bfad1040601907544763b5dc2d3b692'
def require(ok,reason):
    if not ok:raise ValueError(reason)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4<<20),b''): h.update(b)
    return h.hexdigest()
def inventory(raw):
    pairs={}
    for line in raw.decode('utf8').splitlines():
        h,k,n=line.partition('  ')
        require(k and re.fullmatch('[0-9a-f]{64}',h) and n not in pairs,'bad hash line')
        rel(n)
        pairs[n]=h
    return pairs
def rel(n):
    p=PurePosixPath(n)
    require(not p.is_absolute() and p.as_posix()==n and '..' not in p.parts and n!='.' and '\\'not in n and ':'not in n,'unsafe path')
def archiveNames(z):
    names=z.namelist()
    require(len({unicodedata.normalize('NFC',n).casefold() for n in names})==len(names),'duplicate archive path')
    for v in z.infolist():
        rel(v.filename)
        require(not v.is_dir() and (v.external_attr>>28)in(0,8) and not v.flag_bits&1,'unsafe archive member')
    return set(names)
def expand(pack,prefix,parent):
    with zipfile.ZipFile(pack)as z:
        members=archiveNames(z)
        raw=z.read(prefix+'/SHA256SUMS')
        files=inventory(raw)
        require(members=={prefix+'/'+n for n in [*files,'SHA256SUMS']},'incomplete nested inventory')
        root=parent/prefix;root.mkdir()
        (root/'SHA256SUMS').write_bytes(raw)
        for name,expected in files.items():
            p=root/name;p.parent.mkdir(exist_ok=True,parents=True)
            data=z.read(prefix+'/'+name)
            require(digest(data)==expected,'nested hash '+name)
            p.write_bytes(data)
        return root,files
def run(root,argv,expected=0,reason=''):
    env=dict(os.environ,TMPDIR=str(root),TMP=str(root),TEMP=str(root),PYTHONDONTWRITEBYTECODE='1')
    p=subprocess.run([sys.executable,'-IBS',*map(str,argv)],cwd=root,capture_output=True,env=env)
    text=p.stdout.decode('utf8').strip()
    err=p.stderr.decode('utf8').strip()
    require(p.returncode==expected and reason in text+err,'unexpected result: '+(err or text)[-200:])
    return text,err
def flip(p,at):
    with p.open('r+b')as f:
        f.seek(at);old=f.read(1)
        require(len(old)==1,'invalid edit offset')
        f.seek(at);f.write(bytes([old[0]^1]))
def resume_test(tool,tmp,piece,meta):
    # This function never opens a connection. The pinned reader receives
    # an in-memory test response built from a locally supplied part.
    code=runpy.run_path(str(tool))
    data=piece.read_bytes()
    require(digest(data)==meta['sha256'],'bad transport input')
    offset=1_234_567
    f=tmp/meta['name'];pending=tmp/(f.name+'.download')
    pending.write_bytes(data[:offset]);prefix=sha(pending)
    class Local:
        def __init__(self,delta):self.delta=delta
        def open(self,r,timeout):
            require(r.get_header('Range')==f'bytes={offset}-','incorrect request range')
            b=io.BytesIO(data[offset:])
            b.status=206
            b.headers={'Content-Range':f'bytes {offset+self.delta}-{len(data)-1}/{len(data)}'}
            return b
    try:
        code['remote'](f,meta,code['TAG'],attempts=1,opener=Local(1))
    except ValueError as e:
        require('续传范围不符' in str(e),'unexpected offset failure')
    else:raise ValueError('wrong range accepted')
    require(not f.exists() and sha(pending)==prefix,'damaged partial after bad resume')
    code['remote'](f,meta,code['TAG'],attempts=1,opener=Local(0))
    require(sha(f)==meta['sha256'] and not pending.exists(),'resume failed')
    return {'method':'local byte stream, simulated HTTP 206, no server','part':meta['name'],
            'offset':offset,'offsetPlusOneRejected':True,'badResponseKeptPrefix':True,'resumedSHA256':sha(f)}
LEGACY='f7b662ab722874b3ef9b57f77dae37ed397178fc676ec14b75d0c0ddb5287fc1'
BASE='f915e44669ddcd7d2e6b25af0dcffbc8d572004df59938ea1b031eabfc7fa147'
def inspect_clip(data):
    """Independent parse for both pinned compact (version 0) ISO BMFF samples."""
    def boxes(raw):
        pos=0
        while pos<len(raw):
            size,key=struct.unpack_from('>I4s',raw,pos)
            require(8<=size<=len(raw)-pos,'ISO box')
            yield key,raw[pos+8:pos+size]
            pos+=size
        require(pos==len(raw),'ISO parent size')
    def get(raw,key):
        one,=[payload for k,payload in boxes(raw) if k==key]
        return one
    def clk(raw):
        require(raw[0]==0,'unexpected media clock version')
        return struct.unpack_from('>II',raw,12)
    def entries(block):
        require(len(block)==8+8*int.from_bytes(block[4:8],'big'),'invalid packet table')
        return list(struct.iter_unpack('>II',block[8:]))
    moov=get(data,b'moov')
    rate,ticks=clk(get(moov,b'mvhd'))
    require((rate,ticks)==(1000,4000),'invalid movie header')
    tracks={}
    for code,trak in boxes(moov):
        if code!=b'trak':continue
        mdia=get(trak,b'mdia')
        kind=get(mdia,b'hdlr')[8:12].decode('ascii')
        require(kind in ('soun','vide')and kind not in tracks,'invalid track kind')
        tb,length=clk(get(mdia,b'mdhd'))
        header=get(trak,b'tkhd')
        edit=get(get(trak,b'edts'),b'elst')
        require((header[0],edit[0],tb)==(0,0,48000),'unexpected track version or base')
        count,dur,skip,speed=struct.unpack_from('>IIiI',edit,4)
        require(count==1 and speed==65536 and dur==int.from_bytes(header[20:24],'big'),'track header and edit conflict')
        stbl=get(get(mdia,b'minf'),b'stbl')
        durations=[step for num,step in entries(get(stbl,b'stts')) for i in range(num)]
        stsz=get(stbl,b'stsz')
        require(len(durations)==int.from_bytes(stsz[8:12],'big') and sum(durations)==length,'packet sizes or cadence')
        tracks[kind]=dict(editMs=dur,mediaTicks=length,scale=tb,start=skip,packets=len(durations),
                          zeroDurations=durations.count(0),lastPacket=durations[-1])
        if kind=='vide':
            composition=get(stbl,b'ctts')
            require(composition[0]==0,'unexpected ctts version')
            delays=[offset for num,offset in entries(composition) for i in range(num)]
            require(len(delays)==len(durations)==96,'number of pictures')
            dts=0;pts=[]
            for delta,wait in zip(durations,delays):
                pts.append(dts+wait-skip);dts+=delta
            pts.sort()
            require(pts==list(range(0,192000,2000)),'presentation order')
            tracks[kind].update(first=pts[0],last=pts[-1],everyPTSVerified=len(pts))
    require(set(tracks)=={'vide','soun'},'missing track')
    return dict(movieMs=ticks,sha256=digest(data),bytes=len(data),tracks=tracks)
def final_release(tmp,nested,files,reader,catalog,cat,transport,archive,previous,edit,trialCheck):
    old=tmp/'legacy';old.mkdir()
    prior=previous/'red-day-resume.zip'
    require(sha(prior)==LEGACY,'wrong legacy transport fixture')
    oldprog,_=expand(prior,'SOL1000-restore',old)
    oldreader=oldprog/'restore-release.py'
    oldcatpath=oldprog/'red-day-catalog.json'
    require(sha(oldcatpath)==sha(previous/oldcatpath.name),'legacy catalog mismatch')
    oldcat=json.loads(oldcatpath.read_bytes())
    require(len(oldcat['items'])==147 and oldcat['items'][1:]==cat['items'][1:],'non-index asset changed')
    require(cat['items'][0]['path']==oldcat['items'][0]['path']==INDEX,'incorrect index slot')
    run(tmp,[oldreader,'list','all'],reason='成品 147 件')
    trialCheck('new reader and legacy catalog',[reader,'list','all','--catalog',oldcatpath],2,'清单指纹不符')
    trialCheck('legacy reader and new catalog',[oldreader,'list','all','--catalog',catalog],2,'清单指纹不符')
    # The index is first. Crossed readers must reject before any independent media.
    require(sha(previous/INDEX)==oldcat['items'][0]['sha256'],'wrong old index')
    trialCheck('new reader and legacy carrier',[reader,'verify','all','--dir',previous],2,'缺失或损坏 '+INDEX)
    trialCheck('legacy reader and new carrier',[oldreader,'verify','all','--dir',transport],2,'缺失或损坏 '+INDEX)
    with zipfile.ZipFile(previous/INDEX) as z:
        oldnames=archiveNames(z)
        priorRaw=z.read('SHA256SUMS')
        require(digest(priorRaw)==oldcat['checksum'],'legacy manifest')
        priorTable=inventory(priorRaw)
        require(len(priorTable)==600 and list(priorTable)[-1]==EXTRA,'legacy supplement entry')
        for name in ['SHA256SUMS',EXTRA]:
            (old/name).write_bytes(z.read(name))
    require(sha(old/EXTRA)==priorTable[EXTRA],'legacy supplement integrity')
    newRaw=(archive/'SHA256SUMS').read_bytes()
    same=priorRaw.splitlines(keepends=True)[:-1]
    require(newRaw.splitlines(keepends=True)[:-1]==same and len(same)==599 and digest(b''.join(same))==BASE,'base 599 changed')
    with zipfile.ZipFile(transport/INDEX)as z:require(archiveNames(z)==oldnames,'embedded coverage changed')
    oldroot,oldFiles=expand(old/EXTRA,'SOL1000-kit',old)
    require(len(oldFiles)==36 and len(files)==40,'kit edition counts')
    run(tmp,[oldroot/'check-kit.py'],reason='PASS 36 files')
    added=sorted(set(files)-set(oldFiles))
    changed=sorted(n for n in oldFiles if files[n]!=oldFiles[n])
    require(len(added)==4 and set(added)=={'timing.py','comparison.html','issue.py','test-browser.mjs'},'missing new tooling')
    require(files['take/Pickup.mov']==oldFiles['take/Pickup.mov'],'changed pickup')
    mix=tmp/'cross';mix.mkdir()
    for label,table,entry in [('legacy kit and new manifest',archive,old),('new kit and legacy manifest',old,archive)]:
        shutil.copyfile(table/'SHA256SUMS',mix/'SHA256SUMS')
        shutil.copyfile(entry/EXTRA,mix/EXTRA)
        trialCheck(label,[archive/'check-delivery.py','--dir',mix,'--manifest-sha256',sha(table/'SHA256SUMS'),'--only',EXTRA],1,EXTRA)
    oldmovie=oldroot/'take/compare.mp4';movie=nested/'take/compare.mp4'
    now=inspect_clip(movie.read_bytes());before=inspect_clip(oldmovie.read_bytes())
    require(before['tracks']['vide']['lastPacket']==0 and before['tracks']['vide']['editMs']==3959,'wrong old fault')
    require(now['tracks']['vide']['lastPacket']==2000 and now['tracks']['vide']['mediaTicks']==192000,'new picture clock')
    require(all(x['editMs']==4000 and x['zeroDurations']==0 for x in now['tracks'].values()),'short or empty track')
    require(now['tracks']['soun']==before['tracks']['soun'],'changed AAC timing')
    trialCheck('old preview under new timing rules',[nested/'timing.py',oldmovie],1,'wrong edit window vide')
    timing=json.loads(run(tmp,[nested/'timing.py',movie])[0])
    signed=json.loads((nested/'take/compare.json').read_bytes())
    require(timing==signed['timing'] and now['sha256']==signed['sha256'],'signed timing')
    require(signed['sourceFrames']==[2228,2324] and signed['changedFrames']==[2252,2300],'insert span')
    require([row['frame']for row in signed['frames']]==list(range(2228,2324)),'preview mapping')
    require(signed['audio']['sampleInterval']==[4456000,4648000] and all(x[0]==0 for x in signed['audio']['lagAndCorrelation']),'audio sync')
    print('PASS • two signed editions, mixed editions refused, ISO tables checked',flush=True)
    # Keep FFmpeg and NumPy usage confined to the original four-second proof.
    sourceProof=json.loads((edit/'proof.json').read_bytes())
    require(sourceProof['acceptanceMovie']['sha256']==json.loads((nested/'picture/proof.json').read_bytes())['acceptanceMovie']['sha256'],'unrelated edit')
    created=tmp/'four-seconds'
    env=dict(os.environ,TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),PYTHONDONTWRITEBYTECODE='1')
    result=subprocess.run([sys.executable,'-B',str(nested/'compare.py'),str(edit),str(created)],cwd=tmp,env=env,capture_output=True)
    require(result.returncode==0,'compare.py failed: '+result.stderr.decode('utf8','replace')[-300:])
    for n in ['compare.mp4','compare.json']:
        require((created/n).read_bytes()==(nested/'take'/n).read_bytes(),'not byte-identical: '+n)
    # Delete generated outputs only in the isolated source copy. issue.py must
    # rebuild its player and package without reading the issued index.html.
    (nested/'index.html').unlink()
    for n in ['compare.mp4','compare.json']:
        shutil.copyfile(created/n,nested/'take'/n)
    remade=tmp/'issued-again.zip'
    run(tmp,[nested/'issue.py',remade,'--pickup',nested/'take/Pickup.mov'],reason='41 kit files')
    require(sha(remade)==sha(archive/EXTRA),'reissued package differs')
    with zipfile.ZipFile(remade)as z:
        require(len(archiveNames(z))==41 and z.testzip() is None,'rebuilt package corrupt')
        page=z.read('SOL1000-kit/index.html')
        require(digest(page)==files['index.html'],'reissued HTML')
        (nested/'index.html').write_bytes(page)
        videos=re.findall(rb'data:video/mp4;base64,([A-Za-z0-9+/=]+)',page)
        require(len(videos)==1 and base64.b64decode(videos[0],validate=True)==movie.read_bytes(),'embedded player mismatch')
    run(tmp,[nested/'check-kit.py'],reason='PASS 40 files')
    print('PASS • compare.py and issue.py independently reproduce the preview, receipt and ZIP',flush=True)
    return dict(legacy=dict(resume=LEGACY,catalog=sha(oldcatpath),index=oldcat['items'][0]['sha256'],
                 manifest=oldcat['checksum'],supplement=priorTable[EXTRA],verifiedNestedEntries=36,clip=before),
                sameFirst599SHA256=BASE,unchangedDirectFiles=146,added=added,changed=changed,
                finalPreview=now,timingMatchesReceipt=True,previewRange=signed['sourceFrames'],
                replacementRange=signed['changedFrames'],audio=signed['audio'],reproduction=dict(
                    sourceMovieSHA256=sourceProof['acceptanceMovie']['sha256'],
                    ffmpeg=sourceProof.get('ffmpeg',''),movieSHA256=sha(created/'compare.mp4'),
                    compareJSONSHA256=sha(created/'compare.json'),indexHTMLSHA256=files['index.html'],
                    embeddedMovieMatches=True,entries=41,archiveSHA256=sha(remade),allBytesMatch=True))
def check_handoff(archive,transport,restored,previous,edit,resume,tmp):
    require(sha(resume)==sha(transport/'red-day-resume.zip')==PIN,'not the sealed 600-item reader')
    program,issued=expand(resume,'SOL1000-restore',tmp)
    reader=program/'restore-release.py';catalog=program/'red-day-catalog.json'
    require(sha(reader)==sha(transport/reader.name) and sha(catalog)==sha(transport/catalog.name),'wrong issued scripts')
    require("PIN='"+sha(catalog)+"'" in reader.read_text(encoding='utf8'),'catalog pin')
    cat=json.loads(catalog.read_bytes());items=cat['items']
    bypath={r['path']:r for r in items}
    require(len(items)==len(bypath)==147,'logical inventory count')
    report={'status':'RUNNING','network':False,'mergedProRes':False,'scope':'600-item 4s revision; no publication, network or scene rendering',
            'sha256':{'resume':sha(resume),'catalog':sha(catalog),'reader':sha(reader),'manifest':cat['checksum']}}
    listing,_=run(tmp,[reader,'list','all'])
    physical=[line.split() for line in listing.splitlines() if len(line.split())==4 and line.split()[1].isdigit()]
    predicted=[];split={};direct={}
    for r in items:
        n=r['path'];rel(n)
        require((restored/n).stat().st_size==r['bytes'],'restored size '+n)
        if n!=INDEX:
            direct[n]=r['sha256']
            require((archive/n).stat().st_size==r['bytes'],'local size '+n)
        if 'parts'not in r:predicted.append([r['group'],str(r['bytes']),n,r['sha256']]);continue
        pieceRows=[];h=hashlib.sha256();ofs=0
        for i,p in enumerate(r['parts'],1):
            name=p['name'];size=p['bytes']
            require(name==n+f'.part{i:03d}' and ((size==24<<20) if i<len(r['parts']) else 0<size<=24<<20),'bad part order')
            raw=(transport/name).read_bytes()
            require(len(raw)==size and digest(raw)==p['sha256'],'piece hash '+name)
            require((restored/'parts'/name).stat().st_size==size,'missing retained piece')
            h.update(raw);pieceRows.append([i,ofs,ofs+size]);ofs+=size
            predicted.append([r['group'],str(size),'parts/'+name,p['sha256']])
        require(ofs==r['bytes'] and h.hexdigest()==r['sha256'],'concatenation failed '+n)
        split[n]=dict(parts=len(pieceRows),bytes=ofs,sha256=h.hexdigest(),lastBytes=r['parts'][-1]['bytes'],offsets=pieceRows)
    require(physical==predicted and len(physical)==208 and len({k[2] for k in physical})==208,'shipping list mismatch')
    total=sum(r['bytes'] for r in items)
    require(total==sum(int(x[1]) for x in physical),'transport byte count')
    report['split']=split
    report['groups']=dict(collections.Counter(r['group']for r in items))
    report['offsetNotation']='[one-based part, byte start inclusive, byte end exclusive]'
    index=transport/INDEX
    require(sha(index)==bypath[INDEX]['sha256']==sha(restored/INDEX),'index archive fingerprint')
    with zipfile.ZipFile(index)as z:
        allItems=archiveNames(z)
        embedded=allItems-{'SHA256SUMS'}
        raw=z.read('SHA256SUMS')
        require(raw==(archive/'SHA256SUMS').read_bytes()==(restored/'SHA256SUMS').read_bytes() and digest(raw)==cat['checksum'],'manifest mismatch')
        table=inventory(raw)
        require(len(table)==600 and len(embedded)==454 and not set(direct)&embedded and set(table)==set(direct)|embedded,'coverage mismatch')
        require(all(table[n]==h for n,h in direct.items()),'incorrect public file digest')
        require(EXTRA in embedded and EXTRA not in direct and list(table)[-1]==EXTRA,'missing supplement in index')
        for n in embedded:
            require(digest(z.read(n))==table[n],'bad embedded member '+n)
        expanded=sum(q.file_size for q in z.infolist())
        trial=tmp/'index';trial.mkdir()
        for n in ['SHA256SUMS','check-delivery.py',EXTRA]:(trial/n).write_bytes(z.read(n))
    # Exercise the original extraction path with just the shipped carrier.
    # The missing 146 independent media products must prevent a false full pass.
    subset=tmp/'fresh';subset.mkdir()
    shutil.copyfile(index,subset/INDEX)
    native=runpy.run_path(str(reader))['inside']
    try:
        native(subset,bypath[INDEX],True,cat)
    except ValueError as e:
        why=str(e)
        require(why.startswith('完整归档校验失败 ') and why.split(' ',1)[1] in direct,'unexpected carrier-only result')
    else:raise ValueError('carrier alone passed as full archive')
    paths={f.relative_to(subset).as_posix() for f in subset.rglob('*') if f.is_file()}
    require(paths==allItems|{INDEX} and (subset/'SHA256SUMS').read_bytes()==raw,'carrier extraction mismatch')
    require(all(sha(subset/n)==table[n] for n in embedded),'extracted files differ from manifest')
    flip(subset/EXTRA,10_000);wrong=sha(subset/EXTRA)
    try:
        native(subset,bypath[INDEX],True,cat)
    except ValueError as e:
        require(str(e)=='已有不同文件 '+EXTRA,'unexpected existing conflict')
    else:raise ValueError('accepted damaged supplemental file')
    require(sha(subset/EXTRA)==wrong,'silently overwrote existing file')
    (subset/EXTRA).unlink()
    try:
        native(subset,bypath[INDEX],True,cat)
    except ValueError as e:
        require(str(e)==why,'unrelated failure on retry')
    else:raise ValueError('incomplete assembly accepted after retry')
    require(sha(subset/EXTRA)==table[EXTRA],'did not restore removed supplement')
    report['carrierOnly']={'nativeReader':'inside(create=True)','extractedListedFiles':len(embedded),
                           'withoutDirectFilesRejected':True,'conflictingFileKeptAndRejected':True,
                           'removedSupplementRecovered':True,'firstUnavailable':why.split(' ',1)[1]}
    shutil.rmtree(subset)
    supplement=trial/EXTRA
    require(sha(supplement)==sha(archive/EXTRA)==sha(restored/EXTRA)==table[EXTRA],'kit does not match')
    report['index']={'bytes':index.stat().st_size,'sha256':sha(index),'expandedBytes':expanded,
                     'signedFiles':len(embedded),'extraMember':'SHA256SUMS','totalMembers':len(allItems)}
    baseBytes=sum((archive/k).stat().st_size for k in table)
    kept=sum(r['bytes']for r in split.values())
    restoredBytes=sum(q.stat().st_size for q in restored.rglob('*')if q.is_file())
    require(restoredBytes==total+kept+expanded==baseBytes+len(raw)+index.stat().st_size+kept,'restored byte accounting')
    report['accounting']={'transportFiles':len(physical),'transportBytes':total,'logicalProducts':len(items),
             'directArchiveFiles':len(direct),'listedArchiveFiles':len(table),'listedBytes':baseBytes,
             'manifestBytes':len(raw),'keptPartBytes':kept,'restoredBytesWithTransport':restoredBytes}
    masters=json.loads((restored/'母版分卷/red-day-masters.json').read_bytes())['files']
    report['masterOffsetCheck']={}
    for group,r in masters.items():
        offset=0
        for i,p in enumerate(r['parts'],1):
            require(p['offset']==offset and p['name']==f'SOL1000-{group}.mov.{i:03d}','master offsets')
            loc='母版分卷/'+p['name']
            require(bypath[loc]['group']==group and bypath[loc]['sha256']==p['sha256'] and bypath[loc]['bytes']==p['bytes'],'master mismatch')
            offset+=p['bytes']
        require(len(r['parts'])==61 and offset==r['bytes'],'incorrect master table')
        report['masterOffsetCheck'][group]=dict(parts=61,endExclusive=offset)
    print('PASS • shipment, index, byte offsets, local handoff',flush=True)
    negative=[]
    def trialCheck(name,args,rc,hit):
        run(tmp,args,rc,hit)
        negative.append(dict(test=name,exit=rc,detected=hit))
    public=['check-delivery.py','--dir',trial,'--manifest-sha256',cat['checksum'],'--only',EXTRA]
    public[0]=trial/public[0]
    flip(supplement,10_000)
    trialCheck('changed one byte of the outer kit',public,1,EXTRA)
    flip(supplement,10_000)
    run(tmp,public,reason='异常 0')
    nested,files=expand(supplement,'SOL1000-kit',tmp)
    require(len(files)==40,'incorrect supplement inventory')
    run(tmp,[nested/'check-kit.py'],reason='PASS 40 files')
    camera=nested/'take/take.camera.json'
    near=len(camera.read_bytes())//2
    flip(camera,near)
    trialCheck('changed one byte of the inner camera file',[nested/'check-kit.py'],1,'different file take/take.camera.json')
    flip(camera,near)
    run(tmp,[nested/'check-kit.py'],reason='PASS 40 files')
    cam=json.loads(camera.read_bytes())
    result=json.loads((nested/'picture/proof.json').read_bytes())
    require(cam['start']==2252 and cam['last']==2299 and result['status']=='PASS','wrong kit timeline')
    require(sha(nested/'take/Pickup.mov')==result['camera']['normalizedSHA256'],'wrong movie in supplement')
    report['supplement']={'path':EXTRA,'signedEntry':list(table).index(EXTRA)+1,'bytes':supplement.stat().st_size,'sha256':sha(supplement),
        'readFrom':'red-day-archive-index.zip','archiveAndRestoredMatch':True,'nestedSHA256SUMS':sha(nested/'SHA256SUMS'),
        'verifiedNestedEntries':len(files),'cameraFramesInclusive':[cam['start'],cam['last']],'pickupSHA256':files['take/Pickup.mov'],
        'listedInEditingOnly':EXTRA in run(tmp,[reader,'list','editing'])[0]}
    print('PASS • supplemental outer and inner checks incl. signed pickup',flush=True)
    report['editionCheck']=final_release(tmp,nested,files,reader,catalog,cat,transport,archive,previous,edit,trialCheck)
    item=bypath[SPLIT];parts=item['parts']
    report['resumeResponse']=resume_test(reader,tmp,transport/parts[-1]['name'],parts[-1])
    job=tmp/'shipping';segments=job/'parts';segments.mkdir(parents=True)
    def partAction(action):return [reader,action,'movies','--only',SPLIT,'--dir',job]
    final=job/SPLIT
    # Copy only the selected HEVC, never the full delivery or either ProRes.
    for chunk in parts[:-1]:shutil.copyfile(transport/chunk['name'],segments/chunk['name'])
    trialCheck('missing final part',partAction('join'),2,parts[-1]['name'])
    require(not final.exists(),'early output on missing part')
    shutil.copyfile(transport/parts[-1]['name'],segments/parts[-1]['name'])
    victim=parts[11];mid=segments/victim['name'];at=victim['bytes']//2
    flip(mid,at);bad=sha(mid)
    trialCheck('same-size bad part 12',partAction('join'),2,mid.name)
    require(not final.exists() and sha(mid)==bad,'failed operation modified input or left output')
    flip(mid,at)
    run(tmp,partAction('join'),reason='PASS 单件')
    run(tmp,partAction('verify'),reason='PASS 单件')
    require(sha(final)==item['sha256']==sha(archive/SPLIT)==sha(restored/SPLIT),'recovered movie does not match')
    with final.open('rb')as f:
        for part in parts:require(digest(f.read(part['bytes']))==part['sha256'],'wrong output region')
        require(f.read(1)==b'','extra bytes')
    report['join']={'name':SPLIT,'parts':len(parts),'bytes':final.stat().st_size,'sha256':sha(final),'outputRegionsVerified':len(parts),
                    'negativeByteOffset':split[SPLIT]['offsets'][11][1]+at,'archiveAndRestoredMatch':True}
    report['rejections']=negative
    print('PASS • resumed and joined HEVC; starting read-only full audit',flush=True)
    stock,_=run(tmp,[reader,'verify','all','--dir',restored],reason='PASS all')
    require('完整核对 600 项' in stock and stock.count(' 复核 ')==147,'partial verification')
    report['readOnlyVerification']={'catalogEntries':147,'signedEntries':600,'result':stock.splitlines()[-1]}
    report['status']='PASS'
    return report
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for flag in ['resume','archive','transport','restored','previous','edit','out']:ap.add_argument('--'+flag,type=Path,required=True)
    a=ap.parse_args()
    destination=a.out.resolve();locations=[p.resolve()for p in (a.archive,a.transport,a.restored,a.previous,a.edit)]
    require(all(not destination.is_relative_to(src)for src in locations) and not destination.exists(),'use a new report outside all inputs')
    require(destination.parent.is_dir(),'create the report directory first')
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix='receiver-')as tmp:
        result=check_handoff(*locations,a.resume.resolve(),Path(tmp))
    result['verifierSHA256']=sha(Path(__file__))
    with destination.open('x',encoding='utf8')as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
    print('PASS •',destination.name,flush=True)
if __name__=='__main__':main()
