#!/usr/bin/env python3
"""单独变动一批干粮的到货日和重量，保持所有人员、生产和其他物资不变。

python3 -B analysis/arrival-margin.py --out /path/to/new-or-previous-report-directory
python3 -B analysis/arrival-margin.py --inspect E08 432 806.5

仅 Python 3.9+ 标准库和本目录 cargo.py。所有区间含首尾，质量用 kg。
"""
import argparse
import csv
import hashlib
import io
import json
import re
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

import cargo

ROOT = Path(__file__).resolve().parent.parent
END = 1000
FILES = tuple(cargo.INPUTS)+('data/events.csv','data/modules.csv','data/crew.csv',
                             'analysis/cargo.py','analysis/arrival-margin.py')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def number(x,places=12):
    # Decimal rendering is for reading only. The exact unit and integer columns
    # or the fractions in JSON remain authoritative.
    value = Q(x)
    sign = '-' if value<0 else ''
    z = round(abs(value)*10**places)
    whole,part = divmod(z,10**places)
    return sign+str(whole)+('.'+str(part).zfill(places).rstrip('0') if part else '')


def record_csv(src):
    return list(csv.DictReader(io.StringIO(src.decode('utf-8-sig'))))


def inputs():
    src = {name:(ROOT/name).read_bytes() for name in FILES}
    events, plan, unit, error = cargo.baseline(src,END)
    ref, independent = cargo.analyse(src,END)
    external = [r for r in record_csv(src['data/events.csv']) if r['kind']=='supply']
    need_count = len(events)==len(external)==len(independent)==10
    require(need_count and all(e['id']==r['id'] and e['start']==int(r['start']) and
            e['food']==int(r['food']) and e['people']==int(r['people']) and
            r['targets']=='|'.join(e['targets']) for e,r in zip(events,external)), 'Arrival CSV disagreement')
    # Independent demand and harvest check from the CSV schedule. No inventory
    # inferred from binary64 is used for any binding comparison.
    crew = Counter(int(x['sol']) for x in record_csv(src['data/crew.csv']))
    green = Counter(int(x['sol'])+35 for x in record_csv(src['data/modules.csv']) if x['type']=='G')
    calendar = record_csv(src['data/events.csv'])
    storms = [e for e in calendar if e['kind']=='storm']
    require(not any('G' in e['targets'] for e in calendar if e['kind']=='fault'),'Growing areas offline')
    assert_scope = (sum(crew.values())==128 and sum(green.values())==12)
    require(assert_scope, 'Unexpected occupancy or greenhouse count')
    loads = {int(x['start']):int(x['food']) for x in external}
    people = mature = 0
    stock = 650*unit
    controls = []
    for t,(delivery,harvest,demand,closing) in enumerate(plan,1):
        people += crew[t]
        mature += green[t]
        dust = Q(0)
        for e in storms:
            start,pivot,end = [int(e[k]) for k in ('start','peak','end')]
            if start<=t<=end:
                dust = Q(e['peakDust'])*(Q(t-start+1,pivot-start+1) if t<=pivot
                                         else Q(end-t+1,end-pivot+1))
        kg = Q(637044575,1000000000)
        incoming = loads.get(t,0)*unit
        produced = (2*kg*(1-dust*Q(45,100))*mature)*unit
        used = kg*people*unit
        require((incoming,produced,used)==(delivery,harvest,demand),'CSV calendar flow '+str(t))
        step = int(incoming+produced-used)
        stock += step
        require(stock==closing,'CSV closing '+str(t))
        controls.append(step)
    hashes = {k:sha(v) for k,v in src.items()}
    return events,plan,unit,controls,independent,hashes,ref,error


