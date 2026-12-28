#!/usr/bin/env python3
"""A reduced proof sheet. It is never used to derive a count.
python3 -B tools/surface-board.py . OUT
"""
from pathlib import Path
import sys, json,hashlib
from PIL import Image,ImageDraw,ImageFont
root,out=map(Path,sys.argv[1:])
fontdir=root/'film/type'
proof=json.loads((out/'surface-proof.json').read_bytes())
if not proof['nativeFullSet']:raise ValueError('The complete 4K series is required')
W,H=2448,2508
page=Image.new('RGB',(W,H),'#f7f5ee');draw=ImageDraw.Draw(page)
ink='#201f1c';soft='#595a57';rust='#a23823';line='#cbccc5'
def text(x,y,words,fs,fill=ink,bold=False,right=False,maxw=None):
    f=ImageFont.truetype(str(fontdir/('SolSans-Bold.otf' if bold else 'SolSans-Regular.otf')),fs)
    if maxw is not None and f.getlength(words)>maxw: raise ValueError(words)
    draw.text((x,y),words,font=f,fill=fill,anchor='rt' if right else 'lt')
def rule(y):draw.line((72,y,W-72,y),fill=line,width=2)
text(72,58,'赤昼  /  4K 直视面核验',72,bold=True)
text(W-72,86,'3840 × 2160    /    4 VIEWS    /    33,177,600 PX',32,rust,True,True)
rule(170)
text(72,203,'同机位着色图',34,bold=True)
text(920,203,'按三角面分色',34,bold=True)
text(1780,203,'直接出像统计',34,bold=True)
titles=('首日全站','末日总览','末日全阵','锁扣近景')
for i,(z,title) in enumerate(zip(proof['frames'],titles)):
    y=270+i*513
    for x,suffix in [(72,'.png'),(920,'-display.png')]:
        name=z['name']+suffix
        if hashlib.sha256((out/name).read_bytes()).hexdigest()!=proof['files'][name]:raise ValueError(name)
        with Image.open(out/name) as image:
            page.paste(image.convert('RGB').resize((832,468),Image.Resampling.LANCZOS),(x,y))
    t=z['facilityVisible']
    text(1780,y+13,title,47,bold=True)
    text(W-72,y+29,'f'+str(z['f']).zfill(4),30,rust,True,True)
    draw.line((1780,y+86,W-72,y+86),fill=line,width=2)
    for j,(label,value) in enumerate([('全图出像面',z['visible']['expandedTriangles']),('其中设施出像面',t['expandedTriangles']),
                           ('设施局部面去重',t['uniqueLocalFaces']),('可见设施',t['modules']),('可见装配组',t['namedAssemblyRoots'])]):
        pos=y+114+68*j
        text(1780,pos+4,label,31,soft,maxw=345)
        text(W-72,pos,format(value,','),39,rust if j==2 else ink,True,True)
    rule(y+490)
for i,(label,color) in enumerate([('设施本体','#ce5b35'),('装配组','#e79c32'),('乘员','#189fa1'),('管线','#786499'),('地形','#40474b')]):
    x=72+i*238;draw.rectangle((x,2345,x+28,2373),fill=color)
    text(x+46,2343,label,29)
text(W-72,2343,'原图缩小展示    /    按 4K 原图逐点核对',29,soft,False,True)
text(72,2422,'每个画面只计直视的首层表面。装配组已包含在设施内。镜面反射不另计。',33,ink,maxw=2220)
page.save(out/'surface-board.png',compress_level=6)
