#!/usr/bin/env python3
"""Read one sealed JS prefix and summarize mass, energy, event and recovery data.

All recomputations stop at the last day of that prefix. Python 3.9+, stdlib only.
"""
import argparse
import hashlib
import json
from math import fsum, isfinite
from pathlib import Path
import sys

sys.dont_write_bytecode = True
if __package__:
    from .model import P, SHEETS, TERMS, run
else:
    from model import P, SHEETS, TERMS, run

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'data' / 'state.json'
EPS = P[47]
UNITS = {key: 'kWh' if key == 'energy' else 'kg' for key in SHEETS}
FIELDS = ('sol','population','moduleCount','beds','mature','dust','solar',
          'basePower','ls','temp','oxygenCapacity','waterCapacity')
FLOWS = ('delivered','produced','recycled','demand','used','loss','spill','shortfall')
RATES = tuple(i / 1000 for i in range(800,991,5))

def require(test, message):
    if not test:
        raise ValueError(message)

def verify_inputs(state):
    days = state['days']
    end = len(days)
    require(1 <= end <= 1000 and all(day['sol']==i for i,day in enumerate(days,1)),
            'Expected all sols from 1 to the sealed end')
    require(state['seed']==240919 and state['recovery']==P[7], 'Unexpected baseline settings')
    for key in ('crew','modules','events'):
        rows = state[key]
        require(len(rows) == len({x['id'] for x in rows}), 'Duplicate ID in '+key)
        require(all(1 <= x.get('sol',x.get('start')) <= end for x in rows), 'Premature '+key)
    require(len(state['crew'])==days[-1]['population'] and len(state['modules'])==days[-1]['moduleCount'],
            'Terminal manifest mismatch')
    for day in days:
        sol = day['sol']
        live = [e for e in state['events'] if e['start']<=sol<=e['end']]
        require(day['eventIds']==[e['id'] for e in live], f'Sol {sol} event membership')
        expected_offline = [x for e in live if e['kind']=='fault' for x in e['targets']]
        require(day['offline']==expected_offline, f'Sol {sol} outage membership')
        require(day['active']==[m['id'] for m in state['modules'] if m['sol']<=sol], f'Sol {sol} installed set')
        require(day['arrivals']==[p['id'] for p in state['crew'] if p['sol']==sol], f'Sol {sol} arrivals')
        require(day['population'] <= day['beds'], f'Sol {sol} bed deficit')
    return end

def crosscheck(days, rebuilt):
    """Check exactly the 12 operations fields + 43 non-null ledger fields in the workbook."""
    largest, checked, worst = 0.0, 0, None
    require(len(days)==len(rebuilt),'Prefix length mismatch')
    for js,py in zip(days,rebuilt):
        pairs = [(field, js[field], py[field]) for field in FIELDS]
        for resource in SHEETS:
            for term in TERMS:
                raw = js['ledger'][resource][term]
                other = py['ledger'][resource][term]
                if resource=='food' and term=='cap':
                    require(raw is None and other is None, 'Food has no finite cap')
                    continue
                pairs.append((resource+'.'+term,raw,other))
        for field,a,b in pairs:
            err = abs(a-b)
            require(isfinite(err) and err<=EPS, f"Sol {js['sol']} {field} {a} vs {b}")
            if err>largest:
                largest, worst = err, {'sol':js['sol'],'field':field}
            checked += 1
    require(checked==55*len(days), 'Unexpected cross-check width')
    return {'numericFieldsPerSol':55,'checked':checked,'maximumAbsoluteError':largest,'where':worst,
            'tolerance':EPS}

def residual(item):
    return fsum((item['open'],item['delivered'],item['produced'],item['recycled'],
                 -item['used'],-item['loss'],-item['spill'],-item['close']))

