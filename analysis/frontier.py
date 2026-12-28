#!/usr/bin/env python3
"""逐前缀求水回收率门槛，核查不同精度下的供给与电力。

在工程根目录运行 python3 -B analysis/frontier.py --out reports 生成 CSV 与 JSON。
省略 --out 则打印 JSON。--through 只核对封存长度，不允许截断或外推。
"""
import argparse
import csv
import io
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path

sys.dont_write_bytecode = True
if __package__:
    from . import intervals as iv
else:
    import intervals as iv

ROOT = Path(__file__).resolve().parent.parent
INPUTS = ('SPEC.md', 'data/state.json', 'data/ledger.csv', 'data/crew.csv',
          'data/modules.csv', 'data/events.csv')
STEP = Q(1, 100000)   # 0.001 percentage points
NAMES = ('base93', 'comparison90', 'critical', 'below', 'above', 'gridBelow', 'gridAtOrAbove')
check = iv.check


def rates(bound):
    """Keep the symmetric perturbation separate from the two UI grid points."""
    ceil = STEP * math.ceil(bound / STEP)
    return dict(base93=iv.BASE, comparison90=iv.ALT, critical=bound,
                below=(bound-STEP if bound >= STEP else None), above=bound+STEP,
                gridBelow=(ceil-STEP if ceil else None), gridAtOrAbove=ceil)


def fixed_terms(days):
    """Integer common scale for energy, including rational storm envelopes."""
    balances = []
    scale = 10
    for d in days:
        env, cal = d['env'], d['calendar']
        other = ((33+13*env['dust'])*cal['population']+6*cal['moduleCount']
                 +120*d['greenhouse']+12*d['oxygen']['produced'])
        balances.append(env['basePower']+env['solar']-other)
        scale = math.lcm(scale, balances[-1].denominator)
    terms = []
    for d, balance in zip(days, balances):
        check((2*d['crop']).denominator == 1 and (scale*balance).denominator == 1, 'Inexact integer input')
        terms.append((2*d['rDemand'], int(2*d['crop']), 2*d['env']['waterCapacity'],
                      2*d['iceCap'], int(balance*scale), d['eCap']))
    return terms, scale


