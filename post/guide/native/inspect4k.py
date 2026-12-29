#!/usr/bin/env python3
"""Make a time-matched, offline contact viewer from the two actual UHD masters."""
import argparse,base64,csv,hashlib,json,math,subprocess as sp,tempfile,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
FRAMES=[2251,2252,2255,2256,2265,2266,2287,2288,2289,2290,2299,2300]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def cosine(x,y):return sum(a*b for a,b in zip(x,y))
def norm(x):
    z=math.sqrt(cosine(x,x))
    return [v/z for v in x]
def cross(a,b):
    return norm([a[i-2]*b[i-1]-b[i-2]*a[i-1]for i in range(3)])
def project(eye,direction,mm,shift=0):
    f=norm(direction);r=cross(f,[0,1,0]);v=cross(r,f)
    # The original projection adds near * shift / 36 to frustum.left.
    # Convert that near-plane displacement to a pixel offset only once.
    def xy(x,y,z):
        p=[b-a for a,b in zip(eye,[136+x,y,33.22+z])]
        k=mm*(3840/36)/cosine(f,p)
        return [round(1920+cosine(r,p)*k-shift*mm*3840/(36*36),3),round(1080-cosine(v,p)*k,3)]
    return [xy(3.56,2.648,.089),xy(-.9,2.776,.052),xy(4.162,.630,.089)]
