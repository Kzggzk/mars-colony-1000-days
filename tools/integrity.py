#!/usr/bin/env python3
"""Read-only milestone integrity audit for SOL 1000. Python 3.9+, Node and npm ci.

Usage: python3 tools/integrity.py --root . --end 250
A historical milestone must be opened at its original Git snapshot. This test
does not export, render, download or advance simulation. If present, generated
conform and soundtrack folders must match the live calendar. Their absence is
reported separately from the reproducible source audit.
"""
import argparse
import ast
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import sysconfig
import wave
from pathlib import Path

FPS = 24
SR = 48000
SAMPLES = SR // FPS
MEDIA = {
    'film/sources/dialogue.flac':(96,'54f7676237a2fe2fdbf2a62e4c127dd916c77d6843a5b864d8dbaaaff40f34b7'),
    'film/sources/score.flac':(144,'fc8cc17e687988f5788e903a6549c1b8dae28580ee0f77475ee4571ab2c4a122'),
}
INPUTS = ('state.json','ledger.csv','modules.csv','crew.csv','events.csv')
BASE = '''package.json package-lock.json requirements.txt SPEC.md PLAN.md SOURCES.md docs/INTERFACE.md LICENSE docs/earcut-LICENSE.txt
docs/FOUNDATION.json engine/index.js engine/format.js engine/calendar.js engine/export.js
analysis/README.md analysis/model.py analysis/build.py analysis/verify.py analysis/ods.py analysis/SOL-1000.ods
film/timeline.js film/camera.js film/voice.json film/reading.json film/identity.js film/finale.js
film/field.js film/graphics.json film/site.json ui/site.js tools/titles.py tools/finish.py
film/portrait.js ui/portrait.js tools/field-browser.mjs tests/field.test.mjs
film/type/SolSans-Bold.otf film/type/SolSans-Regular.otf film/type/OFL.txt film/type/type.json film/sources/viewer.mp3
scene/index.js scene/layout.js scene/kit.js
scene/crew.js scene/service.js scene/motion.js scene/pad.js scene/industry.js scene/habitat.js
scene/shelter.js scene/terrain.js scene/surface.js ui/app.js ui/studio.js ui/template.html ui/style.css
ui/navigate.js ui/panels.js ui/take.js ui/edits.js ui/render.js tools/build.mjs tools/browser.mjs
tools/launch.mjs tools/studio.mjs tools/reels.mjs tools/dailies.mjs tools/conform.mjs tools/mix.py
tools/world-audit.mjs tools/audit.py tools/challenge.py tools/challenge-all.py tools/gate.py tools/render.mjs
tests/clock.test.mjs tests/motion.test.mjs tests/engine.test.mjs'''.split()
SOUND_POINTS = dict(machine='macro',latch='macro',switch='macro',clutch='drive',
                    cut='collar',reserve='waterColumn',rotor='axis',oxygenGrid='oxygenGrid',
                    oxygenLine='axis',balance='waterGrid',weatherGrid='grid',firstYield='yieldMeter',answer='macro',crown='macro',connect='macro',tripBank='trip',busBank='bus',storage='store')
# esbuild resolves the actual browser-side dependency graph in memory. The
# timeline returns data only through the last frame of the supplied prefix.
NODE = r"""
import {build} from 'esbuild'
import * as THREE from 'three'
import {FPS,SEED,FRAMES,frameOf,atFrame,tc,shots,chapterList} from './film/timeline.js'
import {directed,viewMatrix} from './film/camera.js'
import {portrait} from './film/portrait.js'
import {anchors,layout} from './scene/layout.js'
const end=Number(process.argv[2]),last=frameOf(end,1)
const graph=await build({entryPoints:['ui/app.js','ui/studio.js','ui/portrait.js'],bundle:true,write:false,
  metafile:true,platform:'browser',format:'iife',target:'es2022',outdir:'memory-only',logLevel:'silent'})
const frames=[],cam=new THREE.PerspectiveCamera()
for(let i=0;i<=last;i++){
 const v=atFrame(i),m=directed(v),p=portrait(v),s=v.shot
 for(const k of ['eye','at','up','section','aperture','focus']){
   if(JSON.stringify(p[k])!==JSON.stringify(m[k]))throw Error('mobile camera/listener mismatch f'+i)
 }
 viewMatrix(THREE,cam,p,9/16)
 if(!Number.isFinite(cam.fov)||cam.fov<=0||cam.fov>=180||!(p.mm>0))throw Error('vertical projection f'+i)
 const mobile={lens:p.mm,shiftX:cam.filmOffset}
 viewMatrix(THREE,cam,m,16/9)
 frames.push({frame:v.frame,seconds:v.seconds,tc:tc(i),sol:v.sol,phase:v.phase,
              shot:s.id,id:s.target,rig:s.rig,section:!!m.section,mobile,eye:m.eye,at:m.at,focus:m.focus,mm:m.mm,
              aperture:m.aperture,shiftX:cam.filmOffset,clipNear:cam.near,clipFar:cam.far,back:frameOf(v.sol,v.phase)})
}
const events=Array.from({length:end},(_,i)=>[frameOf(i+1),frameOf(i+1,.58),frameOf(i+1,1)])
process.stdout.write(JSON.stringify({frames,FPS,SEED,FRAMES,inputs:graph.metafile.inputs,
 shots:shots.filter(s=>s.lo<=end),events,layout,anchors,chapters:chapterList.filter(a=>a[0]*FPS<=last)}))
"""