def replay(rate, wanted, terms, scale, days):
    """One exact trajectory per distinct fixed rate, ending at its last request.

    Water uses 1/(2q) kg units. Energy uses 1/(scale*q) kWh units. If water
    is scarce, unmet resident gross use is divided by (q-p) instead of q.
    """
    p, q = rate.numerator, rate.denominator
    check(0 <= p < q, 'Recovery outside supported domain')
    loss = q-p
    W, E = 2*q, scale*q
    water, battery = 450*W, 1200*E
    crop_gap = residential_net_gap = power_gap = 0
    first_water = first_power = None
    min_water = min_power = min_balance = None
    min_water_day = min_power_day = min_balance_day = None
    made_total = needed_total = 0
    output = {}
    for i in range(max(wanted)):
        t = i+1
        resident2, crop2, ice2, cap2, balance_scaled, ecap = terms[i]
        need = resident2*loss+crop2*q
        mine = min(ice2*q, cap2*q-water+need)
        available = water+mine
        deficit = need-available
        missing_crop = missing_resident = 0
        if deficit > 0:
            missing_crop = max(0, crop2*q-available)
            missing_resident = deficit-missing_crop
            crop_gap += missing_crop
            residential_net_gap += missing_resident
            water = 0  # All available primary water was allocated; both shortfalls are explicit.
            if first_water is None:
                first_water = t
        else:
            water = available-need
        made_total += mine
        needed_total += need
        check(0 <= water <= cap2*q and mine >= 0 and 0 <= missing_resident <= resident2*loss,
              'Water allocation outside bounds')
        # 2.2 kWh/kg times 1/(2q) kg per integer water unit.
        balance = balance_scaled*q-11*(scale//10)*mine
        remaining = battery+balance
        if remaining < 0:
            power_gap -= remaining
            battery = 0
            if first_power is None:
                first_power = t
        else:
            battery = min(remaining, ecap*E)
        if min_water is None or water < min_water:
            min_water, min_water_day = water, t
        if min_power is None or battery < min_power:
            min_power, min_power_day = battery, t
        if min_balance is None or balance < min_balance:
            min_balance, min_balance_day = balance, t
        if t not in wanted:
            continue
        check(450*W+made_total-needed_total+crop_gap+residential_net_gap == water,
              f'Sol {t} primary water does not close')
        gross = Q(residential_net_gap, 2*loss)+Q(crop_gap, W)
        primary = Q(residential_net_gap+crop_gap, W)
        check(primary == (1-rate)*(gross-Q(crop_gap, W))+Q(crop_gap, W), 'Gross/net mismatch')
        d = days[i]
        output[t] = dict(rateFraction=str(rate), percent=100*rate,
                         fullySupplied=first_water is None and first_power is None,
                         firstWaterShortSol=first_water, firstPowerShortSol=first_power,
                         oxygenKg=d['oxygen']['close'], waterKg=Q(water,W), foodKg=d['food']['close'],
                         batteryKWh=Q(battery,E),
                         oxygenMarginKg=d['env']['oxygenCapacity']-d['oxygen']['demand'],
                         waterMarginKg=Q(ice2*q-need,W), foodMarginKg=d['harvest']-d['food']['demand'],
                         energyMarginKWh=Q(balance,E), minEnergyMarginKWh=Q(min_balance,E),
                         minEnergyMarginSol=min_balance_day, minBatteryKWh=Q(min_power,E),
                         minBatterySol=min_power_day, minWaterKg=Q(min_water,W), minWaterSol=min_water_day,
                         grossGapKg=gross, netGapKg=primary, greenhouseGapKg=Q(crop_gap,W),
                         powerGapKWh=Q(power_gap,E), todayGrossGapKg=Q(missing_resident,2*loss)+Q(missing_crop,W),
                         todayNetGapKg=Q(missing_resident+missing_crop,W), todayPowerGapKWh=Q(max(0,-remaining),E))
    return output


def window_data(days, daily):
    # Daily binding windows from intervals.py, with all inputs exposed to the UI.
    cumulative = [(0,0,0)]
    for x in days:
        r, g, a = cumulative[-1]
        cumulative.append((r+x['rDemand'], g+x['crop'], a+x['env']['waterCapacity']))
    for d in daily:
        start, stop = d['bindingStart'], d['bindingEnd']
        opening = days[start-2]['iceCap'] if start > 1 else 450
        R, G, A = (b-a for a,b in zip(cumulative[start-1], cumulative[stop]))
        raw = 1-(opening+A-G)/R
        critical = Q(d['criticalFraction'])
        check(critical == max(Q(0), raw), 'Inconsistent binding window')
        d.update(bindingOpeningLimitKg=opening, bindingAvailableMiningKg=A,
                 bindingGreenhouseKg=G, bindingResidentGrossKg=R,
                 bindingRawFraction=str(raw), nonnegativeRateFloorActive=raw < 0,
                 bindingSlackKg=opening+A-G-(1-critical)*R)


def audit_fixed(label, rate, days, files, states, tables):
    """Different arithmetic path for all 93% and 90% daily balances."""
    reference = [{} for _ in days]
    report = iv.trial(label, rate, days, reference, states.get(label), files, set(), [])
    for t, row in enumerate(reference, 1):
        actual = tables[rate][t]
        for key, source in [('waterKg','waterKg'), ('batteryKWh','batteryKWh'), ('todayNetGapKg','primaryGapKg'),
                            ('todayGrossGapKg','grossGapKg'), ('todayPowerGapKWh','powerGapKWh')]:
            check(actual[key] == row[label+'_'+source], f'{label} Sol {t} {key} cross-check')
    final = tables[rate][len(days)]
    check(final['grossGapKg']==report['totalGrossShortfallKg'] and
          final['netGapKg']==report['totalNetMakeupShortfallKg'] and
          final['powerGapKWh']==report['electricityShortfallKWh'], 'Fixed scenario totals')
    return report


def audit_terminal(days, files, tables, last):
    """Re-evaluate the terminal probes using Fraction, including the 3-decimal grid."""
    probes = rates(Q(last['criticalFraction']))
    count = 0
    for rate in set(probes.values())-{None,iv.BASE,iv.ALT}:
        other = iv.trial('probe', rate, days, [{} for _ in days], None, files, set(), [])
        actual = tables[rate][len(days)]
        for key, ref in [('fullySupplied','fullySupplied'),('firstWaterShortSol','firstShortfallSol'),
                         ('firstPowerShortSol','firstPowerShortfallSol'),('minWaterKg','minimumWaterKg'),
                         ('minWaterSol','minimumWaterSol'),('minBatteryKWh','minimumBatteryKWh'),
                         ('minBatterySol','minimumBatterySol'),('batteryKWh','closingBatteryKWh'),
                         ('powerGapKWh','electricityShortfallKWh'),('grossGapKg','totalGrossShortfallKg'),
                         ('netGapKg','totalNetMakeupShortfallKg')]:
            check(actual[key] == other[ref], f'Terminal probe {rate} {key}')
        check(actual['waterKg'] == other['snapshot']['closingKg'], 'Terminal water discrepancy')
        count += 1
    return count


def analyse(src, through):
    check(1 <= through <= 1000, 'Expected a sealed 1..1000 record')
    files, states = iv.load_inputs(src, through)
    days = [iv.conditions(files, t) for t in range(1, through+1)]
    daily = [dict(sol=x['sol'], population=x['calendar']['population'], modules=x['calendar']['moduleCount'])
             for x in days]
    iv.independent_flows(days, [{} for _ in days])
    last, bound = iv.intervals(days, daily)
    window_data(days,daily)
    check(last == Q(daily[-1]['criticalFraction']), 'Terminal bound mismatch')
    terms, scale = fixed_terms(days)
    requests = defaultdict(set)
    for row in daily:
        for r in rates(Q(row['criticalFraction'])).values():
            if r is not None:
                requests[r].add(row['sol'])
    tables = {r:replay(r, wanted, terms, scale, days) for r,wanted in requests.items()}
    baseline = audit_fixed('base93',iv.BASE,days,files,states,tables)
    audit_fixed('comparison90',iv.ALT,days,files,states,tables)
    terminal_checks = audit_terminal(days,files,tables,daily[-1])
    for row in daily:
        t = row['sol']
        bound_rate = Q(row['criticalFraction'])
        for label, rate in rates(bound_rate).items():
            record = None if rate is None else tables[rate][t]
            if record is not None:
                check((record['firstWaterShortSol'] is None)==(rate >= bound_rate), f'Sol {t} {label} water')
                if label=='critical' and bound_rate>0:
                    check(record['minWaterKg']==0, f'Sol {t} bound not attained')
            row[label] = record
        row['provedForAllResources'] = row['critical']['fullySupplied']
        row['gridCeilingFeasible'] = row['gridAtOrAbove']['fullySupplied']
        check(row['base93']['fullySupplied'], f'Sol {t} baseline discrepancy')
    summary = dict(throughSol=through, intervalsChecked=bound['numberOfIntervals'],
                   distinctRateTrajectories=len(tables), integerDaySteps=sum(max(r) for r in requests.values()),
                   dailyChecksAgainstRationalModel=2*through,
                   terminalProbesAgainstRationalModel=terminal_checks,
                   allResourceBoundsProved=sum(row['provedForAllResources'] for row in daily),
                   baselineJsonAndCsvRows=baseline['dailyRecordsCompared'],
                   first90ShortfallSol=next((row['sol'] for row in daily if not row['comparison90']['fullySupplied']),None))
    return summary, daily


def present(row):
    """Preserve all rationals not exactly expressible in the written decimal."""
    fractions = {}
    def number(path, value):
        if not isinstance(value,Q):
            return value
        if value.denominator == 1:
            return value.numerator
        numeric = float(value)
        if Q(str(numeric)) != value:
            fractions[path] = str(value)
        return numeric
    shown = {}
    for key,value in row.items():
        if isinstance(value,dict):
            shown[key] = {k:number(key+'.'+k,v) for k,v in value.items()}
        else:
            shown[key] = number(key,value)
    shown['exact'] = fractions
    return shown


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',',':'))


