#!/usr/bin/env python3
"""在已封存日历内逐批核对干粮减载和延误。只改变一批的干粮，所有人员照常抵达。

运行 python3 -B analysis/cargo.py --out reports 生成 cargo.json 与 cargo.csv。
省略 --out 打印 JSON。--through 只检查输入日数，不截短也不延伸。
"""
import argparse
import csv
import hashlib
import io
import json
import math
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUTS = ('SPEC.md', 'data/state.json', 'data/ledger.csv')
SPEC = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
EPS = Q('0.00001')
RATION = Q('.62')*Q('88775.244')/86400
INITIAL = 650


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def baseline(src, expected):
    """Rebuild demand and rolling harvest from recorded assets, crews and storms."""
    check(sha(src['SPEC.md'])==SPEC, 'Unreviewed SPEC')
    state = json.loads(src['data/state.json'], parse_float=Q)
    csvrows = list(csv.DictReader(io.StringIO(src['data/ledger.csv'].decode('utf-8-sig'))))
    n = len(state['days'])
    check(1 <= n <= 1000 and len(csvrows)==n and (expected is None or n==expected), 'Wrong snapshot length')
    check(state['seed']==240919 and state['recovery']==Q('.93'), 'Baseline input required')
    supplies = [e for e in state['events'] if e['kind']=='supply']
    check(all(1<=e['start']<=n for e in state['events']), 'Event outside prefix')
    check(len(supplies)==len({e['id'] for e in supplies}), 'Duplicate shipment ID')
    check(all(e['start']==e['end'] and e['food']>=0 for e in supplies), 'Bad shipment')
    houses = [m for m in state['modules'] if m['type']=='G']
    scale, largest_error = 1, Q(0)
    food, plan = Q(INITIAL), []
    for t,(day,row) in enumerate(zip(state['days'],csvrows),1):
        check(t==day['sol']==int(row['sol']) and day['feasible'], f'Sol {t} gap or unmet baseline demand')
        check(all(x['shortfall']==0 for x in day['ledger'].values()), f'Sol {t} unsupported upstream shortfall')
        people = sum(c['sol']<=t for c in state['crew'])
        check(people==day['population']==int(row['population'])==
              4+sum(e['people'] for e in supplies if e['start']<=t), f'Sol {t} crew changed')
        live = [e for e in state['events'] if e['start']<=t<=e['end']]
        offline = {m for e in live if e['kind']=='fault' for m in e['targets']}
        mature = sum(m['sol']+35<=t and m['id'] not in offline for m in houses)
        check(mature==day['mature']==int(row['mature']), f'Sol {t} mature crops')
        storms = [e for e in live if e['kind']=='storm']
        check(len(storms)<=1, 'Overlapping dust envelopes')
        dust = Q(0)
        if storms:
            e=storms[0]
            dust=e['peakDust']*min(Q(t-e['start']+1,e['peak']-e['start']+1),
                                   Q(e['end']-t+1,e['end']-e['peak']+1))
        check(abs(day['dust']-dust)<=EPS and abs(Q(row['dust'])-dust)<=EPS, f'Sol {t} dust')
        shipments = sum(e['food'] for e in supplies if e['start']==t)
        demand = people*RATION
        harvest = 2*mature*RATION*(1-Q('.45')*dust)
        after = food + shipments + harvest - demand
        check(after>=0, f'Sol {t} impossible baseline')
        terms = dict(open=food, delivered=shipments, produced=harvest, recycled=0, demand=demand,
                     used=demand, loss=0, spill=0, close=after, shortfall=0)
        actual = day['ledger']['food']
        check(actual['cap'] is None and row['food_cap']=='', 'Bounded food store unsupported')
        for k,value in terms.items():
            error=max(abs(actual[k]-value),abs(Q(row['food_'+k])-value))
            check(error <= (0 if k in ('loss','spill','recycled','delivered','shortfall') else EPS),
                  f'Sol {t} food.{k} mismatch')
            largest_error=max(largest_error,error)
        plan.append((shipments,harvest,demand,after))
        scale=math.lcm(scale,harvest.denominator,demand.denominator)
        food=after
    scaled=[]
    for entry in plan:
        check(all((q*scale).denominator==1 for q in entry), 'Non-integral fixed-point input')
        scaled.append(tuple(int(q*scale) for q in entry))
    return supplies, scaled, scale, largest_error


