#!/usr/bin/env python3
"""对现有日账逐日去除尘暴项。固定原日开账值，不把对照结果滚入下一日。

在工程根目录运行 python3 -B analysis/weather.py。可用 --through 核对封存长度，
--output 指向 data/ 以外的 JSON 文件。不调用天气生成器或任务模拟器。
"""
import argparse
import hashlib
import json
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT/'SPEC.md'
SOURCE = ROOT/'data/state.json'
SPEC_HASH = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
EPS = Q('0.00001')
RATIONS = Q('.62')*Q('88775.244')/86400


def need(ok, why):
    if not ok:
        raise ValueError(why)


def same(a, b, why):
    need(abs(a-b) <= EPS, f'{why} ({float(a)} vs {float(b)})')


def check_day(day):
    """Verify operative quantities, especially whether actual demand was served."""
    n, t = day['population'], day['sol']
    power = day['ledger']['energy']
    food = day['ledger']['food']
    loads = day['powerLoads']
    installed = day['active']
    offline = set(day['offline'])
    online = [name for name in installed if name not in offline]
    p = sum(m.startswith('P') for m in online)
    g = sum(m.startswith('G') for m in online)
    o = day['ledger']['oxygen']['produced']
    w = day['ledger']['water']['produced']
    need(offline <= set(installed) and 0 <= day['mature'] <= g, f'Sol {t} bad equipment')
    need(day['feasible'] and all(leg['shortfall'] == 0 for leg in day['ledger'].values()),
         f'Sol {t} has unmet demand. Fixed-output weather attribution is unsupported.')
    need(power['delivered'] == power['recycled'] == power['loss'] == 0 and
         food['loss'] == food['spill'] == food['recycled'] == 0 and food['cap'] is None,
         f'Sol {t} unexpected transfers, storage limit or losses')
    need(0 <= power['open'] <= power['cap'] and 0 <= power['close'] <= power['cap']+EPS and
         power['spill'] >= 0 and 0 <= day['dust'] <= 1, f'Sol {t} invalid energy/dust')
    same(power['cap'], 1200*(1+sum(m.startswith('P') for m in installed)), 'Battery cap')
    same(day['basePower'], p*40*Q('88775.244')/3600*Q('.86'), 'Base production')
    same(loads['standby'], 6*len(installed), 'Standby')
    same(loads['greenhouse'], 120*g, 'Greenhouse')
    same(loads['water'], Q('2.2')*w, 'Mining')
    same(loads['oxygen'], 12*o, 'Oxygen')
    same(power['used'], power['demand'], 'No electricity shedding')
    same(sum(loads.values()), power['demand'], 'Load components')
    same(power['produced'], day['solar']+day['basePower'], 'Generation components')
    same(food['used'], n*RATIONS, 'Served food')
    same(food['close'], food['open']+food['delivered']+food['produced']-food['used'], 'Food balance')
    return p