def encode(src, summary, daily):
    rows = [present(row) for row in daily]
    table = io.StringIO(newline='')
    top = [k for k in rows[0] if k not in NAMES and k != 'exact']
    terms = list(rows[0]['base93'])
    fields = top+[label+'.'+k for label in NAMES for k in terms]+['exact']
    writer = csv.DictWriter(table, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    for row in rows:
        flat = {k:row[k] for k in top}
        for label in NAMES:
            if row[label] is not None:
                flat.update({label+'.'+k:v for k,v in row[label].items()})
        flat['exact'] = compact(row['exact'])
        writer.writerow({k:(str(v).lower() if isinstance(v,bool) else v) for k,v in flat.items()})
    csv_bytes = table.getvalue().encode('utf-8')
    check(len(iv.rows(csv_bytes)) == len(rows), 'Daily CSV size')
    report = dict(schema='sol-frontier-1', throughSol=summary['throughSol'], summary=summary,
                  inputSha256={k:iv.digest(v) for k,v in src.items()},
                  codeSha256={f.name:iv.digest(f.read_bytes()) for f in (Path(__file__),Path(iv.__file__))},
                  csvSha256=iv.digest(csv_bytes), stepFraction=str(STEP), stepPercentagePoints=0.001,
                  definitions={
                    'scope':'每行用 Sol 1 到该日的输入，在整个前缀保持本行各栏的固定回收率。只改变居民回收率。',
                    'waterBound':'R=20×居民数，G=1.5×在线温室数，A=32×在线矿数，C=800+400×已装矿数，C[0]=450。每段 [s,t] 必须满足 (1−r)ΣR ≤ C[s−1]+ΣA−ΣG。最大下界与 0 取大者。',
                    'binding':'bindingStart、bindingEnd 为首个最紧连续区间，bindingWindows 为并列数。若非负下限起作用，原水量约束仍有余量。开段前仓容只作解析上界。',
                    'scenarios':'base93 与 comparison90 分别固定 93%、90%。critical 取精确分数。below、above 取门槛下、上各 0.001 个百分点。gridBelow 严格低于门槛且最接近，gridAtOrAbove 为不低于门槛的首个三位小数档。低于合法域则整组留空。',
                    'supply':'fullySupplied 要求前缀内每天氧、水、粮、电均足额。provedForAllResources 为真时水量下界也是四环最低满供率。缺电时其余产品仅计调度计划。基准氧、粮不随 r 改变，有欠供时程序拒算。',
                    'grossGapKg':'累计毛缺口 = 居民未获供的循环毛需 + 温室未补足净水。温室先供。回收量按居民实供计。',
                    'netGapKg':'累计净补缺口 = (1−r) × 居民毛缺口 + 温室未补足净水。水库存减少量与欠供分别计算。',
                    'stocks':'oxygenKg、waterKg、foodKg、batteryKWh 分别为日末氧、水、粮、电。前 3 项按 kg 计，电按 kWh 计。满供恰好用尽仓储仍属满供。',
                    'margins':'当日氧、水取可生产上限减需求，水按净补需求。粮为自产减消耗。energyMarginKWh 为总发电减总需电，未计期初储能，负值可由电池弥补。当前日能量余量以 kWh 计。',
                    'time':'min 字段为前缀最低值及首次出现日。first 为首次欠供日，空表示未见欠供。today 为末日发生量。其余 Gap 为整段累计。',
                    'precision':'判定全部使用分数或整数。rateFraction 与 criticalFraction 为以 1 代表 100% 的精确比值。exact 依点分字段名保留写出十进制不能精确表示的原始分数。精确读取时优先用 exact，其他数值按十进制文本解析。',
                    'limits':'仅适用当前日步长、同日回收、无额外补水、仓容不减和固定产能规则。不验证夜间功率、储备下限、事故联动或实际任务安全。'},
                  rows=rows)
    return csv_bytes, (compact(report)+'\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', type=int, help='Require this exact sealed length')
    parser.add_argument('--out', type=Path, help='Write frontier.json and frontier.csv outside data/')
    args = parser.parse_args()
    src = {k:(ROOT/k).read_bytes() for k in INPUTS}
    n = args.through if args.through is not None else len(iv.rows(src['data/ledger.csv']))
    summary, daily = analyse(src,n)
    table, report = encode(src,summary,daily)
    check(all((ROOT/k).read_bytes()==b for k,b in src.items()), 'Source changed during analysis')
    if args.out is None:
        sys.stdout.buffer.write(report)
        return
    out = args.out.resolve()
    check(out != ROOT/'data' and ROOT/'data' not in out.parents, 'Keep reports outside data/')
    out.mkdir(parents=True, exist_ok=True)
    targets = [(out/'frontier.csv',table),(out/'frontier.json',report)]
    for path,_ in targets:
        check(not path.is_symlink() and (not path.exists() or path.stat().st_nlink==1), 'Unsafe destination')
    for path,payload in targets:
        path.write_bytes(payload)
        check(path.read_bytes()==payload, 'Report readback failed')
        print(iv.digest(payload),path.name)


if __name__=='__main__':
    main()