def first_min(days, resource):
    val, s = min((d['ledger'][resource]['close'],d['sol']) for d in days)
    # The existing independent model may differ from exact exhaustion by a
    # floating-point ulp. Preserve the raw value separately and tie by tolerance.
    earliest = next(d['sol'] for d in days if d['ledger'][resource]['close']-val <= EPS)
    return {'value':val,'sol':s,'firstWithinToleranceSol':earliest}

def totals(days, resource):
    values = [d['ledger'][resource] for d in days]
    result = {field:fsum(w[field] for w in values) for field in FLOWS}
    result.update(unit=UNITS[resource],open=values[0]['open'],close=values[-1]['close'],
                  minimum=first_min(days,resource))
    result['residual'] = residual(result)
    result['largestDailyAbsResidual'] = max(abs(residual(w)) for w in values)
    result['largestCarryDifference'] = max((abs(b['open']-a['close']) for a,b in zip(values,values[1:])), default=0)
    for field in ('residual','largestDailyAbsResidual','largestCarryDifference'):
        require(abs(result[field])<=EPS,resource+' '+field+' exceeds tolerance')
    require(all(v['close']>=0 and v['shortfall']==0 and v['used']==v['demand'] and
                (v['cap'] is None or v['close']<=v['cap']+EPS) for v in values),
            resource+' baseline stock, capacity or service violation')
    return result

def food_dependency(food, days):
    use, produced = food['used'], food['produced']
    imported = food['open'] + food['delivered']
    require(use > 0 and food['spill'] == 0 and food['loss'] == 0 and food['shortfall'] == 0,
            'External dry-food attribution requires a positive, fully supplied lossless baseline')
    need = use - produced
    require(abs(need - (imported - food['close']))<=EPS,'Dry-food attribution mismatch')
    # A later delivery cannot supply an earlier meal. At each prefix the
    # cumulative amount used beyond either source forces use of the other.
    # These bounds are attainable by consuming the preferred source first.
    from decimal import Decimal
    consumed = local = unavoidable_import = unavoidable_local = Decimal(0)
    external = Decimal(str(food['open']))
    import_day = local_day = None
    for d in days:
        item = d['ledger']['food']
        consumed += Decimal(str(item['used']))
        local += Decimal(str(item['produced']))
        external += Decimal(str(item['delivered']))
        if consumed-local > unavoidable_import:
            unavoidable_import, import_day = consumed-local, d['sol']
        if consumed-external > unavoidable_local:
            unavoidable_local, local_day = consumed-external, d['sol']
    low, high = float(unavoidable_import), float(consumed-unavoidable_local)
    require(0 <= low <= high <= min(use,imported)+EPS and low >= need-EPS,
            'Inconsistent chronological dry-food attribution')
    last = days[-1]['ledger']['food']
    return {
        'basis':'初存与接驳干粮均为外来。以逐日累计实供超过累计自产或累计外来量的最大正差，分别界定必吃的外来粮和自产粮。按先吃自产或先吃外来分别可达两端。未标记实际批次。',
        'usedKg':use, 'localProducedKg':produced, 'initialPlusDeliveredKg':imported,
        'netExternalDrawKg':need, 'minimumExternalConsumedKg':low, 'maximumExternalConsumedKg':high,
        'minimumLocalConsumedKg':float(unavoidable_local), 'minimumLocalBindingSol':local_day,
        'minimumExternalBindingSol':import_day,
        'minimumExternalShareOfUse':low/use, 'maximumExternalShareOfUse':high/use,
        'localOutputOverUse':produced/use, 'externalShareOfAllInflows':imported/(imported+produced),
        'lastSolLocalOutputOverDemand':last['produced']/last['demand'],
        'lastStockInLastSolRations':last['close']/last['demand'],
        'warning':'外来量与全部入库之比包括剩余库存。末日口粮可用天数按当日消耗折算，未预测下一日。'}