class Arrivals:
    def __init__(self,e,plan,scale,control,reference):
        self.e,self.unit = e,scale
        self.id = e['id']
        self.s,self.kg = e['start'],e['food']
        self.ship = self.kg*self.unit
        self.closing = [650*scale]+[d[3] for d in plan]
        self.base_end = self.closing[-1]
        self.plan = plan
        self.flow = control[self.s-1:].copy()
        self.flow[0] -= self.ship
        self.start_stock = self.closing[self.s-1]
        # R(t) is cumulative unmet food by the end of day t if this cargo is
        # wholly removed. Each new record creates a breakpoint for the mass.
        self.gaps,self.breaks,self.milestones = [0]*self.s,[],[]
        for t in range(self.s,END+1):
            raw = self.ship-self.closing[t]
            if raw>self.gaps[-1]:
                self.breaks.append(raw)
                self.milestones.append(t)
            self.gaps.append(max(self.gaps[-1],raw))
        self.required = self.gaps[-1]
        self.first = self.milestones[0] if self.milestones else None
        self.binding = self.milestones[-1] if self.milestones else None
        self.ceil = -(-self.required//self.unit)
        self.last = self.first if self.first is not None else END
        self.censored = self.first is None
        self.audit = Counter()
        require(self.id==reference['id'] and self.required==reference['minimumRequiredKg']*scale
                and self.first==reference['firstShortfallIfOmittedSol']
                and self.last==reference['latestVerifiedArrivalSol']
                and self.ceil==reference['minimumWholeKg']
                and self.censored==reference['delayCensored']
                and (self.binding is None or self.binding==reference['windowEnd']),'Reference differs '+self.id)
        self.verified = (self.last-self.s+1)*(self.kg-self.ceil+1)
        self.cells = len(self.flow)*(self.kg+1)

    def exact(self,x):
        return Q(x,self.unit)

    def mass(self,x):
        return number(self.exact(x))

    def on_time_first(self,q):
        # An exact equality on a breakpoint is safe through that day.
        i = bisect_right(self.breaks,q)
        return self.milestones[i] if i<len(self.milestones) else None

    def infer(self,u,q):
        require(isinstance(u,int) and self.s<=u<=END and q>=0,'Outside observed dates or negative cargo')
        prior = self.gaps[u-1]
        first = self.first if prior>0 else self.on_time_first(q)
        missing = max(prior,self.required-q)
        signed = self.base_end-self.ship+q
        first_loss = self.ship-self.closing[first]-(q if first>=u else 0) if first else 0
        require((first is None)==(missing==0) and 0<=first_loss<=missing,'Initial shortage proof')
        return first,first_loss,missing,signed+missing

    def replay(self,u,q):
        # Separate daily stock from the CSV schedule. No cumulative-maximum
        # identity or knowledge of any breakpoint is used in this loop.
        stock = self.start_stock
        missed = first_gap = 0
        first = None
        for t,change in enumerate(self.flow,self.s):
            stock += change+(q if t==u else 0)
            if stock<0:
                if first is None:
                    first = t
                    first_gap = -stock
                missed -= stock
                stock = 0
        return first,first_gap,missed,stock

    def check(self,u,q,category):
        inferred = self.infer(u,q)
        observed = self.replay(u,q)
        require(observed==inferred, f'{self.id} {u} {q}: replay {observed} differs from {inferred}')
        self.audit[category] += 1
        self.audit['dailyStockUpdates'] += len(self.flow)
        return inferred

    def case(self,u,q):
        first,first_gap,missing,close = self.check(u,q,'examples')
        total_before = self.gaps[u-1]
        signed = close-missing
        rec = dict(batch=self.id,plannedSol=self.s,day=u,delaySols=u-self.s,
                   retainedKg=self.mass(q),requiredIfOnTimeKg=self.mass(self.required),
                   firstUnservedSol=first,firstUnservedKg=self.mass(first_gap),
                   missedBeforeArrivalKg=self.mass(total_before),
                   cumulativeUnservedKg=self.mass(missing),signedClosingKg=self.mass(signed),
                   physicalClosingKg=self.mass(close),fullThrough1000=first is None,
                   deadlineRightCensored=self.censored,shortageTimeRightCensored=first is None,
                   exactKg={k:str(self.exact(v)) for k,v in [('retained',q),('firstGap',first_gap),
                     ('cumulativeGap',missing),('actualStock',close),('signedClosing',signed)]})
        return rec

    def summary(self):
        return dict(batch=self.id,pad=self.e['targets'][0],arrivalSol=self.s,
            crewAsPlanned=self.e['people'],originalKg=self.kg,minimumKg=self.mass(self.required),
            minimumKgExact=str(self.exact(self.required)),minimumWholeKg=self.ceil,
            maximumReductionKg=self.mass(self.ship-self.required),
            requiredSharePercent=number(Q(100*self.required,self.ship),6),
            firstMissWithoutCargo=self.first,firstMissWithoutCargoKg=self.mass(self.gaps[self.first] if self.first else 0),
            latestVerifiedArrivalSol=self.last,verifiedDelaySols=self.last-self.s,
            maxDelaySols=None if self.censored else self.last-self.s,delayRightCensored=self.censored,
            bindingSol=self.binding,possibleDays=END-self.s+1,wholeKgDatePairs=self.cells,
            pairsFullThrough1000=self.verified,
            earliestFullWholeKg=self.ceil,latestFullWholeKg=self.kg,
            firstFullSol=self.s,lastFullSol=self.last)

    def bands(self):
        # Continuous q>=0, not just integer loads. Finite upper endpoints are
        # excluded because an exact stock of zero still serves the whole day.
        lower = 0
        for t,upper in zip(self.milestones,self.breaks):
            yield [self.id,self.s,self.last,self.mass(lower),self.mass(upper),lower,upper,self.unit,t,
                   'false','on_time_or_before_first_miss']
            lower = upper
        yield [self.id,self.s,self.last,self.mass(lower),'',lower,'',self.unit,'',
               'true','on_time_or_before_first_miss']
        if not self.censored and self.last<END:
            yield [self.id,self.last+1,END,'0','',0,'',self.unit,self.first,'false','too_late_at_any_mass']

    def outputs(self, dates, matrix, bands, max_kg):
        self.check(self.s,0,'omissions')
        for q in (0,self.ship,self.required,self.required+1,self.ship+self.unit):
            for u in sorted(set([self.s,self.last,END]+([self.last+1] if self.last<END else []))):
                first,first_gap,missing,close = self.check(u,q,'quantityDateCorners')
                replay = cargo.play(self.plan,self.unit,self.s,self.ship,u,q)
                require((replay['first'],replay['first_gap'],replay['missed'],replay['close'])==
                        (first,first_gap,missing,close),'Second replay differs')
                self.audit['existingDailyReplayChecks'] += 1
        # Every integer load gets a real replay, as does each possible full
        # shipment date. The matrix is additionally read back cell by cell.
        on_time = []
        for mass in range(self.kg+1):
            first,*_ = self.check(self.s,mass*self.unit,'wholeKgReplays')
            on_time.append(first or 0)
        delayed = [self.first or 0]*(self.kg+1)
        padded = ['']*(max_kg-self.kg)
        for b in self.bands():
            bands.writerow(b)
        for u in range(self.s,END+1):
            prior = self.gaps[u-1]
            first,gap,missed,close = self.check(u,self.ship,'fullShipmentDateReplays')
            require(missed==prior,'Full delivery cannot erase earlier hunger')
            for q in sorted({self.required,self.required+1,max(0,self.required-1),
                             self.ship//2,self.ship+self.unit}):
                self.check(u,q,'dateThresholdAndOverloadReplays')
            dates.writerow([self.id,self.s,u,u-self.s,self.kg,self.mass(prior),prior,self.unit,
                     self.mass(self.required) if not prior else '',self.ceil if not prior else '',
                     not bool(prior),first or '',self.mass(gap),self.mass(missed),self.mass(close),
                     self.censored,first is None,self.kg-self.ceil+1 if not prior else 0])
            matrix.writerow([self.id,self.s,u,u-self.s,self.kg]+(delayed if prior else on_time)+padded)


def plans(data):
    events,plan,unit,controls,refs = data[:5]
    return [Arrivals(e,plan,unit,controls,r) for e,r in zip(events,refs)]


def verify_matrix(path, items, max_kg):
    # Necessary-and-sufficient checks against the independent baseline for every
    # date and integer mass cell, including the exact zero-inventory boundary.
    result = {}
    with path.open(encoding='utf-8',newline='') as handle:
        reader = csv.reader(handle)
        head = next(reader)
        require(head[5:]==['kg_'+str(i) for i in range(max_kg+1)],'Mass columns')
        for item in items:
            s = item.s
            base = item.closing
            shipment = item.ship
            unit = item.unit
            lows = [None]*s
            lo = shipment
            for t in range(s,END+1):
                lo = min(lo,base[t])
                lows.append(lo)
            tested = safe = 0
            for u in range(s,END+1):
                row = next(reader)
                require(len(row)==len(head) and row[:5]==[item.id,str(s),str(u),str(u-s),str(item.kg)],
                        'Bad matrix record')
                vals = row[5:6+item.kg]
                require(not any(row[6+item.kg:]),'Out-of-domain quantity')
                prior_short = u>s and lows[u-1]<shipment
                for mass,val in enumerate(vals):
                    t = int(val)
                    q = mass*unit
                    if t==0:
                        if prior_short or lows[-1]+q<shipment:
                            raise ValueError('False service verdict')
                        safe += 1
                    elif t<u:
                        if t<s or base[t]>=shipment or (t>s and lows[t-1]<shipment):
                            raise ValueError('Wrong pre-delivery day')
                    else:
                        if t>END or prior_short or base[t]+q>=shipment or (t>s and lows[t-1]+q<shipment):
                            raise ValueError('Wrong post-delivery day')
                tested += len(vals)
            require(tested==item.cells and safe==item.verified,'Grid census')
            result[item.id] = dict(validCells=tested,fullySupplied=safe,withUnmetDemand=tested-safe)
        require(next(reader,None) is None,'Extra rows')
    return result


def verify_bands(path,items):
    rows = record_csv(path.read_bytes())
    seen = 0
    for item in items:
        series = [r for r in rows if r['batch']==item.id]
        previous = 0
        for r in series:
            left,right = int(r['firstArrivalSol']),int(r['lastArrivalSol'])
            lo = int(r['minTicksInclusive'])
            hi = int(r['maxTicksExclusive']) if r['maxTicksExclusive'] else None
            require(lo==previous and int(r['ticksPerKg'])==item.unit,'Band continuity')
            for u in {left,right}:
                for q in {lo,hi-1 if hi is not None else max(lo,item.ship+item.unit)}:
                    t,*_ = item.check(u,q,'continuousBandReplays')
                    require(str(t or '')==r['firstMissSol'],'Breakpoint date')
                    require((t is None)==(r['rightCensored']=='true'),'Band censoring')
                    seen += 1
            previous=hi if hi is not None else 0
        require(series[-1]['maxTicksExclusive']=='' and int(series[-1]['lastArrivalSol'])==END, 'Unbounded last interval')
    return dict(bands=len(rows),testedCorners=seen)


def report_text(items,samples,proof):
    rows = []
    for x in items:
        r = x.summary()
        delay = '≥ '+str(r['verifiedDelaySols'])+'，截尾' if x.censored else str(x.last-x.s)
        last = '至 1,000 仍可' if x.censored else str(x.last)
        omission = '期内无' if x.censored else f"{x.first} / {float(x.exact(x.gaps[x.first])):,.3f}"
        rows.append(f"| {x.id} | {x.s} | {x.kg:,} | {delay} | {last} | {omission} | "
                    f"{float(x.exact(x.required)):,.3f} | {x.ceil:,} | {float(100*Q(x.required,x.ship)):.2f}% |")
    table = '\n'.join(rows)
    rates = '\n'.join(f'| {a.id} | {a.s}–{a.last} | {a.ceil:,}–{a.kg:,} | {a.verified:,} |' for a in items)
    day_count = sum(len(a.flow) for a in items)
    min_delay = min((x for x in items if not x.censored),key=lambda a:a.last-a.s)
    max_pct = max(items,key=lambda a:Q(a.required,a.ship))
    max_mass = max(items,key=lambda a:a.required)
    trial = samples['E08_433_2700']
    return f"""# 干粮最迟何时到，才不会少一餐？

**给接驳安排留多少余地，先看 {min_delay.id}。** 原定第 {min_delay.s} 日的货，最晚可在第 {min_delay.last} 日用餐前收到，能延 {min_delay.last-min_delay.s} 个火星日。再迟 1 日，即使原定 {min_delay.kg:,} kg 全到，第 {min_delay.last} 日也已经少供 {float(trial['firstUnservedKg']):.3f} kg。这个限制来自库存。推迟的是一批干粮，船上人员照原计划入住。

**先说清“危险”的尺度。** 若看时间，E08 最紧。若比较必须保留的比例，{max_pct.id} 至少保留 {float(100*Q(max_pct.required,max_pct.ship)):.2f}%。若看绝对重量，{max_mass.id} 至少要 {float(max_mass.exact(max_mass.required)):,.3f} kg，按整公斤装货需 {max_mass.ceil:,} kg。可少装的公斤数最少的是 E02，整公斤最多减 740 kg。这些排序不等同于出事概率。

## 10 批货的两条边界

以下每行只改这一批。收货日和原定日均计在内，延误是两日之差。“不送首缺日 / kg”记录整批不送时首次欠供的日期和当天缺口。最低重量只适用于没有错过可行到货日的情况。表中小数取近似数，装整公斤请用向上取整列。

| 批次 | 原定日 | 原重 kg | 可延 sol | 最迟日 | 不送首缺日 / kg | 最低 kg | 整公斤至少 | 最低占比 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{table}

**末批 E18 不能写成“最多延 33 日”。** 第 967–1,000 日一共 34 个可观测到货日。即便此批完全不送，按原计划保留全部 16 名乘员，期末仍有 {float(samples['E18_1000_0']['physicalClosingKg']):,.3f} kg。只能确认延 33 日仍然供满，实际极限尚未观测到。这叫右删失。没有计算截点以后的日期。

## 货少和货迟，先影响哪一天？

- **送得及时，重量决定后面能撑到哪一天。** E08 在第 432 日餐前送到 807 kg，千日全供。若送 806 kg，则首次欠供在第 {samples['E08_432_806']['firstUnservedSol']} 日，累计少 {samples['E08_432_806']['cumulativeUnservedKg']} kg。只要到货日仍在第 377–432 日内，这两项结论分别不变。再如 E06 只送 1,000 kg，即使原日到货，也在第 {samples['E06_264_1000']['firstUnservedSol']} 日首次不足。
- **一旦错过，增加重量不能补回早先的餐次。** E08 即使改为第 433 日送 2,701 kg，首缺仍是第 432 日。那一天全体的缺口为 {samples['E08_433_2701']['firstUnservedKg']} kg。后面可能恢复供应，累计未供保留。
- **只看期末余额会作出错误决定。** 不送 E16 的 6,100 kg，按千日总量相减还多 {float(samples['E16_872_0']['signedClosingKg']):.3f} kg。实际第 958 日先缺，至第 966 日共有 {float(samples['E16_872_0']['cumulativeUnservedKg']):.3f} kg 没有发出去。E18 到来后能继续供餐，末日实仓为 {float(samples['E16_872_0']['physicalClosingKg']):.3f} kg。不能用当日实仓抵销过去没吃到的份额。
- **取整会改变决定。** E14 在原定日装 1,529 kg，第 {samples['E14_670_1529']['firstUnservedSol']} 日仍缺 {samples['E14_670_1529']['cumulativeUnservedKg']} kg。判断使用精确分数，表中的小数仅为阅读方便。

## 截点前哪些组合都供得上？

下表逐批列出全部可行组合的整公斤范围。任选本行所列的一天和一个重量，到第 1,000 日含当天都未出现欠供。其余批次仍按原日足量送达。若能称到小数，可把整公斤下限换成精确最低量。超过原重的部分不会使已错过的餐次恢复。

| 批次 | 可选到货日，含两端 | 可选重量 kg，含两端 | 可行日期与整公斤组合 |
|---|---:|---:|---:|
{rates}

共 {proof['matrix']['validCells']:,} 个有效格，其中 {proof['matrix']['fullySupplied']:,} 个在本期没有首次缺餐日。这些格子的“首次缺餐时间”都受观察终点截断，只有 E18 连“最迟到货日”也未观察到极限。0 kg 配上不同日期重复表示不送，组合数不能当作独立案例数或概率。每行的最低量不能同时执行，多批一起调整必须另核。

## 如何用自己的数字验算

1. 从原始日账取原到货日起每天的干粮收仓 B。设原货量为 Q，改成第 u 日送 q 千克。第 u 日前从 B 扣 Q，第 u 日起改扣 Q − q。第一个出现负差的日期就是首缺日。恰为零表示当天刚好供满。
2. 记 R 为全段「Q − B」的最大正差，无正差取零。记 L 为同一差额在第 u 日以前的最大正差。若 L 大于零，旧缺已发生，增载也无法避免。若 L 为零且 q ≥ R，则全期供满。末批没有正差，故 R = 0。
3. 累计未供取 L 与 R − q 的较大值。实际末仓等于原末仓 − Q + q + 累计未供。第一步的负差是按所有需求扣除后的账面差，真实库存不会记成负数。上述等式也适用于 q 高于原重的单批算术检查。

### 离线复算

在工程根目录执行以下任一命令。第一条只查看指定批次、到货日和重量，支持精确小数。第二条把本说明、4 份 CSV 和核验 JSON 写进指定文件夹。只用 Python 标准库及同目录 cargo.py。

    python3 -B analysis/arrival-margin.py --inspect E08 432 806.5
    python3 -B analysis/arrival-margin.py --out work/arrival

| 输出 | 用法 |
|---|---|
| arrival-summary.csv | 10 批最低量、精确分数、日期边界和两种删失口径。maxDelaySols 留空表示未观测到极限。 |
| arrival-days.csv | {day_count:,} 个批次与到货日，列送到前已累计未供、原重首缺及当日可行下限。无可行重量时下限留空。 |
| arrival-matrix.csv | 每行一个批次和到货日。kg_0 至 kg_6100 对应改送的整公斤数。正数为首缺日，0 表示期内全供。超出原重的单元格留空。 |
| arrival-bands.csv | 连续重量的全部分段。日期两端皆含，重量左含右不含。上端留空表示未设上限，首缺日留空表示期内全供。用 ticks 除以 ticksPerKg 可精确核对。 |
| arrival-proof.json | 输入及导出文件 SHA-256、全部格子回读、整数日账独立重放、区间端点及反例。 |

**证据边界**　数据来自 SPEC.md、data/state.json、四份原始 CSV 以及 analysis/cargo.py。原始状态的 SHA-256 为 {proof['inputs']['data/state.json']}。原账按每个火星日 88,775.244 秒、每人每地球日 0.62 kg 干粮换算。允许当天到货先于进餐、无仓容上限且无腐损。固定所有人员、其余物资、作物产量、风尘及设备日历。仅计算干粮收支，不改造货船或推算地火发射窗口。同日多批入库在算术上可相加，能否实际同时降落未经验证。模型只知道全体当日未供的干粮质量，不能据此确定少吃几餐、具体哪名成员受影响或营养后果。任何安全储备、分餐时点、仓容、损耗和实际减产要求都会改变边界。
"""


def check_out(out):
    out = out.resolve()
    require(all((ROOT/p).resolve() not in (out,*out.parents) for p in ('data','evidence','analysis','engine')),
            'Choose an independent output folder')
    out.mkdir(parents=True,exist_ok=True)
    for filename in ('arrival-days.csv','arrival-matrix.csv','arrival-bands.csv','arrival-summary.csv',
                     'arrival-proof.json','arrival-margin.md'):
        path = out/filename
        require(not path.is_symlink() and (not path.exists() or path.is_file() and path.stat().st_nlink==1),
                'Refuse linked outputs')
    return out


def generate(out,items,data):
    out = check_out(out)
    max_kg = max(a.kg for a in items)
    with (out/'arrival-days.csv').open('w',encoding='utf-8',newline='') as f1, \
         (out/'arrival-matrix.csv').open('w',encoding='utf-8',newline='') as f2, \
         (out/'arrival-bands.csv').open('w',encoding='utf-8',newline='') as f3:
        dates,matrix,bands = [csv.writer(f) for f in (f1,f2,f3)]
        index = ['batch','plannedSol','deliverySol','delaySols','originalKg']
        dates.writerow(index+['missedBeforeArrivalKg','missedBeforeArrivalTicks','ticksPerKg',
            'requiredKgIfPossible','minimumWholeKgIfPossible','anyMassFeasible',
            'firstMissAtOriginalKg','firstGapAtOriginalKg','cumulativeGapAtOriginalKg','closingAtOriginalKg',
            'delayBoundRightCensored','firstMissTimeRightCensoredAtOriginalKg','fullySuppliedGridCount'])
        matrix.writerow(index+['kg_'+str(i) for i in range(max_kg+1)])
        bands.writerow(['batch','firstArrivalSol','lastArrivalSol','minimumKgInclusive','maximumKgExclusive',
            'minTicksInclusive','maxTicksExclusive','ticksPerKg','firstMissSol','rightCensored','case'])
        for a in items:
            a.outputs(dates,matrix,bands,max_kg)
    summaries = [a.summary() for a in items]
    with (out/'arrival-summary.csv').open('w',encoding='utf-8',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=summaries[0].keys())
        writer.writeheader()
        writer.writerows(summaries)
    matrix = verify_matrix(out/'arrival-matrix.csv',items,max_kg)
    totals = {k:sum(r[k] for r in matrix.values()) for k in next(iter(matrix.values()))}
    bands = verify_bands(out/'arrival-bands.csv',items)
    date_data = record_csv((out/'arrival-days.csv').read_bytes())
    require(len(date_data)==sum(len(a.flow) for a in items),'Day file count')
    lookup = {a.id:a for a in items}
    for r in date_data:
        a = lookup[r['batch']]
        u = int(r['deliverySol'])
        result = a.infer(u,a.ship)
        require(str(result[0] or '')==r['firstMissAtOriginalKg'] and
                result[2]==int(r['missedBeforeArrivalTicks']) and
                (bool(r['minimumWholeKgIfPossible'])==(u<=a.last)),'Date file')
    cases = [('E08',432,806),('E08',432,807),('E08',433,2700),('E08',433,2701),
             ('E06',264,1000),('E14',670,1529),('E14',670,1530),('E16',872,0),
             ('E16',958,6100),('E16',959,6100),('E18',1000,0),('E18',1000,3000)]
    examples = {f'{key}_{u}_{q}':lookup[key].case(u,q*lookup[key].unit) for key,u,q in cases}
    require(examples['E08_432_806']['firstUnservedSol']==465 and
            examples['E08_432_807']['fullThrough1000'] and
            examples['E08_433_2700']['firstUnservedSol']==examples['E08_433_2701']['firstUnservedSol']==432 and
            examples['E18_1000_0']['fullThrough1000'],'Decision examples')
    require(totals==dict(validCells=13333526,fullySupplied=1962071,withUnmetDemand=11371455),
            'Whole-grid census changed')
    rejected = []
    for label,u,q in [('beforeOriginal',376,10),('outsideLedger',END+1,1),('negativeKg',377,-1)]:
        try:
            lookup['E08'].infer(u,q)
        except ValueError:
            rejected.append(label)
        else:
            raise ValueError('Accepted bad input '+label)
    audit = sum((a.audit for a in items),Counter())
    report = dict(schema='arrival-margin-1',throughSol=END,inputs=data[5],
        scenario='仅单批干粮日期与重量变化，人员、生产、其他班次和全部非粮物资照旧。无仓容限制，按日入库先于用餐。截点以后无观察。',
        definitions=dict(firstMissSol='首个当日干粮供给小于需求的 sol。矩阵以 0 表示观察期内无欠供。',
            censoring='有供至截点不等于未来不限期。E18 最晚可推迟时间未知，所有已供满组合的首缺时间均右删失。',
            quantity='kg。CSV 中的整数单位和精确分数用于判定，展示质量最多 12 位小数。',
            matrix='每一格使用原日末库存核截至首缺日前一天的最小余额和首缺日负差。每种整公斤量、所有日期另按实仓逐日重放。'),
        scaleTicksPerKg=data[2],maxOriginalDifferenceKg=float(data[7]),baselineCrossCheck=data[6],
        dates=len(date_data),matrix=totals,byBatch=matrix,bands=bands,independentReplays=dict(audit),
        perBatchTests={a.id:dict(a.audit) for a in items},summaries=summaries,
        rejectedInvalidInputs=rejected,examples=examples,
        allFullDeliveryDelayBoundsCensored=[a.id for a in items if a.censored],
        allWholeKgFirstMissTimesCensored=totals['fullySupplied'],passed=True)
    for name,digest in data[5].items():
        require(hash_file(ROOT/name)==digest,'Input changed during calculation '+name)
    (out/'arrival-margin.md').write_text(report_text(items,examples,report),encoding='utf-8')
    report['outputs']={name:hash_file(out/name) for name in ('arrival-days.csv','arrival-matrix.csv',
                      'arrival-bands.csv','arrival-summary.csv','arrival-margin.md')}
    path = out/'arrival-proof.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    require(json.loads(path.read_bytes())==report,'JSON readback')
    print(json.dumps(dict(passed=True,matrix=totals,dates=report['dates'],bands=bands,
                checks=report['independentReplays'],proofSha256=hash_file(path)),ensure_ascii=False))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--out',type=Path)
    group.add_argument('--inspect',nargs=3,metavar=('EVENT','ARRIVAL_SOL','CARGO_KG'))
    args = cli.parse_args()
    data = inputs()
    trials = plans(data)
    if args.inspect:
        name,when,mass = args.inspect
        selected = next((v for v in trials if v.id==name.upper()),None)
        if not (selected and re.fullmatch(r'[0-9]{1,4}',when) and selected.s<=int(when)<=END and
                re.fullmatch(r'[0-9]{1,20}(?:\.[0-9]{1,24})?',mass)):
            cli.error('Give a supply event, an observed day on or after it, and a nonnegative decimal mass in kg.')
        print(json.dumps(selected.case(int(when),Q(mass)*selected.unit),ensure_ascii=False,indent=2))
    else:
        generate(args.out,trials,data)


if __name__=='__main__':
    main()
