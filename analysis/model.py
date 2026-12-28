"""Independent stock-and-flow reconstruction for offline spreadsheet caches.

Inputs are the commissioned-module and event records only. The JS days are
held out for cross-checks. No temporal extrapolation beyond the input snapshot.
"""
from math import pi, sin

TERMS = ('open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap')
SHEETS = {'oxygen':'氧气','water':'用水','food':'干粮','energy':'供电'}
PARAMS = [
    # C6 onwards. The scientific references point to evidence for scale only.
    ('试验回收率',.90,'比例','反事实','仅此项随对照改变，缺口按实供量计算。','S18'),
    ('基准回收率',.93,'比例','情景','居民用水回收，不含温室净补水。','S18'),
    ('平均太阳日',88775.244,'秒/sol','天文','按平均太阳日换算地球日耗量。','S01'),
    ('季节年',668.5921,'sol','天文','采用回归年，线性季节钟忽略公转变速。','S01'),
    ('起始季节角',42,'度','情景','从北半球春分起算。','S07'),
    ('首批居民',4,'人','情景','首日到达，后续按事件入册。',''),
    ('帐篷床位',4,'床/顶','情景','仅计算常住床位。',''),
    ('居住舱床位',12,'床/舱','情景','洞内避难站不重复计床。',''),
    ('氧日耗',.83,'kg/人/d','参考','人体地球日耗量。','S17'),
    ('干粮日耗',.62,'kg/人/d','参考','干物质口粮，食物水分单列。','S17'),
    ('居民循环水',20,'kg/人/sol','情景','包含饮水、备餐、卫生与清洁。','S17'),
    ('温室净补水',1.5,'kg/座/sol','情景','已扣除温室内部冷凝回收。',''),
    ('单站制氧',1,'kg/h','情景','按大气电解放大，非火星实验实绩。','S16'),
    ('制氧单耗',12,'kWh/kg','情景','含净化与压缩用电。','S16'),
    ('单矿取水',32,'kg/sol','情景','出厂净水，假定已查明矿点。','S14'),
    ('取水单耗',2.2,'kWh/kg','情景','含提取、净化与输送。','S14'),
    ('温室成熟期',35,'sol','情景','从接通到首收，试种期也耗水耗电。','S19'),
    ('成熟温室日产',2,'人份/座/sol','情景','按 100 平方米有效冠层折算。','S19'),
    ('满尘减产率',.45,'比例','情景','随遮光强度线性减产。','S08'),
    ('单站基荷',40,'kWe','设计','远端供电等级，未在火星实证。','S12'),
    ('电源有效率',.86,'比例','情景','含可利用率与输电余量。',''),
    ('单站光伏面积',200,'平方米','情景','按有效受光面积。',''),
    ('光电效率',.22,'比例','情景','相对于面板所受日辐照量。',''),
    ('晴日辐照量',2.6,'kWh/平方米/sol','情景','面板日能量，与大气顶瞬时通量分开。','S06'),
    ('居民负载',33,'kWh/人/sol','情景','含生活与生命支持。',''),
    ('风尘附加热控',13,'kWh/人/sol','情景','按全场额外遮光强度折算。','S09'),
    ('模块待机',6,'kWh/座/sol','情景','含故障隔离但已装模块。',''),
    ('温室负载',120,'kWh/座/sol','情景','含热控、循环与补光。',''),
    ('初始氧',180,'kg','预置','首日只记一次。',''),
    ('初始水',450,'kg','预置','首日只记一次。',''),
    ('初始干粮',650,'kg','预置','后续仅接驳事件向基地交付。',''),
    ('初始储电',1200,'kWh','预置','首船带入。',''),
    ('初始氧容',260,'kg','情景','初始氧仓容量。',''),
    ('单站增氧容',180,'kg/站','情景','按已装制氧站数。',''),
    ('初始水容',800,'kg','情景','初始水仓容量。',''),
    ('单矿增水容',400,'kg/站','情景','按已装水冰矿数。',''),
    ('初始电容',1200,'kWh','情景','首船蓄电池的储能容量。',''),
    ('单站增电容',1200,'kWh/站','情景','断开母线仍可独立放电。',''),
    ('温度代理基准',-55,'°C','参考','全球概述，场址温度为推算。','S04'),
    ('季节温度振幅',17,'°C','情景','正弦近似。',''),
    ('全尘温降',6,'°C','情景','最大额外温降。',''),
    ('绝对误差上限',.00001,'原单位','规格','逐日与 JS 基准对照。',''),
]
P = {i: row[1] for i, row in enumerate(PARAMS, 6)}
assert len(PARAMS) == 42 and P[47] == .00001