def sha(path):
    obj = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            obj.update(chunk)
    return obj.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def rows(path):
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,strict=True)
        names=reader.fieldnames or []
        need(names and len(names)==len(set(names)),'invalid CSV header '+path.name)
        values=list(reader)
        need(all(None not in row and None not in row.values() for row in values),'ragged CSV '+path.name)
        return values


def stamp(frame):
    need(math.isfinite(frame) and int(frame)==frame and frame>=0,'timecode must fall on an integer frame')
    frame=int(frame)
    return f'{frame//86400:02}:{frame//1440%60:02}:{frame//24%60:02}:{frame%24:02}'


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def call(root,command,stdin=None):
    env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','NODE_DISABLE_COMPILE_CACHE':'1'}
    p=subprocess.run(command,cwd=root,env=env,input=stdin,capture_output=True,text=True,timeout=100)
    need(not p.returncode,command[0]+' failed '+p.stderr.replace(str(root),'.')[:400])
    return p.stdout


def sources(root, report, errors):
    package=load(root/'package.json')
    lock=load(root/'package-lock.json')
    files=set(BASE)|set(MEDIA)|{'data/'+k for k in INPUTS}
    dirs=('ui','scene','engine','tools','film','tests','analysis')
    for directory in dirs:
        for p in (root/directory).rglob('*'):
            if p.is_file() and p.suffix in ('.js','.mjs','.py','.html','.css','.flac','.mp3'):
                files.add(p.relative_to(root).as_posix())
    for name,script in package['scripts'].items():
        for entry in re.findall(r'(?:^|[\s\'"])((?:engine|tools|analysis|tests)/[\w.*\-/]+\.(?:m?js|py))\b',script):
            found=[p.relative_to(root).as_posix() for p in root.glob(entry) if p.is_file()]
            if not found:
                errors.append('missing command target '+name+' -> '+entry)
            files.update(found)
    for p in ('requirements.txt','requirements-lock.txt','requirements-film.txt','tools/requirements.txt'):
        if (root/p).is_file():
            files.add(p)
    pins={}
    for key in ('dependencies','devDependencies'):
        need(package.get(key,{})==lock['packages'][''].get(key,{}),'lock '+key+' differs from package.json')
        for name,version in package.get(key,{}).items():
            pkg=lock['packages']['node_modules/'+name]
            need(re.fullmatch(r'\d+\.\d+\.\d+(?:-[.\w-]+)?',version) and pkg['version']==version,
                 'unlocked dependency '+name)
            need(pkg.get('integrity','').startswith('sha512-'),'missing npm integrity '+name)
            installed=root/'node_modules'/name/'package.json'
            need(installed.exists() and load(installed)['version']==version,'npm ci required for '+name)
            pins[name]=version
    for name in ('three','mp4-muxer'):
        need((root/'node_modules'/name/'LICENSE').stat().st_size>100,'license missing '+name)
    report['npmPins']=pins
    req='\n'.join((root/p).read_text(encoding='utf-8') for p in files if p.endswith('.txt'))
    pydeps=set()
    stdlib=set(getattr(sys,'stdlib_module_names',()))|set(sys.builtin_module_names)|{'__future__'}
    if not hasattr(sys,'stdlib_module_names'):
        std=Path(sysconfig.get_path('stdlib'))
        stdlib.update(p.stem for p in std.glob('*.py'))
        stdlib.update(p.parent.name for p in std.glob('*/__init__.py'))
        stdlib.update(p.name.split('.')[0] for p in (std/'lib-dynload').glob('*.so'))
    code={}
    for key in sorted(files):
        path=root/key
        if not path.is_file() or not path.stat().st_size or path.is_symlink() or root not in path.resolve().parents:
            errors.append('missing, empty or redirected source '+key)
            continue
        code[key]=sha(path)
        if path.suffix=='.py':
            tree=ast.parse(path.read_text(encoding='utf-8'),filename=key)
            for item in ast.walk(tree):
                cols=[a.name for a in item.names] if isinstance(item,ast.Import) else [item.module] if isinstance(item,ast.ImportFrom) else []
                for name in cols:
                    top=(name or '').split('.')[0]
                    if top and top not in stdlib and not any((base/suffix).is_file()
                       for base in (root,path.parent) for suffix in (top+'.py',top+'/__init__.py')):
                        pydeps.add({'cv2':'opencv-python','PIL':'Pillow','skimage':'scikit-image',
                                    'yaml':'PyYAML','sklearn':'scikit-learn'}.get(top,top))
        if path.suffix in ('.js','.mjs'):
            text=path.read_text(encoding='utf-8')
            specs=re.findall(r'(?:\bfrom\s*|\bimport\s*(?:\(\s*)?|\brequire\s*\(\s*)[\'"]([^\'"]+)[\'"]',text)
            for spec in specs:
                if spec.startswith('.'):
                    ref=(path.parent/spec).resolve()
                    if root not in ref.parents or not ref.is_file() or ref.relative_to(root).as_posix() not in files:
                        errors.append('unresolved local import '+key+' -> '+spec)
                elif not spec.startswith('node:'):
                    name='/'.join(spec.split('/')[:2]) if spec.startswith('@') else spec.split('/')[0]
                    if name not in pins:
                        errors.append('undeclared package '+key+' -> '+name)
    report['pythonThirdParty']=sorted(pydeps)
    loose=[k for k in pydeps if not re.search(r'(?im)^\s*'+re.escape(k)+r'(?:-headless)?\s*==\s*[\w.-]+',req)]
    if loose:
        errors.append('missing pinned Python dependencies '+','.join(sorted(loose)))
    report['sourceSha256']=code
    if (root/'.git').exists():
        index=set(call(root,['git','ls-files','-z']).split('\0'))
        missing=sorted(files-index)
        report['git']={'trackedInputs':len(files&index),'untrackedInputs':missing}
        if missing:
            errors.append('not in Git index '+', '.join(missing))
    else:
        report['git']={'trackedInputs':None,'reason':'source archive has no Git index'}
        report['notChecked'].append('Git tracking unavailable in archive')
    return set(code)


