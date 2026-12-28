#!/usr/bin/env python3
"""已封存日期的储电约束与故障容忍试验。仅改发电可用性，负载路径不变。

python3 -B analysis/power.py --through 700 --output power.json
可加 --variant 指定同长度、同日历的 90% 状态副本。省略 --output 打印 JSON。
所有试验都止于现有日账。仅分析日能量收支，不判断小时级功率或设备可靠性。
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
SPEC = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
EPS = Q('0.00001')
HOURS = Q('88775.244')/3600


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def reconstruct(state, ledger=None):
    """Recreate the observed demand and production in rational arithmetic."""
    rate = state['recovery']
    schedule = []
    energy, oxygen, water = Q(1200), Q(180), Q(450)
    scale = 1
    max_error = Q(0)
    for t, row in enumerate(state['days'], 1):
        check(t == row['sol'], 'Discontinuous prefix')
        installed = [m['id'] for m in state['modules'] if m['sol']<=t]
        live = [e for e in state['events'] if e['start']<=t<=e['end']]
        faults = [e for e in live if e['kind']=='fault']
        offline = [m for e in faults for m in e['targets']]
        storms = [e for e in live if e['kind']=='storm']
        check(len(storms)<=1 and set(offline)<=set(installed), 'Unsupported event combination')
        check(row['active']==installed and row['offline']==offline, f'Sol {t} equipment differs')
        dust = Q(0)
        if storms:
            e = storms[0]
            dust = e['peakDust']*min(Q(t-e['start']+1,e['peak']-e['start']+1),
                                      Q(e['end']-t+1,e['end']-e['peak']+1))
        n = sum(c['sol']<=t for c in state['crew'])
        check(row['population']==n, f'Sol {t} crew differs')
        active = [m for m in installed if m not in offline]
        count = lambda ids, k: sum(m[0]==k for m in ids)
        g = count(active,'G')
        stations = [m for m in installed if m[0]=='P']
        producers = [m for m in active if m[0]=='P']
        # Tanks and battery are sized by installed units, even during isolation.
        demand_o = n*Q('.83')*HOURS/24
        output_o = min(count(active,'O')*HOURS,260+180*count(installed,'O')-oxygen+demand_o)
        oxygen += output_o-demand_o
        check(oxygen>=0, 'Unsupported oxygen shortfall')
        net = 20*n*(1-rate)+Q('1.5')*g
        mined = min(count(active,'I')*32,800+400*count(installed,'I')-water+net)
        supplied_primary = min(water+mined,net)
        water += mined-supplied_primary
        loads = dict(residents=n*(33+13*dust), standby=6*len(installed), greenhouse=120*g,
                     oxygen=12*output_o, water=Q('2.2')*mined)
        demand = sum(loads.values())
        thermal = 40*HOURS*Q('.86')
        pv = Q('114.4')*(1-dust)
        unit = thermal+pv
        generation = unit*len(producers)
        cap = 1200*(1+len(stations))
        draw = demand-generation
        remainder = energy-draw
        check(remainder>=0 and row['ledger']['energy']['shortfall']==0,
              f'Sol {t} insufficient energy for recorded production')
        spill = max(0,remainder-cap)
        close = remainder-spill
        expected = dict(open=energy,delivered=0,produced=generation,recycled=0,demand=demand,
                        used=demand,loss=0,spill=spill,close=close,shortfall=0,cap=cap)
        checks = [(f'energy_{key}',row['ledger']['energy'][key],v) for key,v in expected.items()]
        checks += [(f'powerLoads_{key}',row['powerLoads'][key],v) for key,v in loads.items()]
        checks += [('water_produced',row['ledger']['water']['produced'],mined),
                   ('oxygen_produced',row['ledger']['oxygen']['produced'],output_o),
                   ('water_close',row['ledger']['water']['close'],water),
                   ('oxygen_close',row['ledger']['oxygen']['close'],oxygen),
                   ('basePower',row['basePower'],len(producers)*thermal),
                   ('solar',row['solar'],len(producers)*pv),('dust',row['dust'],dust)]
        for field,actual,wanted in checks:
            err = abs(actual-wanted)
            if ledger is not None:
                check(int(ledger[t-1]['sol'])==t,'CSV day mismatch')
                err = max(err,abs(Q(ledger[t-1][field])-wanted))
            check(err<=EPS,f'Sol {t} {field} discrepancy')
            max_error=max(max_error,err)
        schedule.append(dict(sol=t,installed=stations,online=producers,unit=unit,cap=cap,load=demand,
                             generated=generation,open=energy,close=close,spill=spill,draw=draw))
        energy=close
        scale=math.lcm(scale,unit.denominator,demand.denominator)
    keys=('unit','cap','load','generated','open','close','spill','draw')
    for day in schedule:
        for key in keys:
            value=day[key]*scale
            check(value.denominator==1,'Energy unit is not integral')
            day[key]=int(value)
    return schedule,scale,max_error


def interval_bound(days, unit):
    """Expand the capped battery recursion over all contiguous intervals."""
    totals=[0]
    caps=[1200*unit]
    best=minimum=None
    ratio_num,ratio_den=0,1
    count=0
    initial_required=0
    for t,d in enumerate(days,1):
        totals.append(totals[-1]+d['draw'])
        caps.append(d['cap'])
        initial_required=max(initial_required,totals[-1])
        day_bound=caps[t]
        for j in range(t):
            delta=totals[t]-totals[j]
            margin=caps[j]-delta
            count+=1
            if best is None or delta>best:
                best,segment=delta,(j+1,t)
            if minimum is None or margin<minimum:
                minimum,tight=margin,(j+1,t)
            if delta*ratio_den > ratio_num*caps[j]:
                ratio_num,ratio_den,scale_segment=delta,caps[j],(j+1,t)
            day_bound=min(day_bound,margin)
        check(day_bound==d['close'], f'Sol {t} interval proof differs from battery ledger')
    check(count==len(days)*(len(days)+1)//2 and minimum>=0, 'Interval test failed')
    # Check both limiting stores by direct replay. The constant-size
    # battery starts full. The variable-capacity case keeps actual caps.
    def reserve_test(initial,constant_cap=None):
        battery=initial
        for day in days:
            remaining=battery-day['draw']
            if remaining<0:
                return False
            battery=min(day['cap'] if constant_cap is None else constant_cap,remaining)
        return True
    check(reserve_test(initial_required) and (initial_required==0 or not reserve_test(initial_required-1)),
          'Minimum initial energy did not bind')
    check(reserve_test(best,best) and (best==0 or not reserve_test(best-1,best-1)),
          'Constant battery bound did not bind')
    scale=Q(ratio_num,ratio_den)
    # Keep initial energy and every installed capacity at the same fraction.
    # Integer cross-products establish exact equality and strict failure.
    def supports(num,den):
        battery=caps[0]*num
        for day in days:
            available=battery-day['draw']*den
            if available<0:
                return False
            battery=min(day['cap']*num,available)
        return True
    check(supports(scale.numerator,scale.denominator),'Scale boundary not feasible')
    if scale>0:
        check(not supports(scale.numerator*1000000-1,scale.denominator*1000000),'Scale not tight')
    worst=min(days,key=lambda d:d['close'])
    single=max(days,key=lambda d:d['draw'])
    return dict(intervalsChecked=count,allMet=True,maximumCumulativeDeficitKWh=Q(best,unit),
                minimumFullConstantBatteryKWh=Q(best,unit),
                maximumDeficitStartSol=segment[0],maximumDeficitEndSol=segment[1],
                minimumInitialEnergyKWh=Q(initial_required,unit),
                minimumIntervalReserveKWh=Q(minimum,unit),minimumReserveInterval=list(tight),
                lowestClosingEnergyKWh=Q(worst['close'],unit),lowestClosingSol=worst['sol'],
                peakOneDayDeficitKWh=Q(single['draw'],unit),peakOneDayDeficitSol=single['sol'],
                minimumProportionalStorageFraction=str(scale),minimumProportionalStoragePercent=100*scale,
                proportionalStorageBindingInterval=list(scale_segment) if scale else None)


def single_day_limits(days, unit):
    """Required residual charge to protect all following observed demand."""
    n=len(days)
    later=[0]*(n+1)
    for i in range(n-1,-1,-1):
        later[i]=max(0,days[i]['draw']+later[i+1])
        check(later[i]<=days[i]['open'], 'Recorded charge cannot cover suffix')
    results=[]
    for i,d in enumerate(days):
        online=len(d['online'])
        charge_before_spill=d['open']-d['draw']
        slack=charge_before_spill-later[i+1]
        same_day=min(online,charge_before_spill//d['unit'])
        safe=min(online,slack//d['unit'])
        check(0<=safe<=same_day,'Single-day headroom')
        check(safe*d['unit']<=slack and (safe==online or (safe+1)*d['unit']>slack),
              'Single-day loss boundary failed')
        # All power cut from i for successive *observed* days. The next
        # unaltered day must still have enough charge to cover its suffix.
        stock=d['open']
        safe_days=0
        for j in range(i,n):
            stock-=days[j]['load']
            if stock<later[j+1]:
                break
            safe_days+=1
        censored=(i+safe_days==n)
        results.append(dict(sol=i+1,online=online,openingKWh=Q(d['open'],unit),
                            generatedKWh=Q(d['generated'],unit),demandKWh=Q(d['load'],unit),
                            closingKWh=Q(d['close'],unit),netDrawKWh=Q(d['draw'],unit),
                            requiredAfterTodayKWh=Q(later[i+1],unit),
                            maxAdditionalOneSolLossKWh=Q(min(slack,d['generated']),unit),
                            extraUnitsOffForTodayOnly=same_day,extraUnitsOffWithoutLaterShortfall=safe,
                            fullBlackoutVerifiedSols=safe_days,fullBlackoutCensored=censored,
                            maxFullBlackoutSols=None if censored else safe_days))
    return results


def fault_limits(event, days, unit):
    """Replace this event alone by a fixed subset outage, varying duration."""
    begin=event['start']-1
    last=min(len(days),event['end'])
    original=[k for k in event['targets'] if k.startswith('P')]
    pool=original+[k for k in days[begin]['online'] if k not in original]
    check(set(pool)==set(days[begin]['installed']), 'Multiple simultaneous P faults at event start')
    period=days[begin:last]
    check(period and set(original)<=set(days[begin]['installed']), 'Unknown P fault')
    for d in period:
        check(set(original)==set(d['installed'])-set(d['online']), 'Additional P fault in window')
    duration=last-begin
    covered=len(days)-begin
    def experiment(count,length):
        check(0<=length<=covered, 'Trial exceeds sealed days')
        missing=set(pool[:count])
        battery=days[begin]['open']
        least=battery
        for i in range(begin,len(days)):
            d=days[i]
            active=set(d['online'])
            if i<last:
                active.update(original)
            if i<begin+length:
                active.difference_update(missing)
            remaining=battery+len(active)*d['unit']-d['load']
            if remaining<0:
                return dict(full=False,firstShortfallSol=i+1,firstUnservedKWh=Q(-remaining,unit))
            battery=min(d['cap'],remaining)
            least=min(least,battery)
            if length==duration and count==len(original):
                check(battery==d['close'],'Actual fault replay differs')
        return dict(full=True,firstShortfallSol=None,firstUnservedKWh=0,
                    minimumSinceOpeningKWh=Q(least,unit))
    profiles=[]
    for count in range(1,len(pool)+1):
        left,right=0,covered
        while left<right:
            midpoint=(left+right+1)//2
            if experiment(count,midpoint)['full']:
                left=midpoint
            else:
                right=midpoint-1
        edge=experiment(count,left)
        check(edge['full'],'Whole-day fault duration boundary')
        past=experiment(count,left+1) if left<covered else None
        check(past is None or not past['full'],'Duration boundary not tight')
        profiles.append(dict(offCount=count,targets=pool[:count],verifiedSols=left,
                             maxDurationSols=left if left<covered else None,delayCensored=left==covered,
                             firstFailureOneSolLonger=past,atObservedDuration=experiment(count,duration)))
    restored=next((d for d in days[last:] if set(original)<=set(d['online'])),None)
    full=next((d for d in days[last:] if d['close']==d['cap']),None)
    previous=days[begin]['open']
    low=min(period,key=lambda d:d['close'])
    prior=next((d for d in days[last:] if d['close']>=previous),None)
    return dict(id=event['id'],start=begin+1,through=last,targets=original,observedDurationSols=duration,
                restoredSol=restored['sol'] if restored else None,minimumSol=low['sol'],
                minimumKWh=Q(low['close'],unit),openingKWh=Q(previous,unit),
                peakDrawdownKWh=Q(previous-low['close'],unit),
                generationUnavailableKWh=Q(sum(len(original)*d['unit'] for d in period),unit),
                firstReturnToPriorStockSol=prior['sol'] if prior else None,firstFullSol=full['sol'] if full else None,
                maximumConcurrentOutagesForObservedDuration=max([0]+[p['offCount'] for p in profiles
                    if p['atObservedDuration']['full']]),durationLimits=profiles)


def analyse(src, through=None):
    check(sha(src['SPEC.md'])==SPEC, 'Unreviewed SPEC')
    base=json.loads(src['data/state.json'],parse_float=Q)
    ledger=list(csv.DictReader(io.StringIO(src['data/ledger.csv'].decode('utf-8-sig'))))
    n=len(base['days'])
    check(n==len(ledger) and 1<=n<=1000 and (through is None or n==through),'Wrong sealed length')
    check(base['seed']==240919 and base['recovery']==Q('.93') and
          all(d['feasible'] for d in base['days']), 'Expected a fully supplied baseline')
    check(all(1<=e['start']<=n for e in base['events']),'Future event in input')
    scenarios={'base93':base}
    if 'variant.json' in src:
        other=json.loads(src['variant.json'],parse_float=Q)
        check(all(base[k]==other[k] for k in ('seed','modules','events','crew')) and
              len(other['days'])==n and other['recovery']==Q('.90'),'Not a matching single-variable trial')
        scenarios['comparison90']=other
    outputs={}
    for key,state in scenarios.items():
        days,unit,err=reconstruct(state,ledger if key=='base93' else None)
        bounds=interval_bound(days,unit)
        limits=single_day_limits(days,unit)
        faults=[fault_limits(e,days,unit) for e in base['events']
                if e['kind']=='fault' and any(k.startswith('P') for k in e['targets'])]
        outputs[key]=dict(recovery=state['recovery'],allResourcesSupplied=state['days'][-1]['feasible'],
                          arithmeticUnitKWh=str(Q(1,unit)),maximumInputError=err,
                          storage=bounds,faults=faults,daily=limits)
    return dict(schema='sol-power-1',throughSol=n,inputSha256={k:sha(b) for k,b in src.items()},
                units='日内发电、需电、未供电及储能均以 kWh 计。正净取电表示当日需动用电池。',
                method=[
                    '仅在已记录的日期内改变发电可用性。固定各情景的制氧、取冰、温室、居民和设备负载，停机不拆除独立电池。计算按有理数与整数作出判断。',
                    '净缺口 D = 需电 − 发电。若全供，日末储电 B = min(已装容量 C, 上日 B − D)。首日用 1200 kWh 期初电代替前日 C。',
                    '任一连续区间累计 D 必须不超过区间前日容量。逐段核全部约束，并把每个结束日的最紧上界与日账比较。全期最大累计缺口和全期最低日末储电可在不同日期。',
                    '等比例储能边界将所有电池容量和初存同乘一个比例。取各段累计 D 除以前日容量的最大正值。最小初存则保持各日原容量不变，取从第一日算起的最大累计 D。另测容量从首日起固定且满电时的最小电池，等于全期最大累计缺口。',
                    '从末日倒推后续满供所需储电。单日可再少发电量不超过当前发电量，也不超过当日结余在弃电前扣除后续必需储电的差额。',
                    'daily 每日表在原有故障上叠加试验，分别列仅顾当日与仍能支持余下已观测日期的额外停机路数。全停检验按当天起全部发电中断，结束后恢复原班表，原有故障若尚未解除仍会继续。',
                    'faults 中的持续时间试验整体替换选中故障，替换期结束即解除该故障。按故障原目标在前、其他已装机组在后的顺序选择停机组，保持其余日期与负载不变。逐档验证最长可满供时长和多停一天的首次缺口。',
                    'delayCensored 或 fullBlackoutCensored 为真时，已观察日期不足以给出上限。空值不代表无限期。未推算下一日。',
                    '停机和储能比例是条件试验，不是任务预测。没有模拟小时峰值、充放电功率、独立电池同时失效、负载削减或重排产量。若对照其他资源已欠供，电量通过仍不代表该情景可行。'],
                scenarios=outputs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--through',type=int,help='Require exact snapshot length')
    p.add_argument('--variant',type=Path,help='Optional matching 90 percent JSON')
    p.add_argument('--output',type=Path,help='JSON outside data/, default stdout')
    args=p.parse_args()
    files={k:ROOT/k for k in ('SPEC.md','data/state.json','data/ledger.csv')}
    if args.variant:
        files['variant.json']=args.variant
    src={k:p.read_bytes() for k,p in files.items()}
    result=analyse(src,args.through)
    payload=(json.dumps(result,default=float,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
    check(all(f.read_bytes()==src[k] for k,f in files.items()),'Source drift')
    if args.output is None:
        sys.stdout.buffer.write(payload)
        return
    out=args.output.resolve()
    check(out.suffix.lower()=='.json' and out not in {f.resolve() for f in files.values()} and
          ROOT/'data' not in out.parents and not args.output.is_symlink() and
          (not out.exists() or out.stat().st_nlink==1), 'Unsafe output')
    out.write_bytes(payload)
    check(out.read_bytes()==payload,'Readback mismatch')


if __name__=='__main__':
    main()
