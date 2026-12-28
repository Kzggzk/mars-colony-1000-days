#!/usr/bin/env python3
"""Independent exact interval certificate. Reads only a supplied sealed prefix."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_HASH = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
EPS = F('0.00001')           # SPEC, only for comparisons against binary64 data
BASE, ALT, DELTA = F('.93'), F('.90'), F(1, 1_000_000)
DAYS = F('88775.244') / 86400
RATION = F('.62') * DAYS
NAMES = ('open', 'delivered', 'produced', 'recycled', 'demand', 'used', 'loss',
         'spill', 'close', 'shortfall', 'cap')
KINDS = ('oxygen', 'water', 'food', 'energy')


def check(condition, why):
    if not condition:
        raise ValueError(why)


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline='')))


def near(actual, expected, label):
    diff = abs(F(actual) - expected)
    check(diff <= EPS, f'{label} exceeds SPEC tolerance, received {actual}, wanted {expected}')
    return diff


def check_manifest(state, inputs, through, rate):
    check(state['seed'] == 240919 and state['recovery'] == rate, 'Unexpected seed or recovery')
    check(len(state['days']) == through, 'Wrong snapshot length')
    for k in ('events', 'crew', 'modules'):
        check(state[k] == inputs[k], f'{k} JSON/CSV mismatch')


def load_inputs(src, through):
    check(digest(src['SPEC.md']) == SPEC_HASH, 'Unreviewed SPEC. Recheck constants before use.')
    files = {k: rows(src[f'data/{k}.csv']) for k in ('ledger', 'crew', 'events', 'modules')}
    check(len(files['ledger']) == through, 'Wrong ledger length')
    for k in ('crew', 'modules', 'events'):
        ids = [x['id'] for x in files[k]]
        check(len(ids) == len(set(ids)), f'Duplicate {k} ID')
    for obj in files['modules'] + files['crew']:
        obj['sol'] = int(obj['sol'])
        check(1 <= obj['sol'] <= through, 'Manifest outside sealed prefix')
    for module in files['modules']:
        check(module['type'] == module['id'][0] and module['type'] in 'THGIOPBDL', 'Unexpected module type')
    for e in files['events']:
        for name in ('start', 'peak', 'end', 'people', 'food'):
            e[name] = int(e[name])
        e['targets'] = e['targets'].split('|')
        check(1 <= e['start'] <= through and e['start'] <= e['peak'] <= e['end'], 'Bad event interval')
        check(e['kind'] in ('storm', 'fault', 'supply', 'expansion'), 'Unknown event kind')
        if e['kind'] == 'storm':
            e['peakDust'] = F(e['peakDust'])
            check(0 <= e['peakDust'] <= 1, 'Invalid dust intensity')
        else:
            check(not e.pop('peakDust'), 'Unexpected intensity for non-storm')
        if e['kind'] != 'supply':
            check(e['people'] == e['food'] == 0, 'Unlisted shipment')
        else:
            check(e['people'] >= 0 and e['food'] >= 0 and e['start'] == e['end'], 'Invalid supply')
    states = {}
    for label, path, rate in (('base93', 'data/state.json', BASE), ('comparison90', 'variant.json', ALT)):
        if path in src:
            state = json.loads(src[path], parse_float=F)
            check_manifest(state, files, through, rate)
            states[label] = state['days']
    return files, states


def conditions(files, sol):
    active = [m for m in files['modules'] if m['sol'] <= sol]
    people = [c for c in files['crew'] if c['sol'] <= sol]
    live = [e for e in files['events'] if e['start'] <= sol <= e['end']]
    offline = [target for e in live if e['kind'] == 'fault' for target in e['targets']]
    ids = [m['id'] for m in active]
    check(set(offline) <= set(ids) and len(offline) == len(set(offline)), 'Unknown/duplicate outage')
    installed = Counter(m['type'] for m in active)
    online = Counter(m['type'] for m in active if m['id'] not in offline)
    storms = [e for e in live if e['kind'] == 'storm']
    check(len(storms) <= 1, 'Overlapping dust envelopes unsupported')
    dust = F(0)
    if storms:
        e = storms[0]
        dust = e['peakDust'] * min(F(sol - e['start'] + 1, e['peak'] - e['start'] + 1),
                                    F(e['end'] - sol + 1, e['end'] - e['peak'] + 1))
    n = len(people)
    check(n == 4 + sum(e['people'] for e in files['events'] if e['start'] <= sol), 'Crew total')
    check(0 < n <= installed['T'] * 4 + installed['H'] * 12, 'Missing residents or beds')
    mature = sum(m['type'] == 'G' and m['id'] not in offline and sol - m['sol'] >= 35 for m in active)
    delivery = sum(e['food'] for e in live if e['start'] == sol)
    calendar = dict(sol=sol, population=n, beds=installed['T']*4 + installed['H']*12,
                    moduleCount=len(ids), mature=mature, active=ids, offline=offline,
                    eventIds=[e['id'] for e in live],
                    commissioned=[m['id'] for m in active if m['sol'] == sol],
                    arrivals=[c['id'] for c in people if c['sol'] == sol])
    generation = dict(dust=dust, waterCapacity=32*online['I'], oxygenCapacity=24*DAYS*online['O'],
                      basePower=online['P']*40*24*DAYS*F('.86'),
                      solar=online['P']*200*F('.22')*F('2.6')*(1-dust))
    return dict(sol=sol, calendar=calendar, env=generation, delivery=delivery,
                rDemand=20*n, crop=F(3*online['G'], 2), harvest=2*mature*RATION*(1-F('.45')*dust),
                iceCap=800+400*installed['I'], oCap=260+180*installed['O'],
                eCap=1200+1200*installed['P'], greenhouse=online['G'])


def intervals(days, daily):
    # In half-kg units the candidate value is an integer fraction. Cross
    # multiplication avoids binary rounding and O(n^2) Fraction allocations.
    R, G, A, C = [0], [0], [0], [900]
    num, den, j0, t0, ties = None, None, None, None, 0
    count = 0
    for t, x in enumerate(days, 1):
        R.append(R[-1] + 2*x['rDemand'])
        G.append(G[-1] + int(2*x['crop']))
        A.append(A[-1] + 2*x['env']['waterCapacity'])
        C.append(2*x['iceCap'])
        check(C[-1] >= C[-2], 'Shrinking water capacity is outside this model')
        for j in range(t):
            volume = R[t]-R[j]
            missing = volume - (C[j] + A[t]-A[j] - (G[t]-G[j]))
            count += 1
            if num is None or num*volume < missing*den:
                num, den, j0, t0, ties = missing, volume, j, t, 1
            elif num*volume == missing*den:
                ties += 1
        raw = F(num, den)
        physical = max(F(0), raw)
        daily[t-1].update(criticalFraction=str(physical), criticalPercent=100*physical,
                          bindingStart=j0+1, bindingEnd=t0, bindingWindows=ties)
    check(count == len(days)*(len(days)+1)//2, 'Missing intervals')
    r = F(R[t0]-R[j0], 2)
    g = F(G[t0]-G[j0], 2)
    a = F(A[t0]-A[j0], 2)
    c = F(C[j0], 2)
    check(raw == 1-(c+a-g)/r and physical <= BASE, 'Invalid lower bound for sealed baseline')
    binding = dict(start=j0+1, end=t0, openingLimitKg=c, availableMiningKg=a,
                   greenhouseKg=g, grossResidentialKg=r, primaryWaterBalanceAt85Kg=c+a-g-F('.15')*r)
    return physical, dict(numberOfIntervals=count, bindingWindows=ties, binding=binding,
                          exactRate=str(physical), requiredPercent=100*physical, unclippedRate=str(raw))


def replay_prefixes(daily, ledger):
    """Re-run every rolling threshold directly against the CSV water inputs.

    Each replay uses a constant rate across the whole prefix. Keeping half-kg
    units scaled by the rate denominator avoids any tolerance in this test.
    """
    volumes = []
    for row in ledger:
        residential = 2*int(row['population'])*20
        crop = 2*F(row['water_demand']) - residential
        cap = 2*F(row['water_cap'])
        supply = 2*F(row['waterCapacity'])
        check(all(v.denominator == 1 for v in (crop, cap, supply)), 'Expected half-kg inputs')
        volumes.append((residential, int(crop), int(cap), int(supply)))
    replays = 0
    for t, row in enumerate(daily, 1):
        bound = F(row['criticalFraction'])
        rates = [bound]
        if bound > 0:
            rates.append(max(F(0), bound-F(1, 100_000_000)))
        for rate in rates:
            den = rate.denominator
            loss = den-rate.numerator
            w = 900*den
            for i in range(t):
                residential, crop, cap, supply = volumes[i]
                w = min(cap*den, w+(supply-crop)*den-residential*loss)
                if w < 0:
                    break
            check((w < 0) == (rate < bound), f'Water bound is not sharp through Sol {t}')
            replays += 1
    return dict(prefixesVerified=len(daily), independentWaterReplays=replays, lowerProbeStep='1/100000000')


def account(opening, made, demand, cap, delivered=0, recycled=0, used=None):
    available = opening + made + delivered + recycled
    supplied = min(demand, available) if used is None else used
    spill = max(0, available-supplied-cap) if cap is not None else 0
    close = available - supplied - spill
    check(0 <= supplied <= demand and close >= 0 and (cap is None or close <= cap), 'Closure failed')
    return dict(zip(NAMES, (opening, delivered, made, recycled, demand, supplied, 0, spill, close,
                            demand-supplied, cap)))


def independent_flows(days, daily):
    # These two resources have no recovery-rate term in SPEC. Reconstruct them
    # once, then carry their exact physical quantities into each power trial.
    o, food = F(180), F(650)
    edible_local = F(0)
    edible_external = external = food
    lower = upper = used = harvested = 0
    for i, x in enumerate(days):
        n = x['calendar']['population']
        ox = n*F('.83')*DAYS
        oxygen = min(x['env']['oxygenCapacity'], x['oCap']-o+ox)
        x['oxygen'] = account(o, oxygen, ox, x['oCap'])
        o = x['oxygen']['close']
        consume = n*RATION
        fresh, imported = x['harvest'], x['delivery']
        x['food'] = account(food, fresh, consume, None, delivered=imported)
        check(not x['food']['shortfall'] and not x['oxygen']['shortfall'], 'Unserved fixed demand')
        food = x['food']['close']
        edible_local += fresh
        take_local = min(edible_local, consume)
        edible_local -= take_local
        lower += consume - take_local
        edible_external += imported
        take_import = min(edible_external, consume)
        edible_external -= take_import
        upper += take_import
        external += imported
        harvested += fresh
        used += consume
        check(0 <= lower <= upper <= used and external+harvested-used == food, 'Food provenance')
        check(lower == used-harvested+edible_local and upper == external-edible_external, 'Food attribution')
        net = consume-fresh
        cover = food/net if net > 0 else None
        snapshot = dict(stockKg=food, consumptionKgPerSol=consume, harvestKgPerSol=fresh,
                        netDepletionKgPerSol=net, staticNetCoverSols=cover,
                        completeNetCoverSols=(food//net if net > 0 else None),
                        stockOverGrossDemandSols=food/consume, lastSolLocalShare=fresh/consume)
        cumulative = dict(usedKg=used, producedKg=harvested, openingPlusDeliveredKg=external,
                          localCoverage=harvested/used, externalDrawKg=used-harvested,
                          minimumExternalShareOfUse=lower/used, maximumExternalShareOfUse=upper/used,
                          externalShareOfAllInflows=external/(external+harvested))
        daily[i].update(**snapshot, **cumulative, minimumExternalUsedKg=lower,
                        maximumExternalUsedKg=upper, deliveredTodayKg=imported,
                        dust=x['env']['dust'], residents=n, mature=x['calendar']['mature'])
    return dict(**cumulative, snapshot=snapshot, minimumExternalUsedKg=lower, maximumExternalUsedKg=upper)


def compare(day, x, ledger, columns, feasible, csv_row, errors):
    sol = x['sol']
    for k, v in x['calendar'].items():
        check(day[k] == v, f'Sol {sol} {k} mismatch')
        if csv_row is not None:
            expected = '|'.join(v) if isinstance(v, list) else str(v)
            check(csv_row[k] == expected, f'Sol {sol} {k} CSV mismatch')
    for kind, leg in ledger.items():
        for k, v in leg.items():
            label = f'Sol {sol} {kind}.{k}'
            js = day['ledger'][kind][k]
            if v is None:
                check(js is None and (csv_row is None or csv_row[kind+'_'+k] == ''), label+' expected blank')
                continue
            dif = near(js, v, label)
            if csv_row is not None:
                dif = max(dif, near(csv_row[kind+'_'+k], v, label+' CSV'))
            errors[kind] = max(errors[kind], dif)
    for k, v in columns.items():
        parts = k.split('_', 1)
        js = day[k] if len(parts) == 1 else day[parts[0]][parts[1]]
        dif = near(js, v, f'Sol {sol} {k}')
        if csv_row is not None:
            dif = max(dif, near(csv_row[k], v, f'Sol {sol} CSV {k}'))
        errors['detail'] = max(errors['detail'], dif)
    check(day['feasible'] is feasible and (csv_row is None or csv_row['feasible'] == str(feasible).lower()),
          f'Sol {sol} feasibility diverges')


def trial(label, rate, days, daily, refs, files, focus, outages):
    check(0 <= rate < 1, 'Trial outside 0 <= r < 1')
    power, w = F(1200), F(450)
    cumulative = {k: F(0) for k in KINDS}
    first = {k: None for k in KINDS}
    errors = {k: F(0) for k in (*KINDS, 'detail')}
    minimum, minimum_water, minimum_power_sol, minimum_water_sol = None, None, None, None
    extracted = net_short = kwh = gross_demand = total_return = 0
    short_days, trajectory = 0, {}
    restored = {e['id']: None for e in outages}
    for i, x in enumerate(days):
        sol = i+1
        env, cal = x['env'], x['calendar']
        R, G = x['rDemand'], x['crop']
        needed = R*(1-rate)+G
        mine = min(env['waterCapacity'], x['iceCap']-w+needed)
        available = w+mine
        crop = min(available, G)
        res = min(R, (available-crop)/(1-rate))
        returned = rate*res
        used = crop+res
        water = account(w, mine, R+G, x['iceCap'], recycled=returned, used=used)
        primary_gap = needed-(used-returned)
        check(primary_gap == max(0, needed-available) == (R-res)*(1-rate)+G-crop,
              f'Sol {sol} net water mismatch')
        check(water['shortfall'] == R-res+G-crop and water['spill'] == 0,
              f'Sol {sol} gross water mismatch')
        if not cumulative['water'] and not water['shortfall']:
            check(water['close'] == min(x['iceCap'], w+env['waterCapacity']-needed),
                  'Analytic water recursion mismatch')
        w = water['close']
        loads = dict(residents=(33+13*env['dust'])*cal['population'], standby=6*cal['moduleCount'],
                     greenhouse=120*x['greenhouse'], oxygen=12*x['oxygen']['produced'], water=F('2.2')*mine)
        demand = sum(loads.values())
        power_leg = account(power, env['basePower']+env['solar'], demand, x['eCap'])
        power = power_leg['close']
        ledger = dict(oxygen=x['oxygen'], food=x['food'], water=water, energy=power_leg)
        for name in KINDS:
            cumulative[name] += ledger[name]['shortfall']
            if cumulative[name] and first[name] is None:
                first[name] = sol
        feasible = not any(cumulative.values())
        if refs is not None:
            margins = dict(beds=cal['beds']-cal['population'], oxygen=env['oxygenCapacity']-x['oxygen']['demand'],
                           water=env['waterCapacity']-needed, food=x['harvest']-x['food']['demand'],
                           energy=power_leg['produced']-demand)
            columns = dict(**env, waterResidentUsed=res, waterGreenhouseUsed=crop)
            for group, vals in (('margins', margins), ('powerLoads', loads), ('cumulativeShortfall', cumulative)):
                columns.update({group+'_'+k: v for k, v in vals.items()})
            compare(refs[i], x, ledger, columns, feasible,
                    files['ledger'][i] if label == 'base93' else None, errors)
        if minimum is None or power < minimum:
            minimum, minimum_power_sol = power, sol
        if minimum_water is None or w < minimum_water:
            minimum_water, minimum_water_sol = w, sol
        gross_demand += R+G
        total_return += returned
        extracted += mine
        net_short += primary_gap
        short_days += int(water['shortfall'] > 0)
        kwh += demand
        if sol in focus:
            trajectory[str(sol)] = w
        for event in outages:
            if sol > event['end'] and w == x['iceCap'] and restored[event['id']] is None:
                restored[event['id']] = sol
        prefix = label+'_'
        daily[i].update({prefix+'waterKg': w, prefix+'grossGapKg': water['shortfall'],
                         prefix+'primaryGapKg': primary_gap, prefix+'batteryKWh': power,
                         prefix+'powerGapKWh': power_leg['shortfall']})
    check(net_short == sum(x['rDemand']*(1-rate)+x['crop'] for x in days) - 450-extracted+w,
          'Cumulative primary water mismatch')
    snapshot = dict(openKg=water['open'], extractedKg=mine, grossDemandKg=R+G,
                    cropTopUpKg=crop, residentSupplyKg=res, recycledKg=returned,
                    usedKg=used, closingKg=w, netMakeupDemandKg=needed, netMakeupServedKg=used-returned,
                    grossShortfallKg=water['shortfall'], netMakeupShortfallKg=primary_gap)
    return dict(percent=100*rate, exactRate=str(rate), firstShortfallSol=first['water'],
                totalGrossShortfallKg=cumulative['water'], totalNetMakeupShortfallKg=net_short,
                grossDemandKg=gross_demand, recycledKg=total_return, shortfallDays=short_days,
                extractedKg=extracted, electricityDemandKWh=kwh, minimumBatteryKWh=minimum,
                minimumBatterySol=minimum_power_sol, minimumWaterKg=minimum_water, minimumWaterSol=minimum_water_sol,
                firstFullReservoirAfterOutageSol=restored[outages[-1]['id']] if outages else None,
                reservoirRecoveryByEvent=restored, closingWaterAtSelectedSols=trajectory, snapshot=snapshot,
                maxAbsLedgerErrorKg=errors['water'] if label == 'base93' else None,
                comparisonMaxAbsError=errors if refs is not None else None, dailyRecordsCompared=len(days) if refs else 0,
                supportedByPower=first['energy'] is None, firstPowerShortfallSol=first['energy'],
                electricityShortfallKWh=cumulative['energy'], closingBatteryKWh=power,
                fullySupplied=feasible)


def plain(obj):
    if isinstance(obj, F):
        return float(obj)
    raise TypeError(type(obj).__name__)


def encode(data):
    return json.dumps(data, default=plain, ensure_ascii=False, allow_nan=False, indent=2)+'\n'


def verify_receipt(result, prior):
    # Exact JSON number equality after final decimal rendering. Compare all
    # earlier reported observables, including the peak baseline discrepancies.
    def subset(old, current, path):
        if isinstance(old, dict):
            count = 0
            for k in old:
                check(k in current, f'{path}.{k} absent')
                count += subset(old[k], current[k], path+'.'+k)
            return count
        check(old == current, f'{path} differs, old {old}, new {current}')
        return 1
    now = json.loads(encode(result))
    check(prior['through'] == now['through'] == 250, 'Historical check requires Sol 250')
    for name in now['inputSha256']:
        if name.startswith('data/') or name == 'SPEC.md':
            check(prior['inputSha256'][name] == now['inputSha256'][name], 'Different snapshot '+name)
    return sum(subset(prior[k], now[k], k) for k in ('food', 'primaryWaterBound', 'water'))


def verify_grid(result, report, days, files):
    """Check all fixed recovery rates in the independently generated summary."""
    check(report['throughSol'] == result['through'] and
          report['source']['sha256'] == result['inputSha256']['data/state.json'], 'Research snapshot mismatch')
    grid = report['scan']['rows']
    check(len(grid) == report['scan']['count'] == 39, 'Wrong recovery scan length')
    previous = {F(t['exactRate']): t for t in result['water'].values()}
    base = result['water']['base93']
    max_err = F(0)
    count = 0
    passed = []
    for i, row in enumerate(grid):
        r = F(160+i, 200)
        check(row['percent'] == 100*r and row['recovery'] == r and row['isBaseline'] is (r == BASE),
              'Recovery grid mismatch')
        run = previous.get(r)
        if run is None:
            run = trial('scan', r, days, [{} for _ in days], None, files, set(), [])
        if run['fullySupplied']:
            passed.append(100*r)
        check(run['fullySupplied'] is row['fullySupplied'], 'Grid feasibility mismatch')
        check(run['firstShortfallSol'] == row['water']['firstShortfallSol'] and
              run['firstPowerShortfallSol'] == row['energy']['firstShortfallSol'] and
              run['shortfallDays'] == row['water']['shortfallDays'], 'Grid shortfall dates diverge')
        first = min((t for t in (run['firstShortfallSol'], run['firstPowerShortfallSol']) if t is not None),
                    default=None)
        check(first == (row['firstShortfall'] or {}).get('sol'), 'Grid first failure mismatch')
        w = dict(grossDemandKg=run['grossDemandKg'], grossServedKg=run['grossDemandKg']-run['totalGrossShortfallKg'],
                 grossShortfallKg=run['totalGrossShortfallKg'], recycledKg=run['recycledKg'],
                 netMakeupDemandKg=run['extractedKg']+450-run['snapshot']['closingKg']+run['totalNetMakeupShortfallKg'],
                 netMakeupShortfallKg=run['totalNetMakeupShortfallKg'], extractedKg=run['extractedKg'],
                 closeKg=run['snapshot']['closingKg'],
                 closeDeltaVsBaseKg=run['snapshot']['closingKg']-base['snapshot']['closingKg'],
                 extractedDeltaVsBaseKg=run['extractedKg']-base['extractedKg'])
        e = dict(demandKWh=run['electricityDemandKWh'], extractionKWh=F('2.2')*run['extractedKg'],
                 demandDeltaVsBaseKWh=run['electricityDemandKWh']-base['electricityDemandKWh'],
                 shortfallKWh=run['electricityShortfallKWh'], closeKWh=run['closingBatteryKWh'])
        for group, values, minimum in (('water', w, 'minimumWaterKg'), ('energy', e, 'minimumBatteryKWh')):
            for name, expected in values.items():
                max_err = max(max_err, near(row[group][name], expected, f'{100*r}% {group}.{name}'))
                count += 1
            max_err = max(max_err, near(row[group]['minimum']['value'], run[minimum], f'{100*r}% {minimum}'))
            count += 1
    check(len(passed) == report['scan']['fullySuppliedCount'] and
          min(passed, default=None) == report['scan']['lowestObservedFullySuppliedPercent'],
          'Grid pass count or first passing rate mismatch')
    return dict(ratesChecked=len(grid), numericFieldsChecked=count, maximumAbsoluteError=max_err,
                fullySuppliedCount=len(passed), lowestFullySuppliedPercent=min(passed, default=None))


def analyse(src, n):
    files, states = load_inputs(src, n)
    days = [conditions(files, i) for i in range(1, n+1)]
    daily = [dict(sol=x['sol']) for x in days]
    critical, bound = intervals(days, daily)
    bound['rollingVerification'] = replay_prefixes(daily, files['ledger'])
    food = independent_flows(days, daily)
    outages = [e for e in files['events'] if e['kind'] == 'fault' and any(t.startswith('I') for t in e['targets'])]
    focus = {n, n-1, bound['binding']['start']-1, bound['binding']['end']}
    for e in outages:
        focus.update([e['start']-1, e['end'], e['end']+1, e['end']+2])
    rates = dict(base93=BASE, comparison90=ALT, test85=F('.85'), test85_5=F('.855'),
                 exactCritical=critical, aboveCritical=critical+DELTA)
    if critical > 0:
        rates['belowCritical'] = max(F(0), critical-DELTA)
    survey = {label: trial(label, r, days, daily, states.get(label), files, focus, outages)
              for label, r in rates.items()}
    baseline = survey['base93']
    check(baseline['fullySupplied'], 'Baseline has unmet demand')
    food['maxAbsLedgerErrorKg'] = baseline['comparisonMaxAbsError']['food']
    edge = survey['exactCritical']
    check(not edge['totalGrossShortfallKg'] and not survey['aboveCritical']['totalGrossShortfallKg'],
          'Candidate or upper perturbation does not meet all water demand')
    if critical > 0:
        check(edge['minimumWaterKg'] == 0 and survey['belowCritical']['totalGrossShortfallKg'] > 0,
              'Lower perturbation does not establish a tight water bound')
    bound.update(deltaRate=str(DELTA), lowerProbeRun=critical > 0,
                 criticalSupportedByPower=edge['supportedByPower'],
                 provedMinimumForAllResources=edge['fullySupplied'],
                 onlyWaterBoundUnlessAllResourcesPass=True)
    # Rates in trial columns are fixed at the final prefix. The separate
    # criticalFraction column is a rolling bound, never a changing control law.
    result = dict(through=n, method='Exact rational arithmetic. Each trial has one fixed recovery rate.',
                  inputSha256={k: digest(v) for k, v in src.items()}, food=food,
                  primaryWaterBound=bound, water=survey,
                  coverage=dict(stormSols=sum(d['env']['dust'] > 0 for d in days),
                                powerFaultSols=sum(any(t.startswith('P') for t in d['calendar']['offline']) for d in days),
                                iceFaultSols=sum(any(t.startswith('I') for t in d['calendar']['offline']) for d in days),
                                oxygenFaultSols=sum(any(t.startswith('O') for t in d['calendar']['offline']) for d in days)))
    if 'reference250.json' in src:
        result['historicalFieldsExactlyMatched'] = verify_receipt(result, json.loads(src['reference250.json']))
    if 'research.json' in src:
        result['researchVerification'] = verify_grid(result, json.loads(src['research.json'], parse_float=F),
                                                       days, files)
    return result, daily


def save(folder, name, content):
    dest = folder/name
    check(not dest.is_symlink() and (not dest.exists() or dest.stat().st_nlink == 1), 'Unsafe output')
    raw = content.encode('utf-8')
    dest.write_bytes(raw)
    check(dest.read_bytes() == raw, 'Failed readback '+name)
    print(digest(raw), name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--through', type=int, help='Require this exact record count, never truncate')
    p.add_argument('--data', type=Path, default=HERE.parent/'data', help='Defaults to the project data folder')
    p.add_argument('--spec', type=Path, help='Defaults to SPEC.md beside data/')
    p.add_argument('--variant', type=Path, help='Optional independent JS 90 percent variant snapshot')
    p.add_argument('--research', type=Path, help='Cross-check all 39 recovery rates from summary.py')
    p.add_argument('--verify-250', type=Path, help='Optional earlier rational result.json receipt for Sol 250 only')
    p.add_argument('--out', type=Path, help='Write interval.json and daily.csv outside data/. Default prints summary JSON')
    args = p.parse_args()
    paths = {'data/'+s: args.data/s for s in ('state.json', 'ledger.csv', 'modules.csv', 'crew.csv', 'events.csv')}
    paths['SPEC.md'] = args.spec or args.data.parent/'SPEC.md'
    if args.variant:
        paths['variant.json'] = args.variant
    if args.research:
        paths['research.json'] = args.research
    if args.verify_250:
        paths['reference250.json'] = args.verify_250
    inputs = {k: path.read_bytes() for k, path in paths.items()}
    n = args.through if args.through is not None else len(rows(inputs['data/ledger.csv']))
    check(1 <= n <= 1000, 'Expected a sealed 1..1000 prefix')
    result, daily = analyse(inputs, n)
    check(all(path.read_bytes() == inputs[k] for k, path in paths.items()), 'Inputs changed while computing')
    if args.out is None:
        print(encode(result), end='')
        return
    out = args.out.resolve()
    for folder in {args.data.resolve(), (HERE.parent/'data').resolve()}:
        check(out != folder and folder not in out.parents, 'Keep generated reports outside data/')
    protected = {p.resolve() for p in paths.values()}
    check(all((out/f).resolve() not in protected for f in ('daily.csv', 'interval.json')), 'Would overwrite input')
    out.mkdir(parents=True, exist_ok=True)
    table = io.StringIO(newline='')
    writer = csv.DictWriter(table, fieldnames=list(daily[0]), lineterminator='\n')
    writer.writeheader()
    for row in daily:
        writer.writerow({k: (float(v) if isinstance(v, F) else v) for k, v in row.items()})
    payload = table.getvalue()
    check(len(rows(payload.encode())) == n, 'CSV size mismatch')
    result['dailySha256'] = digest(payload.encode())
    save(out, 'daily.csv', payload)
    save(out, 'interval.json', encode(result))


if __name__ == '__main__':
    main()