def runtime(root, graph):
    files=[k for k in graph['inputs'] if not k.startswith('node_modules/')]
    for key,meta in graph['inputs'].items():
        need(not any(r.get('external') for r in meta['imports']),'external module '+key)
    for k in ('data/state.json','film/camera.js','film/timeline.js','film/voice.json','film/reading.json','film/identity.js','film/field.js','film/site.json','ui/site.js',
              'scene/index.js','engine/index.js','ui/app.js','ui/studio.js','ui/take.js','ui/portrait.js','film/portrait.js'):
        need(k in files,'missing browser bundle input '+k)
    template=(root/'ui/template.html').read_text(encoding='utf-8')
    for slot in ('/*CSS*/','/*MIX*/','/*BUNDLE*/'):
        need(template.count(slot)==1,'missing or duplicate embedded '+slot)
    need(re.search(r'<audio\b[^>]*id="soundtrack"[^>]*src="/\*MIX\*/"',template),'missing embedded audio slot')
    allowed_links=[]
    for key in files+['ui/template.html','ui/style.css']:
        if not key.endswith(('.css','.html','.js','.mjs')):
            continue
        src=(root/key).read_text(encoding='utf-8')
        # Only user-activated navigation to this project's own source is exempt.
        for url in re.findall(r'<a\s[^>]*href="(https://github\.com/Kzggzk/mars-colony-1000-days(?:/[^"]*)?)"',src):
            allowed_links.append(url)
            src=src.replace('href="'+url+'"','href="#"')
        src=src.replace('xmlns="http://www.w3.org/2000/svg"','')
        if key=='ui/take.js':
            src=src.replace('fetch(audio.src)','LOCAL_AUDIO_BYTES')
        bad=re.search(r'(?i)\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|WebTransport|RTCPeerConnection)\s*\(|'
                      r'\b(?:https?|wss?|ftp)://|(?:href|src)\s*=\s*["\']//|@import\b|url\(\s*["\']?//|'
                      r'\baudio\.src\s*=|\.serviceWorker\.register\s*\(',src)
        need(not bad,'undeclared browser request/reference '+key+' '+(bad.group(0)[:60] if bad else ''))
    return dict(browserFiles=len(files),userNavigation=sorted(set(allowed_links)),
                method='esbuild metadata and first-party source scan, not a network trace')


