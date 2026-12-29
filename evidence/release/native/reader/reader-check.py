#!/usr/bin/env python3
"""Offline evidence cross-check for the two SOL 1000 4K P07 contact pages.
Python 3.9+ standard library. No browser, executable project code, or MOV reads.
"""
import argparse,ast,base64,csv,hashlib,io,json,math,re,struct,sys
from pathlib import Path
from decimal import Decimal as D
from statistics import median
from copy import deepcopy
from functools import lru_cache
from html.parser import HTMLParser

F=(2251,2252,2255,2256,2265,2266,2287,2288,2289,2290,2299,2300)
CUT=range(2252,2300)
LAB=('master','clean')
EXTRACT={'master':'1a997c6ca3c2d4dc3731c561dc5a57fedb873680ced99ba2a5eb463b348e22f8',
         'clean':'e0f42c7837364a27c11551ac3062ff9ef48997f4f85ec9e9ad7a24030ca56904'}
JPG_SIZE={'master':12589978,'clean':12751217}
W,H=3840,2160
def check(v,why):
    if not v:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def pairs(v):
    t=dict(v);check(len(v)==len(t),'duplicate JSON key');return t
def loads(v):return json.loads(v,object_pairs_hook=pairs,parse_constant=lambda a:check(False,'nonfinite'))
def clock(f):return '%02d:%02d:%02d:%02d'%(f//86400,f//1440%60,f//24%60,f%24)
def need_close(x,y,key,tol=1e-8):
    check(math.isfinite(float(x)) and abs(float(x)-float(y))<=tol,key)
def filedata(p):
    h=p.read_bytes()
    return h,sha(h)
def view_matrix(cam):
    def apply(m,v):return [sum(m[i+4*j]*x for j,x in enumerate(v))for i in range(4)]
    def locate(x,y,z):
        clip=apply(cam['projection'],apply(cam['view'],[136+x,y,33.22+z,1]))
        check(clip[3]>0,'point behind alternative camera')
        return W*(1+clip[0]/clip[3])/2,H*(1-clip[1]/clip[3])/2
    return locate

def original(fr,shift):
    eye=tuple(float(fr[k])for k in ('x','y','z'))
    direction=tuple(float(fr['t'+k])-eye[j]for j,k in enumerate(('x','y','z')))
    dx,dy,dz=direction
    yaw=math.atan2(-dx,-dz);pitch=math.atan2(dy,math.hypot(dx,dz))
    c,s=math.cos(yaw),math.sin(yaw)
    cp,sp=math.cos(pitch),math.sin(pitch)
    mm=float(fr['lens_mm'])
    def locate(x,y,z):
        a,b,h=136+x-eye[0],y-eye[1],33.22+z-eye[2]
        front=-s*a-c*h
        depth=front*cp+b*sp
        check(depth>0,'point behind original camera')
        u=(a*c-h*s)/depth-shift/36
        v=(b*cp-front*sp)/depth
        return W/2+W*mm/36*u,H/2-W*mm/36*v
    return locate

# Narrow reader for the exact embedded JPEG profile only. Recover requested
# sample sites with inverse DCT, retain neither a frame nor an output image.
ZIG=sorted(((u,v) for u in range(8)for v in range(8)),key=lambda p:(sum(p),p[0]*(-1 if sum(p)%2 else 1)))
B=[[.5*(1/math.sqrt(2) if u==0 else math.cos((2*x+1)*u*math.pi/16))for u in range(8)]for x in range(8)]
@lru_cache(maxsize=64)
def basis(x,y):return [B[x][u]*B[y][v]for u,v in ZIG]
def jpeg_headers(raw):
    check(raw[:2]==b'\xff\xd8' and raw[-2:]==b'\xff\xd9','JPEG boundaries')
    i=2;dct={};trees={};found=False
    while i<len(raw)-2:
        mark,n=struct.unpack_from('>HH',raw,i);check(2<=n<=len(raw)-i-2,'JPEG segment')
        d=raw[i+4:i+2+n];i+=2+n
        if mark in (0xffe0,0xfffe):continue
        if mark==0xffdb:
            check(len(d)==65 and d[0]==0,'JPEG quantizer');dct[0]=d[1:]
        elif mark==0xffc4:
            while d:
                name=d[0];counts=d[1:17];symbols=d[17:17+sum(counts)]
                check(name not in trees and len(counts)==16 and len(symbols)==sum(counts),'JPEG Huffman')
                trees[name]=(counts,symbols);d=d[17+len(symbols):]
        elif mark==0xffc0:
            check(not found and d==bytes.fromhex('0808700f0003012200021200031200'),'JPEG not 3840 x 2160 baseline 8-bit 4:2:2')
            found=True
        elif mark==0xffda:
            check(d==bytes.fromhex('03010002110311003f00') and found and set(trees)=={0,1,16,17} and 0 in dct,'JPEG scan layout')
            return i,dct[0],trees
        else:raise ValueError('unsupported JPEG segment')
    raise ValueError('missing JPEG scan')
def huffman(arg):
    counts,symbols=arg
    tab=[None]*65536;j=code=0
    for length,n in enumerate(counts,1):
        width=1<<(16-length)
        for _ in range(n):
            sym=symbols[j];j+=1
            check(code*width+width<=65536,'Huffman overrun')
            tab[code*width:(code+1)*width]=[(length,sym>>4,sym&15)]*width
            code+=1
        code*=2
    return tab
def sparse(raw,requests):
    start,quant,trees=jpeg_headers(raw)
    samples={}
    for name,(x,y,ch)in requests.items():
        check(0<=x<W and 0<=y<H and ch in (0,1,2),'requested image site')
        tile=(y//16)*(W//16)+x//16
        k=2*(y//8%2)+x//8%2 if ch==0 else 2*ch+2+y//8%2
        samples.setdefault(tile*8+k,[]).append((name,(x if ch==0 else x//2)%8,y%8))
    check(samples,'no JPEG probes')
    data=raw[start:-2].replace(b'\xff\x00',b'\xff')
    blocks=iter(struct.iter_unpack('>I',data+bytes(8-len(data)%4)))
    dc0,dc1,ac0,ac1=(huffman(trees[k])for k in (0,1,16,17))
    last=[0,0,0];out={};bits=cache=0
    table=((0,dc0,ac0),)*4+((1,dc1,ac1),)*2+((2,dc1,ac1),)*2
    for b in range(max(samples)+1):
        comp,dc,ac=table[b&7]
        if bits<16:
            cache=((cache&65535)<<32)|next(blocks)[0];bits+=32
        n,_,amt=dc[(cache>>(bits-16))&65535];bits-=n
        if bits<amt:
            cache=((cache&65535)<<32)|next(blocks)[0];bits+=32
        if amt:
            bits-=amt;delta=(cache>>bits)&((1<<amt)-1)
            last[comp]+=delta if delta>=1<<(amt-1)else delta+1-(1<<amt)
        want=b in samples
        if want:terms=[(0,last[comp]*quant[0])]
        pos=1
        while pos<64:
            if bits<16:
                cache=((cache&65535)<<32)|next(blocks)[0];bits+=32
            n,num,amt=ac[(cache>>(bits-16))&65535];bits-=n
            if not amt:
                if not num:break
                check(num==15,'AC run');pos+=16;continue
            pos+=num
            if want:
                if bits<amt:
                    cache=((cache&65535)<<32)|next(blocks)[0];bits+=32
                val=(cache>>(bits-amt))&((1<<amt)-1)
                if val<1<<(amt-1):val+=1-(1<<amt)
                terms.append((pos,val*quant[pos]))
            bits-=amt;pos+=1
        if want:
            for key,x,y in samples[b]:
                coeff=basis(x,y)
                out[key]=sum(coeff[k]*v for k,v in terms)
    return out

NUM=[63,6,91,79,102,109,125,7,127,111]
def probes(aim,board,lamps):
    pts={}
    for j in lamps:
        x,y=aim(-4.98+1.02*j,2.776,.052)
        for ox in (-2,0,2):
            for oy in (-2,0,2):
                for c in (1,2):pts['lamp',j,ox,oy,c]=int(x)+ox,int(y)+oy,c
    if board:
        for label,y,h,dx,cx in [('BAT',2.648,.396,0.439,0),('GEN',1.027,.233,.276,.602),('LOAD',.630,.233,.276,.602)]:
            for j in range(6):
                p=3.56+cx+dx*(j-2.5)+h*(.39 if j==5 else -.13)
                for k,(sx,sy) in enumerate(((0,2),(1,1),(1,-1),(0,-2),(-1,-1),(-1,1),(0,0))):
                    for a in (-.08,-.04,0,.04,.08):
                        u,v=aim(p+h*(.265*sx+(0 if sx else a)),y+h*(sy/4+(a if sx else 0)),.089)
                        pts[label,j,k,a]=int(u),int(v),0
    if board:pts.update(legend(aim))
    return pts
def decode_points(raw,aim,board,lamps):
    d=sparse(raw,probes(aim,board,lamps))
    dg={}
    for j in lamps:
        dg[j]=median(-.344136*d['lamp',j,x,y,1]-2.116136*d['lamp',j,x,y,2]for x in (-2,0,2)for y in (-2,0,2))
    meters={}
    if board:
        for label in ('BAT','GEN','LOAD'):
            meters[label]=[[median(128+d[label,j,k,a] for a in (-.08,-.04,0,.04,.08))for k in range(7)]for j in range(6)]
    words={}
    if board:
        for word in ('IN','OUT','HOLD'):
            probes_=[v+128 for k,v in d.items()if k[:2]==('word',word)]
            words[word]=sum(q>=65 for q in probes_)/len(probes_)
    return dg,meters,words

# Letter-stroke centres, in the scene's six-unit grid, from scene/kit.js.
STROKES={'O':'103041453616050110','U':'060110304146','T':'0646 2620',
         'I':'0646 002040 2620','N':'00064046','H':'0006 4046 0343','L':'060040','D':'00062645413000'}
def legend(aim):
    out={}
    for text,x,y,z,h in [('OUT',-1.152,1.596,.082,.208),('IN',-1.152,1.596,.082,.208),('HOLD',-1.116,1.602,.079,.183)]:
        k=h/6;index=0
        for i,ch in enumerate(text):
            for stroke in STROKES[ch].split():
                for j in range(0,len(stroke)-2,2):
                    a,b,c,d=map(int,stroke[j:j+4])
                    for t in (.22,.5,.78):
                        px,py=aim(3.56+x+(i*6+a+t*(c-a)-(3*len(text)-1))*k,y+(b+t*(d-b)-3)*k,z+k*.115)
                        out['word',text,index]=int(px),int(py),0;index+=1
    return out

PINS={
    'SPEC.md':'8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67',
    'data/ledger.csv':'43f5c934d4c9d7a7df4b5574e28751ece9b6b03ccb3db739e5563abd4a9c7642',
    'data/state.json':'f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330',
    'scene/bus.js':'00259c40a14f5d208331c150be3b3f7f4383154e088ea88383e29938170439ea',
    'scene/kit.js':'bf20361869ae3a7115ce17dbcfedc5592b15c72cad8c94b92fba5bb32017d58c',
    'evidence/07/bus.json':'7d34ca0fcac9f10964178c7b553a9ca5ca9d8aa5004b5a630d8eef023742e342',
    'post/rebuild/lock.json':'d6fe944a7dcfe088a57670616420c2f9b92d6d9d104d219eedece243c66e6b54',
    'post/guide/handoff/take/frames.csv':'d157866a9bcfe9e34f5420d9c37b37d8858d78def09f776461680a015aacae46',
    'evidence/release/native/retake/frames.json':'674e2b92a87b0847d40ab8d1e06a0dbcf053055196fae8402f97aef5396b402b',
    'evidence/release/native/retake/lens-shift.json':'f62300b77451a3a6101ba285161aa1b6234590e6bf3cb983c2c32dd75dc1d247',
    'evidence/release/native/retake/audit.json':'1be8762c5a7775486e45fd6aa28eb2786a091e8ca130b8949da38d12abd94b04',
    'evidence/release/native/picture/insert-checks.json':'8d638481a7c9ea1b0f38d8bed233ce965b6cd3a02b6f94d64985637d568413b6',
    'evidence/release/native/audio/master-audit.json':'45e55f4cdcbadfbbfbdd0247bcb5b781618c573e1a91bf27cd020f6ac4ee0c95',
    'evidence/release/native/audio/master-ledger.csv':'e0437d46f6b0f2669192a777c8f7cb344e93d36ac150440f5ee268207fd9f32f',
    'evidence/release/native/picture/master-conform.json':'6011a1915b1cecd20951878ccd265f1392c905be31335a324e416b235f539649',
    'evidence/release/native/audio/clean-audit.json':'9774d83c7cb4e85be68e787b69f624a6509f5b8800123e0032456694957b00d7',
    'evidence/release/native/audio/clean-ledger.csv':'97dd1dc76ac3bfc3385d6c8714f1023b53ea9b66afda4303ee8f7b2665f8a749',
    'evidence/release/native/picture/clean-conform.json':'cab1b042b68e097c856a0b484139176c18ee46e809dd68540669df22410c04dc',
}
NATIVE='evidence/release/native/'
OLD={'master':'069f67fc6f767a152a66c74313201868e40bcaf3ec31db71c1bf14191c128cff',
     'clean':'9ac5cc5eee8f775969a9630b774df1e9e3f1d9dad6cea32f6e9f68eba0bbfed4',
     'local':'d084c6fb957e8add9706024bff5d556d88ccdaba49d9ec2ded69636952edb6cf'}
def csvrows(b):return list(csv.DictReader(io.StringIO(b.decode('utf8'))))
def energy_table(rows,state):
    check(len(rows)==len(state)==1000,'daily ledger size')
    out={};last=D(rows[628]['energy_close'])
    for day in range(630,648):
        row=rows[day-1];d=state[day-1]
        check(d['sol']==int(row['sol'])==day,'day index')
        off=['P04','P05','P06']if 631<=day<=636 else []
        check(d['offline']==off and row['offline']=='|'.join(off) and row['eventIds']==('E13'if off else ''),'E13 days')
        active=row['active'].split('|');gen=[k for k in active if k.startswith('P')];ng=sum(k.startswith('G')for k in active)
        check(active==d['active'] and len(gen)==7 and ng==8 and d['population']==int(row['population'])==72,'E13 equipment')
        check(int(row['moduleCount'])==len(active)==41+int(day>=642) and ('I05'in active)==(day>=642),'I05 capacity')
        online=len(gen)-len(off);dust=D(row['dust'])
        cap=1200*(len(gen)+1)
        base=online*D('40')*D('88775.244')/3600*D('0.86')
        solar=online*D('200')*D('.22')*D('2.6')*(1-dust)
        prod=base+solar
        parts={'residents':(33+13*dust)*72,'standby':6*len(active),'greenhouse':120*ng,
               'oxygen':D(row['oxygen_produced'])*12,'water':D(row['water_produced'])*D('2.2')}
        need_close(row['basePower'],base,'base generation')
        need_close(row['solar'],solar,'solar generation')
        for k,v in parts.items():need_close(row['powerLoads_'+k],v,'power load '+k)
        load=sum(parts.values());avail=last+prod-load
        check(avail>0,'unexpected unmet energy load')
        spill=max(D(0),avail-cap);close=avail-spill
        for field,v in {'open':last,'produced':prod,'demand':load,'used':load,'delivered':0,'recycled':0,'loss':0,'spill':spill,
                        'close':close,'shortfall':0,'cap':cap}.items():
            need_close(row['energy_'+field],v,'ledger '+field)
            need_close(d['ledger']['energy'][field],v,'state '+field)
        change=close-last
        meter={'BAT':round(float(close),1),'GEN':round(float(prod),1),'LOAD':round(float(load),1)}
        out[day]=dict(open=round(float(last),9),generated=round(float(prod),9),load=round(float(load),9),
                      spill=round(float(spill),9),close=round(float(close),9),movement=round(float(change),6),
                      direction='IN'if change>0 else 'OUT'if change<0 else 'HOLD',meter=meter,online=online,
                      loadByUse={k:round(float(v),9)for k,v in parts.items()})
        last=close
    check(min(i for i in out if i>630 and out[i]['close']==9600)==638,'recharge day')
    check(out[630]['close']==9600 and out[639]['direction']=='HOLD'and out[638]['direction']=='IN','HOLD boundary')
    return out

class Sources:
    def __init__(self,root):
        data={}
        for name,hash_ in PINS.items():
            b,h=filedata(root/name);check(h==hash_,'wrong evidence '+name);data[name]=b
        def native(s):return loads(data[NATIVE+s])
        lock=loads(data['post/rebuild/lock.json'])['conform']
        for key,name in [('bus.json','evidence/07/bus.json'),('frames.csv','post/guide/handoff/take/frames.csv'),('lens-shift.json',NATIVE+'retake/lens-shift.json')]:
            check(lock[key]==PINS[name],'conform lock '+key)
        self.energy=energy_table(csvrows(data['data/ledger.csv']),loads(data['data/state.json'])['days'])
        self.frames=csvrows(data['post/guide/handoff/take/frames.csv'])
        self.shifts={d['frame']:d['shiftX_mm']for d in native('retake/lens-shift.json')}
        self.cameras={d['plan']['f']:d for d in native('retake/frames.json')['records']}
        self.lamps={d['f']:d for d in native('retake/audit.json')['rows']}
        bus=loads(data['evidence/07/bus.json']);self.bus={v['f']:v for v in bus['samples']}
        check([bus[k]for k in ('event','id','reset','seats','full','generatorIds')]==['E13','P07',2256,2266,2288,['P04','P05','P06']],'action anchors')
        check(len(self.frames)==3456 and list(self.cameras)==list(self.lamps)==list(CUT),'camera range')
        self.audio={};self.rows={};self.panel={}
        for ed in LAB:
            a=self.audio[ed]=native('audio/'+ed+'-audit.json')
            p=native('picture/'+ed+'-conform.json')
            b=data[NATIVE+'audio/'+ed+'-ledger.csv']
            check(a['resultVerified'] and a['referenceMode']=='read original MOV' and a['ledger']['sha256']==sha(b),'audio evidence')
            check([p[k]for k in ('baselineSha256','insertSha256','sha256')]==[a[k]['sha256'] for k in ('original','insert','result')],'source hashes')
            check(p['changedIntervalsExclusive']==[[2252,2300]] and p['identicalInsertPackets']==48 and p['sameOldOutside']==3408,'join lengths')
            check(p['pcm24Ref']==p['pcm24']==a['original']['pcmSHA256']==a['result']['pcmSHA256'],'whole sound')
            check(a['result']['pcmSamplesPerChannel']==6912000 and len(a['result']['meta']['chapters'])==11,'chapter and PCM counts')
            check(a['result']['meta']['chapters']==a['original']['meta']['chapters'],'chapter schedule')
            self.rows[ed]=csvrows(b);check(len(self.rows[ed])==3456,'frame count')
            img=[s for s in native('picture/insert-checks.json')['files']if s['sha256']==a['insert']['sha256']]
            check(len(img)==1 and len(img[0]['details'])==48,'insert panel readings')
            self.panel[ed]={d['frame']:d for d in img[0]['details']}
            for f,r in enumerate(self.rows[ed]):
                check(int(r['frame0'])==f and r['display24']==clock(f),'packet clock')
                check(r['expectedSource']==('insert'if f in CUT else 'original'),'edit gate')
                check(r['resultProResSHA256']==r[r['expectedSource']+'ProResSHA256'],'raw video source')
                check((r['resultProResSHA256']!=r['originalProResSHA256'])==(f in CUT),'different video')
        check([v['pcmSHA256'] for v in self.rows['master']]==[v['pcmSHA256'] for v in self.rows['clean']],'PCM blocks across versions')
        check(self.audio['master']['result']['pcmSHA256']==self.audio['clean']['result']['pcmSHA256'],'common mix')
        self.calendar={}
        for f in range(2251,2301):
            row=self.frames[f];d=int(row['sol']);e=self.energy[d];on=f>=2266
            check(int(row['frame'])==f and row['tc']==clock(f) and row['id']=='P07','shot clock')
            shot='28C' if f<2256 else '29A' if f<2270 else '29B'
            check(row['shot']==shot and row['rig']==('tripBank'if shot=='29A'else'storage'),'original cut')
            check(d==(636 if f<=2255 else 637 if f<=2287 else 638 if f<=2289 else [639,640,641,642,642,643,644,645,646,646,647][f-2290]),'calendar transition')
            need_close(row['energy_kWh'],e['close'],'frame day-end battery',.00000051)
            lights=[1,1,1]+[int(on)]*3+[1]
            gap=.48 if f<2256 else 0 if on else .48*(1-((f-2256)/10)**2*(3-2*(f-2256)/10))
            if f in self.bus:
                s=self.bus[f]
                check(s['sol']==d and s['closed']==on and sum(s['online'])==e['online'],'daily and action clocks')
                need_close(s['gap'],gap,'gap')
                for k,k2 in [('delta','movement'),('produced','generated'),('demand','load'),('close','close')]:
                    need_close(s[k],e[k2],k,.00000051)
            else:check(f>2289,'uncovered bus clock before final sample')
            if f in CUT:
                pose=self.cameras[f]['plan']
                check((pose['sol'],pose['shot'],pose['target'],pose['tc'])==(d,shot,'P07',clock(f)),'pickup provenance')
                check([int(v>0)for v in self.lamps[f]['lampGreenMinusRed']]==lights,'native optical state')
                for ed in LAB:
                    k=self.panel[ed][f]
                    check(int(k['sol'])==d and k['lamps']==lights and k['readings']==e['meter'],'native digit/lamps')
            self.calendar[f]=dict(sol=d,shot=shot,lights=lights,gap=round(gap,9),spot=int(shot=='29A'))
        check([(f,self.calendar[f]['sol']) for f in F]==list(zip(F,[636,636,636,637,637,637,637,638,638,639,646,647])),'selected day list')
    def geometry(self,f):
        original_view=original(self.frames[f],self.shifts.get(f,0))
        return original_view,view_matrix(self.cameras[f]['camera']) if f in CUT else original_view

class Page(HTMLParser):
    def __init__(self,html):
        super().__init__(convert_charrefs=True)
        self.kind='';self.data=[];self.code=[];self.copy=[];self.ids=[]
        self.feed(html);self.close()
        check(len(self.data)==1 and self.ids.count('record')==1,'embedded record count')
        self.payload=loads(self.data[0]);self.js='\n'.join(self.code)
        self.words=''.join(self.copy)
    def handle_starttag(self,name,attrs):
        tags=dict(attrs)
        if 'id'in tags:self.ids.append(tags['id'])
        if name=='style':self.kind='css'
        if name=='script':
            self.kind='record' if tags.get('id')=='record' else 'code'
            if self.kind=='record':check(tags.get('type')=='application/json','record MIME')
    def handle_endtag(self,name):
        if name in ('style','script'):self.kind=''
    def handle_data(self,s):
        if self.kind=='record':self.data.append(s)
        elif self.kind=='code':self.code.append(s)
        elif not self.kind:self.copy.append(s)
def squish(s):return re.sub(r'\s+','',s)
def check_copy(words,js,edition,legacy):
    txt=squish(words);code=squish(js)
    for p in ['有字版'if edition=='master'else'无字版','P07','E13','24帧/秒','6组相邻帧','日末储电kWh','当日发电kWh/sol','当日负载kWh/sol',
              '3,840×2,160','JPEG','10位YUV4:2:2小端','两声道交错的24位PCM','模拟重建','11章','日账','闭合帧变色','画面抽样不含声音',
              '00:01:33:20','00:01:35:20','出点不含','帧号从0起算','替换48帧','其余3,408帧保留']:
        check(p in txt,'missing or altered declaration '+p)
    for p in ["txt('bat',value(r.energy.BAT))","txt('gen',value(r.energy.GEN))","txt('load',value(r.energy.LOAD))",
              "txt('clock',r.tc)","'SOL'+r.sol","'['+r.start+','+r.end+')／每声道2,000个样本'",
              "['这段PCM',r.pcm]","['原片解码帧',r.image[0].decoded]","['换镜版解码帧',r.image[1].decoded]",
              "['原片整件',M.original]","['48帧插片',M.insert]","['换镜版整件',M.result]",
              'r.f-2251','r.movement>0?','r.movement<0?','净充入','净放出','Math.abs(r.movement)','maximumFractionDigits:3',
              'M.images[r.image[j].sha256]','explanation[active][0]','explanation[active][1]']:
        check(p in code,'display binding '+p)
    def array(k):
        m=re.search(r'\b(?:const|let|var)\s+'+k+r'\s*=\s*(\[.*?\])\s*;',js,re.S)
        check(m is not None,'missing copy '+k)
        return ast.literal_eval(m.group(1))
    names=array('chapters');rows=array('explanation')
    check(len(names)==6 and len(rows)==12,'explanation count')
    check(('首次满电'==names[3]) if legacy else ('故障后'in names[3] and '满'in names[3]),'must scope recharge to outage')
    requirements=[['前1帧','同一帧','放电','5,302.8kWh'],['跨过切点','同样的储电量'],
                  ['636日','P04','P05','P06','仍断开','716.207kWh'],['637日','还没有闭合'],
                  ['合闸前1帧','橙色','日末储电'],['637日','三路同时合闸','由橙转青'],
                  ['还没有回满','7,474.6kWh','IN','净充电'],['9,600.0kWh','638日','净充入2,125.362kWh','仍显示IN'],
                  ['满电','IN','638日','净变化'],['639日','HOLD','都为满电'],['最后1帧','646日','下一帧'],['f2300','11章','每声道6,912,000']]
    if not legacy:requirements[7].append('故障后');requirements[9].append('回满后')
    for f,pair,req in zip(F,rows,requirements):
        check(len(pair)==2 and all(k in squish(''.join(pair))for k in req),'cue meaning f'+str(f))
    return dict(groups=names,copySHA256=sha(json.dumps(rows,ensure_ascii=False).encode()),scope='historic ambiguous'if legacy else'after E13')

def validate_scene(ev,v,j,ed):
    f=F[j];pre='f'+str(f)+' '
    m=ev.calendar[f];a=ev.audio[ed];row=ev.rows[ed][f]
    check(type(v['f'])is int and v['f']==f and v['tc']==clock(f),pre+'clock')
    check(v['inside']is (f in CUT),pre+'edit')
    check(v['sol']==m['sol'] and v['shot']==m['shot'] and v['spot']==m['spot'],pre+'day/shot')
    check(v['lights']==m['lights'],pre+'lights')
    meter=ev.energy[m['sol']]
    check(v['energy']==meter['meter'],pre+'meter')
    check(v['movement']==meter['movement'] and v['direction']==meter['direction'],pre+'net change')
    check((v['start'],v['end'])==(f*2000,(f+1)*2000)==(int(row['pcmFirst0']),int(row['pcmEndExclusive'])),pre+'PCM window')
    check(v['pcm']==row['pcmSHA256'],pre+'PCM digest')
    check(len(v['targets'])==2 and len(v['image'])==2,pre+'image pair')
    withnorm=[]
    for i,project in enumerate(ev.geometry(f)):
        ref=v['image'][i]
        check(ref['file']==('ab'[i]+'/%02d.jpg'%(j+1)),pre+'image name')
        anchor='result'if i else'original'
        check(ref['decoded']==row[('result'if i else'old')+'DecodedSHA256']==a[anchor]['window'][str(f)],pre+'decoded hash')
        if i and f in CUT:check(ref['decoded']==a['insert']['window'][str(f)],pre+'insert decoding')
        visible=v['targets'][i];check(len(visible)==3,pre+'geometry count')
        for t,p in enumerate([(3.56,2.648,.089),(-.9,2.776,.052),(4.162,.630,.089)]):
            check(len(visible[t])==2,pre+'point')
            for x,y in zip(visible[t],project(*p)):need_close(x,y,pre+'image target',.000500001)
        u,w=visible[m['spot']];check(20<u<W-20 and 20<w<H-20,pre+'active target outside image')
        withnorm.append([u,w])
    for k in ('decoded','sha256'):
        check((v['image'][0][k]!=v['image'][1][k])==(f in CUT),pre+'old vs new '+k)
    return dict(frame=f,tc=clock(f),sol=m['sol'],shot=m['shot'],inInsert=f in CUT,pcmSamples=[f*2000,(f+1)*2000],
                pcmSHA256=v['pcm'],lit=v['lights'],mechanicalGap_m=m['gap'],activePixels=withnorm,proof=v['image'])

def optical(raw,ev,v,j):
    f=v['f'];alt=bool(j and f in CUT)
    board=alt or v['spot']==0
    probes_=range(7) if alt else range(3,6)if v['spot'] else []
    light,y,words=decode_points(raw,ev.geometry(f)[j],board,probes_)
    for k,d in light.items():
        check(d>25 if v['lights'][k]else d< -25,'JPEG lamp polarity f'+str(f))
    result={'GminusR':{'P0'+str(k+1):round(d,3)for k,d in light.items()}}
    if board:
        lo=[];hi=[];values={}
        for label,rows in y.items():
            chars=''
            for row in rows:
                for lum in row:
                    check(lum<=45 or lum>=95,'ambiguous seven-segment luminance')
                    (hi if lum>=95 else lo).append(lum)
                k=sum((1<<j)for j,v0 in enumerate(row)if v0>=95)
                check(k==0 or k in NUM,'unrecognised seven-segment code')
                chars+=' 'if k==0 else str(NUM.index(k))
            check(re.fullmatch(r' [0-9]{5}',chars),'digit spacing at f'+str(f))
            values[label]=int(chars)/10
        check(values==v['energy'],'JPEG digits disagree f'+str(f))
        ordered=sorted(words.items(),key=lambda p:-p[1])
        check(ordered[0][0]==v['direction'] and ordered[0][1]>=.92 and ordered[1][1]<=.75,'JPEG legend mismatch')
        result.update(litFloor=round(min(hi),4),darkCeiling=round(max(lo),4),digits=values,
                      legend=ordered[0][0],strokeRatios={k:round(p,4)for k,p in words.items()})
    return result
def jpeg_bytes(data,expected):
    check(data.startswith('data:image/jpeg;base64,'),'JPEG MIME')
    b=base64.b64decode(data.split(',',1)[1],validate=True)
    check(sha(b)==expected,'JPEG digest')
    return b
def jpeg_source(value,key,directory):
    check(type(key)is str and re.fullmatch('[0-9a-f]{64}',key),'noncanonical digest')
    if directory is None:return jpeg_bytes(value,key)
    name=key+'.jpg'
    check(value=='frames/'+name,'noncanonical relative JPEG route')
    parent=directory/'frames';p=parent/name
    check(not parent.is_symlink()and parent.is_dir()and not p.is_symlink()and p.is_file(),'missing or indirect frame')
    check(p.resolve().parent==parent.resolve() and name in {item.name for item in parent.iterdir()},'unexpected JPEG target')
    raw=p.read_bytes();check(sha(raw)==key,'external JPEG digest')
    return raw

def snapshots(q,root):
    ed=q['edition'];base=root/('stills-'+ed+'-r3')
    log=(root/('snapshot-'+ed+'-r3.log')).read_text(encoding='utf8').strip()
    count=sum(t['bytes']for s in q['scenes']for t in s['image'])
    check(log==f'{ed} 12 frame pairs / 24 matched native decoded hashes {count} '+EXTRACT[ed],'r3 snapshot log')
    raw=filedata(base/'extract.json')
    check(raw[1]==EXTRACT[ed]and loads(raw[0])==q,'external extract.json')
    for v in q['scenes']:
        for t in v['image']:
            b,h=filedata(base/t['file']);check(len(b)==t['bytes'] and h==t['sha256'],'external JPEG')
    return dict(checked=True,logSHA256=sha((log+'\n').encode()),images=24)
def validate_page(path,kind,ev,legacy,stills,cache,external=False):
    b,h=filedata(path)
    if legacy:check(h==OLD[kind],'unexpected retired page')
    html=b.decode('utf8');page=Page(html)
    page.externalDir=path.parent if external else None
    if external:
        check('data:image/jpeg;base64,' not in html and '<base 'not in html.lower(),'unexpected embed or base path')
    d=page.payload;ed='master' if kind=='local' else kind
    check(d['schema']==1 and d['edition']==ed and d['local']is (kind=='local'),'edition and local marker')
    copy=check_copy(page.words,page.js,ed,legacy)
    for k in ('original','insert','result'):check(d[k]==ev.audio[ed][k]['sha256'],'film identity '+k)
    check(d['ffmpeg']=='ffmpeg version '+ev.audio[ed]['decoder'],'decoder provenance')
    check(len(d['scenes'])==12 and len(d['images'])==22,'12 time points 22 unique JPEGs')
    rows=[validate_scene(ev,v,j,ed)for j,v in enumerate(d['scenes'])]
    q={k:v for k,v in d.items()if k not in ('local','images')}
    canonical=(json.dumps(q,ensure_ascii=False,indent=2)+'\n').encode()
    check(sha(canonical)==EXTRACT[ed],'r3 extraction identity')
    used=set();images={};nbytes=0
    for v in d['scenes']:
        for j,t in enumerate(v['image']):
            key=t['sha256']
            if key not in used:
                raw=jpeg_source(d['images'][key],key,page.externalDir)
                check(len(raw)==t['bytes'],'JPEG size')
                if key not in cache:cache[key]=optical(raw,ev,v,j)
                images[key]=cache[key];used.add(key)
            nbytes+=t['bytes']
    check(used==set(d['images']) and nbytes==JPG_SIZE[ed],'orphan or missing JPEGs')
    return dict(htmlSHA256=h,bytes=len(b),edition=ed,local=d['local'],copy=copy,
                imageRoute='frames/sha256.jpg' if external else 'data:image/jpeg;base64',
                extractSHA256=EXTRACT[ed],observations=len(rows),imageSlots=24,uniqueImages=len(images),
                nativeMovieSHA256={k:q[k]for k in ('original','insert','result')},data=rows,
                optionalStills=snapshots(q,stills) if stills else dict(checked=False)),page

def negatives(ev,page,legacy):
    failures=[]
    def reject(name,rule,fn):
        try:fn()
        except ValueError as e:
            check(rule in str(e),'negative caught by wrong rule: '+name+' '+str(e))
            failures.append([name,str(e)])
            return
        raise ValueError('negative escaped '+name)
    q=page.payload
    def inject(j,name,key,fn):
        v=deepcopy(q['scenes'][j]);fn(v)
        reject(name,key,lambda:validate_scene(ev,v,j,'master'))
    inject(0,'outside treated as pickup','edit',lambda s:s.update(inside=True))
    inject(1,'first pickup omitted','edit',lambda s:s.update(inside=False))
    inject(10,'last pickup omitted','edit',lambda s:s.update(inside=False))
    inject(11,'return included in pickup','edit',lambda s:s.update(inside=True))
    inject(5,'timecode one frame late','clock',lambda s:s.update(tc=clock(2267)))
    inject(3,'old day at reset','day/shot',lambda s:s.update(sol=636))
    inject(3,'lamps follow daily online flag','lights',lambda s:s.update(lights=[1]*7))
    inject(4,'lights one frame early','lights',lambda s:s.update(lights=[1]*7))
    inject(5,'lights one frame late','lights',lambda s:s.update(lights=[1,1,1,0,0,0,1]))
    inject(7,'ignore spill','net change',lambda s:s.update(movement=2171.882907))
    inject(8,'already in HOLD while topping up','net change',lambda s:s.update(direction='HOLD'))
    inject(9,'generation surplus as charging','net change',lambda s:s.update(movement=2171.882907))
    inject(10,'forget I05 demand','meter',lambda s:s['energy'].update(LOAD=4567.0))
    inject(6,'wrong day-end stock','meter',lambda s:s['energy'].update(BAT=5302.8))
    inject(7,'wrong daily generation','meter',lambda s:s['energy'].update(GEN=3850.8))
    inject(2,'include rightmost PCM sample','PCM window',lambda s:s.update(end=s['end']+1))
    inject(3,'copy preceding PCM digest','PCM digest',lambda s:s.update(pcm=q['scenes'][2]['pcm']))
    inject(5,'wrong decoded picture','decoded hash',lambda s:s['image'][1].update(decoded=s['image'][0]['decoded']))
    inject(3,'crop centre moves by one pixel','image target',lambda s:s['targets'][0][1].__setitem__(0,s['targets'][0][1][0]+1))
    d=q['scenes'][5];h=d['image'][1]['sha256'];uri=q['images'][h];raw=jpeg_source(uri,h,page.externalDir)
    b=bytearray(raw);b[1500]^=1
    if page.externalDir:
        for name,variant in [('parent escape','../'+uri),('external URL','https://invalid.invalid/'+uri),
                             ('uppercase digest',uri.upper()),('fragment',uri+'#x'),('cross-frame alias',q['images'][q['scenes'][4]['image'][1]['sha256']]),
                             ('extra separator',uri.replace('frames/','frames//')),('embedded substitution','data:image/jpeg;base64,AA==')]:
            reject(name,'relative JPEG route',lambda:jpeg_source(variant,h,page.externalDir))
        reject('upper-case image index','noncanonical digest',lambda:jpeg_source(uri,h.upper(),page.externalDir))
    reject('one JPEG bit','JPEG digest',lambda:jpeg_bytes('data:image/jpeg;base64,'+base64.b64encode(b).decode(),h))
    reject('wrong unit','declaration',lambda:check_copy(page.words.replace('kWh/sol','kW'),page.js,'master',legacy))
    reject('wrong caption value','cue meaning',lambda:check_copy(page.words,page.js.replace('2,125.362','2,171.883'),'master',legacy))
    if not legacy:
        reject('unbounded first recharge','scope',lambda:check_copy(page.words,page.js.replace('故障后回满','首次满电'),'master',False))
    raw=jpeg_source(uri,h,page.externalDir)
    # Feed the independently decoded JPEG to wrong expectations without relying
    # on any mismatch of the JPEG or MOV fingerprint.
    v=deepcopy(d);v['lights'][4]=0
    reject('pixel test wrong lamp','polarity',lambda:optical(raw,ev,v,1))
    v=deepcopy(d);v['energy']['BAT']=5302.8
    reject('pixel test wrong display','JPEG digits',lambda:optical(raw,ev,v,1))
    v=deepcopy(d);v['direction']='HOLD'
    reject('pixel test wrong flow','JPEG legend',lambda:optical(raw,ev,v,1))
    return dict(rejected=len(failures),cases=failures)

def check_all(args):
    check(args.json is None or (args.json.parent.is_dir()and not args.json.exists()),'choose a new receipt filename')
    ev=Sources(args.root)
    cache={};reports={};checks=None;folders={}
    for label,default in [('master','master.html'),('clean','clean.html'),('local','赤昼-4K接点核验.html')]:
        path=getattr(args,label)or args.pages/default
        external=label!='local'and not (args.legacy_v1 or args.embedded_v2)
        rpt,page=validate_page(path,label,ev,args.legacy_v1,args.stills,cache,external=external);reports[label]=rpt
        if external:
            folders.setdefault(path.parent.resolve()/'frames',set()).update(k+'.jpg'for k in page.payload['images'])
        if label=='master':checks=negatives(ev,page,args.legacy_v1)
    for directory,want in folders.items():
        actual={item.name for item in directory.iterdir() if item.name.lower().endswith(('.jpg','.jpeg'))}
        check(actual==want,'extra, missing or orphaned JPEG file')
    check(reports['master']['data']==reports['local']['data'],'local and portable data mismatch')
    fields=['frame','tc','sol','shot','inInsert','pcmSamples','pcmSHA256','lit','mechanicalGap_m','activePixels']
    for left,right in zip(reports['master']['data'],reports['clean']['data']):
        check(all(left[k]==right[k] for k in fields),'clean/master factual difference')
    check(all(reports[k]['copy']==reports['master']['copy']for k in ('local','clean')),'inconsistent explanations')
    panels=[v for v in cache.values()if 'digits'in v]
    lights=[d for v in cache.values()for d in v['GminusR'].values()]
    check((len(cache),len(panels),len(lights))==(44,38,158),'unexpected unique optical coverage')
    summary=dict(pages=3,framePairs=6,selectedTimes=12,distinctJPEGs=len(cache),panelSites=len(panels),
                 meterValues=len(panels)*3,segments=len(panels)*3*6*7,directionWords=len(panels),lampSites=len(lights),
                 dimSegmentMax=max(v['darkCeiling']for v in panels),litSegmentMin=min(v['litFloor']for v in panels),
                 minAbsLampContrast=min(abs(v)for v in lights),rejected=checks['rejected'])
    return dict(status='HISTORICAL_SCOPE_WARNING'if args.legacy_v1 else'PASS',checker=sha(Path(__file__).read_bytes()),summary=summary,
                sourceSHA256=PINS,physicalMoviesRead=False,formula='open + generation - used - spill = closing kWh, net = closing - open',
                daily=ev.energy,event=dict(cut=[2252,2300],dailyReset=2256,mechanicalClosure=2266,fullAfterE13=2288,holdAfterE13=2290),
                pages=reports,pixelProofByJPEG=cache,negativeControls=checks)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    root=next((d for d in Path(__file__).resolve().parents if (d/'data/ledger.csv').is_file() and (d/'evidence/release/native').is_dir()),Path.cwd())
    p.add_argument('--root',type=Path,default=root,help='source project root; automatically detected when filed with evidence')
    p.add_argument('--pages',type=Path,default=Path.cwd(),help='folder containing the three saved HTML pages')
    for k in ('master','clean','local'):p.add_argument('--'+k,type=Path,help='override one of the three files')
    p.add_argument('--stills',type=Path,help='optional original snapshot logs and stills folders for direct cross-check')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--legacy-v1',action='store_true',help='historical check of pinned retired v1 pages; scope warning')
    mode.add_argument('--embedded-v2',action='store_true',help='test all-embedded pages with corrected outage wording')

    p.add_argument('--json',type=Path,help='new audit receipt (no overwrite)')
    try:
        args=p.parse_args();out=check_all(args)
        if args.json:
            with args.json.open('x',encoding='utf8',newline='\n') as h:json.dump(out,h,ensure_ascii=False,indent=2);h.write('\n')
        print(out['status'],json.dumps(out['summary']))
    except (ValueError,TypeError,IndexError,KeyError,struct.error,OSError,StopIteration,SyntaxError)as e:
        print('FAIL',str(e),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
