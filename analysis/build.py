#!/usr/bin/env python3
"""Build the portable, formula-driven OpenDocument workbook with Python 3.9+."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from model import P, PARAMS, SHEETS, TERMS, run
from ods import Cell, Table, col, f, n, t, write_ods

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / 'data' / 'state.json'
OUTPUT = BASE / 'SOL-1000.ods'
F = {k: col(3+i) for i,k in enumerate(TERMS)}
TITLES = ['期初','到货','生产','回收','需求','实供','损失','溢出','期末','缺口','容量']
SUMMARY_FIELDS = {
    'sol':('B','Sol'), 'population':('C','居民'), 'moduleCount':('D','模块'), 'beds':('E','床位'),
    'mature':('J','成熟温室'), 'dust':('K','遮光率'), 'solar':('P','光伏 kWh'),
    'basePower':('Q','基荷 kWh'), 'ls':('S','季节角 °'), 'temp':('T','温度 °C'),
    'oxygenCapacity':('U','氧 kg/sol'), 'waterCapacity':('V','水 kg/sol')}
UNITS = {'oxygen':'kg', 'water':'kg', 'food':'kg', 'energy':'kWh'}

def ref(k):
    return '参数!$C$' + str(k)

def checked(expr, val, style='num', trial=False):
    ok = '参数!$G$6' if trial else '参数!$G$7'
    return f('IF(' + ok + '=1;' + expr + ';"缺参数")', val, style)

def striping(row, fmt):
    return fmt + ('Alt' if row % 2 else '')

def sources():
    text = (BASE.parent / 'SOURCES.md').read_text(encoding='utf-8')
    return dict(re.findall(r'^\| (S\d+) .*?\]\((https?://[^)]+)\)', text, re.M))

def parameters():
    evidence = sources()
    s = Table('参数',[4.1,3.25,3.55,2.4,9.5,2.4,2.3],
              '参数与证据', 'C6 为单项试验。其他值沿用工程规格，各项来源说明见 SOURCES.md。',
              header=['变量','数值','单位','依据','口径','有效 1','来源'])
    for no, (name, value, unit, kind, note, citation) in enumerate(PARAMS, 6):
        fmt = ('pct' if unit == '比例' else 'raw' if no == 47 else
               'int' if isinstance(value, int) else 'num')
        if no == 9: fmt = 'raw'
        c = Cell(value, 'input', validation='rate_range') if no == 6 else n(value, fmt)
        if no == 6:
            good = 'AND(COUNT(C6)=1;C6>=0;C6<=1;G7=1)'
        elif no == 7:
            good = 'AND(COUNT(C7:C47)=41;MIN(C7:C43)>=0;MIN(C45:C47)>=0;C7<=1;C8>0;C9>0;C24<=1;C26<=1;C28<=1;C47>0)'
        else:
            good = f'COUNT(C{no})=1'
        link = Cell(citation, 'link', link=evidence[citation]) if citation else 'SPEC'
        s.row([name,c,unit,kind,note,f(f'IF({good};1;0)',1,'int'),link],.69)
    s.row(['地球日换算',f('C8/86400',P[8]/86400,'raw'),'d/sol','推算','24 小时为 1 个地球日。'])
    s.row(['小时换算',f('C8/3600',P[8]/3600,'raw'),'h/sol','推算','按平均太阳日换算连续设备的产量。'])
    return s

def modules_and_events(state):
    modules = Table('投产',[3.6,3.2,3.4,6.3,4.5], '设施投产顺序',
                    '编号与日期来自引擎模块表。故障不注销已安装的仓储。',
                    header=['编号','类型','投运 sol','构筑物','累计模块'])
    for i,m in enumerate(state['modules'],6):
        modules.row([m['id'],m['type'],n(m['sol'],'int'),m['name'],f(f'COUNT(D$6:D{i})',i-5,'int')])
    events = Table('事件',[2.45,2.9,2.3,2.3,2.3,5,2.65,3.1,2.7,2.4,2.4,2.4,6.8,14.6],
                   '事件与生效区间','剧本事件按首末日计。到货仅以首日入账，P、I、O 指受影响的设备类别。',
                   header=['编号','类型','首日','峰日','末日','目标编号','增员','干粮 kg','峰值遮光','停 P','停 I','停 O','事件','作用'])
    labels = {'fault':'故障','storm':'尘暴','supply':'接驳','expansion':'扩建'}
    for i,e in enumerate(state['events'],6):
        targets = e['targets'] if e['kind']=='fault' else []
        counts = [sum(id[0]==typ for id in targets) for typ in 'PIO']
        events.row([e['id'],labels[e['kind']],*[n(e[k],'int') for k in ('start','peak','end')],
                    ' / '.join(e['targets']),n(e['people'],'int'),n(e['food'],'int'),n(e.get('peakDust',0),'pct'),
                    *[n(x,'int') for x in counts], e['title'].replace(' · ',' '), t(e['description'],'wrap')], 1.55)
    return modules, events

def operations(state, rows):
    s = Table('运行',[2.15,2.15,2.15,2.15,2.2,2.2,2.2,2.2,2.7,2.7,3.2,3.2,3.2,3.4,3.3,3.3,
                       3.5,3.2,3.2,3.5,3.5,2.4,2.4,2.4,2.4],
              '逐日运行条件','P 配电，I 采冰，O 制氧，G 温室。在线数扣除停机，仓容按安装数计算。',
              header=['Sol','居民','模块','床位','在线 P','在线 I','在线 O','温室 G','成熟 G','遮光率','到粮 kg',
                      '氧容 kg','水容 kg','电容 kWh','光伏 kWh','基荷 kWh','固定 kWh','季节角 °','温度 °C',
                      '氧 kg/sol','水 kg/sol','停 P','停 I','停 O','增员'])
    m_last = len(state['modules'])+5
    e_last = max(6,len(state['events'])+5)
    def mr(k): return f'投产!${k}$6:${k}${m_last}'
    def er(k): return f'事件!${k}$6:${k}${e_last}'
    storms = [i for i,e in enumerate(state['events'],6) if e['kind'] == 'storm']
    for j,d in enumerate(rows,6):
        q = f'B{j}'
        def count(typ, maturity=''):
            return f'SUMPRODUCT(({mr("C")}="{typ}")*({mr("D")}<={q}{maturity}))'
        def deliveries(k):
            return f'SUMPRODUCT(({er("D")}={q})*{er(k)})'
        def fault(k):
            return f'SUMPRODUCT(({er("D")}<={q})*({er("F")}>={q})*{er(k)})'
        storm_pieces = []
        for k in storms:
            a, b, c, peak = [f'事件!${letter}${k}' for letter in 'DEFJ']
            storm_pieces.append(f'IF(AND({q}>={a};{q}<={c});{peak}*MIN(({q}-{a}+1)/({b}-{a}+1);({c}-{q}+1)/({c}-{b}+1));0)')
        dust = '+'.join(storm_pieces) or '0'
        n0 = ref(11) if j == 6 else 'C' + str(j-1)
        active, caps, out = d['active'], d['caps'], d['out']
        def i(expr, value, fmt='int'): return checked(expr, value, striping(j,fmt))
        s.row([
            f('ROW()-5',d['sol'],'key'),
            i(f'{n0}+Z{j}',d['population']),
            i(f'SUMPRODUCT(({mr("D")}<={q})*1)',d['moduleCount']),
            i(f'{count("T")}*{ref(12)}+{count("H")}*{ref(13)}',d['beds']),
            *[i(f'{count(k)}-{off}{j}',active[k]) for k,off in zip('PIO','WXY')],
            i(count('G'),active['G']),i(count('G','-'+ref(22)),d['mature']),
            i(dust,d['dust'],'pct'),i(deliveries('I'),d['delivered']),
            i(f'{ref(38)}+(H{j}+Y{j})*{ref(39)}',caps['oxygen']),
            i(f'{ref(40)}+(G{j}+X{j})*{ref(41)}',caps['water']),
            i(f'{ref(42)}+(F{j}+W{j})*{ref(43)}',caps['energy']),
            i(f'F{j}*{ref(27)}*{ref(28)}*{ref(29)}*(1-K{j})',d['solar'],'num'),
            i(f'F{j}*{ref(25)}*{ref(49)}*{ref(26)}',d['basePower'],'num'),
            i(f'C{j}*({ref(30)}+{ref(31)}*K{j})+D{j}*{ref(32)}+I{j}*{ref(33)}',d['fixed'],'num'),
            i(f'MOD({ref(10)}+360*(B{j}-1)/{ref(9)};360)',d['ls'],'num'),
            i(f'{ref(44)}+{ref(45)}*SIN(S{j}*PI()/180)-{ref(46)}*K{j}',d['temp'],'num'),
            i(f'H{j}*{ref(18)}*{ref(49)}',d['oxygenCapacity'],'num'),
            i(f'G{j}*{ref(20)}',d['waterCapacity'],'num'),
            *[i(fault(letter),out[k]) for k,letter in zip('PIO','KLM')],
            i(deliveries('H'),d['arrivals'])])
    return s

def ledger(key, rows):
    extra = {'oxygen':['制氧 kWh'], 'water':['居民实供','温室实供','取水 kWh','净需求'],
             'food':['自产减需求'], 'energy':['固定耗电','制氧耗电','取水耗电']}[key]
    unit = UNITS[key]
    notes = {'oxygen':'先按需求和仓容调度，未启动的产能不计溢出。氧源为大气中的二氧化碳。',
             'water':'温室先补水，居民回收量只按实际供水计。净需求为满足全部需求所需的补水量。',
             'food':'干粮按折算干重入账。接驳船自带库容，温室投运满成熟期后开始滚动收获。',
             'energy':'发电与用电同日结算。超出储能容量的部分记作溢出，未检验逐小时供电。'}
    s = Table(SHEETS[key], [2.1]+[3.15]*11+[3.4]*len(extra),
              SHEETS[key] + '日账（' + unit + '）', notes[key], header=['Sol'] + TITLES + extra)
    for j,d in enumerate(rows,6):
        x = d['ledger'][key]
        vals = d['ledger']
        init = ref(34 + list(SHEETS).index(key)) if j == 6 else 'K' + str(j-1)
        delivered = f'运行!L{j}' if key == 'food' else '0'
        produced = {
            'oxygen':f'MIN(运行!U{j};M{j}-C{j}+G{j})',
            'water':f'MIN(运行!V{j};M{j}-C{j}+Q{j})',
            'food':f'运行!J{j}*{ref(23)}*{ref(15)}*{ref(48)}*(1-{ref(24)}*运行!K{j})',
            'energy':f'运行!P{j}+运行!Q{j}'}[key]
        recycled = f'N{j}*{ref(7)}' if key == 'water' else '0'
        demand = {
            'oxygen':f'运行!C{j}*{ref(14)}*{ref(48)}',
            'water':f'运行!C{j}*{ref(16)}+运行!I{j}*{ref(17)}',
            'food':f'运行!C{j}*{ref(15)}*{ref(48)}',
            'energy':f'N{j}+O{j}+P{j}'}[key]
        used = f'N{j}+O{j}' if key == 'water' else f'MIN(G{j};SUM(C{j}:F{j}))'
        spill = '0' if key == 'food' else f'MAX(0;SUM(C{j}:F{j})-H{j}-I{j}-M{j})'
        cap = {'oxygen':'M','water':'N','food':None,'energy':'O'}[key]
        expressions = [init, delivered, produced, recycled, demand, used, '0', spill,
                       f'SUM(C{j}:F{j})-SUM(H{j}:J{j})', f'G{j}-H{j}', f'运行!{cap}{j}']
        data = [f(f'运行!B{j}',d['sol'],'key')]
        for term,expr in zip(TERMS,expressions):
            if term=='cap' and key=='food':
                data.append('自带库容')
            else:
                fmt = 'result' if term=='close' else striping(j,'num')
                data.append(checked(expr,x[term],fmt))
        if key == 'oxygen':
            data.append(checked(f'E{j}*{ref(19)}',x['produced']*P[19]))
        elif key == 'water':
            home = f'运行!C{j}*{ref(16)}'
            grow = f'运行!I{j}*{ref(17)}'
            data.extend([
                checked(f'IF({ref(7)}=1;{home};MIN({home};(C{j}+E{j}-O{j})/(1-{ref(7)})))',d['residents']),
                checked(f'MIN({grow};C{j}+E{j})',d['crops']),
                checked(f'E{j}*{ref(21)}',x['produced']*P[21]),
                checked(f'{home}*(1-{ref(7)})+{grow}',d['net'])])
        elif key == 'food':
            data.append(checked(f'E{j}-G{j}',x['produced']-x['demand']))
        else:
            data.extend([checked(f'运行!R{j}',d['fixed']),
                         checked(f'氧气!N{j}',vals['oxygen']['produced']*P[19]),
                         checked(f'用水!P{j}',vals['water']['produced']*P[21])])
        s.row(data)
    return s

def scenario(rows, alt):
    headers = ['Sol','期初水 kg','取水 kg','温室 kg','居民 kg','回收 kg','期末水 kg','欠水 kg','累计欠水 kg',
               '期初电 kWh','需电 kWh','弃电 kWh','期末电 kWh','欠电 kWh','累计欠电 kWh','基准水 kg','水差 kg',
               '用电差 kWh','溢水 kg','净需水 kg','累计状态']
    s = Table('回收对照',[2.1]+[3.4]*21, '单独改变回收率',
              '试验减基准。发生欠供后沿用原班表追踪缺口，后续生产量仅代表计划。',header=headers)
    for j,(raw,d) in enumerate(zip(rows,alt),6):
        w, p = d['ledger']['water'], d['ledger']['energy']
        w0, p0 = raw['ledger']['water'], raw['ledger']['energy']
        rate, home, grow = ref(6), f'运行!C{j}*{ref(16)}', f'运行!I{j}*{ref(17)}'
        wc, pc = d['cumulative']['water'], d['cumulative']['energy']
        def a(expr, value, style='num'):
            return checked(expr,value,striping(j,style) if style=='num' else style,trial=True)
        s.row([
            f(f'运行!B{j}',d['sol'],'key'),
            a(ref(35) if j==6 else f'H{j-1}',w['open']),
            a(f'MIN(运行!V{j};运行!N{j}-C{j}+U{j})',w['produced']),
            a(f'MIN({grow};C{j}+D{j})',d['crops']),
            a(f'IF({rate}=1;{home};MIN({home};(C{j}+D{j}-E{j})/(1-{rate})))',d['residents']),
            a(f'F{j}*{rate}',w['recycled']),
            a(f'C{j}+D{j}+G{j}-E{j}-F{j}-T{j}',w['close'],'result'),
            a(f'用水!G{j}-E{j}-F{j}',w['shortfall']),
            a(f'I{j}' if j==6 else f'J{j-1}+I{j}',wc,'result'),
            a(ref(37) if j==6 else f'N{j-1}',p['open']),
            a(f'供电!N{j}+供电!O{j}+D{j}*{ref(21)}',p['demand']),
            a(f'MAX(0;K{j}+供电!E{j}-L{j}-运行!O{j})',p['spill']),
            a(f'K{j}+供电!E{j}-L{j}+O{j}-M{j}',p['close'],'result'),
            a(f'MAX(0;L{j}-K{j}-供电!E{j})',p['shortfall']),
            a(f'O{j}' if j==6 else f'P{j-1}+O{j}',pc),
            a(f'用水!K{j}',w0['close']),
            a(f'H{j}-Q{j}',w['close']-w0['close']),
            a(f'L{j}-供电!G{j}',p['demand']-p0['demand']),
            a(f'MAX(0;C{j}+D{j}+G{j}-E{j}-F{j}-运行!N{j})',w['spill']),
            a(f'{home}*(1-{rate})+{grow}',d['net']),
            a(f'IF(OR(J{j}>{ref(47)};P{j}>{ref(47)});"欠供";"无欠供")',
              '欠供' if max(wc,pc)>P[47] else '无欠供','supply')])
    return s

def checks(state, rows):
    labels = [label for _,label in SUMMARY_FIELDS.values()]
    for key, title in SHEETS.items():
        labels.extend(title+label for label in TITLES[:10 if key=='food' else 11])
    raw = Table('原始',[2.15]+[3.65]*(len(labels)-1),'JS 原始日账',
                '只读基准。数量单位为 kg，电为 kWh，日序和表列来自 data/state.json。',header=labels)
    audit = Table('差异',[2.3,3.4,3.4,3.4,3.4,3.4,3.2,3.2,3.2,2.4],
                  '逐日差异','每组显示最大绝对误差。右侧逐行累计异常天数，末行即全程合计。',
                  header=['Sol','运行量差','氧差 kg','水差 kg','粮差 kg','电差 kWh','缺失数','最大绝对差','核对状态','累计异常'])
    for j,(d,source) in enumerate(zip(rows,state['days']),6):
        vals = []
        diffs = [[] for _ in range(5)]
        def field(sheet, column, calc, original, group, fmt='raw'):
            assert abs(calc-original) <= P[47], (j,sheet,column,calc,original)
            a = col(len(vals) + 2)
            diffs[group].append((f'ABS({sheet}!{column}{j}-原始!{a}{j})',abs(calc-original)))
            vals.append(n(original,striping(j,fmt)))
        for k,(column,label) in SUMMARY_FIELDS.items():
            field('运行',column,d[k],source[k],0,'int' if k in ('sol','population','moduleCount','beds','mature') else 'raw')
        for g,(key,title) in enumerate(SHEETS.items(),1):
            for term in TERMS:
                if key == 'food' and term == 'cap': continue
                field(title,F[term],d['ledger'][key][term],source['ledger'][key][term],g)
        raw.row(vals)
        terms = [f(f'运行!B{j}',d['sol'],'key')]
        maxerr = 0
        for group in diffs:
            mx = max(value for _,value in group)
            maxerr = max(maxerr,mx)
            terms.append(checked('MAX(' + ';'.join(expr for expr,_ in group) + ')',mx,'err'))
        last = col(len(vals)+1)
        prior = f'K{j-1}' if j>6 else '0'
        terms += [
            f(f'{len(vals)}-COUNT(原始!B{j}:{last}{j})',0,'badcount'),
            checked(f'MAX(C{j}:G{j})',maxerr,'err'),
            f(f'IF(K{j}={prior};"一致";"异常")','一致','status'),
            f(f'{prior}+IF(AND(H{j}=0;COUNT(C{j}:G{j})=5;I{j}<={ref(47)};B{j}=ROW()-5);0;1)',0,'badcount')]
        audit.row(terms)
    return raw,audit

def milestones(rows, alt):
    s = Table('节点',[3.9,2.15,2.15,2.25,2.2,3.1,3.2,3.2,3.2,3.6],
              '阶段与里程碑','每 100 日列阶段末数，每 250 日单列里程碑。只显示当前数据范围内的日期。',
              header=['节点','Sol','居民','模块','余床','氧 kg','水 kg','粮 kg','电 kWh','试验欠水 kg'])
    through = len(rows)
    cuts = {1, through} | set(range(100,through+1,100)) | set(range(250,through+1,250))
    for i in sorted(cuts):
        day, j = rows[i-1], i+5
        label = '首日' if i == 1 else '当前截点'
        if i%100 == 0: label = f'阶段 {i//100:02d}'
        if i%250 == 0: label = '里程碑' if i%100 else label + ' / 里程碑'
        s.row([t(label,'label' if i%250==0 else 'txt'),f(f'运行!B{j}',i,'key'),
               checked(f'运行!C{j}',day['population'],'int'),checked(f'运行!D{j}',day['moduleCount'],'int'),
               checked(f'运行!E{j}-运行!C{j}',day['beds']-day['population'],'int'),
               *[checked(f'{sheet}!K{j}',day['ledger'][key]['close']) for key,sheet in SHEETS.items()],
               checked(f'回收对照!J{j}',alt[i-1]['cumulative']['water'],trial=True)],.73)
    return s

def briefing(state, rows, alt):
    s = Table('简报',[4.15,2.3,3.05,3.1,3.1,3.2,3.0,3.0,2.55],
              '赤昼火星基地的日供给','模拟重建。仅复算现有日账，未求解夜间供电和地火转移轨道。',freeze=(0,0))
    end = len(rows)
    j, last, trial = end+5, rows[-1], alt[-1]
    first = next((day['sol'] for day in alt if max(day['cumulative'].values()) > P[47]), None)
    eventstop = max(6,len(state['events'])+5)
    s.header(['截止 sol','居民','已装模块','常住床位','重大事件','基准回收率','试验回收率','对照状态','余床'])
    s.row([f(f'运行!B{j}',end,'key'),
           checked(f'运行!C{j}',last['population'],'key'),checked(f'运行!D{j}',last['moduleCount'],'key'),
           checked(f'运行!E{j}',last['beds'],'key'),f(f'COUNT(事件!D6:D{eventstop})',len(state['events']),'int'),
           checked(ref(7),P[7],'pct'),checked(ref(6),P[6],'pct',trial=True),
           checked(f'回收对照!V{j}','欠供' if first else '无欠供','supply',trial=True),
           checked(f'运行!E{j}-运行!C{j}',last['beds']-last['population'],'int')],.75)
    s.gap().band('基准四环累计收支').gap()
    s.header(['资源','初始库存','到货','生产','回收','实供','溢出','最低库存','期末库存'])
    for key, sheet in SHEETS.items():
        def val(term): return [d['ledger'][key][term] for d in rows]
        cells = [t(sheet+' '+UNITS[key],'label'),checked(sheet+'!C6',val('open')[0],'sum')]
        for term in ('delivered','produced','recycled','used','spill'):
            k=F[term]
            cells.append(checked(f'SUM({sheet}!{k}6:{k}{j})',sum(val(term)),'sum'))
        cells += [checked(f'MIN({sheet}!K6:K{j})',min(val('close')),'sum'),
                  checked(f'{sheet}!K{j}',val('close')[-1],'sum')]
        s.row(cells,.69)
    s.gap().band('回收率与缺供').gap()
    s.header(['方案','回收率','取水 kg','最低水 kg','欠水 kg','需电 kWh','欠电 kWh','首欠供 sol','末水 kg'])
    def total(seq, key, term): return sum(row['ledger'][key][term] for row in seq)
    def lowest(seq): return min(row['ledger']['water']['close'] for row in seq)
    s.row([t('基准','label'),checked(ref(7),P[7],'pct'),
           checked(f'SUM(用水!E6:E{j})',total(rows,'water','produced'),'sum'),
           checked(f'MIN(用水!K6:K{j})',lowest(rows),'sum'),
           checked(f'SUM(用水!L6:L{j})',last['cumulative']['water'],'sum'),
           checked(f'SUM(供电!G6:G{j})',total(rows,'energy','demand'),'sum'),
           checked(f'SUM(供电!L6:L{j})',last['cumulative']['energy'],'sum'),
           checked(f'IF(MAX(用水!L6:L{j};供电!L6:L{j})>{ref(47)};"见日账";"无")','无','status'),
           checked(f'用水!K{j}',last['ledger']['water']['close'],'sum')],.69)
    def what(expr, val, fmt='sum'): return checked(expr,val,fmt,trial=True)
    s.row([t('仅改回收率','label'),what(ref(6),P[6],'pct'),
           what(f'SUM(回收对照!D6:D{j})',total(alt,'water','produced')),
           what(f'MIN(回收对照!H6:H{j})',lowest(alt)),
           what(f'回收对照!J{j}',trial['cumulative']['water']),
           what(f'SUM(回收对照!L6:L{j})',total(alt,'energy','demand')),
           what(f'回收对照!P{j}',trial['cumulative']['energy']),
           what(f'IF(回收对照!V{j}="欠供";MATCH("欠供";回收对照!V6:V{j};0);"无")',first or '无','int'),
           what(f'回收对照!H{j}',trial['ledger']['water']['close'])],.69)
    s.gap().band('末日供给余量').gap()
    s.header(['每日余量','余床','制氧 kg','取水 kg','干粮 kg','电力 kWh','粮自产率','基准欠供','存粮 sol'])
    o,w,g,p=(last['ledger'][k] for k in SHEETS)
    s.row([t('自产或产能减需求','label'),
           checked(f'运行!E{j}-运行!C{j}',last['beds']-last['population'],'int'),
           checked(f'运行!U{j}-氧气!G{j}',last['oxygenCapacity']-o['demand']),
           checked(f'运行!V{j}-用水!Q{j}',last['waterCapacity']-last['net']),
           checked(f'干粮!N{j}',g['produced']-g['demand']),
           checked(f'供电!E{j}-供电!G{j}',p['produced']-p['demand']),
           checked(f'IF(干粮!G{j}>0;干粮!E{j}/干粮!G{j};"无需求")',g['produced']/g['demand'],'pct'),
           checked('IF(MAX('+';'.join(f'{k}!L6:L{j}' for k in SHEETS.values())+')>'+ref(47)+';"有";"无")','无','status'),
           checked(f'IF(干粮!G{j}>0;干粮!K{j}/干粮!G{j};"无需求")',g['close']/g['demand'],'sum')],.7)
    s.gap()
    s.row([t('使用方法','label'),'只改“参数”C6，可输入 0% 至 100%。到“回收对照”查首次缺供，到“差异”逐日核对原始日账。'],.7)
    s.row([t('如何理解','label'),'水按扣除回收后的净需求。干粮负余量由库存与预置船队弥补，低于零不等于已缺供。'],.7)
    s.row([t('适用范围','label'),'欠供后保留原计划追踪缺口。存粮天数按末日需求折算库存，未计未来增员、收获或到货。'],.7)
    return s

def generate(state):
    end = len(state['days'])
    if not 1 <= end <= 1000 or [row['sol'] for row in state['days']] != list(range(1,end+1)):
        raise ValueError('Invalid or discontinuous day index')
    if any(m['sol'] > end for m in state['modules'] + state['crew']) or any(e['start'] > end for e in state['events']):
        raise ValueError('Future objects in current input')
    if state['recovery'] != P[7]:
        raise ValueError('Baseline recovery differs from the locked specification')
    rows, alt = run(state), run(state, True)
    return [briefing(state,rows,alt), milestones(rows,alt), parameters(), operations(state,rows),
            *[ledger(k,rows) for k in SHEETS], scenario(rows,alt),
            *modules_and_events(state), *checks(state,rows)]

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    data = SOURCE.read_bytes()
    state = json.loads(data)
    tables = generate(state)
    if SOURCE.read_bytes() != data:
        raise RuntimeError('Source changed during generation')
    write_ods(args.output, tables)
    print(json.dumps(dict(through=len(state['days']), sheets=[s.name for s in tables],
              max_error=max(tables[-1].get('I',n+6) for n in range(len(state['days']))),
              sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
              source_sha256=hashlib.sha256(data).hexdigest()),ensure_ascii=False))

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Keep Python checks enabled.')
    main()