def media(root):
    result={}
    for name,(duration,signature) in MEDIA.items():
        path=root/name
        need(sha(path)==signature,'changed production source '+name)
        with path.open('rb') as f:
            header=f.read(42)
        need(header[:4]==b'fLaC' and header[4]&127==0,'bad FLAC header '+name)
        field=int.from_bytes(header[18:26],'big')
        rate,channels,bits,samples=field>>44,1+((field>>41)&7),1+((field>>36)&31),field&((1<<36)-1)
        need((rate,channels,samples)==(SR,2,SR*duration),'FLAC sample domain '+name)
        result[name]=dict(seconds=duration,hz=rate,channels=channels,sourceBits=bits)
    return result


def projection(graph,v,xyz=None):
    key=SOUND_POINTS.get(v['rig'],'center')
    if xyz is None:
        xyz=graph['anchors'][v['id']][key]
    eye=v['eye']
    need(len(xyz)==3 and all(math.isfinite(n) for n in xyz),'invalid source '+key)
    distance=math.dist(xyz,eye)
    # Horizontal unit vector perpendicular to sightline, projected on source direction.
    dx,dz=v['at'][0]-eye[0],v['at'][2]-eye[2]
    norm=math.hypot(dx,dz)
    need(norm>0 and distance>0,'degenerate sound projection')
    pan=math.fsum((-(dz/norm)*(xyz[0]-eye[0]),(dx/norm)*(xyz[2]-eye[2])))/distance
    return key,distance,pan


def clock(graph,state,end):
    need((graph['FPS'],graph['SEED'],graph['FRAMES'])==(FPS,state['seed'],144*FPS),'wrong media clock')
    frames=graph['frames']
    prev=0
    projections={}
    for i,c in enumerate(frames):
        sol=c['sol']
        need(sol in (prev,prev+1) and 1<=sol<=end,f'day discontinuity f{i}')
        prev=sol
        need(i==c['frame']==c['back'] and c['tc']==stamp(i) and abs(c['seconds']*FPS-i)<1e-8,
             f'frame roundtrip f{i}')
        need(c['id'] in state['days'][sol-1]['active'],f'future target f{i}')
        vals=c['eye']+c['at']+[c['mm'],c['aperture'],c['phase'],c['clipNear'],c['clipFar']]
        need(all(v is not None and math.isfinite(v) for v in vals),f'nonfinite camera f{i}')
        need(0<=c['phase']<=1 and c['mm']>0 and c['aperture']>0 and
             abs(math.dist(c['eye'],c['at'])-c['focus'])<1e-8 and c['focus']>0,f'lens f{i}')
        need(0<c['clipNear']<c['focus']<c['clipFar'] and
             abs(c['clipNear']-min(4,max(.022,.012*c['focus'])))<1e-8,f'near/far clipping f{i}')
        key,distance,pan=projection(graph,c)
        need(-1.000001<=pan<=1.000001 and distance>0,f'projection f{i}')
        label=c['rig']+' → '+key
        projections[label]=projections.get(label,0)+1
    need(prev==end and len(graph['events'])==end,'calendar truncated')
    if end==1000:
        need(len(frames)==144*FPS,'master frame count')
    for event in state['events']:
        for s in range(event['start'],event['end']+1):
            a,_,b=graph['events'][s-1]
            need(0<=a<=b<len(frames) and frames[a]['sol']==frames[b]['sol']==s,'event range '+event['id'])
            need(event['id'] in state['days'][s-1]['eventIds'],'event missing '+event['id'])
            need(set(event['targets']) <= set(state['days'][s-1]['active']),'event before installation '+event['id'])
    return dict(frames=len(frames),sols=end,through=stamp(len(frames)-1),fps=FPS,
                events=len(state['events']),shots=len(graph['shots']),sourceSamples=len(frames)*SAMPLES,
                soundAnchorFrames=projections)