def fixed(day, dust):
    """Change only one day's PV, resident heating and mature-crop yield."""
    t = day['sol']
    p = check_day(day)
    n = day['population']
    power = day['ledger']['energy']
    food = day['ledger']['food']
    pv = 200*Q('.22')*Q('2.6')*p
    crop = 2*day['mature']*RATIONS
    solar_gap = pv*dust
    heating_gap = 13*dust*n
    yield_gap = crop*Q('.45')*dust
    same(day['dust'], dust, f'Sol {t} dust')
    same(day['solar'], pv-solar_gap, f'Sol {t} PV')
    same(day['powerLoads']['residents'], n*33+heating_gap, f'Sol {t} heating')
    same(food['produced'], crop-yield_gap, f'Sol {t} crop')
    other_loads = sum(q for name, q in day['powerLoads'].items() if name != 'residents')

    def balance(remove_solar, remove_heating):
        gen = day['basePower']+pv-(0 if remove_solar else solar_gap)
        load = other_loads+33*n+(0 if remove_heating else heating_gap)
        remaining = power['open']+gen-load
        need(remaining >= 0, f'Sol {t} insufficient electricity. Static estimate invalid.')
        return dict(generatedKWh=gen, demandKWh=load, spillKWh=max(0, remaining-power['cap']),
                    batteryCloseKWh=min(power['cap'], remaining))

    actual = balance(False, False)
    solar_only = balance(True, False)
    heat_only = balance(False, True)
    clear = balance(True, True)
    for field, term in [('generatedKWh','produced'), ('demandKWh','demand'),
                        ('spillKWh','spill'), ('batteryCloseKWh','close')]:
        same(actual[field], power[term], f'Sol {t} observed {field}')
    actual.update(solarKWh=pv-solar_gap, residentLoadKWh=33*n+heating_gap, harvestKg=crop-yield_gap)
    clear.update(solarKWh=pv, residentLoadKWh=33*n, harvestKg=crop)
    spill_gap = clear['spillKWh']-actual['spillKWh']
    store_gap = clear['batteryCloseKWh']-actual['batteryCloseKWh']
    margin = solar_gap+heating_gap
    need(spill_gap >= 0 and store_gap >= 0, f'Sol {t} counterfactual sign')
    same(spill_gap+store_gap, margin, f'Sol {t} energy difference')
    full = actual['batteryCloseKWh'] == power['cap']
    if full:
        need(store_gap == 0 and margin == spill_gap, f'Sol {t} saturation identity failed')
    # When there is free battery capacity, the isolated spill effects can
    # interact. Only the combined balance identifies the total spill change.
    pv_spill = solar_only['spillKWh']-actual['spillKWh']
    heat_spill = heat_only['spillKWh']-actual['spillKWh']
    changes = dict(solarReductionKWh=solar_gap, addedThermalDemandKWh=heating_gap,
                   harvestReductionKg=yield_gap, netEnergyMarginReductionKWh=margin,
                   unusedElectricityReductionKWh=spill_gap, sameDayBatteryReductionKWh=store_gap,
                   pvOnlySpillGainKWh=pv_spill, heatingOnlySpillGainKWh=heat_spill,
                   spillInteractionKWh=spill_gap-pv_spill-heat_spill)
    return dict(sol=t, dust=dust, population=n, onlinePowerStations=p, mature=day['mature'],
                batteryOpenKWh=power['open'], capacityKWh=power['cap'], basePowerKWh=day['basePower'],
                fullAfterActualDay=full, observed=actual, withoutDust=clear, effects=changes)


def controls(day):
    power = day['ledger']['energy']
    ctl = {k: day[k] for k in ('population','active','offline','moduleCount','mature','basePower')}
    ctl.update(batteryOpenKWh=power['open'], capacityKWh=power['cap'],
               extractedWaterKg=day['ledger']['water']['produced'],
               oxygenProducedKg=day['ledger']['oxygen']['produced'])
    ctl.update({k+'KWh': v for k, v in day['powerLoads'].items() if k != 'residents'})
    return ctl


def compare(peak, peak_record, reference):
    """Check an actual clear comparison, refusing to equate different loads."""
    ctl, other = controls(peak), controls(reference)
    differences = [k for k in ctl if (ctl[k] != other[k] if isinstance(ctl[k], list)
                   else abs(ctl[k]-other[k]) > EPS)]
    example = fixed(reference, 0)
    residual = {k: example['observed'][k]-v for k,v in peak_record['withoutDust'].items()}
    if not differences:
        for k, value in residual.items():
            same(value, 0, f'Matched clear day {k}')
    return dict(sol=reference['sol'], matched=not differences, differingFactors=differences,
                measuredClear=example['observed'], clearMinusEstimated=residual,
                peakMinusReferenceDemandKWh=peak_record['observed']['demandKWh']-example['observed']['demandKWh'])


def aggregate(records):
    if not records:
        return dict(dayCount=0)
    result = dict(dayCount=len(records), allPowerServed=True,
                  allEndedAtBatteryCapacity=all(row['fullAfterActualDay'] for row in records))
    for group in ('observed','withoutDust','effects'):
        result[group] = {k:sum(row[group][k] for row in records)
                         for k in records[0][group] if k != 'batteryCloseKWh'}
    change = result['effects']
    same(result['withoutDust']['spillKWh']-result['observed']['spillKWh'],
         change['unusedElectricityReductionKWh'], 'Aggregate spill')
    if result['allEndedAtBatteryCapacity']:
        need(change['unusedElectricityReductionKWh'] == change['netEnergyMarginReductionKWh'] and
             change['spillInteractionKWh'] == change['sameDayBatteryReductionKWh'] == 0,
             'Full-capacity equivalence failed')
    return result