def play(plan, unit, start, payload, day=None, replacement=0):
    """Serve real demand without borrowing. Unserved quantities remain visible."""
    stock=INITIAL*unit
    missed=0
    first=None
    first_gap=0
    short_days=0
    for t,(delivered,harvest,demand,_) in enumerate(plan,1):
        arrival=delivered-(payload if t==start else 0)+(replacement if t==day else 0)
        check(arrival>=0, 'Negative shipment')
        available=stock+arrival+harvest
        served=min(available,demand)
        stock=available-served
        gap=demand-served
        if gap:
            if first is None:
                first,first_gap=t,gap
            missed+=gap
            short_days+=1
    return dict(first=first, first_gap=first_gap, missed=missed, short_days=short_days, close=stock)


def one_batch(event, plan, unit, sums, stocks):
    n=len(plan)
    s=event['start']
    payload=event['food']*unit
    check(payload>0, 'Cargo sensitivity requires a positive shipment')
    no_cargo=play(plan,unit,s,payload)
    # Every interval [a,b] containing s starts at the *unchanged* S[a-1].
    # The tested cargo is removed from the other-delivery sum. An unlimited
    # store makes all starts a<=s equivalent for a given end b.
    H,D,A=sums
    best=None
    first=None
    windows=0
    for b in range(s,n+1):
        for j in range(s):
            required=(D[b]-D[j])-(H[b]-H[j])-(A[b]-A[j]-payload)-stocks[j]
            if j==0:
                same_end=required
            check(required==same_end, 'Inconsistent interval opening')
            if best is None or required>best:
                best,binding=required,b
            if required>0 and first is None:
                first=b
            windows+=1
    check(windows==s*(n-s+1), 'Incomplete interval scan')
    minimum=max(0,best)
    reducible=payload-minimum
    # A second bound comes from removing the same constant from every
    # baseline closing stock on or after the shipment day.
    floor=min(stocks[s:])
    check(reducible==min(payload,floor) and 0<=minimum<=payload, 'Suffix bound differs')
    check(no_cargo['first']==first and no_cargo['missed']==minimum, 'Omission trajectory differs')
    check(no_cargo['close']==stocks[-1]-payload+minimum, 'Omission conservation')
    check(play(plan,unit,s,payload,s,minimum)['missed']==0, 'Minimum payload fails')
    if minimum>0:
        check(play(plan,unit,s,payload,s,minimum-1)['missed']==1, 'One-tick decrease failed to bind')
    # A cargo received at the start of the first would-be shortage day
    # can still cover that day. Never create an observation after n.
    last=first if first is not None else n
    restored=play(plan,unit,s,payload,last,payload)
    check(restored['missed']==0 and restored['close']==stocks[-1], 'Delay boundary fails')
    if first is not None and first<n:
        later=play(plan,unit,s,payload,first+1,payload)
        check(later['first']==first and later['missed']==no_cargo['first_gap'],
              'One-sol delay did not reveal expected unmet demand')
    mass=lambda x:Q(x,unit)
    return dict(id=event['id'],pad='|'.join(event['targets']),arrivalSol=s,peopleUnchanged=event['people'],
                deliveredKg=event['food'],minimumRequiredKg=mass(minimum),maximumReductionKg=mass(reducible),
                minimumWholeKg=math.ceil(mass(minimum)),maximumWholeKgReduction=math.floor(mass(reducible)),
                requiredShare=Q(minimum,payload),firstShortfallIfOmittedSol=first,
                firstShortfallIfOmittedKg=mass(no_cargo['first_gap']),shortfallDaysIfOmitted=no_cargo['short_days'],
                totalUnservedIfOmittedKg=mass(no_cargo['missed']),closingIfOmittedKg=mass(no_cargo['close']),
                maxDelaySols=first-s if first is not None else None,delayCensored=first is None,
                latestVerifiedArrivalSol=last,verifiedDelaySols=last-s,throughSol=n,
                windowStart=s,windowEnd=binding,intervalsChecked=windows,openingKg=mass(stocks[s-1]),
                demandThroughWindowKg=mass(D[binding]-D[s-1]),harvestThroughWindowKg=mass(H[binding]-H[s-1]),
                otherDeliveriesThroughWindowKg=mass(A[binding]-A[s-1]-payload),
                rawLowerBoundKg=mass(best),minimumBaselineStockFromArrivalKg=mass(floor),
                firstDayAtBaselineMinimum=binding,oneTickBelowTested=minimum>0,
                lateByOneDayTested=first is not None and first<n)