def conform(folder,graph,state,voice):
    c=rows(folder/'frames.csv')
    count=len(graph['frames'])
    need(len(c)==count,f'stale {folder.name}/frames.csv {len(c)} != {count}')
    need(load(folder/'sections.json')==[dict(frame=v['frame'],shot=v['shot'],id=v['id'])
         for v in graph['frames'] if v['section']],'incorrect cutaway seals or dates')
    upright=rows(folder/'portrait.csv')
    need(len(upright)==count,'wrong count of upright shots')
    for r,m in zip(upright,graph['frames']):
        need([int(r['frame']),r['shot'],int(r['sol']),int(r['section'])]==
             [m['frame'],m['shot'],m['sol'],int(m['section'])] and
             [float(r['lens_mm']),float(r['shiftX_mm'])]==[m['mobile']['lens'],m['mobile']['shiftX']],
             'wrong mobile optics f'+str(m['frame']))
    shifts=load(folder/'lens-shift.json')
    need(shifts==[dict(frame=row['frame'],shiftX_mm=row['shiftX']) for row in graph['frames'] if row['shiftX']],
         'camera shift and optical metadata disagree')
    bridges=load(folder/'room-bridge.json')
    for tail in bridges:
        cut=tail['frame']
        need(0<cut<count and tail['releaseSamples']==1152 and
             tail['previous']==c[cut-1]['shot'] and tail['current']==c[cut]['shot'] and
             tail['emitter']==c[cut-1]['id'] and tail['source']==graph['anchors'][tail['emitter']]['center'] and
             abs(math.dist(tail['source'],tail['eye'])-tail['source_m'])<1e-6,'room tone cut')
    need([v['frame'] for v in bridges]==[s['first'] for s in graph['shots'] if s['rig']=='newBerth'],
         'missing room tone cut')
    need(list(c[0])==('frame tc sol phase shot id rig x y z tx ty tz lens_mm fstop focus_m source_m '
                      'pan people modules event dust oxygen_kg water_kg food_kg energy_kWh').split(),
         'wrong frame CSV header')
    need(load(folder/'layout.json')=={'layout':graph['layout'],'anchors':graph['anchors']},
         'mismatched layout.json')
    for row,v in zip(c,graph['frames']):
        f=v['frame']
        d=state['days'][v['sol']-1]
        target={'tc':stamp(f),'frame':f,'sol':d['sol'],'shot':v['shot'],'id':v['id'],'rig':v['rig'],
                'people':d['population'],'modules':d['moduleCount'],'event':'|'.join(d['eventIds'])}
        for k,x in target.items():
            need(row[k]==str(x),f'f{f} {k} differs')
        numbers=dict(zip(('x','y','z','tx','ty','tz'),v['eye']+v['at']))
        numbers.update(phase=v['phase'],lens_mm=v['mm'],fstop=v['aperture'],focus_m=v['focus'],dust=d['dust'])
        for key,unit in zip(('oxygen_kg','water_kg','food_kg','energy_kWh'),('oxygen','water','food','energy')):
            numbers[key]=d['ledger'][unit]['close']
        key,distance,pan=projection(graph,v)
        need(abs(float(row['source_m'])-distance)<=5.1e-7 and abs(float(row['pan'])-pan)<=5.1e-7,
             f"f{f} sound distance/azimuth differs from {v['id']}.{key}")
        for k,x in numbers.items():
            need(abs(float(row[k])-x)<=5.1e-7,f'f{f} stale {k}')
    events=rows(folder/'events.csv')
    need(len(events)==len(state['events']),'event export count')
    if events:
        need(list(events[0])=='id start_sol peak_sol end_sol start_tc peak_tc out_exclusive targets title'.split(),
             'wrong event CSV header')
    for r,e in zip(events,state['events']):
        bounds=graph['events']
        expected=(e['id'],str(e['start']),str(e['peak']),str(e['end']),stamp(bounds[e['start']-1][0]),
                  stamp(bounds[e['peak']-1][1]),stamp(bounds[e['end']-1][2]+1),'|'.join(e['targets']),e['title'])
        need(tuple(r.values())==expected,'events.csv '+e['id'])
    shots=rows(folder/'shots.csv')
    need(len(shots)==len(graph['shots']),'shot export count')
    need(list(shots[0])=='shot in out_exclusive first_sol last_sol subject camera lens_mm title cut'.split(),
         'wrong shot CSV header')
    for r,s in zip(shots,graph['shots']):
        expected=(s['id'],stamp(s['first']),stamp(min(count,s['last']+1)),str(s['lo']),
                  str(min(s['hi'],len(state['days']))),s['target'],s['rig'],str(s['mm']),s['title'],s['why'])
        need(tuple(r.values())==expected,'shots.csv '+s['id'])
    chapters=(folder/'chapters.txt').read_text(encoding='utf-8').strip().splitlines()
    need(all(a[0]<b[0] for a,b in zip(graph['chapters'],graph['chapters'][1:])), 'chapters must advance')
    need(chapters==[stamp(t*FPS)+'  '+label for t,label in graph['chapters']],'chapters.txt stale')
    ffmeta=(folder/'chapters.ffmeta').read_text(encoding='utf-8')
    starts=[int(t*FPS) for t,_ in graph['chapters']]
    need([int(x) for x in re.findall(r'(?m)^START=(\d+)$',ffmeta)]==starts and
         [int(x) for x in re.findall(r'(?m)^END=(\d+)$',ffmeta)]==starts[1:]+[count] and
         ffmeta.count('TIMEBASE=1/24')==len(starts),'chapter metadata')
    for code,col in [('en',3),('zh-Hans',4)]:
        text=(folder/(code+'.srt')).read_text(encoding='utf-8')
        vtt=(folder/(code+'.vtt')).read_text(encoding='utf-8')
        need(vtt=='WEBVTT\n\n'+re.sub(r'(\d\d:\d\d:\d\d),',r'\1.',text),'VTT/SRT mismatch '+code)
        seq=text.strip().split('\n\n')
        lines=[row for row in voice if row[2]<count/FPS]
        need(len(seq)==len(lines),'subtitle count '+code)
        for i,(block,item) in enumerate(zip(seq,lines),1):
            index,times,content=block.split('\n',2)
            need(int(index)==i and content==item[col],f'{code} subtitle text {i}')
            stamps=re.findall(r'(\d+):(\d+):(\d+),(\d+)',times)
            actual=[3600*int(h)+60*int(m)+int(s)+int(ms)/1000 for h,m,s,ms in stamps]
            expected=[item[2]-.06,min(count/FPS,item[2]+item[1]-item[0]+.18)]
            need(len(actual)==2 and max(abs(a-b) for a,b in zip(actual,expected))<.000501,
                 f'{code} subtitle time {i}')
    return dict(frames=len(c),events=len(events),shots=len(shots),subtitlePairs=len(lines),chapterCount=len(starts))


