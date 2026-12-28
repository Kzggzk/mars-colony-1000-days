#!/usr/bin/env python3
"""已封存前缀的氧气机群产能与实产归因。仅读取现有日账，不分摊单机产量。

在工程根目录执行 python3 -B analysis/oxygen.py，默认向终端输出 JSON。
可加 --through 核对封存日数，--output 指向 data/ 之外的 JSON 文件。
"""
import argparse
import csv
import hashlib
import io
import json
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ('SPEC.md', 'data/state.json', 'data/ledger.csv')
SPEC = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
EPS = Q('0.00001')
HOURS = Q('88775.244')/3600
CONSUMPTION = Q('.83')*HOURS/24


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def record(day, row, installed, unavailable):
    sol, n = day['sol'], day['population']
    online = [m for m in installed if m not in unavailable]
    observed = day['ledger']['oxygen']
    capacity = day['oxygenCapacity']
    made, used, opening = observed['produced'], observed['used'], observed['open']
    warehouse = 260 + 180*len(installed)
    available = len(online)*HOURS
    restoring = (warehouse-opening)+n*CONSUMPTION
    dispatch = min(available, restoring)
    check(day['feasible'] and day['ledger']['energy']['shortfall'] == 0, f'Sol {sol} lacks power')
    check(installed == [m for m in day['active'] if m.startswith('O')] and
          unavailable == [m for m in day['offline'] if m.startswith('O')] and
          set(unavailable) <= set(installed), f'Sol {sol} oxygen service set')
    check(int(row['sol']) == sol and int(row['population']) == n and
          row['offline'] == '|'.join(day['offline']), f'Sol {sol} calendar differs')
    check(all(observed[k] == 0 for k in ('delivered','recycled','loss','spill','shortfall')),
          f'Sol {sol} unsupported external flow, waste or unmet oxygen demand')
    check(0 <= opening <= warehouse and 0 <= observed['close'] <= warehouse,
          f'Sol {sol} out-of-range stock')
    residuals = {'onlineCapacity':capacity-available, 'warehouse':observed['cap']-warehouse,
                 'demand':observed['demand']-n*CONSUMPTION, 'dispatch':made-dispatch,
                 'served':used-observed['demand'], 'power':day['powerLoads']['oxygen']-12*made,
                 'oxygenMargin':day['margins']['oxygen']-(capacity-observed['demand']),
                 'balance':opening+made-used-observed['close'],
                 'csvPower':Q(row['powerLoads_oxygen'])-day['powerLoads']['oxygen'],
                 'csvCapacity':Q(row['oxygenCapacity'])-capacity}
    for field, value in observed.items():
        residuals['csv_'+field] = Q(row['oxygen_'+field])-value
    for k, residual in residuals.items():
        check(abs(residual) <= EPS, f'Sol {sol} oxygen {k} discrepancy')
    # The inventory and demand here are the observed opening values. The
    # no-fault comparison changes today's capacity only, never actual dispatch.
    all_available = len(installed)*HOURS
    all_online_dispatch = min(all_available, restoring)
    increment = all_online_dispatch-dispatch
    headroom = available-n*CONSUMPTION
    minimum_units = -(-n*CONSUMPTION//HOURS)
    return dict(sol=sol, population=n, installed=installed, offline=unavailable, online=online,
                installedCapacityKgPerSol=all_available, onlineCapacityKgPerSol=capacity,
                unavailableCapacityKgPerSol=all_available-available,
                demandKgPerSol=observed['demand'], servedKgPerSol=used, actualProductionKgPerSol=made,
                dispatchLimitKgPerSol=restoring, headroomAboveDemandKgPerSol=headroom,
                unusedOnlineCapacityKgPerSol=capacity-made,
                openingKg=opening, storageCapacityKg=warehouse, closingKg=observed['close'],
                netStoreChangeKg=observed['close']-opening, actualProductionEnergyKWh=day['powerLoads']['oxygen'],
                fixedOpeningNoFaultDispatchKgPerSol=all_online_dispatch,
                fixedOpeningDispatchReductionKgPerSol=increment,
                minimumWorkingUnitsForSteadyDemand=minimum_units,
                minimumMeanRateKgPerHourPerOnlineUnit=(n*CONSUMPTION/available if available else None),
                dailyReserveUseIfOneMoreUnitOfflineKg=max(0,n*CONSUMPTION-max(0,len(online)-1)*HOURS),
                maxAbsError=max(map(abs,residuals.values())))


def event_summary(event, records, supplies):
    start, end = event['start'], event['end']
    last = min(len(records), end)
    affected = records[start-1:last]
    check(affected, 'Fault outside observed prefix')
    after = next((e['start'] for e in supplies if e['start'] > end), None)
    dates = [start-1, start, last]
    if end < len(records):
        dates.append(end+1)
    if after is not None:
        dates.extend((after-1, after))
    focus = [records[t-1] for t in sorted(set(dates)) if 1 <= t <= len(records)]
    total = lambda k: sum(r[k] for r in affected)
    opening = affected[0]['openingKg']
    zero_margin = opening-total('demandKgPerSol')
    output = dict(id=event['id'], targets=event['targets'], start=start, through=last, observedDays=len(affected),
                  completed=end <= len(records), firstObservedRestoredSol=(end+1 if end < len(records) else None),
                  nextSupplySol=after, selectedSols=focus, duringFault=affected,
                  totals=dict(unavailableCapacityKg=total('unavailableCapacityKgPerSol'),
                              onlineCapacityKg=total('onlineCapacityKgPerSol'),
                              actualProductionKg=total('actualProductionKgPerSol'),
                              servedKg=total('servedKgPerSol'), demandKg=total('demandKgPerSol'),
                              productionEnergyKWh=total('actualProductionEnergyKWh'),
                              fixedOpeningDispatchReductionKg=total('fixedOpeningDispatchReductionKgPerSol'),
                              netStoreChangeKg=total('netStoreChangeKg')),
                  staticStress=dict(minimumDailyCapacityHeadroomKgPerSol=min(
                      d['headroomAboveDemandKgPerSol'] for d in affected),
                      maximumRequiredMeanRateKgPerHourPerOnlineUnit=max(
                      (d['minimumMeanRateKgPerHourPerOnlineUnit'] for d in affected
                       if d['minimumMeanRateKgPerHourPerOnlineUnit'] is not None),default=None),
                      additionalSingleOutageStoreDrawKg=sum(
                      d['dailyReserveUseIfOneMoreUnitOfflineKg'] for d in affected),
                      openingKg=opening, balanceWithoutAnyProductionKg=zero_margin,
                      unmetWithoutAnyProductionKg=max(0,-zero_margin)))
    if end < len(records):
        check(not (set(records[end]['offline']) & set(event['targets'])), 'Equipment still offline after event')
    if event['id'] == 'E09' and len(records) >= 466:
        check([r['sol'] for r in focus] == [445,446,454,455,465,466], 'Wrong inspection window')
        check(all(r['offline']==['O02'] and r['online']==['O01','O03','O04'] and
                  r['closingKg']==r['openingKg']==980 and r['fixedOpeningDispatchReductionKgPerSol']==0
                  for r in affected), 'Unexplained production reduction or stock withdrawal')
        check(all(r['population']==48 for r in focus[:-1]) and focus[-1]['population']==60,
              'Unexplained population change')
    return output


def analyse(src, expected=None):
    check(sha(src['SPEC.md'])==SPEC, 'Unreviewed SPEC')
    js = json.loads(src['data/state.json'],parse_float=Q)
    csv_rows = list(csv.DictReader(io.StringIO(src['data/ledger.csv'].decode('utf-8-sig'))))
    n = len(js['days'])
    check(n == len(csv_rows) and 1 <= n <= 1000 and (expected is None or n == expected), 'Snapshot length')
    check(js['seed']==240919 and js['recovery']==Q('.93'), 'Baseline only')
    stations = [m for m in js['modules'] if m['type']=='O']
    faults = [e for e in js['events'] if e['kind']=='fault' and any(k.startswith('O') for k in e['targets'])]
    supplies = [e for e in js['events'] if e['kind']=='supply']
    check(all(1<=m['sol']<=n for m in stations) and all(1<=e['start']<=n for e in faults+supplies),
          'Unobserved event in prefix')
    records = []
    prev = 180
    for t,(day,row) in enumerate(zip(js['days'],csv_rows),1):
        check(t==day['sol'] and day['ledger']['oxygen']['open']==prev, f'Sol {t} discontinuity')
        installed = [m['id'] for m in stations if m['sol']<=t]
        off = [k for e in faults if e['start']<=t<=e['end'] for k in e['targets'] if k.startswith('O')]
        rec = record(day,row,installed,off)
        records.append(rec)
        prev = rec['closingKg']
    entries = [event_summary(e,records,supplies) for e in faults]
    return dict(throughSol=n, sourceSha256={k:sha(v) for k,v in src.items()},
                verifiedDailyRecords=len(records), maxAbsError=max(r['maxAbsError'] for r in records),
                units=dict(capacity='kg/sol', production='kg/sol', consumption='kg/sol', inventory='kg',
                           energy='kWh', ratedOutput='kg/h', hoursPerSol=HOURS),
                attribution=[
                    '只从日账读取机群实产与电耗。设备清单只给出投运和离线状态，无法识别每台在线机组的实际分工。',
                    '在线日产能为在线数乘每火星日小时数，按每台 1 kg/h 假设。可调度产量为在线产能与当日耗氧加期初空仓量的较小者。',
                    '同日无故障比较只恢复可用上限，固定人口与期初库存。潜在产能差、按需实产差、库存变化分别核算。',
                    '连续运行所需最低台数和最低平均小时率只衡量当天收支平衡。低于门槛时可消耗库存，不能据此断言立即断供。',
                    '极端检验只看已发生的停机区间，假定所有库存可用、需求不变、无泄漏。全停余额为故障前库存减该段需求，负值表示短缺。',
                    '没有求解事故联动、瞬态电力、纯化失效或分机排班。备用产能未发出，不计作氧气损失或实际用电。'],
                perUnitActualProductionIdentifiable=False, faults=entries)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--through',type=int)
    p.add_argument('--output',type=Path)
    args = p.parse_args()
    src = {k:(ROOT/k).read_bytes() for k in INPUT}
    result = analyse(src,args.through)
    check(all((ROOT/k).read_bytes()==b for k,b in src.items()), 'Inputs changed')
    payload = json.dumps(result,default=float,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    if args.output is None:
        print(payload,end='')
        return
    out = args.output.resolve()
    check(out.suffix.lower()=='.json' and ROOT/'data' not in out.parents and not args.output.is_symlink()
          and (not out.exists() or out.stat().st_nlink==1), 'Unsafe output')
    out.write_bytes(payload.encode())
    check(out.read_bytes()==payload.encode(),'Readback failed')


if __name__=='__main__':
    main()
