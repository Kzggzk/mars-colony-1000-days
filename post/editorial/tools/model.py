"""Frame and sound conventions shared by all local project builders."""
import sys
sys.dont_write_bytecode=True
import csv,hashlib,json,math,re,subprocess,os
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
FRAMES=3456;FPS=24;RATE=48000;SPF=2000;NS=FRAMES*SPF
STEMS=('dialogue','foley','ambience','score')
TRACKS=STEMS+('mix',)
PROXY='media/Colony-HD.mp4'
HD='media/Titles-HD.mov'
UHD='media/Titles-UHD.mov'
LABEL_HD='media/Labels-HD.mov'
LABEL_UHD='media/Labels-UHD.mov'
FACE='source/film/type/SolSans-Regular.otf'
NATIVE='赤昼-4K剪辑底片.mov'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(file):
    h=hashlib.sha256()
    with open(file,'rb')as f:
        for block in iter(lambda:f.read(4<<20),b''):h.update(block)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def write(p,q):
    Path(p).write_text(json.dumps(q,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def csvrows(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvwrite(p,rows):
    with open(p,'w',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def frame(tc):
    raw=tc.split(':');require(len(raw)==4 and all(len(q)==2 and q.isdigit() for q in raw),'Timecode format')
    h,m,s,f=map(int,raw);require(m<60 and s<60 and f<24,'Timecode bounds')
    return ((h*60+m)*60+s)*24+f
def tc(n):
    sec,f=divmod(n,24);q,s=divmod(sec,60);h,m=divmod(q,60)
    return '%02d:%02d:%02d:%02d'%(h,m,s,f)
def ms(n,vtt=False):
    t=round(n*1000/24);s,d=divmod(t,1000);m,s=divmod(s,60);h,m=divmod(m,60)
    return '%02d:%02d:%02d%s%03d'%(h,m,s,'.' if vtt else ',',d)
def ff(args,withlog=False):
    r=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-nostats','-loglevel','info'if withlog else'error','-xerror',*map(str,args)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    return (r.stdout,r.stderr.decode())if withlog else r.stdout
def names(mode):
    require(mode in ('stems','mix'),'Expected stems or mix')
    return STEMS if mode=='stems' else ('mix',)
def wavefile(k):return 'media/'+k+'.wav'
def extract(root):
    src=root/'source/conform'
    cuts=csvrows(src/'shots.csv');frames=csvrows(src/'frames.csv')
    require(len(cuts)==92 and len(frames)==FRAMES,'Timing data')
    at=0;shots=[];seen=set()
    for i,s in enumerate(cuts):
        a,b=frame(s['in']),frame(s['out_exclusive']);name=s['shot']
        require(a==at and a<b<=FRAMES and name not in seen,'Invalid shot '+name)
        require((int(s['first_sol']),int(s['last_sol']))==(int(frames[a]['sol']),int(frames[b-1]['sol'])),'Shot date '+name)
        for n in range(a,b):
            r=frames[n]
            require(n==int(r['frame']) and r['tc']==tc(n) and r['shot']==name and r['id']==s['subject'],'Shot clock '+str(n))
        shots.append(dict(index=i+1,shot=name,srcIn=a,srcOut=b,start=a,end=b,tc=s['in'],duration=b-a,
                        firstSol=int(s['first_sol']),lastSol=int(s['last_sol']),target=s['subject'],title=s['title'],
                        label=name+' · '+s['subject']+' · '+s['title'],note=s['cut']))
        at=b;seen.add(name)
    require(at==FRAMES,'Incomplete cut')
    parts=(src/'chapters.ffmeta').read_text(encoding='utf8').split('[CHAPTER]')[1:]
    chapters=[];at=0
    for n,p in enumerate(parts):
        raw=dict(item.split('=',1) for item in p.strip().splitlines()if '=' in item)
        a,b=int(raw['START']),int(raw['END'])
        require(raw['TIMEBASE']=='1/24' and a==at and a<b<=FRAMES,'Chapter clock')
        chapters.append(dict(index=n+1,start=a,end=b,tc=tc(a),title=raw['title']));at=b
    require(at==FRAMES and len(chapters)==11,'Chapter count')
    cues=read(root/'source/film/reading.json');require(len(cues)==30,'Caption count')
    at=0
    for a,b,vo,en,zh in cues:
        require(at<=a<b<=FRAMES and 1<=vo<=17 and zh and en,'Captions')
        at=b
    return dict(fps=FPS,frameCount=FRAMES,rate=RATE,bits=24,samplesPerChannel=NS,timecode='00:00:00:00 NDF',bounds='zero-based, exclusive end',
                chapters=chapters,shots=shots,speech=cues)
def subtitling(cues,language,vtt):
    lines=['WEBVTT','']if vtt else []
    for i,(a,b,vo,en,zh) in enumerate(cues):
        t=en if language=='en' else zh
        lines.extend([str(i+1),ms(a,vtt)+' --> '+ms(b,vtt),t,''])
    return '\n'.join(lines)
