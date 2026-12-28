#!/usr/bin/env python3
"""Independent, read-only check for the P03 informational graphics.
Python 3.9+. Read trusted project code only. No renderer, imports from project modules or network.
python3 -B tools/claims-graphics.py . /external/claims-p03.json
"""
import argparse,ast,csv,hashlib,io,json,math,re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

def check(ok,why):
    if not ok:raise ValueError(str(why))
def sha(p):
    h=hashlib.sha256()
    with p.open('rb')as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('project',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();root=args.project.resolve();out=args.output.resolve()
    check(root not in (out,*out.parents),'Use a separate output path')
    source={}
    def fingerprint(k):
        h=sha(root/k)
        check(source.setdefault(k,h)==h,'Changed while reading '+k)
        return h
    def read(k):
        b=(root/k).read_bytes()
        check(fingerprint(k)==hashlib.sha256(b).hexdigest(),'File drift '+k)
        return b.decode('utf8')
    def obj(k):return json.loads(read(k))
    def table(k):return list(csv.DictReader(io.StringIO(read(k))))
    signatures={}
    for folder in ('conform-p02','conform-p03','sound-p02','sound-p03'):
        signatures[folder]={p.name:fingerprint(p.relative_to(root).as_posix())for p in sorted((root/'.cache'/folder).iterdir())if p.is_file() and not p.name.startswith('.')}
    ca='.cache/conform-p02/';cb='.cache/conform-p03/'
    def diff(prefix):
        a,b=[signatures[prefix+'-p0'+str(i)]for i in (2,3)]
        return sorted(k for k in set(a)|set(b)if a.get(k)!=b.get(k))
    check(not diff('sound'),'Sound files changed')
    check(set(diff('conform'))<={'frames.csv','shots.csv'},'Conform timing or objects changed')
    a,b=table(ca+'frames.csv'),table(cb+'frames.csv')
    check(len(a)==len(b)==3456,'24 fps × 144 s')
    changed={k:sum(q[k]!=r[k] for q,r in zip(a,b))for k in a[0]if any(q[k]!=r[k]for q,r in zip(a,b))}
    check(set(changed)<={'lens_mm'},'Non-lens shot change')
    data=obj('data/state.json');days=data['days'];units=data['modules'];crew=data['crew'];graphics=obj('film/graphics.json')
    events={e['id']:e for e in data['events']}
    check(len(graphics)==9 and len(days)==1000,'Card or Sol count')
    components={x['frame'] for fn in ('identities','water-pair')for x in obj(cb+fn+'.json')}
    check(len(components)==146,'Other source cards')
    # Restrict the display check to the actual value method, without loading any font, image or audio code.
    titles=read('tools/titles.py');node=ast.parse(titles)
    cls=next(q for q in node.body if isinstance(q,ast.ClassDef)and q.name=='Plates')
    value=next(q for q in cls.body if isinstance(q,ast.FunctionDef)and q.name=='value')
    ctx={'__builtins__':{'int':int,'str':str,'format':format,'ValueError':ValueError}}
    exec(compile(ast.Module(body=[value],type_ignores=[]),'tools/titles.py','exec',optimize=0),ctx)
    plates=SimpleNamespace(days=days,events=events)
    check("if f in self.cues:self.graphic" in titles and "if not ramp:return" in titles,'Graphic activation')
    check("f-g['in'],g['out']-1-f" in titles,'Fade boundary')
    ledger=table('data/ledger.csv')
    check(len(ledger)==len(days),'Daily CSV')
    check(all(int(f['sol'])==int(ledger[int(f['sol'])-1]['sol'])and i==int(f['frame'])for i,f in enumerate(b)),'Frame map')
    cards=[];occupied=set();daily=[]
    manifest=[e for e in data['events']if e['kind']=='supply']
    for g in graphics:
        runs=[];kind=g['type'];lo,hi=g['in'],g['out'];station=g.get('station','T01')
        check(0<=lo<hi<=len(b) and hi-lo>=24,'Graphic length')
        if kind=='battery':check((lo,hi)==(2156,2196),'P03 battery cut expected')
        for i in range(lo,hi):
            check(i not in occupied|components,'Graphic overlap');occupied.add(i)
            frame=b[i];s=int(frame['sol']);day=days[s-1];row=ledger[s-1]
            active={u['id']for u in units if u['sol']<=s}
            people=4+sum(e['people']for e in manifest if e['start']<=s)
            beds=4+12*sum(h.startswith('H') for h in active)
            check(station in active and active==set(day['active']) and int(frame['modules'])==len(active),'Station status')
            check(people==day['population']==int(frame['people'])and beds==day['beds'],'Occupancy')
            if 'event' in g:
                event=events[g['event']]
                check(event['start']<=s<=event['end'] and event['id'] in frame['event'].split('|'),'Event span')
            numeric={}
            if kind=='title':
                text=f"{len(days):,} 个火星日"
            elif kind=='capacity':
                label=g['label']
                if station=='L03':
                    check('第 5 批'in label and len([e for e in manifest if e['start']<=s])==5,'Arrival count')
                text=f"{people} 人   /   {beds} 床";numeric=dict(people=people,beds=beds)
            elif kind=='total':
                check(s==len(days) and len(crew)==people,'Last day')
                text=f"{people} 人   /   {len(active)} 个模块";numeric=dict(people=people,modules=len(active))
            elif kind=='supply':
                arrival=people-days[s-2]['population'];food=int(float(row['food_delivered']))
                check(arrival==len(day['arrivals'])==event['people'] and food==event['food'],'Manifest')
                text=f"+{arrival} 人   /   {food:,} kg 干粮";numeric=dict(peopleArriving=arrival,dryFoodKg=food)
            elif kind in ('water','battery'):
                label='water'if kind=='water'else 'energy'
                def x(k):return float(row[label+'_'+k])
                debit=x('demand')-x('produced')-x('recycled')
                check(debit>0 and all(x(k)==0 for k in ('loss','shortfall','spill','delivered'))and
                       abs(debit-(x('open')-x('close')))<1e-8,'Supply and stock flow')
                if kind=='water':
                    check(day['offline']==['I02'] and station=='I02','Mine')
                    text=f"{debit:.1f} kg / 日"
                else:
                    check(day['offline']==['P04','P05','P06'] and station=='P07' and station not in day['offline'],'Power monitor and equipment')
                    text=f"{debit:,.1f} kWh / 日"
                numeric=dict(open=x('open'),close=x('close'),demand=x('demand'),produced=x('produced'),recycled=x('recycled'),
                         dailyNetDraw=debit,unit='kg/sol'if kind=='water'else 'kWh/sol',offline=day['offline'])
            elif kind=='food':
                mature=sum(m['type']=='G' and s>=m['sol']+35 for m in units)
                share=2*mature*(1-.45*day['dust'])/people
                check(mature==12 and '12 座' in g['label']and float(row['food_shortfall'])==0,'Harvest')
                check(abs(share-float(row['food_produced'])/float(row['food_demand']))<1e-12,'Dry food ratio')
                text='占需求的  '+format(share,'.2%')
                numeric=dict(mature=mature,dryFoodKg=float(row['food_produced']),demandKg=float(row['food_demand']),share=share)
            else:raise ValueError(kind)
            actual=ctx['value'](plates,frame,g)
            check(actual==text,(i,actual,text))
            if not runs or runs[-1]['text']!=text:runs.append(dict(first=i,solStart=s,text=text,example=numeric))
            runs[-1].update(lastInclusive=i,solEnd=s)
            if not daily or (daily[-1]['kind'],daily[-1]['sol'])!=(kind,s):
                daily.append(dict(kind=kind,sol=s,firstFrame=i,values=numeric))
            daily[-1]['lastFrameInclusive']=i
        cards.append(dict(label=g['label'],type=kind,station=station,start=lo,endExclusive=hi,
                          frames=hi-lo,nonzeroRampFrames=hi-lo-2,runs=runs))
    for k in source:fingerprint(k)
    proof=dict(schema='claims-p03-graphics-1',revision='p03 尚在镜头调试的输入快照',scriptSha256=sha(Path(__file__)),sourceSha256=source,
               changedConformFiles=diff('conform'),changedFrameColumns=changed,changedSoundFiles=diff('sound'),soundFilesCompared=len(signatures['sound-p03']),
               checkedFrames=len(occupied),nonzeroRampFrames=sum(k['nonzeroRampFrames']for k in cards),cards=cards,dayValues=daily,
               note='逐帧按 Sol、启用日、名册、库存流量复算，与字幕脚本 value 的实值逐字核对。每张首尾帧渐变值为零。未验证成片像素、可见性和镜头构图。',
               limits=['日均指火星日。储电净支出为全站储能净下降，P07 是取景对象。','第 5 批仅数补给接驳，初始 4 人单列。','成熟温室供粮占当日干粮需求，未计营养组成。'])
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(proof,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('Verified',len(cards),'graphics,',len(occupied),'scheduled frames,',proof['nonzeroRampFrames'],'nonzero ramps,',changed)
    for g in cards:print(g['label'],[r['text']for r in g['runs']])
if __name__=='__main__':main()