def water_split(d,r):
    """Gross demand not met and extra primary water needed are distinct quantities."""
    a = d['ledger']['water']
    residential_short = d['population']*P[16] - d['residents']
    crop_short = d['active']['G']*P[17] - d['crops']
    gross = a['shortfall']
    net = (1-r)*residential_short + crop_short
    require(abs(gross-residential_short-crop_short)<=EPS, 'Water allocation mismatch')
    require(abs(net - (d['net'] - (a['used']-a['recycled'])))<=EPS,'Net makeup mismatch')
    return {'grossShortfallKg':gross,'residentGrossShortfallKg':residential_short,
            'greenhouseShortfallKg':crop_short, 'netMakeupShortfallKg':net}

def first_failure(rows,r):
    for d in rows:
        keys = [name for name in SHEETS if d['ledger'][name]['shortfall']>EPS]
        if keys:
            a = d['ledger']['water']
            return {'sol':d['sol'],'resources':keys,'eventIds':d.get('eventIds',[]),
                    'water':{'openingKg':a['open'],'extractedKg':a['produced'],'recycledKg':a['recycled'],
                             'grossDemandKg':a['demand'],'grossServedKg':a['used'],'closingKg':a['close'],
                             **water_split(d,r)},
                    'energyShortfallKWh':d['ledger']['energy']['shortfall']}
    return None

def experiment(rows, rate, base):
    first = first_failure(rows,rate)
    w = [d['ledger']['water'] for d in rows]
    p = [d['ledger']['energy'] for d in rows]
    splits = [water_split(d,rate) for d in rows]
    extracted = fsum(a['produced'] for a in w)
    demand = fsum(a['demand'] for a in p)
    require(min(v['close'] for v in w+p)>=-EPS,'Negative trial inventory')
    require(max(abs(residual(a)) for a in w+p)<=EPS,'Trial mass/energy divergence')
    require(abs((demand-base['energy']['demand']) - (extracted-base['water']['produced'])*P[21])<=EPS,
            'Changed energy demand must come exclusively from water production')
    gross = fsum(x['grossShortfallKg'] for x in splits)
    net = fsum(x['netMakeupShortfallKg'] for x in splits)
    makeup = fsum(d['net'] for d in rows)
    require(abs(makeup-net - (w[0]['open']+extracted-w[-1]['close']-fsum(a['spill'] for a in w))) <= EPS,
            'Primary water reconciliation failed')
    return {
        'recovery':rate,'percent':round(rate*100,1),'isBaseline':rate==P[7],
        'fullySupplied':first is None,'firstShortfall':first,
        'water':{'grossDemandKg':fsum(a['demand'] for a in w),'grossServedKg':fsum(a['used'] for a in w),
                 'grossShortfallKg':gross, 'netMakeupDemandKg':makeup, 'netMakeupShortfallKg':net,
                 'recycledKg':fsum(a['recycled'] for a in w),'extractedKg':extracted,
                 'shortfallDays':sum(a['shortfall']>EPS for a in w),
                 'firstShortfallSol':next((i for i,a in enumerate(w,1) if a['shortfall']>EPS),None),
                 'minimum':first_min(rows,'water'),'closeKg':w[-1]['close'],
                 'closeDeltaVsBaseKg':w[-1]['close']-base['water']['close'],
                 'extractedDeltaVsBaseKg':extracted-base['water']['produced']},
        'energy':{'demandKWh':demand,'extractionKWh':extracted*P[21],
                  'demandDeltaVsBaseKWh':demand-base['energy']['demand'],
                  'shortfallKWh':fsum(a['shortfall'] for a in p),
                  'firstShortfallSol':next((i for i,a in enumerate(p,1) if a['shortfall']>EPS),None),
                  'minimum':first_min(rows,'energy'),'closeKWh':p[-1]['close']}}