def analyse(src, expected=None):
    supplies, plan, unit, error=baseline(src,expected)
    harvest=[0]
    demand=[0]
    delivered=[0]
    stocks=[INITIAL*unit]
    for a,h,d,stock in plan:
        harvest.append(harvest[-1]+h)
        demand.append(demand[-1]+d)
        delivered.append(delivered[-1]+a)
        stocks.append(stock)
    rows=[one_batch(e,plan,unit,(harvest,demand,delivered),stocks) for e in supplies if e['food']>0]
    timed=[x for x in rows if not x['delayCensored']]
    def limiting(records,field,operation):
        if not records:
            return []
        value=operation(x[field] for x in records)
        return [x['id'] for x in records if x[field]==value]
    totals=dict(throughSol=len(plan),batchCount=len(rows),initialStockKg=INITIAL,
                intervalsChecked=sum(x['intervalsChecked'] for x in rows),
                arithmeticUnitKg=str(Q(1,unit)),maxAbsBaselineErrorKg=float(error),
                shortestObservedDeadline=limiting(timed,'maxDelaySols',min),
                highestRequiredShare=limiting(rows,'requiredShare',max),
                largestRequiredMass=limiting(rows,'minimumRequiredKg',max),
                smallestRemovableMass=limiting(rows,'maximumReductionKg',min),
                censored=[x['id'] for x in rows if x['delayCensored']])
    return totals,rows


def public(row):
    out={}
    exact={}
    for k,v in row.items():
        if isinstance(v,Q):
            exact[k]=str(v)
            v=float(v)
        out[k]=v
    out['exact']=exact
    return out


def compact(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def encode(src, totals, raw):
    rows=[public(item) for item in raw]
    buf=io.StringIO(newline='')
    fields=list(rows[0]) if rows else ['id','arrivalSol','throughSol','exact']
    writer=csv.DictWriter(buf,fieldnames=fields,lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:compact(v) if isinstance(v,(dict,bool)) else v for k,v in row.items()})
    table=buf.getvalue().encode('utf-8')
    report=dict(schema='sol-cargo-1',throughSol=totals['throughSol'],summary=totals,rows=rows,
        inputSha256={k:sha(v) for k,v in src.items()},csvSha256=sha(table),
        definitions=[
            '每行只改变这一批干粮，乘员照常抵达。其余批次、日历、需求、收成和设备不变。首日 650 kg 是固定初存。',
            '库存无固定上限、无损耗。到货和收成均可用于当日需求。结论只适用于给定的干粮收支，不计算飞行、燃料、运输窗口及库存安全线。',
            '对到货日 s、原量 L，在每个 a≤s≤b 的区间求累计需求减收成、其他到货和 a 日开仓量。最大值与 0 取大者为最低必需量。',
            '最大单批减载量为 L 与从 s 起全部日末库存最小值的较小者。不能把各批减载额相加。',
            '另按去掉该批的收支逐日对账，实供取需求和可用量中较小者。记录首次不足和累计未满足量，之后的到货不能追补先前的缺口。',
            '若不送时首次欠供日为 k，整批最晚可在 k 日需求前入账，最大延误为 k−s。无欠供时 maxDelaySols 为空，verifiedDelaySols 仅为已验证下限。',
            'windowStart 和 windowEnd 选从到货日开始、最早达到最大原始下界的区间，含首尾。负下界表示即便不送仍有余粮。',
            '质量单位 kg。minimumWholeKg 对必需量向上取整。requiredShare 为 0 至 1 的比例。exact 保留原始分数，计算与边界检查均使用整数或分数。'])
    return table,(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode('utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--through',type=int,help='Exact saved day count, never a projection')
    p.add_argument('--out',type=Path,help='Write cargo.json and cargo.csv outside data/')
    args=p.parse_args()
    src={k:(ROOT/k).read_bytes() for k in INPUTS}
    summary,rows=analyse(src,args.through)
    table,report=encode(src,summary,rows)
    check(all((ROOT/k).read_bytes()==v for k,v in src.items()), 'Input drift')
    if args.out is None:
        sys.stdout.buffer.write(report)
        return
    out=args.out.resolve()
    check(out != ROOT/'data' and ROOT/'data' not in out.parents,'Keep output outside data/')
    out.mkdir(parents=True,exist_ok=True)
    targets=[(out/'cargo.csv',table),(out/'cargo.json',report)]
    for path,_ in targets:
        check(not path.is_symlink() and (not path.exists() or path.stat().st_nlink==1),'Unsafe output')
    for path,raw in targets:
        path.write_bytes(raw)
        check(path.read_bytes()==raw,'Readback failed')
        print(sha(raw),path.name)


if __name__=='__main__':
    main()