def spatial_cues(cues,graph,state):
    pulse=[]
    for cue in cues:
        if 'frame' not in cue:
            need('words' in cue,'untimed cue '+cue['name'])
            continue
        f=cue['frame']
        label=cue['name']+' at f'+str(f)
        need(type(f)==int and 0<=f<len(graph['frames']) and abs(cue['t']*FPS-f)<=.50013,
             'drifted effect '+label)
        source=graph['frames'][f]
        need(cue['sol']==source['sol'] and cue['id']==source['id'],'cue camera target '+label)
        need({'emitter','source_xyz_m','side'}<=set(cue),'missing physical cue metadata '+label)
        emitter=cue['emitter']
        need(emitter in state['days'][cue['sol']-1]['active'],'unbuilt emitter '+label)
        xyz=cue['source_xyz_m']
        need(isinstance(xyz,list) and len(xyz)==3 and
             all(type(x) in (int,float) and math.isfinite(x) for x in xyz),'invalid XYZ '+label)
        if cue['name']=='I01 pulse':
            need(emitter=='I01' and cue['side']==0 and
                 math.dist(xyz,graph['anchors']['I01']['drive'])<1e-6,'wrong I01 drive '+label)
            pulse.append(f)
        elif cue['name'].endswith(' commissioned'):
            need(emitter==cue['name'].split()[0] and
                 math.dist(xyz,graph['anchors'][emitter]['macro'])<1e-6,'commissioning emitter '+label)
        elif cue['name'] in ('I02 isolation','I02 brake','I02 live'):
            need(emitter=='I02' and math.dist(xyz,graph['anchors'][emitter]['drive'])<1e-6,
                 'wrong I02 drive '+label)
        site=graph['layout'][emitter]
        need(math.hypot(xyz[0]-site['x'],xyz[2]-site['z'])<=site['radius'],
             'source outside emitter envelope '+label)
        _,distance,azimuth=projection(graph,source,xyz)
        need(math.isfinite(cue['side']),'nonfinite cue side '+label)
        pan=max(-.86,min(.86,azimuth*1.5+cue['side']))
        need(abs(cue['distance_m']-distance)<.000007 and abs(cue['pan']-pan)<.000007,
             'cue distance or pan '+label)
        need(abs(cue['air_delay_s']-distance/240)<.0000051,'cue air delay '+label)
    if len(graph['frames'])>1052:
        need(pulse==list(range(968,1053,12)),'I01 pulse frames or count')
    return dict(positioned=sum('frame' in q for q in cues),remotePulses=pulse)