def analyse(state):
    days = state['days']
    n = len(days)
    need(1 <= n <= 1000 and state['recovery'] == Q('.93') and state['seed'] == 240919,
         'Baseline required')
    need(all(d['sol'] == i for i,d in enumerate(days,1)), 'Discontinuous daily index')
    storms = [e for e in state['events'] if e['kind']=='storm']
    records, events, visited = [], [], set()
    for e in storms:
        start, peak, end = e['start'],e['peak'],e['end']
        need(1 <= start <= n and start <= peak <= end and 0 < e['peakDust'] <= 1, 'Bad dust event')
        rows = []
        for sol in range(start, min(end,n)+1):
            d = days[sol-1]
            need(sol not in visited and e['id'] in d['eventIds'], 'Overlapping or missing dust record')
            visited.add(sol)
            dust = e['peakDust']*min(Q(sol-start+1,peak-start+1), Q(end-sol+1,end-peak+1))
            rows.append(fixed(d,dust))
        event = dict(id=e['id'], start=start, through=rows[-1]['sol'], completed=end <= n,
                     totals=aggregate(rows), daily=rows)
        if peak <= n:
            actual, top = days[peak-1], rows[peak-start]
            event.update(peakSol=peak, peakControlledInputs=controls(actual))
            if start > 1 and days[start-2]['dust'] == 0:
                event['priorClear'] = compare(actual, top, days[start-2])
            if end < n and days[end]['dust'] == 0:
                event['nextClear'] = compare(actual, top, days[end])
        if e['id'] == 'E07' and n >= 366:
            need((start,peak,end)==(348,355,365) and event['nextClear']['matched'],
                 'Sol 355 and 366 do not have comparable operating inputs')
            need(event['totals']['allEndedAtBatteryCapacity'], 'E07 needs a headroom-aware interpretation')
            need(not event['priorClear']['matched'], 'Expected different mining loads on Sol 347')
        events.append(event)
        records.extend(rows)
    need(visited == {d['sol'] for d in days if d['dust'] != 0}, 'Unexplained dust day')
    return dict(throughSol=n, scope='逐日静态对照，不将对照日末库存滚入下一日。',
                method=[
                    '固定各日原始期初储电、仓容、人员与设备、成熟温室、采水和制氧实产。仅将同日尘暴遮光强度设为零。',
                    '光伏少发 = 在线 P × 114.4 × d，居民热控增耗 = 13 × 人数 × d，少收干粮 = 晴天同日收成 × 0.45 × d。',
                    '变化量取正值表达尘暴造成的少发、增耗、减产或未消纳电减少。未消纳电取日账 spill，按发电、负载与容量重算。',
                    '光伏和热控分别单独移除，再联合移除。未消纳电减少加同日期末储电减少，等于光伏少发加热控增耗。',
                    '日期间不累计库存水平。累计储电差仅汇总逐日静态差异，不能解读为期末库存差。'],
                limitations=[
                    '要求各环足额供给、在线设备基荷足额发电，且无额外电力转入或储能损耗。满电时净电量差才可全部归于未消纳电。',
                    '晴天匹配仅核收成、发电和负载的计量条件。粮仓期初、季节角和环境温度不参与这些同日算式。',
                    '没有估计夜间供电、积尘残留、风损、作物生长滞后、调度反应或节余电力可转化的额外产量。',
                    '数值是冻结情景内的条件差额，不能证明真实气象影响或任务安全。'],
                combined=aggregate(records), events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', type=int, help='Expected sealed length, no truncation')
    parser.add_argument('--output', type=Path, help='JSON file outside data/, default stdout')
    args = parser.parse_args()
    spec, data = SPEC.read_bytes(), SOURCE.read_bytes()
    need(hashlib.sha256(spec).hexdigest() == SPEC_HASH, 'Unreviewed SPEC')
    state = json.loads(data, parse_float=Q)
    if args.through is not None:
        need(len(state['days']) == args.through, 'Wrong sealed length')
    result = analyse(state)
    result['sourceSha256'] = {'SPEC.md':SPEC_HASH, 'data/state.json':hashlib.sha256(data).hexdigest()}
    payload = json.dumps(result, default=float, ensure_ascii=False, allow_nan=False, indent=2)+'\n'
    need(SPEC.read_bytes() == spec and SOURCE.read_bytes() == data, 'Source changed while checking')
    if args.output is None:
        print(payload,end='')
        return
    out = args.output.resolve()
    need(out.suffix.lower()=='.json' and SOURCE.parent not in out.parents, 'Output must be JSON outside data/')
    need(not args.output.is_symlink() and (not out.exists() or out.stat().st_nlink == 1), 'Unsafe output')
    out.write_bytes(payload.encode())
    need(out.read_bytes() == payload.encode(), 'Readback failed')


if __name__ == '__main__':
    main()