def run(state, trial=False, rate=None):
    """Compute a second numeric implementation from only the published inputs."""
    p = P.copy()
    r = rate if rate is not None else p[6 if trial else 7]
    assert 0 <= r <= 1
    day, hr = p[8] / 86400, p[8] / 3600
    people = p[11]
    stocks = dict(zip(SHEETS, (p[34], p[35], p[36], p[37])))
    cumulative = {k: 0 for k in SHEETS}
    rows = []
    for i in range(1, len(state['days']) + 1):
        modules = [m for m in state['modules'] if m['sol'] <= i]
        ev = [e for e in state['events'] if e['start'] <= i <= e['end']]
        arrivals = sum(e['people'] for e in ev if e['start'] == i)
        food = sum(e['food'] for e in ev if e['start'] == i)
        people += arrivals
        disabled = [id for e in ev if e['kind'] == 'fault' for id in e['targets']]
        installed = {t: sum(m['type'] == t for m in modules) for t in 'THGIPO'}
        out = {t: sum(id[0] == t for id in disabled) for t in 'IPO'}
        active = {t: installed[t] - out.get(t, 0) for t in installed}
        mature = sum(m['type'] == 'G' and i >= m['sol'] + p[22] for m in modules)
        dust = sum(e['peakDust'] * min((i-e['start']+1)/(e['peak']-e['start']+1),
                       (e['end']-i+1)/(e['end']-e['peak']+1)) for e in ev if e['kind'] == 'storm')
        angle = (p[10] + 360 * (i-1) / p[9]) % 360
        temp = p[44] + p[45] * sin(pi * angle / 180) - p[46] * dust
        caps = {'oxygen':p[38]+installed['O']*p[39], 'water':p[40]+installed['I']*p[41],
                'food':None, 'energy':p[42]+installed['P']*p[43]}
        lim_o, lim_w = active['O']*hr*p[18], active['I']*p[20]
        power_base = active['P']*hr*p[25]*p[26]
        power_pv = active['P']*p[27]*p[28]*p[29]*(1-dust)
        fixed = people*(p[30]+dust*p[31]) + len(modules)*p[32] + active['G']*p[33]
        o_demand = people*p[14]*day
        o_output = min(lim_o, caps['oxygen']-stocks['oxygen']+o_demand)
        residents, crops = people*p[16], active['G']*p[17]
        w_net = crops + residents*(1-r)
        w_output = min(lim_w, caps['water']-stocks['water']+w_net)
        water_in = stocks['water'] + w_output
        irrigated = min(crops, water_in)
        resident_used = residents if r == 1 else min(residents,(water_in-irrigated)/(1-r))
        food_output = mature*p[23]*p[15]*day*(1-p[24]*dust)
        p_demand = fixed+o_output*p[19]+w_output*p[21]
        ledger = {}
        for key, prod, demand in [('oxygen',o_output,o_demand),('water',w_output,residents+crops),
                                   ('food',food_output,people*p[15]*day),('energy',power_base+power_pv,p_demand)]:
            initial = stocks[key]
            cargo = food if key == 'food' else 0
            recycled = r * resident_used if key == 'water' else 0
            available = initial + prod + cargo + recycled
            used = resident_used + irrigated if key == 'water' else min(demand, available)
            spill = 0 if key == 'food' else max(0, available-used-caps[key])
            end = available - used - spill
            gap = demand - used
            cumulative[key] += gap
            ledger[key] = dict(zip(TERMS,(initial,cargo,prod,recycled,demand,used,0,spill,end,gap,caps[key])))
            stocks[key] = end
        row = dict(sol=i, population=people, moduleCount=len(modules),
                   beds=installed['T']*p[12]+installed['H']*p[13], active=active, out=out,
                   mature=mature, dust=dust, delivered=food, caps=caps, solar=power_pv, basePower=power_base,
                   fixed=fixed, ls=angle, temp=temp, oxygenCapacity=lim_o, waterCapacity=lim_w,
                   arrivals=arrivals, ledger=ledger, residents=resident_used, crops=irrigated,
                   net=w_net, cumulative=cumulative.copy())
        rows.append(row)
    return rows