def mix(directory,graph,voice,state):
    m=load(directory/'mix.json')
    field=load(directory/'site.json')
    need(sha(directory/'site.json')==sha(directory.parent.parent/'film/site.json'),
         'site mix differs from browser cue sheet')
    need(field and [c[0] for c in field]==sorted(c[0] for c in field) and all(
        type(c[0]) is int and 0<=c[0]<len(graph['frames'])*SAMPLES and
        c[1] in graph['layout'] and len(c[3])==3 and all(math.isfinite(v) for v in c[3]) for c in field),
        'invalid site source, sample or position')
    count=len(graph['frames'])
    need(m['frame_count']==count and m['sample_rate']==SR and m['bits']==24 and m['samples']==count*SAMPLES,
         'stale mix timebase or length')
    need(set(m['tracks'])=={'mix','dialogue','foley','ambience','score'},'stem names')
    for stem,info in m['tracks'].items():
        path=directory/(stem+'.wav')
        need(sha(path)==info['sha256'],'stale WAV '+stem)
        with wave.open(str(path),'rb') as wav:
            need(wav.getparams()[:4]==(2,3,SR,count*SAMPLES),'bad WAV metadata '+stem)
            wav.setpos(count*SAMPLES-1)
            need(len(wav.readframes(1))==6,'short WAV '+stem)
    cues=load(directory/'sound-cues.json')
    speech=[(q['t'],q['words']) for q in cues if 'words' in q]
    need(speech==[(row[2],row[3]) for row in voice if row[2]<count/FPS],'voiceover cue mismatch')
    positions=spatial_cues(cues,graph,state)
    return dict(samplesPerChannel=count*SAMPLES,siteContacts=len(field),stems=len(m['tracks']),cues=len(cues),
                mixSha256=m['tracks']['mix']['sha256'],**positions)


def receipts(root,end,graph):
    seen={}
    for name in ('audit','mutations','world'):
        path=root/f'evidence/{name}-{end:04}.json'
        r=load(path)
        need(r['result']=='PASS','not passed '+name)
        deps=r['inputSha256']
        if name=='world':
            expected={'data/state.json','film/camera.js','film/timeline.js','tools/world-audit.mjs'}
            expected.update('scene/'+p.name for p in (root/'scene').glob('*.js'))
            need(expected<=set(deps),'incomplete world input manifest')
            need(r['days']==end and r['sweeps']>=2 and r['framesWithCamera']==len(graph['frames']),
                 'stale world time range')
            targets=deps
        else:
            need(set(INPUTS)==set(deps),'incomplete data manifest '+name)
            targets={'data/'+k:v for k,v in deps.items()}
            if name=='audit':
                targets['tools/audit.py']=r['checkerSha256']
                need(r['base']['days']==end and r['base']['resourceFields']==end*44 and
                     not r['base']['firstShortfall'],'wrong ledger audit scope')
            else:
                need(r['throughSol']==end and len(r['original25'])==25 and
                     len(r['rejected'])+25==r['caught'],'wrong mutation audit scope')
                need({'challenge.py','challenge-all.py','audit.py'}<=set(r['codeSha256']),
                     'mutation checker manifest')
                targets.update({'tools/'+k:v for k,v in r['codeSha256'].items()})
        for k,v in targets.items():
            p=(root/k).resolve()
            need(root in p.parents and p.is_file() and sha(p)==v,'stale '+name+' receipt '+k)
        seen[name]=sha(path)
    return seen