def trace_row(d, original, focus):
    row = d['ledger'][focus]
    return {
        'sol':d['sol'], 'offline':original['offline'], 'commissioned':original['commissioned'],
        'eventIds':original['eventIds'],'population':d['population'],'dust':d['dust'],
        'activeSupplyCount':d['active'][{'water':'I','oxygen':'O','energy':'P'}[focus]],
        'onlineCapacity':{'oxygen':d['oxygenCapacity'],'water':d['waterCapacity'],
                          'energy':d['solar']+d['basePower']}[focus],
        'produced':row['produced'],'demand':row['demand'],'recycled':row['recycled'],
        'netDemandIfFullyServed':d['net'] if focus=='water' else row['demand'],
        'closing':row['close'],'spill':row['spill'],'shortfall':row['shortfall'],
        'processKWh':row['produced']*{'oxygen':P[19],'water':P[21]}[focus] if focus!='energy' else None,
        'powerDemandKWh':d['ledger']['energy']['demand'],'storedEnergyKWh':d['ledger']['energy']['close'],
        'photovoltaicKWh':d['solar'],'harvestKg':d['ledger']['food']['produced']}

def event_window(event, rows, actual):
    start, end = event['start'], event['end']
    through = len(rows)
    finish = min(end,through)
    focus = {'I':'water','O':'oxygen','P':'energy'}[event['targets'][0][0]]
    before = rows[start-2] if start>1 else None
    previous = before['ledger'][focus]['close'] if before else None
    period = rows[start-1:finish]
    low = first_min(period,focus)
    draw = max(0,previous-low['value']) if before else None
    after = rows[end:]
    route = next((d['sol'] for d in after
                  if not set(actual[d['sol']-1]['offline']).intersection(event['targets'])
                  and (event['kind']!='storm' or d['dust']<=EPS)),None)
    if not before:
        status, rebound = '无事件前读数', None
    elif draw <= EPS:
        status, rebound = '未低于事件前库存', None
    else:
        rebound = next((d['sol'] for d in after if d['ledger'][focus]['close'] >= previous-EPS),None)
        status = '库存已回到事件前水平' if rebound is not None else '截至末日仍未回到事件前水平'
    last_sol = max(rebound or (through if draw and draw>EPS else finish),
                   route or finish, min(end+1,through))
    path = [trace_row(d,actual[d['sol']-1],focus) for d in rows[max(0,start-2):last_sol]]
    return {'resource':focus,'unit':UNITS[focus],
            'beforeSol':before['sol'] if before else None,'beforeClose':previous,
            'eventMinimum':low,'drawdownFromPriorClose':draw,
            'firstOperationalAfterSol':route,'firstPostEventRestoreToPriorCloseSol':rebound,
            'recoveryStatus':status,'path':path}

def event_record(event, base, trial, actual):
    result = {k:event[k] for k in ('id','kind','title','targets','start','peak','end')}
    result['completedInPrefix'] = event['end']<=len(base)
    result['baseline'] = event_window(event, base, actual)
    result['trial90'] = event_window(event, trial, actual)
    if event['kind']=='storm':
        # Direct terms at that day's actual plant count and crew, not an
        # additional counterfactual run or an estimate of storage losses.
        days=base[event['start']-1:min(event['end'],len(base))]
        result['directStormEffects'] = {
            'sameDaySolarReductionKWh':fsum(d['active']['P']*P[27]*P[28]*P[29]*d['dust'] for d in days),
            'sameDayHarvestReductionKg':fsum(d['mature']*P[23]*P[15]*P[8]/86400*P[24]*d['dust'] for d in days),
            'addedThermalDemandKWh':fsum(d['population']*P[31]*d['dust'] for d in days)}
    return result

