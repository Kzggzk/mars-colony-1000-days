#!/usr/bin/env python3
"""Rebuild locked SOL 1000 frames or prints without invoking a DCC or changing the source tree."""
from __future__ import annotations
import sys
sys.dont_write_bytecode=True
import argparse,contextlib,csv,datetime,hashlib,json,os,re,shutil,subprocess,time,wave
from pathlib import Path
HERE=Path(__file__).resolve().parent
LOCK_SHA='d6fe944a7dcfe088a57670616420c2f9b92d6d9d104d219eedece243c66e6b54'
MAX=3455
RATE=48000
SPF=2000
TRACKS=('dialogue','foley','ambience','score','mix')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def digest(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name('.'+p.name+'.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    os.replace(tmp,p)
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds')
def signature(values):
    return hashlib.sha256(json.dumps(values,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def flags(q,frames):
    numbers=[]
    for x in q.split(','):
        m=re.fullmatch(r'f?(\d+)(?:-f?(\d+))?',x.strip(),flags=re.I)
        need(m,'Use e.g. 53,2252,3264 or 2248-2269')
        lo=int(m[1]);hi=int(m[2]or lo)
        need(0<=lo<=hi<=MAX,'Expected 0 to 3455 inclusive')
        numbers.extend(range(lo,hi+1))
    need(frames or ',' not in q,'A clip must be contiguous')
    return sorted(set(numbers))
def ranges(frames):
    r=[];head=last=frames[0]
    for x in [*frames[1:],None]:
        if x is not None and last+1==x:last=x;continue
        r.append(str(head)if head==last else f'{head}-{last}');head=last=x
    return ','.join(r)
def norm(a):
    if isinstance(a,dict):return {k:norm(v)for k,v in a.items()}
    if isinstance(a,list):return [norm(q)for q in a]
    if not isinstance(a,str):return a
    return a.replace(str(Path.home()),'~')
def paircheck(folder,expected):
    return [k for k,h in expected.items()if not(folder/k).is_file()or digest(folder/k)!=h]
def sources_match(q,r):
    return all(x in q and q[x]==v for x,v in r.items())
def parse():
    p=argparse.ArgumentParser(description='SOL 1000 · 锁片重建。帧号从 0 起，两端包含。')
    p.add_argument('--root',type=Path,default=HERE.parents[1],help='Source tree (default: two levels above this folder)')
    p.add_argument('--out',type=Path,required=True,help='New work directory, or the same directory to resume')
    p.add_argument('--deps',type=Path,help='Existing node_modules from package-lock.json')
    p.add_argument('--install',action='store_true',help='Explicitly allow npm ci in the output scratch project')
    p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    p.add_argument('--chrome',type=Path,help='Chrome or Chromium binary. CHROME also works.')
    p.add_argument('--workers',type=int,default=2,choices=range(1,7))
    p.add_argument('--view',choices=['wide','phone','both'],default='both')
    p.add_argument('--profile',choices=['prores-sw','prores','hevc','hd','preview'],default='prores-sw',help='Wide output only. Phone always uses 1080 x 1920.')
    p.add_argument('--clean',action='store_true',help='Omit graphics but retain the original sound')
    p.add_argument('--verify-only',action='store_true',help='No rendering, repairs or encoding. Write fresh checks.')
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--frames',help='Audit selected plates (comma list or ranges), no movie')
    g.add_argument('--clip',help='Print start-end inclusive')
    g.add_argument('--full',action='store_true',help='All 3456 frames and 11 chapters')
    a=p.parse_args()
    a.frameset=flags(a.frames or a.clip or '0-3455',bool(a.frames))
    a.root=a.root.resolve();a.out=a.out.resolve()
    need(not a.out.is_relative_to(a.root)and not a.root.is_relative_to(a.out),'Select a dedicated work folder outside the read-only source tree')
    need(a.root.is_dir() and (a.root/'package-lock.json').is_file(),'Set --root to the SOL 1000 repository')
    need(not(a.deps and a.install),'Choose either --deps or --install')
    need(not a.verify_only or not a.install,'Verification must not install dependencies')
    return a
class Rebuild:
    def __init__(self,a):
        self.a=a;self.root=a.root;self.out=a.out;self.frames=a.frameset
        self.first=self.frames[0];self.last=self.frames[-1];self.range=ranges(self.frames)
        self.stage=self.out/'.studio';self.conform=self.out/'conform';self.sound=self.out/'sound'
        self.start=time.monotonic()
        self.id=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'-'+str(os.getpid())
        self.logs=self.out/'logs'/self.id
        self.env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','TMPDIR':str(self.out/'tmp'),'TEMP':str(self.out/'tmp'),'TMP':str(self.out/'tmp')}
        if a.chrome:self.env['CHROME']=str(a.chrome.resolve())
        self.summary=dict(status='RUNNING',started=stamp(),auditOnly=a.verify_only,lockSHA256=LOCK_SHA,ranges=self.range,requested=len(self.frames),framesOnly=bool(a.frames),clean=a.clean,
            view=a.view,wideProfile=a.profile,workers=a.workers,segments={},prints=[],steps=[])
    def safe(self,s):
        for p,t in [(self.out,'<work>'),(self.root,'<source>'),(Path.home(),'~')]:s=s.replace(str(p),t)
        return s
    def flush(self):
        self.summary['seconds']=round(time.monotonic()-self.start,3)
        save(self.logs/'run.json',norm(self.summary));save(self.out/'latest.json',norm(self.summary))
    def call(self,name,args,asjson=False):
        t=time.monotonic()
        print(name,flush=True)
        rec=dict(name=name,started=stamp(),status='RUNNING')
        self.summary['steps'].append(rec);self.flush()
        log=self.logs/(name+('.json'if asjson else'.log'))
        # Preserve progress for interrupted jobs. The child render.mjs keeps its own per-frame journal.
        with log.open('w',encoding='utf8')as out:
            p=subprocess.Popen(list(map(str,args)),cwd=self.stage,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                 text=True,encoding='utf8',errors='replace')
            try:
                for raw in p.stdout:
                    line=self.safe(raw);out.write(line);out.flush()
                    if name.startswith('render-')or 'encoding ' in line:print('  '+line.strip()[:155],flush=True)
                code=p.wait()
            except BaseException:
                if p.poll()is None:
                    p.terminate()
                    try:p.wait(timeout=15)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
                raise
        rec.update(status='PASS'if not code else'FAIL',seconds=round(time.monotonic()-t,3),code=code)
        self.flush()
        if code:raise RuntimeError(name+' failed. '+log.read_text(encoding='utf8')[-560:])
        if asjson:return read(log)
    def init(self):
        a=self.a;file=HERE/'lock.json';need(digest(file)==LOCK_SHA,'Changed reference table')
        need(sys.version_info>=(3,9)and __debug__ and not os.environ.get('PYTHONOPTIMIZE'),'Python 3.9+ with assertions enabled is required')
        self.lock=read(file);self.src=self.lock['src']
        bad=paircheck(self.root,self.src);need(not bad,'Missing or changed project input '+str(bad[:8]))
        for exe in ['node','ffmpeg']:
            need(shutil.which(exe),'Missing '+exe)
        self.probe=shutil.which(a.probe)
        if not a.frames:
            need(self.probe,'Set --probe to an ffprobe executable')
            self.probe=str(Path(self.probe).resolve())
        import numpy,scipy,PIL,fontTools
        node=subprocess.check_output(['node','-v'],text=True).strip()
        need(int(node.lstrip('v').split('.')[0])>=22,'Node 22 or newer is required')
        self.summary['tools']=dict(node=node,python=sys.version.split()[0],numpy=numpy.__version__,scipy=scipy.__version__,pillow=PIL.__version__,
           fonttools=fontTools.__version__,ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0].split(' Copyright')[0])
        self.stage.mkdir(exist_ok=True);(self.out/'tmp').mkdir(exist_ok=True)
        for rel in self.src:
            dst=self.stage/rel
            need(not dst.is_symlink()and dst.resolve().is_relative_to(self.stage.resolve()),'Unexpected link '+rel)
            if not dst.is_file()or digest(dst)!=self.src[rel]:
                need(not a.verify_only,'Altered scratch input '+rel)
                dst.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(self.root/rel,dst)
        target=self.stage/'node_modules'
        if not target.exists():
            need(not a.verify_only,'Missing isolated dependencies')
            if a.install:
                self.env['npm_config_cache']=str(self.out/'.npm')
                self.call('npm-ci',['npm','ci','--no-audit','--no-fund'])
            else:
                dep=(a.deps or self.root/'node_modules').resolve()
                need(dep.is_dir(),'Use --deps with a matching node_modules or explicitly allow --install')
                shutil.copytree(dep,target,symlinks=True,ignore=shutil.ignore_patterns('.cache'))
        versions=read(self.stage/'package-lock.json')['packages']
        for name in ('three','playwright-core','esbuild'):
            need(read(target/name/'package.json')['version']==versions['node_modules/'+name]['version'],'npm dependency mismatch '+name)
        for kind in ('4k','phone'):
            d=read(self.stage/f'evidence/release/plates/final-{kind}.json')
            need(d['status']=='PASS' and d['requested']==3456 and d['uniqueImages']==3456,'Incomplete lock')
            bad=paircheck(self.stage,d['inputSha256']);need(not bad,'Render dependency mismatch '+repr(bad))
        self.summary['sourceInputsVerified']=len(self.src)
    def refresh(self):
        for key,folder,cmd in [
           ('conform',self.conform,['node','tools/conform.mjs',self.conform]),
           ('sound',self.sound,[sys.executable,'-B','tools/mix.py','--out',self.sound,'--conform',self.conform])]:
            wanted=self.lock[key];bad=paircheck(folder,wanted)
            result=dict(files=len(wanted),invalidOnEntry=bad,regenerated=False)
            self.summary[key]=result
            if bad:
                need(not self.a.verify_only,key+' changed '+str(bad[:6]))
                self.call(key,cmd);result['regenerated']=True
            bad=paircheck(folder,wanted)
            need(not bad,'Release mismatch after rebuilding '+key+': '+str(bad))
            result.update(verified=True,manifestSHA256=signature(wanted))
        report=self.call('check-mix',[sys.executable,'-B','tools/soundcheck.py',self.sound,'--frames','3456'],True)
        need(report['result']=='PASS'and report['nullPeakLSB']==0,'Failed mix check')
        self.summary['sound'].update(mixSHA256=digest(self.sound/'mix.wav'),nullPeakLSB=report['nullPeakLSB'],
            LUFS=report['meters']['stereo']['LUFS'],samplesPerChannel=SPF*3456)
    def damaged(self,pic,record,expected):
        # Compare the independent release stamp as well as the renderer's own checksum.
        if not pic.is_file()or not record.is_file():return 'missing'
        try:
            x=read(record)
            if pic.stat().st_size!=expected[4]or digest(pic)!=expected[3]:return 'picture'
            if [x['f'],x['sol'],x['shot'],x['sha256'],x['bytes']]!=expected[:5]or not x['verified']:return 'record'
        except (KeyError,OSError,ValueError,TypeError):return 'record'
        return None
    def plates(self,view):
        phone=view=='phone';key='phone'if phone else'4k'
        ref=read(self.stage/f'evidence/release/plates/final-{key}.json')
        s=ref['settings'];folder=self.out/'plates'/view;folder.mkdir(parents=True,exist_ok=True)
        rows={x[0]:x for x in ref['rows']};bad={};reasons={}
        for f in self.frames:
            pic=folder/f'{f:05d}.png';rec=folder/f'records/{f:05d}.json'
            reason=self.damaged(pic,rec,rows[f])
            if reason:
                bad[f]=reason;reasons[reason]=reasons.get(reason,0)+1
                if not self.a.verify_only and reason!='missing':
                    for p in [rec,pic]if reason=='picture' else [rec]:
                        dst=self.logs/'rejected'/view/p.relative_to(folder)
                        dst.parent.mkdir(parents=True,exist_ok=True);p.replace(dst)
        info=dict(lock=ref['sequenceSHA256'],settings=s,entryFaults=reasons,firstAffected=list(bad)[:40])
        self.summary['segments'][view]=info;self.flush()
        need(not self.a.verify_only or not bad,'Damaged '+view+' plates '+str(list(bad.items())[:6]))
        task='audit' if self.a.verify_only else 'render'
        base=['node','tools/render.mjs','--out',folder,'--width',s['w'],'--height',s['h'],'--samples',s['samples'],'--quality',s['quality'],
              '--workers',self.a.workers,'--format','png','--ranges',self.range,'--recheck']+(['--portrait']if phone else [])
        self.call('render-'+view,[*base,'--task',task]+(['--check']if self.a.verify_only else []))
        doc=read(folder/(task+'.json'))
        need(doc['status']=='PASS'and doc['requested']==len(self.frames)==doc['uniqueImages'] and doc['settings']==s,'Renderer clock or uniqueness')
        need(doc['inputSha256']==ref['inputSha256']and doc['shared']==ref['shared'],'Renderer input or shared signature')
        info.update(created=doc['created'],reused=doc['reused'],retries=doc['retries'],browsers=doc['browsers'],devices=doc['devices'],selectionSHA256=doc['sequenceSHA256'])
        if not self.a.verify_only:
            self.call('recheck-'+view,[*base,'--task','audit','--check'])
            audited=read(folder/'audit.json')
            need(audited['status']=='PASS'and audited['created']==0 and audited['sequenceSHA256']==doc['sequenceSHA256'],'Fresh readback mismatch')
        variants=[r[0]for r in doc['rows']if r[:5]!=rows[r[0]][:5]]
        need([r[0]for r in doc['rows']]==self.frames,'Missing or unordered frames')
        info.update(mismatchedCount=len(variants),mismatchedExamples=variants[:24]);self.flush()
        need(not variants,'Rendered PNG differs from released print in '+view+' '+str(variants[:8])+'. Check the original Chrome version, GPU, driver and projection. No render substitutions permitted.')
        if len(self.frames)==3456:need(doc['sequenceSHA256']==ref['sequenceSHA256'],'Full sequence signature mismatch')
        info['verifiedRows']=len(self.frames)
        info['sample']=[]
        for f in sorted({self.first,self.last,*[n for n in (53,2252,3264)if n in self.frames]}):
            d=read(folder/f'records/{f:05d}.json')
            info['sample'].append({k:d.get(k)for k in ['f','sol','shot','frameTime','target','crew','modules','cam','exposures','sha256']})
        self.flush()
        return folder,doc
    def check_audio(self,movie,profile):
        import numpy as np
        n=len(self.frames)*SPF
        with wave.open(str(self.sound/'mix.wav'),'rb')as f:
            f.setpos(self.first*SPF);pcm=f.readframes(n)
        need(len(pcm)==n*6,'Unexpected PCM length')
        high=profile in ('prores','prores-sw','hevc')
        codec='s24le' if high else 'f32le'
        x=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',movie,'-map','0:a:0','-f',codec,'-'])
        hashes=dict(sourceSample=self.first*SPF,endSampleExclusive=(self.last+1)*SPF,pcmSHA256=hashlib.sha256(pcm).hexdigest())
        if high:
            need(x==pcm,'Returned 24-bit PCM differs from the source range')
            return dict(hashes,absolutePCM=True,decodedSamples=n)
        output=np.frombuffer(x,'<f4').reshape(-1,2)
        need(0<=len(output)-n<1024,'AAC length')
        v=np.zeros((n*2,4),'u1');v[:,1:]=np.frombuffer(pcm,'u1').reshape(-1,3)
        ref=v.view('<i4').reshape(-1,2).astype('f8')/2147483648
        actual=output[:n].astype('f8');rms=float(np.sqrt(np.mean(ref**2)));den=np.sqrt((ref**2).sum()*(actual**2).sum())
        corr=float((ref*actual).sum()/den)if den else None
        need((corr is not None and corr>.96)or (rms<.0001 and float(np.abs(actual-ref).max())<.001),'AAC waveform not aligned to source range')
        return dict(hashes,decodedSamples=len(output),padding=len(output)-n,correlationAtZero=corr)
    def finish(self,view,folder,doc):
        profile='phone' if view=='phone' else self.a.profile
        clean=self.a.clean
        suffix='mov'if profile in ('prores','prores-sw','hevc')else'mp4'
        name=f'{view}-{self.first:05d}-{self.last:05d}-{profile}'+('-clean'if clean else'')
        movie=self.out/'prints'/(name+'.'+suffix);receipt=movie.with_suffix('.print.json')
        source={'range':[self.first,self.last],'profile':profile,'clean':clean,'clock':24,'lock':LOCK_SHA,
                'frames':doc['sequenceSHA256'],'mix':self.lock['sound']['mix.wav']}
        token=signature(source);mark=movie.with_suffix('.ok.json')
        result=dict(file=movie.relative_to(self.out).as_posix(),profile=profile,stamp=token);self.summary['prints'].append(result)
        good=False
        if movie.is_file()and receipt.is_file()and mark.is_file():
            try:
                signed=read(mark);printed=read(receipt)
                good=bool(signed['stamp']==token and signed['report']==digest(receipt)and printed['status']=='PASS'
                       and printed['bytes']==movie.stat().st_size and printed['sha256']==signed['sha256']==digest(movie))
            except (KeyError,TypeError,OSError,ValueError):pass
        result['reused']=good;self.flush()
        need(good or not self.a.verify_only,'Missing or damaged print '+name)
        if not good:
            cmd=[sys.executable,'-B','tools/finish.py','--profile',profile,'--plates',folder,'--conform',self.conform,'--sound',self.sound,
                 '--probe',self.probe,'--first',self.first,'--last',self.last,'--output',movie,'--overwrite']
            if clean:cmd+=['--clean']
            self.call('finish-'+view,cmd)
        info=read(receipt)
        need(info['status']=='PASS'and info['frames']==len(self.frames)and info['profile']==profile and info['clean']==clean
             and info['sha256']==digest(movie)and info['file']==movie.name,'Print receipt mismatch')
        need(info['plateListSha256']==hashlib.sha256(''.join(str(x[0])+' '+x[3]+'\n'for x in doc['rows']).encode()).hexdigest(),'Print references wrong plates')
        baseline=read(self.stage/'evidence/release/print'/('release-phone.json'if view=='phone'else'release-hq.json'))['source']
        need(all(baseline.get(k)==v for k,v in info['source'].items())and info['source']['mix.wav']==self.lock['sound']['mix.wav'],'Print did not use the approved inputs')
        sound=self.check_audio(movie,profile)
        if len(self.frames)==3456:
            need(len(info['chapters'])==11,'Chapter count')
            full=self.call('check-print-'+view,[sys.executable,'-B','tools/soundcheck.py',movie,'--frames',3456],True)
            need(full['result']=='PASS','Full programme sound check failed')
        result.update(sha256=info['sha256'],bytes=info['bytes'],dimensions=[info['width'],info['height']],audio=sound,
                      releaseVideoIdentityRequired=False,chapters=len(info.get('chapters',[])))
        if not good:save(mark,dict(stamp=token,report=digest(receipt),sha256=info['sha256']))
        self.flush()
    def run(self):
        a=self.a
        marker=self.out/'project.json'
        if self.out.is_dir()and any(self.out.iterdir()):
            need(marker.is_file()and read(marker).get('lockSHA256')==LOCK_SHA,'Use a dedicated empty output folder, or the work folder for this lock')
        else:
            need(not a.verify_only,'No job to verify')
            self.out.mkdir(parents=True,exist_ok=True)
            save(marker,dict(lockSHA256=LOCK_SHA,project='SOL 1000',version=1))
        self.logs.mkdir(parents=True,exist_ok=False)
        try:
            self.init();self.refresh()
            for view in (['wide','phone']if a.view=='both'else[a.view]):
                folder,doc=self.plates(view)
                if not a.frames:self.finish(view,folder,doc)
            need(not paircheck(self.root,self.src)and not paircheck(self.stage,self.src),'Source changed while running')
            need(not paircheck(self.conform,self.lock['conform'])and not paircheck(self.sound,self.lock['sound']),'Cut or sound changed while running')
            self.summary['status']='PASS'
        except BaseException as e:
            self.summary.update(status='INTERRUPTED'if isinstance(e,KeyboardInterrupt)else'FAIL',error=self.safe(str(e))[:960]);raise
        finally:
            self.summary.update(finished=stamp());self.flush()
        print('PASS',self.range,a.view,'•',len(self.summary['prints']),'prints • latest.json',flush=True)
if __name__=='__main__':
    try:Rebuild(parse()).run()
    except (RuntimeError,ValueError,OSError,KeyError,subprocess.CalledProcessError)as e:
        print('STOP:',e,file=sys.stderr);sys.exit(2)
