"""Build the two licensed subsets used by the film. No network required."""
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont
import argparse,hashlib,json
args=argparse.ArgumentParser()
args.add_argument('source',type=Path,help='Noto CJK Sans 2.004 SC OTF source directory')
args.add_argument('--out',type=Path,default=Path('film/type'))
o=args.parse_args()
o.out.mkdir(parents=True,exist_ok=True)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check(file,digest):
    f=o.source/file
    assert sha(f)==digest,file
    return f
lic=check('OFL.txt','6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2')
(o.out/'OFL.txt').write_text('© 2014-2021 Adobe (http://www.adobe.com/).\nDerived selection, renamed Sol Sans. Original release 2.004.\n\n'+lic.read_text())
glyphs=set(''.join(map(chr,range(32,127)))+'　。…°≈×÷‰±㎡²³·→←−–—，。、？％“”《》（）＋｜／：αβ₂₃色光川百拾给种列占底追多零第尺度使上就是此台日')
paths=[Path(k) for k in ('film/voice.json','film/reading.json','film/timeline.js','SPEC.md','tools/titles.py','tools/poster.py','film/graphics.json','docs/DIRECTION.md','ui/panels.js','engine/index.js','film/water.js','data/events.csv')]
for p in paths:
    if p.exists():glyphs.update(p.read_text())
manifest={}
for wt,digest in [('Bold','b5f0d1a190a7f9b43c310a8850630af12553df32c4c050543f9059732d9b4c0a'),('Regular','2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b')]:
    src=check('NotoSansCJKsc-'+wt+'.otf',digest)
    name='SolSans-'+wt
    font=TTFont(src,recalcTimestamp=False)
    opt=subset.Options()
    opt.layout_features=['kern','palt','halt','tnum','liga','locl']
    opt.name_IDs=['*']
    opt.name_languages=['*']
    opt.recalc_timestamp=False
    sub=subset.Subsetter(options=opt)
    sub.populate(text=''.join(sorted(glyphs)))
    sub.subset(font)
    names=font['name']
    for k in (1,2,3,4,6,7,16,17,18,21,22,25):
        names.removeNames(nameID=k)
    for k,text in [(1,'Sol Sans'),(2,wt),(3,'2.004;SolSans;'+name),(4,'Sol Sans '+wt),(6,name),(16,'Sol Sans'),(17,wt)]:
        names.setName(text,k,3,1,0x409)
    if 'CFF ' in font:
        cff=font['CFF '].cff
        cff.fontNames[0]=name
        top=cff.topDictIndex[0]
        top.FullName='Sol Sans '+wt
        top.FamilyName='Sol Sans'
        for i,d in enumerate(top.FDArray):
            if hasattr(d,'FontName'):d.FontName=name+str(i)
    path=o.out/(name+'.otf')
    font.save(path)
    manifest[name]={'url':'https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/Sans/OTF/SimplifiedChinese/'+src.name,'original':digest,'derived':sha(path),'codepoints':len(TTFont(path).getBestCmap())}
(o.out/'type.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(manifest)