def milestone(root,end):
    folder=root/f'evidence/milestones/{end:04}'
    result={}
    sheet=folder/'sheet-check.json'
    if sheet.is_file():
        t=load(sheet)
        need(t['through']==end and t['sourceSha256']==sha(root/'data/state.json') and
             t['workbookSha256']==sha(root/'analysis/SOL-1000.ods'),'stale workbook receipt')
        result[sheet.name]=sha(sheet)
    prefix=folder/'prefix.json'
    if prefix.is_file():
        t=load(prefix)
        need(t['through']==end and t['newSha256']==sha(root/'data/state.json')
             and t['reparsedPrefixIdentical'] and t['prefixRegeneratedSha256']==t['oldSha256'],
             'stale prefix receipt')
        need(set(t['unchangedCsvPrefixes'])==set(INPUTS[1:]),'incomplete CSV prefix receipt')
        for name,part in t['unchangedCsvPrefixes'].items():
            with (root/'data'/name).open('rb') as f:
                b=f.read(part['bytes'])
                need(0<len(b)==part['bytes'] and hashlib.sha256(b).hexdigest()==part['sha256'],
                     'CSV prefix receipt '+name)
        result[prefix.name]=sha(prefix)
    return result


def inspect(root,end):
    root=root.resolve()
    errors=[]
    report={'scope':'current source, browser imports, media, receipts and frame-clock alignment',
            'end':end,'notChecked':[]}
    def probe(label,method):
        try:
            result=method()
            report[label]=result
            return result
        except (ValueError,RuntimeError,OSError,TypeError,KeyError,IndexError,ZeroDivisionError,
                ArithmeticError,csv.Error,wave.Error,subprocess.TimeoutExpired,SyntaxError) as exc:
            errors.append(label+' '+str(exc).replace(str(root),'.')[:500])
            return None
    state=load(root/'data/state.json')
    need(end==len(state['days'])==state['days'][-1]['sol'],
         'use the exact checkpoint export for this --end, no future state is generated')
    voice=load(root/'film/voice.json')
    need(all(0<=r[0]-.16<r[1]+.22<=96 and 0<=r[2]<144 and r[3] and r[4] for r in voice),
         'invalid voice cut bounds')
    probe('sourceCount',lambda:len(sources(root,report,errors)))
    probe('audioSources',lambda:media(root))
    try:
        g=json.loads(call(root,['node','--input-type=module','-',str(end)],NODE))
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        errors.append('node module graph '+str(exc)[:450])
        g=None
    if g:
        probe('clock',lambda:clock(g,state,end))
        probe('offline',lambda:runtime(root,g))
        missing=sorted(k for k in g['inputs'] if not k.startswith('node_modules/')
                       and k not in report.get('sourceSha256',{}))
        if missing:
            errors.append('unlisted browser dependency '+', '.join(missing))
        probe('receiptSha256',lambda:receipts(root,end,g))
        if end%250==0:
            verified=probe('milestoneSha256',lambda:milestone(root,end))
            for required in ('prefix.json','sheet-check.json'):
                if verified is not None and required not in verified:
                    report['notChecked'].append('no milestone '+required)
        for key in ('film/conform','.cache/conform'):
            if (root/key).is_dir():
                probe(key,lambda:conform(root/key,g,state,voice))
        if not any((root/k).is_dir() for k in ('film/conform','.cache/conform')):
            report['notChecked'].append('no generated conform folder')
        if (root/'.cache/sound').is_dir():
            probe('mix',lambda:mix(root/'.cache/sound',g,voice,state))
        else:
            report['notChecked'].append('no generated WAV cache')
    for k,v in report.get('sourceSha256',{}).items():
        if not (root/k).is_file() or sha(root/k)!=v:
            errors.append('source changed during audit '+k)
    report['checkerSha256']=sha(Path(__file__))
    report['errors']=errors
    report['result']='FAIL' if errors else 'PASS'
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path,nargs='?')
    parser.add_argument('cutoff',type=int,nargs='?')
    parser.add_argument('--root',type=Path)
    parser.add_argument('--end',type=int)
    params=parser.parse_args()
    location=params.root or params.path or Path(__file__).resolve().parent.parent
    through=params.end if params.end is not None else params.cutoff
    if through is None:
        parser.error('please specify --end')
    try:
        result=inspect(location,through)
    except (ValueError,OSError,TypeError,KeyError,IndexError) as exc:
        result={'result':'FAIL','errors':[str(exc).replace(str(location.resolve()),'.')[:500]]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(0 if result['result']=='PASS' else 1)