def csvread(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def extraction(movie,table,version,dest):
    keys=('oldDecodedSHA256','resultDecodedSHA256')
    expected=keys[version]
    output=dest/('a'if version==0 else'b')
    output.mkdir()
    picks='+'.join('eq(n,'+str(j-FRAMES[0])+')' for j in FRAMES)
    graph="[0:v]trim=end_frame=50,select='"+picks+"',split=2[hash][image];[image]scale=in_color_matrix=bt709:out_color_matrix=bt601:in_range=limited:out_range=full,format=yuvj422p[jpg]"
    cmd=['ffmpeg','-nostdin','-xerror','-v','error','-copyts','-ss',f'{FRAMES[0]/24:.9f}','-threads','3',
         '-protocol_whitelist','file,pipe','-i',str(movie),'-filter_complex_threads','2','-filter_complex',graph,
         '-map','[hash]','-an','-sn','-dn','-fps_mode','passthrough','-c:v','rawvideo','-threads','1',
         '-pix_fmt','+yuv422p10le','-f','framehash','-hash','sha256','pipe:1',
         '-map','[jpg]','-an','-sn','-dn','-fps_mode','passthrough','-c:v','mjpeg','-threads','2','-q:v','6','-n',str(output/'%02d.jpg')]
    report=sp.check_output(cmd,text=True)
    rows=[[s.strip()for s in ln.split(',')]for ln in report.splitlines()if ln and ln[0]!='#']
    need(len(rows)==len(FRAMES)and '#tb 0: 1/24' in report,'Unexpected window')
    receipt={}
    for i,(f,row)in enumerate(zip(FRAMES,rows)):
        digest=table[f][expected]
        need(int(row[2])==f and row[-1]==digest and int(row[-2])==3840*2160*4,'Unexpected decoded frame '+str(f))
        frame=(output/f'{i+1:02d}.jpg').read_bytes()
        receipt[f]=dict(file=str((output/f'{i+1:02d}.jpg').relative_to(dest).as_posix()),bytes=len(frame),sha256=sha(frame),decoded=digest)
    return receipt
def snapshot(o):
    root=o.root
    signed=runpy.run_path(str(HERE/'remount.py'))
    cuts=signed['CUTS'][o.edition]
    ev=root/'evidence/release/native'
    day=json.loads((root/'data/state.json').read_bytes())['days']
    rows=csvread(ev/'audio'/(o.edition+'-ledger.csv'))
    frames=csvread(root/'post/guide/handoff/take/frames.csv')
    lens=(ev/'retake/lens-shift.json').read_bytes()
    need(sha(lens)==json.loads((root/'post/rebuild/lock.json').read_bytes())['conform']['lens-shift.json'],'Check original lens shift')
    shifts={r['frame']:r['shiftX_mm']for r in json.loads(lens)}
    poses={r['plan']['f']:r['camera'] for r in json.loads((ev/'retake/frames.json').read_bytes())['records']}
    watched=json.loads((ev/'picture/insert-checks.json').read_bytes())['files']
    seen={r['frame']:r for movie in watched if movie['file']==cuts['insert'][0]for r in movie['details']}
    need(len(seen)==48,'Panel evidence')
    need(o.original and o.result,'Provide full master files')
    signed['identity'](o.original,cuts['source']);signed['identity'](o.result,cuts['output'])
    o.out.mkdir(parents=True,exist_ok=False)
    pictures=[extraction(movie,rows,i,o.out)for i,movie in enumerate([o.original,o.result])]
    scenes=[]
    for f in FRAMES:
        row,fr=rows[f],frames[f]
        sol=int(fr['sol'])
        ledger=day[sol-1]['ledger']['energy']
        inside=2252<=f<2300
        need(int(row['frame0'])==f==int(fr['frame']) and row['display24']==fr['tc'],'Clock')
        need(abs(float(fr['energy_kWh'])-ledger['close'])<=.00000051,'Meter')
        eye=[float(fr[t])for t in ('x','y','z')]
        trg=[float(fr[t])for t in ('tx','ty','tz')]
        aim=project(eye,[t-e for t,e in zip(trg,eye)],float(fr['lens_mm']),shifts.get(f,0))
        old,new=(p[f]for p in pictures)
        need((new['decoded']!=old['decoded'])==inside,'Outside edit')
        meter={k:round(ledger[t],1)for k,t in [('BAT','close'),('GEN','produced'),('LOAD','demand')]}
        lights=[1,1,1]+[int(f>=2266)]*3+[1]
        if inside:
            c=poses[f]
            alt=project(c['eye'],c['forward'],c['focal'],c['shift'])
            need((int(seen[f]['sol']),seen[f]['readings'],seen[f]['lamps'])==(sol,meter,lights),'Independent reading f'+str(f))
        else:alt=aim
        spot=1 if fr['shot']=='29A'else 0
        for loc in (aim,alt):
            x,y=loc[spot]
            need(20<x<3820 and 20<y<2140,'Off-frame intended centre at '+str(f))
        scenes.append(dict(f=f,spot=spot,tc=fr['tc'],sol=sol,inside=inside,energy=meter,lights=lights,
                           direction='OUT' if ledger['close']<ledger['open']else 'IN'if ledger['close']>ledger['open']else 'HOLD',
                           movement=round(ledger['close']-ledger['open'],6),targets=[aim,alt],image=[old,new],shot=fr['shot'],
                           start=int(row['pcmFirst0']),end=int(row['pcmEndExclusive']),pcm=row['pcmSHA256']))
    result=dict(schema=1,ffmpeg=sp.check_output(['ffmpeg','-version'],text=True).splitlines()[0].split(' Copyright')[0],
                edition=o.edition,original=cuts['source'][1],insert=cuts['insert'][2],result=cuts['output'][1],scenes=scenes)
    receipt=o.out/'extract.json'
    receipt.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(o.edition,'12 frame pairs / 24 matched native decoded hashes',sum(x.stat().st_size for x in o.out.rglob('*.jpg')),sha(receipt.read_bytes()))
def build(o):
    data=json.loads((o.out/'extract.json').read_text(encoding='utf-8'))
    need(data['edition']==o.edition and [q['f']for q in data['scenes']]==FRAMES,'Edition')
    images={}
    for i,q in enumerate(data['scenes']):
        for j,p in enumerate(q['image']):
            n=f'{"ab"[j]}/{i+1:02d}.jpg'
            raw=(o.out/n).read_bytes()
            need(n==p['file'] and len(raw)==p['bytes'] and sha(raw)==p['sha256'],'Contact frame mismatch')
            key=p['sha256']
            if o.local:
                images[key]='data:image/jpeg;base64,'+base64.b64encode(raw).decode('ascii')
            else:
                path='frames/'+key+'.jpg'
                dest=o.html.parent/path
                dest.parent.mkdir(exist_ok=True)
                need(not dest.is_symlink() and not dest.parent.is_symlink(),'Unexpected frame location')
                if dest.exists():need(dest.is_file()and dest.read_bytes()==raw,'Different frame at '+path)
                else:
                    with dest.open('xb')as f:f.write(raw)
                images[key]=path
    data['images']=images;data['local']=o.local
    template=(HERE/'inspect4k.html.in').read_text(encoding='utf-8')
    need(template.count('@@PROOF@@')==1 and template.count('@@EDITION@@')==1,'Template')
    if not o.local:
        need(template.count('img-src data:;')==1,'Image origin')
        template=template.replace('img-src data:;', "img-src 'self' file:;")
    src=template.replace('@@EDITION@@','有字'if o.edition=='master'else'无字')
    src=src.replace('@@PROOF@@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
    with o.html.open('x',encoding='utf-8',newline='\n')as file:file.write(src)
    print(o.html.name,o.html.stat().st_size,sha(o.html.read_bytes()))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('edition',choices=['master','clean'])
    ap.add_argument('--root',type=Path,default=Path.cwd())
    ap.add_argument('--original',type=Path)
    ap.add_argument('--result',type=Path)
    ap.add_argument('--out',type=Path,required=True,help='New stills directory, or existing extracted directory with --html')
    ap.add_argument('--html',type=Path,help='Write a page and its adjacent frames directory, or embed with --local')
    ap.add_argument('--local',action='store_true',help='Embed the images locally and link the matching Chinese-named output files')
    o=ap.parse_args()
    if o.html:build(o)
    else:snapshot(o)
if __name__=='__main__':main()
