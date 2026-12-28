"""Render editable, frame-matched typography to a raw transparent video stream.
No plates or online resources are read. FFmpeg composites over the same camera.
All film frame numbers are absolute and zero-based, including for short extracts.
"""
import argparse,csv,sys,json,math
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
import numpy as np

D=Path(__file__).resolve().parents[1]
text=lambda p:Path(p).read_text(encoding='utf8')
read=lambda p:json.loads(text(p))
def fontfile(weight):return D/'film'/'type'/('SolSans-'+weight+'.otf')
@lru_cache(180)
def face(px,b):return ImageFont.truetype(str(fontfile('Bold' if b else 'Regular')),px,layout_engine=ImageFont.Layout.BASIC)
def ease(t):
    k=min(1,max(0,t))
    return k*k*(3-2*k)
white='#FFF9EA'
frost='#8BF1D4'
amber='#FFA570'
ink='#10201F'
def wrap_words(s,lim):
    if len(s)<=lim:return [s]
    lo=len(s)//2
    picks=[i+1 for i,v in enumerate(s[:-1]) if v in '。？，、；' and max(i+1,len(s)-i-1)<=lim]
    cut=min(picks,key=lambda i:abs(i-lo)) if picks else lo
    return [s[:cut],s[cut:]]
class Plates:
    def __init__(self,conform,w,h):
        self.w,self.h=w,h
        self.vertical=h>w
        self.scale=w/(1080 if self.vertical else 1920)
        self.W,self.H=round(w/self.scale),round(h/self.scale)
        self.size=(w,h)
        self.frames=list(csv.DictReader(text(conform/'frames.csv').splitlines()))
        self.captions=read(D/'film/reading.json')
        self.pairs={p['frame']:p for p in read(conform/'water-pair.json')}
        self.tags={p['frame']:p for p in read(conform/'identities.json')}
        self.extra=read(D/'film/graphics.json') if (D/'film/graphics.json').exists() else []
        self.glyphs=set()
        self.v=self.vertical
        self.ml=66 if self.v else 85
    def dim(self,x):return round(x*self.scale)
    def box(self,*values):return tuple(self.dim(v) for v in values)
    def words(self,x,y,s,px=36,b=False,anchor='ls',col=white,a=255,shadow=True,outline=0):
        self.glyphs.update(s)
        family=face(max(6,self.dim(px)),b)
        tx,ty=self.box(x,y)
        args={'font':family,'anchor':anchor}
        if shadow:self.draw.text((tx,ty+self.dim(2)),s,fill=(8,14,15,round(a*.51)),stroke_width=max(1,self.dim(.85)),stroke_fill=(8,14,15,round(a*.29)),**args)
        if isinstance(col,str):col=tuple(bytes.fromhex(col[1:]))
        box=self.draw.textbbox((tx,ty),s,**args)
        assert box[0]>=0 and box[1]>=0 and box[2]<=self.w and box[3]<=self.h,(s,box)
        self.draw.text((tx,ty),s,fill=(*col,a),stroke_width=self.dim(outline),stroke_fill=(8,16,18,211),**args)
        return (box[2]-box[0])/self.scale
    def boxfill(self,x,y,w,h,fill):self.draw.rectangle(self.box(x,y,x+w,y+h),fill=fill)
    @lru_cache(maxsize=8)
    def ramp(self,top,bot):
        start=round(self.h*top)
        end=round(self.h*bot)
        layer=Image.new('RGBA',(self.w,self.h),(8,10,14,0))
        a=np.zeros(self.h,dtype=np.uint8)
        if start:a[:start]=np.rint(131*np.linspace(1,0,start)**1.8)
        if end:a[-end:]=np.rint(211*np.linspace(0,1,end)**1.02)
        layer.putalpha(Image.fromarray(a.reshape(-1,1)).resize((self.w,self.h)))
        return layer
    def dial(self,d):
        x=self.ml
        y=98 if not self.v else 140
        r=16 if not self.v else 21
        # The gauge follows the geometry of the open hatch ring.
        self.draw.arc(self.box(x,y-2*r,x+2*r,y),-56,250,fill=white,width=self.dim(3))
        self.draw.line(self.box(x+r*.64,y+.19*r,x+2.22*r,y-2.23*r),fill=amber,width=self.dim(3))
        x+=r*2+18
        self.words(x,y-3,'SOL',22 if not self.v else 29,True)
        self.words(x+(54 if not self.v else 71),y-2,str(int(d['sol'])).zfill(4),38 if not self.v else 47,True)
        self.words(self.W-self.ml,y-6,'火星  /  模拟重建',23 if not self.v else 31,False,'rs')
    def identify(self,d,q):
        assert q['sol']==int(d['sol']) and q['shot']==d['shot']
        if q['kind']=='visor':
            x=self.ml
            y=188 if self.v else 121
            s=1.28 if self.v else 1.0
            self.boxfill(x,y,273*s,54*s,(14,29,28,211))
            self.boxfill(x,y,4*s,54*s,frost)
            self.words(x+17*s,y+38*s,q['id']+'   /   头盔视角',27*s,True,col=white,shadow=False)
        else:
            assert q['kind']=='homes' and len(q['groups'])==2
            for i,g in enumerate(q['groups'][::-1]):
                x=(.245+.51*i)*self.W
                y=self.H-(384 if self.v else 260)
                self.words(x,y,g['home']+'   /   '+str(g['n'])+' 人',31 if self.v else 30,True,'ms',outline=1.5)
    def water(self,p):
        assert p['unit']=='kg' and p['sol']==int(self.frames[p['frame']]['sol'])
        x=self.ml
        y=126 if not self.v else 188
        s=1.20 if self.v else 1
        w=386*s
        self.boxfill(x,y,w,125*s,(11,22,23,226))
        self.boxfill(x,y,5*s,125*s,frost)
        for i,q in enumerate(p['items']):
            off=x+s*(24+i*184)
            color=amber if q['missing'] else frost
            rate=round(q['rate']*100)
            self.words(off,y+40*s,'回收 '+str(rate)+'%',25*s,True,shadow=False)
            size=self.words(off,y+99*s,format(q['stored'],',.0f'),46*s,True,col=color,shadow=False)
            self.words(off+size+9*s,y+98*s,'kg',21*s,False,shadow=False)
        self.boxfill(x+185*s,y+20*s,1,86*s,(227,244,241,104))
        self.words(x,y+159*s,'日末存水   /   同日对照',23*s,True)
    def caption(self,line,frame):
        px=44 if self.v else 41
        lines=wrap_words(line,19 if self.v else 34)
        baseline=self.H-(218 if self.v else 85)
        for i,t in enumerate(lines):
            self.words(self.W/2,baseline-(len(lines)-1-i)*(px+16),t,px,False,'ms',outline=2.1)
    def frame(self,f):
        d=self.frames[f]
        assert int(d['frame'])==f
        line=next((v[4] for v in self.captions if v[0]<=f<v[1]),'')
        self.rgba=self.ramp(.20 if not self.v else .16,(.294 if not self.v else .37) if line else .11).copy()
        self.draw=ImageDraw.Draw(self.rgba)
        self.dial(d)
        if f in self.tags:self.identify(d,self.tags[f])
        if f in self.pairs:self.water(self.pairs[f])
        if line:self.caption(line,f)
        return self.rgba
    def check(self):
        from fontTools.ttLib import TTFont
        for style in ['Bold','Regular']:
            missing=self.glyphs-set(map(chr,TTFont(fontfile(style)).getBestCmap()))
            assert not missing,(style,'missing '+''.join(sorted(missing)))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--conform',type=Path,default=Path('.cache/conform'))
    p.add_argument('--width',type=int,default=3840)
    p.add_argument('--height',type=int,default=2160)
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--last',type=int)
    p.add_argument('--probe',type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    o=Plates(args.conform,args.width,args.height)
    first=args.first
    last=len(o.frames)-1 if args.last is None else args.last
    assert 0<=first<=last<len(o.frames)
    if args.probe:args.probe.mkdir(parents=True,exist_ok=True)
    for f in range(first,last+1):
        x=o.frame(f)
        if args.probe:x.save(args.probe/(str(f)+'.png'))
        elif not args.verify:sys.stdout.buffer.write(x.tobytes('raw','RGBA'))
    o.check()
    print(f'{first}–{last} • {args.width} × {args.height} • {len(o.glyphs)} glyphs • PASS',file=sys.stderr)
