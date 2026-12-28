#!/usr/bin/env python3
"""Static food coverage and cumulative direct greenhouse energy from a sealed CSV export."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_HASH = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
INPUTS = ('ledger','modules','crew','events')
RATION = F('0.62')*F('88775.244')/86400
CASES = ('observed','zeroHarvest','clearSky')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def fraction(x):
    return x if isinstance(x, F) else F(str(x))


def serialized(x):
    if isinstance(x,F):
        return x.numerator if x.denominator==1 else float(x)
    raise TypeError(type(x).__name__)


def coverage(stock, demand, harvest):
    """Use the sealed closing inventory. No hypothetical daily calendar is generated."""
    stock,demand,harvest = map(fraction,(stock,demand,harvest))
    require(min(stock,demand,harvest)>=0, 'Negative food quantity')
    net = demand-harvest
    if net>0:
        whole,remainder = divmod(stock,net)
        extra = net-remainder
        require(whole*net<=stock<(whole+1)*net and 0<=remainder<net and
                stock+extra==(whole+1)*net and extra>0,'Whole-sol division failed')
        ratio, status = stock/net, 'finite'
    else:
        whole=remainder=extra=ratio=None
        status='balanced' if net==0 else 'surplus'
    result=dict(harvestKgPerSol=harvest,netKgPerSol=net,status=status,
                equivalentSols=ratio,wholeSols=whole,remainderKg=remainder,
                additionalKgForOneMoreWholeSol=extra)
    result['exact']={k:str(v) for k,v in result.items() if isinstance(v,F)}
    return result


def self_test():
    # Integer boundaries and neighbours differ even when a floating label rounds equal.
    eps=F(1,10**12)
    examples=[
        (0,5,2,'finite',0,0,3),
        (1,5,2,'finite',0,1,2),
        (0,5,5,'balanced',None,None,None),
        (3,5,5,'balanced',None,None,None),
        (0,0,0,'balanced',None,None,None),
        (3,5,6,'surplus',None,None,None),
        (F('0.3'),F('0.2'),F('0.1'),'finite',3,0,F('0.1')),
        (6-eps,5,2,'finite',1,3-eps,eps),
        (6,5,2,'finite',2,0,3),
        (6+eps,5,2,'finite',2,eps,3-eps)]
    for stock,demand,harvest,status,whole,remaining,extra in examples:
        case=coverage(stock,demand,harvest)
        require((case['status'],case['wholeSols'],case['remainderKg'],
                 case['additionalKgForOneMoreWholeSol'])==(status,whole,remaining,extra),
                'Self-test failed at '+str((stock,demand,harvest)))
    invalid=[(-1,5,4),(1,-1,0),(1,5,-1)]
    for triple in invalid:
        try:
            coverage(*triple)
        except ValueError:
            continue
        raise ValueError('Negative input accepted')
    return dict(passed=len(examples)+len(invalid),emptyStock=True,zeroNet=True,negativeNet=True,
                exactDivision=True,adjacentStepKg=str(eps),negativeInputsRejected=len(invalid))


def snapshot(t,event,count,ripe,dust,stock,used,harvest):
    clear=2*RATION*ripe
    cases={k:coverage(stock,used,h) for k,h in zip(CASES,(harvest,0,clear))}
    require(0<=harvest<=clear,'Harvest outside light response')
    if dust==0:
        require(cases['observed']==cases['clearSky'],'Clear-day equivalence')
    require(all(cases[k]['wholeSols'] is None or cases[k]['wholeSols']>=0 for k in CASES),'Negative cover')
    return dict(sol=t,eventId=event['id'] if event else None,
                pad=event['targets'] if event else None,deliveryKg=int(event['food']) if event else 0,
                population=count,matureGreenhouses=ripe,dust=dust,
                closingKg=stock,demandKgPerSol=used,closingExactKg=str(stock),
                demandExactKgPerSol=str(used),**cases)


def compare_extrema(samples,which):
    finite=[x for x in samples if x[which]['wholeSols'] is not None]
    if not finite:
        return None
    low=min(x[which]['wholeSols'] for x in finite)
    high=max(x[which]['wholeSols'] for x in finite)
    return dict(lowestWholeSols=low,highestWholeSols=high,
                lowestEvents=[x['eventId'] for x in finite if x[which]['wholeSols']==low],
                highestEvents=[x['eventId'] for x in finite if x[which]['wholeSols']==high])


def analyse(raw,through=None):
    require(hashlib.sha256(raw['SPEC.md']).hexdigest()==SPEC_HASH,'Unreviewed SPEC')
    def table(name):
        text=raw['data/'+name+'.csv'].decode('utf-8-sig')
        return list(csv.DictReader(io.StringIO(text,newline='')))
    ledger,modules,crew,events=map(table,INPUTS)
    n=len(ledger)
    require(1<=n<=1000 and through in (None,n),'Wrong sealed length')
    require(all(1<=int(x['sol'])<=n for x in modules+crew) and
            all(1<=int(x['start'])<=n for x in events),'Future manifest entry')
    require(all(len({x['id'] for x in seq})==len(seq) for seq in (modules,events,crew)),'Duplicate manifest ID')
    births=Counter(int(c['sol']) for c in crew)
    farms={m['id']:dict(id=m['id'],commissionedSol=int(m['sol']),firstHarvestSol=None,
                       serviceSols=0,onlineSols=0,harvestSols=0,foodKg=F(0),dustLossKg=F(0),
                       operatingKWh=0,standbyKWh=0,establishmentKWh=0)
           for m in modules if m['type']=='G'}
    population=0
    stock=F(650)
    running_use=running_harvest=external=F(0)
    direct=0
    samples=[]
    storm=None
    maximum=F(0)
    checks=0
    for t,row in enumerate(ledger,1):
        def verify(key,want):
            nonlocal maximum,checks
            delta=abs(F(row[key])-want)
            require(delta<=F(1,10**7),f'Sol {t} CSV discrepancy in {key}')
            maximum=max(maximum,delta)
            checks+=1
        population+=births[t]
        active=[m['id'] for m in modules if int(m['sol'])<=t]
        live=[e for e in events if int(e['start'])<=t<=int(e['end'])]
        storms=[e for e in live if e['kind']=='storm']
        supply=[e for e in live if e['kind']=='supply' and int(e['start'])==t]
        require(len(storms)<=1 and len(supply)<=1,'Unsupported overlapping events')
        event=supply[0] if supply else None
        cargo=int(event['food']) if event else 0
        if event:
            require(int(event['people'])==births[t] and event['targets'] in active,'Shipment manifest differs')
        offline=[k for e in live if e['kind']=='fault' for k in e['targets'].split('|')]
        require('|'.join(active)==row['active'] and '|'.join(offline)==row['offline'],
                f'Sol {t} active list differs')
        require(row['eventIds']=='|'.join(e['id'] for e in live),f'Sol {t} event list differs')
        dust=F(0)
        if storms:
            e=storms[0]
            a,b,c=[int(e[k]) for k in ('start','peak','end')]
            dust=F(e['peakDust'])*min(F(t-a+1,b-a+1),F(c-t+1,c-b+1))
        require(0<=dust<=1,'Invalid dust')
        harvest=F(0)
        ripe=online=installed=0
        for k,farm in farms.items():
            age=t-farm['commissionedSol']
            if age<0:
                continue
            on=k not in offline
            installed+=1
            online+=on
            farm['serviceSols']+=1
            farm['onlineSols']+=on
            farm['operatingKWh']+=120*on
            farm['standbyKWh']+=6
            if age<35:
                farm['establishmentKWh']+=120*on+6
            elif on:
                ripe+=1
                farm['harvestSols']+=1
                if farm['firstHarvestSol'] is None:
                    farm['firstHarvestSol']=t
                loss=2*RATION*F('.45')*dust
                farm['dustLossKg']+=loss
                farm['foodKg']+=2*RATION-loss
                harvest+=2*RATION-loss
        demand=population*RATION
        require(harvest==ripe*2*RATION*(1-F('.45')*dust),'Canopy sum mismatch')
        require(row['food_cap']=='',f'Sol {t} scenario requires no dry food cap')
        for field,expected in dict(sol=t,population=population,mature=ripe,dust=dust,food_open=stock,
                                   food_delivered=cargo,food_produced=harvest,food_demand=demand,
                                   food_used=demand,food_recycled=0,food_loss=0,food_spill=0,food_shortfall=0,
                                   powerLoads_greenhouse=120*online,powerLoads_standby=6*len(active),
                                   energy_shortfall=0,waterGreenhouseUsed=F('1.5')*online).items():
            verify(field,expected)
        stock+=cargo+harvest-demand
        require(stock>=0,'Observed food shortfall')
        verify('food_close',stock)
        direct+=F(row['powerLoads_greenhouse'])+F(row['powerLoads_standby'])-6*(len(active)-installed)
        running_harvest+=harvest
        running_use+=demand
        external+=cargo
        if event or t==n or dust>0 and (storm is None or dust>storm['dust']):
            item=snapshot(t,event,population,ripe,dust,stock,demand,harvest)
            if event:
                samples.append(item)
            if dust>0 and (storm is None or dust>storm['dust']):
                storm=item
            if t==n:
                terminal=item
    require(len(samples)==sum(e['kind']=='supply' for e in events),'Missing shipment')
    for unit in farms.values():
        unit['directKWh']=unit['operatingKWh']+unit['standbyKWh']
        unit['directKWhPerKg']=unit['directKWh']/unit['foodKg'] if unit['foodKg'] else None
        unit['exactFoodKg']=str(unit['foodKg'])
        require(unit['foodKg']+unit['dustLossKg']==2*RATION*unit['harvestSols'],'Row harvest mismatch')
        require(unit['directKWh']==120*unit['onlineSols']+6*unit['serviceSols'],'Row energy mismatch')
    require(sum(m['foodKg'] for m in farms.values())==running_harvest,'Cumulative food mismatch')
    require(sum(m['directKWh'] for m in farms.values())==direct,'Cumulative power mismatch')
    require(650+external+running_harvest-running_use==stock,'Cumulative inventory mismatch')
    return dict(schema='static-food-coverage-1',throughSol=n,
                inputSha256={k:hashlib.sha256(v).hexdigest() for k,v in raw.items()},
                assumptions=['只取现有日账中的截点。以当天闭仓干粮除以当天净耗量，向下取整。',
                             '固定该日人口和口粮，无新增到货。三种分母采用实际收成、零收成及同日在线成熟温室无尘收成。',
                             '三组只替换分母中的日产粮量，不改已结算的库存。没有生成后续日历、耗尽日期或供给承诺。',
                             '净耗为零或负时不定义有限整日数。直接用电为在线温室热控等加已装温室待机，不含采水、施工或其他间接电耗。'],
                shipments=samples,extrema={k:compare_extrema(samples,k) for k in CASES},
                highestObservedDust=storm,terminal=terminal,greenhouses=list(farms.values()),
                totals=dict(deliveriesKg=external,harvestKg=running_harvest,consumedKg=running_use,
                            closingKg=stock,directKWh=direct,exactHarvestKg=str(running_harvest),
                            directKWhPerKg=direct/running_harvest if running_harvest else None),
                checks=dict(csvFields=checks,maxAbsError=maximum,selfTest=self_test(),
                            observedAndClearCoincide=all(x['observed']==x['clearSky'] for x in samples)))


def markdown(report):
    def fmt(x,places=3):
        if x is None:
            return '—'
        return f'{float(x):,.{places}f}' if places else f'{float(x):,.0f}'
    def whole(row):
        return ' / '.join(str(row[k]['wholeSols']) if row[k]['wholeSols'] is not None else '—' for k in CASES)
    n=report['throughSol']
    out=[f'# 干粮库存能折合几个整日？｜Sol 1–{n}','',
         '**这是日末干粮库存按当日净消耗量的静态折算。** 当日到货、消费和收成均已结账。固定人数、口粮与相应收成，后续到货按零计。没有生成未来轨迹或耗尽日期。','',
         '每人每 sol 计 0.62 × 88775.244 / 86400 kg 干食。整日数取 ⌊期末库存 /（毛需求 − 指定收成）⌋。三列均沿用同一份已结账库存。“无尘”只去掉该日遮光，保留当日在线且成熟的温室。“再多 1 日需补”按实际收成口径计算。','',
         '| 批次 · Sol | 人数 | 到货 kg | 期末 kg | 实际净耗 kg/sol | 当日收成（整日） | 零收成（整日） | 无尘（整日） | 再多 1 日需补 kg |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for x in report['shipments']:
        case=x['observed']
        counts=whole(x).replace(' / ',' | ')
        out.append(f"| {x['eventId']} · {x['sol']} | {x['population']} | {fmt(x['deliveryKg'],0)} | {fmt(x['closingKg'])} | {fmt(case['netKgPerSol'])} | {counts} | {fmt(case['additionalKgForOneMoreWholeSol'],6)} |")
    if not report['shipments']:
        out.extend(['','本段尚无接驳干粮到货。'])
    elif report['checks']['observedAndClearCoincide']:
        out.extend(['','本段所有补给日的实际收成与无尘收成相同。'])
    extreme=report['extrema']['observed']
    if extreme:
        ids='、'.join(extreme['lowestEvents'])
        out.extend(['',f"按当日收成，折合整日数最少的批次为 {ids}，共 {extreme['lowestWholeSols']} 个整日。这只能比较各自的库存与消耗，无法判定哪一批最晚必须送达。"])
    if report['highestObservedDust']:
        x=report['highestObservedDust']
        out.extend(['',f"**已发生的尘扰对照**　第 {x['sol']} 日遮光系数 {fmt(x['dust'])}，期末 {fmt(x['closingKg'])} kg。依次按实际、零收成、无尘折合 {whole(x)} 个整日。"])
    last=report['terminal']
    out.extend(['',f"**第 {n} 日截面**　{last['population']} 人，成熟温室 {last['matureGreenhouses']} 座，库存 {fmt(last['closingKg'])} kg，毛需 {fmt(last['demandKgPerSol'])} kg/sol，实际收成 {fmt(last['observed']['harvestKgPerSol'])} kg/sol。三种口径依次折合 {whole(last)} 个整日。",'',
                '## 各座温室的历史产出与直接用电','',
                '计入在线时的补光、热控与循环 120 kWh/sol，以及投运后每座 6 kWh/sol 待机。成熟前的耗电已计入，采水、施工等间接耗电另计。新投运温室的试种用电占比较高，不宜据此评判设备优劣。','',
                '| 温室 | 投运日 | 首收日 | 已收获天数 | 累计干粮 kg | 运行 kWh | 待机 kWh | 直接合计 kWh | kWh/kg |',
                '|---|---:|---:|---:|---:|---:|---:|---:|---:|'])
    for g in report['greenhouses']:
        out.append(f"| {g['id']} | {g['commissionedSol']} | {g['firstHarvestSol'] or '未首收'} | {g['harvestSols']} | {fmt(g['foodKg'])} | {fmt(g['operatingKWh'],0)} | {fmt(g['standbyKWh'],0)} | {fmt(g['directKWh'],0)} | {fmt(g['directKWhPerKg'],2)} |")
    sums=report['totals']
    out.extend(['',f"合计自产 {fmt(sums['harvestKg'])} kg，直接用电 {fmt(sums['directKWh'],0)} kWh。总电量除以总收成得 {fmt(sums['directKWhPerKg'],2)} kWh/kg。",'',
                '净耗为零或负数时，整日数没有有限值。库存为零且净耗为正时记 0。未收获时不计算单位产粮用电。以上未定义值均以“—”表示。显示值四舍五入，库存除法与整日判定用精确分数。','',
                '依据项目 SPEC 的干粮、模块待机与温室负载公式，资料口径见 SOURCES 的 S17、S19。35 日成熟和产量、能耗属于工程设定。[查看逐项读数与核对结果](coverage.json)。'])
    return '\n'.join(out)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=ROOT/'data',help='Directory containing four sealed CSV files')
    ap.add_argument('--through',type=int,help='Optional exact length guard')
    ap.add_argument('--out',type=Path,help='Write coverage.json and coverage.md here, otherwise print JSON')
    ap.add_argument('--self-test',action='store_true')
    args=ap.parse_args()
    if args.self_test:
        print(json.dumps(self_test(),ensure_ascii=False))
        return
    files={k:ROOT/k for k in ('SPEC.md','SOURCES.md')}
    files.update({'data/'+k+'.csv':args.data/(k+'.csv') for k in INPUTS})
    raw={k:p.read_bytes() for k,p in files.items()}
    report=analyse(raw,args.through)
    payload=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False,default=serialized)+'\n'
    if not args.out:
        print(payload,end='')
        return
    out=args.out.resolve()
    require(all(base.resolve() not in [out,*out.parents] for base in (args.data,ROOT/'data',ROOT/'engine',ROOT/'ui')),
            'Choose a separate analysis output directory')
    out.mkdir(parents=True,exist_ok=True)
    require(all(files[k].read_bytes()==v for k,v in raw.items()),'Sealed input changed')
    for name,value in [('coverage.json',payload),('coverage.md',markdown(report))]:
        dest=out/name
        require(not dest.is_symlink(),'Unexpected symlink')
        dest.write_text(value,encoding='utf-8')
        require(dest.read_text(encoding='utf-8')==value,'Output readback failed')
    print(report['throughSol'],len(report['shipments']),len(report['greenhouses']),
          report['checks']['csvFields'],float(report['checks']['maxAbsError']))


if __name__=='__main__':
    main()