def summarize(state, digest):
    through = verify_inputs(state)
    days = state['days']
    independent = run(state)
    verification = crosscheck(days,independent)
    base = {k:totals(days,k) for k in SHEETS}
    trials = []
    trial90 = None
    for rate in RATES:
        variant = independent if rate==P[7] else run(state,rate=rate)
        for py, js in zip(variant,days):
            py['eventIds']=js['eventIds']
            for k in FIELDS:
                require(abs(py[k]-js[k])<=EPS, 'Single-input scenario changed '+k)
            for k in ('oxygen','food'):
                for field in TERMS:
                    if k == 'food' and field == 'cap': continue
                    require(abs(py['ledger'][k][field]-js['ledger'][k][field])<=EPS,
                            f'Single-input scenario changed {k}.{field}')
        trials.append(experiment(variant,rate,base))
        if rate==.90:
            trial90=variant
    require(len(trials)==39 and trial90 is not None,'Incomplete scan')
    passed = [t['percent'] for t in trials if t['fullySupplied']]
    failed = [t['percent'] for t in trials if not t['fullySupplied']]
    result = {
        'schema':'sol-research-1','throughSol':through,'seed':state['seed'],'baselineRecovery':P[7],
        'source':{'path':'data/state.json','sha256':digest,
                  'independentModelSha256':hashlib.sha256((ROOT/'analysis'/'model.py').read_bytes()).hexdigest()},
        'crosscheck':verification,
        'population':{'start':days[0]['population'],'end':days[-1]['population'],
                      'personSols':sum(d['population'] for d in days),
                      'finalBeds':days[-1]['beds'],'modules':days[-1]['moduleCount']},
        'baseline':base,
        'foodDependency':food_dependency(base['food'],days),
        'outagesAndStorms':[event_record(e,independent,trial90,days) for e in state['events']
                             if e['kind'] in ('fault','storm')],
        'scan':{
            'input':'resident water recovery', 'minPercent':80,'maxPercent':99,'stepPercentagePoints':.5,
            'count':len(trials), 'fullySuppliedCount':len(passed),
            'lowestObservedFullySuppliedPercent':min(passed,default=None),
            'highestObservedShortfallPercent':max(failed,default=None),
            'monotoneOnGrid':not passed or not failed or max(failed)<min(passed),
            'rows':trials},
        'definitions':{
            'scope':'按当前前缀逐日结算。不能由此推断后续日期、小时级峰值、真实任务或选址安全。',
            'residual':'期初 + 到货 + 生产 + 回收 − 实供 − 损失 − 溢出 − 期末。最低值取日末，另列容差内最早日。',
            'shortfall':'欠供为需求减实供，逐日累加。居民未满足毛需乘以 1−r，再加温室缺口，得到净补水缺口。',
            'inventoryDifference':'期末差为试验库存减基准库存。生产量、毛需缺口、净补水缺口与库存差分别列示。',
            'trial':'仅改居民回收率。首先满足温室净补水，再限制居民用水并按实供回收。失供后仍按原班表测算代价，生产需求不代表可行。',
            'scan':'零缺供判断采用逐日绝对误差 0.00001。最低通过档只在采样网格和本期输入有效，不做插值。',
            'events':'故障容量按工作设备求和，尘暴点位仅作观测。复机、库存恢复和满仓是不同指标。恢复路径从事件前一日至解除后恢复到此前库存，未恢复则止于截点。',
            'storm':'仅列按当天有效设备、成熟冠层和居民数直接换算的遮光减产与附加热控。没有另跑无风暴剧本。'}}
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,help='Optional JSON destination outside data/. Defaults to stdout.')
    args=parser.parse_args()
    blob=SOURCE.read_bytes()
    result=summarize(json.loads(blob),hashlib.sha256(blob).hexdigest())
    payload=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    require(blob==SOURCE.read_bytes(),'Source changed during calculation')
    if args.output is None:
        sys.stdout.write(payload)
    else:
        dest = args.output.resolve()
        require(dest.suffix.lower()=='.json' and SOURCE.parent not in dest.parents,
                'Output must be a JSON file outside data/')
        require(not args.output.is_symlink() and (not dest.exists() or dest.stat().st_nlink==1),
                'Refusing symlink or hard-linked output')
        dest.write_text(payload,encoding='utf-8')
        require(dest.read_bytes()==payload.encode('utf-8'),'Output readback failure')

if __name__ == '__main__':
    main()
