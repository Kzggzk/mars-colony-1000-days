#!/usr/bin/env python3
"""Audit the signed model against its input tables and narration using an independent daily calculation.
python3 -B tools/claims-audit.py . OUT [--trial-rate 0.90] [--resident-count 128] [--harvest-factor 1]
Uses Python's standard library and Node for the original editing clock, identities, seat geometry and on-screen water comparison. No network access.
"""
import argparse, ast, csv, io, json, hashlib, math, re, subprocess, zipfile
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from xml.etree import ElementTree as ET

def check(ok,msg):
    if not ok:raise ValueError(str(msg))

def close(x,y,why):
    check((x==y if x is None or y is None else math.isclose(float(x),float(y),rel_tol=0,abs_tol=1e-5)),(why,x,y))

def parse(path):
    return json.loads(read(path))

def sha(data):return hashlib.sha256(data).hexdigest()
def read(path):
    b=(ROOT/path).read_bytes()
    h=sha(b);check(used.setdefault(str(path),h)==h,'Changed input '+str(path))
    return b

def text(path):return read(path).decode('utf8')
def records(path):return list(csv.DictReader(io.StringIO(text(path))))
def lines(path):return text(path).splitlines()
def prefix(day):return 'evidence/milestones/'+str(day).zfill(4)+'/'
def printf(path,x):
    (OUT/path).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def tab(path,rows):
    with (OUT/path).open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.DictWriter(f,list(rows[0]),delimiter='\t',lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    with (OUT/path).open(encoding='utf-8-sig',newline='')as f:
        check(list(csv.DictReader(f,delimiter='\t'))==[{k:str(v)for k,v in d.items()}for d in rows],'TSV readback')
def markdown(path):
    return [(n,[a.strip()for a in v.strip('|').split('|')])for n,v in enumerate(lines(path),1)
            if v.startswith('|')and not re.match(r'^\| *[-:]',v)]
def locate(path,needle):
    candidates=[(j,t)for j,t in enumerate(lines(path),1) if needle in t]
    check(candidates,(path,needle));return f'{path}:L{candidates[0][0]}'
def dec(value):return float(value.replace(',','').replace(' kg','').replace('%',''))
def rounded(s,x):
    digits=len(s.split('.')[1].split()[0].rstrip('%'))if '.'in s else 0
    check(abs(dec(s)-float(x))<=0.50000001*10**(-digits),('display mismatch',s,x))

def params():
    model=ast.parse(text('analysis/model.py'))
    vals=next(ast.literal_eval(n.value)for n in model.body if isinstance(n,ast.Assign) and n.targets[0].id=='PARAMS')
    check(len(vals)==42,'42 parameters')
    result=dict(enumerate(vals,6))
    with zipfile.ZipFile(io.BytesIO(read('analysis/SOL-1000.ods')))as z,z.open('content.xml')as xml:
        tables=[];actual={};count=0
        for action,e in ET.iterparse(xml,events=['start','end']):
            tag=e.tag.split('}')[-1]
            if action=='start'and tag=='table':
                tables.append(next(v for k,v in e.attrib.items()if k.endswith('}name')));j=0
            if action=='end'and tag=='table-row':
                j+=1
                if tables[-1]=='参数'and 6<=j<=47:
                    strings=[''.join(x.itertext())for x in e]
                    label,value,unit,kind,note,cite=result[j]
                    check(strings[1]==label and strings[3:6]==[unit,kind,note] and strings[7]==(cite or 'SPEC'),'ODS C'+str(j))
                    actual[j]=float(next(v for k,v in e[2].attrib.items()if k.endswith('}value')))
                    check(actual[j]==value,'Parameter mismatch C'+str(j))
                elif tables[-1]=='参数'and j in (48,49):
                    close(float(next(v for k,v in e[2].attrib.items() if k.endswith('}value'))),actual[8]/(86400 if j==48 else 3600),'time conversion')
                count+=sum(any(k.endswith('}formula')for k in x.attrib)for x in e)
                e.clear()
    check(len(actual)==42 and len(tables)==13 and count==112288,('sheet count',len(actual),tables,count))
    return result,{j:row[1]for j,row in result.items()},dict(tabs=tables,formulaCells=count,parameterCells=42,clockCells=2)

def extract_sources():
    links=lambda s:re.findall(r'\]\((https?://[^)]+)\)',s)
    citations={}
    for n,row in markdown('SOURCES.md'):
        m=re.match(r'([SW]\d\d) ·',row[0])
        if not m:continue
        k=m[1];check(len(row)==3 and links(row[0]),k)
        citations[k]=(f'SOURCES.md:L{n}',row[0],row[1],row[2],links(row[0]))
    for n,s in enumerate(lines('docs/DUST.md'),1):
        m=re.match(r'\*\*(D\d)　(.*?)\*\*',s)
        if m:
            tags=re.findall(r'\[([^\]]+)\]\(https?://[^)]+\)',s)
            citations[m[1]]=(f'docs/DUST.md:L{n}',m[2],' / '.join(tags),'不同测量层次不能替用。',links(s))
    for k in [f'S{i:02}'for i in range(1,20)]+[f'D{i}'for i in range(1,8)]:
        check(citations[k][-1],'Source link '+k)
    return citations

# The citation column names evidence used for context. It never upgrades a design assumption.
# Numeric entries and descriptions are local project assertions, not live source retrievals.
def make_table(registry,refs,manifest,events):
    p={k:row[1]for k,row in registry.items()};hours=p[8]/3600;day=p[8]/86400
    adopted=[.90,.93,88775.244,668.5921,42,4,4,12,.83,.62,20,1.5,1,12,32,2.2,35,2,.45,40,.86,200,.22,2.6,33,13,6,120,180,450,650,1200,260,180,800,400,1200,1200,-55,17,6,.00001]
    check([p[j]for j in range(6,48)]==adopted,'Model revision detected. Review each changed source mapping before updating.')
    table=[]
    def row(key,label,level,origin,adopt,unit,formula,ids,location,boundary):
        keys=ids.split()
        source=[refs[k]for k in keys]
        urls=list(dict.fromkeys(url for v in source for url in v[4]))
        links=' | '.join(urls) if urls else '无外部实测依据'
        table.append({'键':key,'项目':label,'模型采用值':adopt,'采用单位':unit,'证据级别':level,
            '原始量与单位':origin,'换算或关系':formula,'来源编号':ids or 'SPEC',
            '原文位置':' ／ '.join(k+' '+refs[k][2]for k in keys) if keys else location,
            '出处与日期':' ／ '.join(re.sub(r'\[([^]]+)\]\([^)]+\)',r'\1',v[1]) for v in source)or '工程情景',
            '来源链接':links,'本地引文位置':' | '.join(v[0]for v in source)or location,
            '采用位置':location,'查阅口径':'项目表核对日 2026-12-28 UTC，未重新联网' if keys else '只核工程内记录',
            '限制与推翻条件':boundary})
    dark='无对应实测值'
    source={
      6:('S18','ISS 浓盐水装置加装前约 93%–94%，后演示 98%','对照取 90%，只变居民回收率','压力试验，不能外推至全部废水或农业。'),
      7:('S18','ISS 原系统约 93%–94%','选用区间下端 93%，实供居民水量 × r','收集边界和农业不同，未做火星连续运行验证。'),
      8:('S01 S02','24 h 39 min 35.244 s','24×3600+39×60+35.244，除 86400 得 '+str(day)+' d/sol','S02 为整数秒近似，恒星日不替代太阳日。'),
      9:('S01','668.5921 sol/回归年','按回归年直接采用','不采用恒星年 668.5992 sol。'),
     10:('S07','南半球区域尘暴常见 Ls 180°–360°','Ls*=(42+360×(sol−1)/668.5921) mod 360','42° 为起点设定，线性季节钟不是实际星历。'),
     11:('',dark,'初始 C001–004','不推算人口损耗或生育。'),
     12:('W12 W13','地面类比与概念设计','帐篷仅 1 顶 × 4 床','地面类比不能验证火星气密性和辐射安全。'),
     13:('W13','地面居住类比','常住床=4T+12H','H 型容量为设定，B 不重复算床。'),
     14:('S17','KSC 0.83，JSC 0.84 kg/(人·地球日)',f'按 KSC 取值，× {day} = {.83*day:.9f} kg/(人·sol)','不同活动和个体可能改变需求。'),
     15:('S17','0.62 kg/(人·地球日)',f'× {day} = {.62*day:.9f} kg/(人·sol)','按干物质计，不将备餐水加到干粮质量。'),
     16:('S17','饮食 3.56、另有卫生洗涤约 26 kg/(人·地球日)',f'饮食部分折合 {3.56*day:.8f} kg/(人·sol)，已含于 20','20 是重新设定的全周转量，不能再加饮食部分。'),
     17:('',dark,'每座已投运温室每日 1.5 kg，不再乘回收率','温室冷凝后的净补水，非外部实测蒸散。'),
     18:('S15 S16','MOXIE 终期峰值 12 g/h，累计 122 g，NASA 推进剂设想 2.2–3.5 kg/h',
         f'12 g/h=0.012 kg/h，模型 1 kg/h 为峰值的 {1/.012:.2f} 倍，即每 sol 上限 {hours:.8f} kg','设备放大与持续时长均未验证，净实产还受仓容调度限制。'),
     19:('S16','设计工况 3 kg/h、平均 22.2 kW','估算 22.2÷3=7.4 kWh/kg，模型另取 12','净化、压缩、液化的工程边界不同。'),
     20:('S13 S14 W01 W02 W03','约 1 m 内潜在浅冰及地面换热试验','32×在线矿数为每日净水生产上限','未证明探明储量、埋深、连续作业与净化达标。'),
     21:('S14','地面 Rodwell 概念试验','实采净水 × 2.2 kWh/kg','本值为设定，浅层挖取与深部水井工艺不同。'),
     22:('S19','冠层面积与营养量级','首收日=投运日+35','统一成熟龄为设定，试种期也耗水电。'),
     23:('S19 S17','30–40 mol/(m²·地球日) 条件下约 50 m²/人供热量',
         f'100 m²÷50=2 人份，约 {2*.62*day:.8f} kg/sol 干粮等价','不能推定完整营养或实际鲜重。'),
     24:('D6 D7 S08','地球光周期试验和火星风暴影像','产量乘 1−0.45d','45% 灵敏度为情景设定，照明和作物响应有非线性。'),
     25:('S12','NASA 设计目标至少 40 kW',f'40×{hours:.8f} h/sol ≈ {40*hours:.6f} kWh/sol，另乘有效率','尚无此处火星连续运行实绩。'),
     26:('S12',dark,f'40×小时数×0.86 = {40*hours*.86:.8f} kWh/站/sol','0.86 包含可用率和传输余量，非实测转换效率。'),
     27:('',dark,'200 m²×在线 P 数','净受光面积，未解排布遮挡和朝向。'),
     28:('',dark,'光伏入射量 × 有效面积 × 0.22','不再扣一次同口径效率。'),
     29:('S03 S06 D1 D2 D3 D4 D5','轨道处特征辐照度 586.2 W/m²，老口径 590 W/m²','面板日量 2.6×200×0.22=114.4 kWh/站/sol，再乘 1−d','独立面板日辐照情景。不可把大气顶瞬时通量、UV 峰值或光学厚度直接当日发电。'),
     30:('',dark,'人均基础用电 33×N','含生命支持与回收，不再叠加回收能耗。'),
     31:('S09 D5','InSight 430→275 Wh/sol，10 月 8 日已为 300 Wh/sol','附加热控 13×N×d kWh/sol','13 是模型灵敏度，单台着陆器日发电变化不能推导基地耗热量。'),
     32:('',dark,'6×全部已投运模块数','隔离期间待机仍消耗电量。'),
     33:('S19',dark,'温室工艺负载 120×G，含通用待机为每座 126 kWh/sol','试种即耗电；实际采水耗电另看调度。'),
     44:('S04 S03 S05','ESA −55 °C，NASA 214 K 与另表约 −53 °C','214 K−273.15≈−59 °C，模型采用 ESA 中心值','地表、大气和具体场址不可混同。'),
     45:('',dark,'季节项=17×sin(Ls*)','未按气象站拟合。'),
     46:('',dark,'附加降温=6×d °C','温度代理不决定病理或设备安全。'),
     47:('',dark,'独立绝对误差逐项小于或等于 1e−5','仅核数值复算，不免除真实欠供。')}
    for j in range(34,44):
        source[j]=('',dark,('首日仅入账一次' if j<=37 else ['260+180×已装 O','800+400×已装 I','1200+1200×已装 P'][(j-38)//2]),'随日历设定，停机不扣仓容。干粮自带仓容，未求解体积。')
    for j,(label,val,unit,kind,note,cite)in registry.items():
        ids,orig,conv,limit=source[j]
        check(not cite or cite in ids.split(),(label,cite,ids))
        tag={6:'单变量反事实',7:'以轨道演示作参照的设定',8:'天文参考',9:'天文参考',14:'设计耗量参考',15:'设计耗量参考',
             23:'面积等价设定',25:'规划功率等级',44:'概述参考',47:'复算标准'}.get(j,'预置初值' if j in range(34,38) else '工程设定')
        row('C'+str(j),label,tag,orig,val,unit,conv,ids,'参数!C'+str(j)+' / '+locate('analysis/model.py',"('"+label+"'"),limit)

    extra=[
     ('ATM.P','气压背景','ESA 6.35 mbar、NASA 6.36 mb',635,'Pa','1 mbar = 100 Pa。两值相差 1 Pa，约 0.16%。','S03 S04','635 Pa','全局参考，不用于求解舱压。'),
     ('ATM.CO2','大气 CO₂','95.32% 与 95.1% 体积分数',95.32,'%','相差 0.22 个百分点。','S04 S03','95.32%','大气为外源，未解 CO₂ 和 CO 净收支。'),
     ('RAD','外部辐射背景','盖尔坑 RAD 银河宇宙线当量剂量率 0.64±0.12 mSv/d','不入账','mSv/sol',
      f'按平均太阳日约 {0.64*day:.7f} ± {0.12*day:.7f} mSv/sol。','S10 S11','辐射仅展示来历','同一仪器不能重复计入。没有舱内剂量、太阳事件累计或安全认证。'),
     ('ORBIT','地火窗口','地火会合 779.94 d，短转移机会约每 26 个月','不排地火发射','sol',
      f'779.94÷{day}=约 {779.94/day:.3f} sol。','S03 S05','26 个月','只设计近火预置船下行，不能推地球起飞日。'),
     ('SITE.ICE','虚构场站选址','北部中纬浅冰线索','无真实经纬度','地点','无定量外推。','S13 W01 W02 W03','阿卡迪亚平原','冰存在、可采、水质与能源条件需分别证实。'),
     ('SITE.B','庇护站床位','火山地貌与洞穴候选体',0,'常住床/座','应急避难不增加常住床。','W04 W05','B 是应急设施','假设邻近洞穴已经勘验，未解辐射屏蔽与岩体受力。'),
     ('G.AREA','每座温室有效冠层','规划参考 50 m²/人',100,'m²','分床滚动收获，每日 2 人份。','S19','100 m²','在给定光量条件下的热量等价。'),
     ('DUST','风尘场强','单任务日发电 430→275 Wh/sol','0–1','无量纲','三角包络；E07 峰 0.90，E17 峰 0.96。','S07 S08 S09 D1 D2 D3 D4 D5','三角包络','d 与光学厚度、积尘比例及整站电量降幅不是同一物理量。'),
     ('TIME','时间边界','日结 1次/sol',1000,'sol','首尾都计，时钟按 24 fps 剪辑。','S01','日账 1…1000','禁止从最后一天直接指定下一段历史。'),
     ('FOOD.STORE','干粮仓容量',dark,'随货增加','kg','初始库存加以后各日干粮到货和自产，减实际供给。','','干粮分批自带库容','不验证实际装箱、仓储体积和保质期。'),
     ('P.BATT','储电可用率',dark,'故障时保留','kWh','断开的混合电源仍可放出已有储能。','','独立蓄电','未求解峰值功率、日内电流、倍率和夜间可靠性。'),
     ('VOICE','单船上限','4 排，每排 4 个约束位',16,'人/艘','4×4=16，与当日人员名册核对。','','capacity:16','模拟几何上限，不代表可认证运输能力。')]
    for key,label,orig,value,unit,conv,ids,needle,limit in extra:
        loc=locate('scene/motion.js' if key=='VOICE'else 'SPEC.md',needle)
        row(key,label,'仅外部背景' if key in ('ATM.P','ATM.CO2','RAD','ORBIT') else '情景设定',orig,value,unit,conv,ids,loc,limit)
    for mid,day in manifest.items():
        where=locate('SPEC.md',str(day)+' '+mid)
        row(mid,'设施投运','日历设定',dark,day,'sol','当日生效，永久编号。','',where,'初装和故障状态分列，不将设备数当作人数。')
    for e in events:
        key=e['id'];loc=locate('SPEC.md','|'+key+'|')
        row(key,'事件起止 / '+','.join(e['targets']),'日历设定',dark,str(e['start'])+'–'+str(e['end']),'sol','含首末两日。','',loc,'剧本时间，不由火星观测预报。')
        if e['kind']=='supply':
            row(key+'.N','近火接驳到人','舱单设定',dark,e['people'],'人','到达后当日即计需求。','',loc,'其余批不变时才可独立计算。')
            row(key+'.Q','到货干粮','舱单设定',dark,e['food'],'kg','先入库，之后扣当天需求。','',loc,'不是载荷上限，未含推进剂、其他物资和人员。')
        if e['kind']=='storm':
            row(key+'.D','遮光峰值','风尘情景',dark,e['peakDust'],'比例','峰值位于第 '+str(e['peak'])+' 日。','S07 S08 S09 D1 D5',loc,'目标电站仅为观测点，扰动施加到全场。')
    check(len(table)==len({r['键']for r in table}),'Duplicate parameter key')
    return table

def read_calendar(state):
    manifest={};events=[];units=[]
    for n,cols in markdown('SPEC.md'):
        if re.fullmatch(r'\d\d',cols[0]):
            unit=int(cols[0]);day=state['days'][unit*100-1]
            check([day['population'],day['moduleCount']]==list(map(int,cols[2].split('/'))),'Unit target')
            for code in cols[1].split('、'):
                a,b=code.split();manifest[b]=int(a)
            units.append(unit)
        if re.fullmatch(r'E\d\d',cols[0]):
            key,span,data,detail=cols;dates=list(map(int,span.split('–')))
            kind,targets=data.split()
            rec=dict(id=key,start=dates[0],end=dates[-1],peak=dates[0],targets=targets.split('、'),people=0,food=0,
                kind={'补给':'supply','故障':'fault','扩建':'expansion','尘暴':'storm'}[kind])
            if kind=='补给':rec['people'],rec['food']=map(int,re.findall(r'\+(\d+)',detail))
            if kind=='尘暴':
                a,b=detail.removeprefix('峰 ').split('、');rec.update(peak=int(a),peakDust=float(b))
            events.append(rec)
    check(len(manifest)==62 and len(events)==18 and len(units)==10,'Calendar dimensions')
    check([(a['id'],a['sol'])for a in state['modules']]==list(manifest.items()),'Commissioning dates')
    for expected,actual in zip(events,state['events']):
        check(all(actual[k]==v for k,v in expected.items()),expected['id'])
    return manifest,events

def flatten(obj):
    return {k+'_'+t:y for k,v in obj.items()if isinstance(v,dict)for t,y in v.items()}
def csv_audit(state):
    fields={}
    for name in ('ledger','modules','events','crew'):
        dataset=records('data/'+name+'.csv');reference=state['days' if name=='ledger' else name]
        check(len(dataset)==len(reference),name+' length');num=0
        for i,(a,b)in enumerate(zip(dataset,reference),1):
            if name=='ledger':
                b={**{k:v for k,v in b.items() if not isinstance(v,dict)},**flatten(b['ledger']),
                  **flatten({k:v for k,v in b.items()if k!='ledger'})}
            if name=='events':b={'peakDust':None,**b}
            check(set(a)==set(b),(name,set(a)^set(b)))
            for k,value in b.items():
                num+=1
                if type(value) in (float,int):close(a[k],value,(name,i,k));continue
                expected='|'.join(value) if isinstance(value,list) else '' if value is None else str(value).lower() if isinstance(value,bool)else value
                check(a[k]==expected,(name,i,k,value))
        fields[name]=dict(rows=len(dataset),columns=len(dataset[0]),cells=num)
    return fields

def reconstruct(manifest,events,p):
    rows=[];last=dict(oxygen=p[34],water=p[35],food=p[36],energy=p[37]);totals={k:0 for k in last};people=0
    hours=p[8]/3600;dt=hours/24;r=p[7]
    for sol in range(1,1001):
        active=[k for k,d in manifest.items() if d<=sol];new=[k for k in active if manifest[k]==sol]
        now=[e for e in events if e['start']<=sol<=e['end']]
        outage=[k for e in now if e['kind']=='fault'for k in e['targets']]
        check(set(outage)<=set(active),'Outage before commissioning')
        installed=Counter(k[0]for k in active);running=Counter(k[0]for k in active if k not in outage)
        arrivals=sum(e['people']for e in now)+(p[11] if sol==1 else 0)
        roster=['C'+str(i).zfill(3)for i in range(people+1,people+arrivals+1)]
        people+=arrivals;food=sum(e['food']for e in now)
        d=sum(e['peakDust']*min((sol-e['start']+1)/(e['peak']-e['start']+1),(e['end']-sol+1)/(e['end']-e['peak']+1)) for e in now if e['kind']=='storm')
        check(0<=d<=1,'Dust range')
        mature=sum(k.startswith('G')and sol-manifest[k]>=p[22] for k in active)
        angle=(p[10]+360*(sol-1)/p[9])%360
        O=people*p[14]*dt;F=people*p[15]*dt;W=people*p[16];G=running['G']*p[17]
        caps=dict(oxygen=p[38]+installed['O']*p[39],water=p[40]+installed['I']*p[41],
                  food=None,energy=p[42]+installed['P']*p[43])
        limO=running['O']*p[18]*hours;limW=running['I']*p[20]
        prodO=min(limO,O+caps['oxygen']-last['oxygen'])
        prodW=min(limW,W*(1-r)+G+caps['water']-last['water'])
        grow=mature*p[23]*p[15]*dt*(1-p[24]*d)
        base=running['P']*p[25]*hours*p[26];pv=running['P']*p[27]*p[28]*p[29]*(1-d)
        power=dict(residents=people*(p[30]+p[31]*d),standby=len(active)*p[32],greenhouse=running['G']*p[33],oxygen=prodO*p[19],water=prodW*p[21])
        E=sum(power.values());ledger={};beds=installed['T']*p[12]+installed['H']*p[13]
        for k,demand,made,inbound,returned in [('oxygen',O,prodO,0,0),('water',W+G,prodW,0,W*r),('food',F,grow,food,0),('energy',E,base+pv,0,0)]:
            amount=last[k]+made+inbound+returned-demand
            check(amount>=-1e-9 and beds>=people,'Baseline shortfall')
            spill=max(0,amount-caps[k]) if caps[k] is not None else 0
            ledger[k]=dict(open=last[k],delivered=inbound,produced=made,recycled=returned,demand=demand,used=demand,
                loss=0,spill=spill,close=amount-spill,shortfall=0,cap=caps[k])
            last[k]=amount-spill
        rows.append(dict(sol=sol,population=people,beds=beds,moduleCount=len(active),active=active,offline=outage,eventIds=[e['id']for e in now],
            commissioned=new,arrivals=roster,ls=angle,temp=p[44]+p[45]*math.sin(math.radians(angle))-p[46]*d,dust=d,solar=pv,
            basePower=base,mature=mature,oxygenCapacity=limO,waterCapacity=limW,ledger=ledger,waterResidentUsed=W,
            waterGreenhouseUsed=G,powerLoads=power,margins=dict(beds=beds-people,oxygen=limO-O,water=limW-W*(1-r)-G,food=grow-F,energy=base+pv-E),
            feasible=True,cumulativeShortfall=totals))
    return rows

def compare(a,b,key,log):
    if isinstance(a,dict):
        check(set(a)==set(b),(key,set(a)^set(b)))
        for k in a:compare(a[k],b[k],key+'.'+k,log)
    elif type(a)in (float,int):
        close(a,b,key)
        error=abs(a-b)
        if error>log['maxAbsoluteDifference']:log.update(maxAbsoluteDifference=error,location=key)
        log['numeric']+=1
    else:check(a==b,(key,a,b));log['other']+=1

def trial(rows,p,r):
    # Count water in integer units of 1/(2b) kg for r=a/b. No tolerance determines the first missed day.
    r=Q(str(r));b=r.denominator;a=r.numerator;scale=2*b;check(0<=a<=b,'Recovery range')
    water=p[35]*scale;electric=p[37];cum=Counter();out=[];first=None;unpowered=None;shortDays=0
    for q in rows:
        sol=q['sol'];L=q['ledger'];w=L['water'];e=L['energy']
        resident=q['population']*p[16];crop=int(round(q['waterGreenhouseUsed']*scale))
        need=crop+2*resident*(b-a)
        mine=min(q['waterCapacity']*scale,w['cap']*scale+need-water)
        avail=water+mine;cropMiss=max(0,crop-avail)
        unmet=max(0,need-avail)
        gross=cropMiss/scale+((unmet-cropMiss)/(2*(b-a))if b>a else 0)
        served=resident-gross+cropMiss/scale
        recovered=served*(a/b);water=max(0,avail-need)
        if unmet>0:
            shortDays+=1
            if not first:first=sol
        power=e['demand']-p[21]*w['produced']+p[21]*mine/scale
        possible=electric+e['produced'];gap=max(0,power-possible)
        if gap>0 and not unpowered:unpowered=sol
        electric=min(e['cap'],max(0,possible-power))
        cum.update(dict(grossDemandKg=w['demand'],grossServedKg=w['demand']-gross,grossShortfallKg=gross,
            netMakeupDemandKg=need/scale,netMakeupShortfallKg=unmet/scale,recycledKg=recovered,extractedKg=mine/scale,
            demandKWh=power,extractionKWh=mine*p[21]/scale,shortfallKWh=gap))
        out.append(dict(firstShortfallSol=first,shortfallDays=shortDays,closeKg=water/scale,closeKWh=electric,firstPower=unpowered,
            dailyMining=mine/scale,dailyGrossShort=gross,dailyNetShort=unmet/scale,dailyPowerGap=gap,powerMargin=e["produced"]-power,**cum))
    return out

def frontier(rows):
    # Every consecutive interval must supply resident losses after greenhouse makeup.
    # Half-kg volumes permit exact cross-products. This is necessary, subject also to power.
    best=None;answer={};totals=[];ties=0
    for t,d in enumerate(rows,1):
        totals.append([int(d['waterResidentUsed']*2),int(d['waterGreenhouseUsed']*2),int(d['waterCapacity']*2)])
        supply=garden=people=0
        for i in range(t-1,-1,-1):
            amount,plants,cap=totals[i];supply+=cap;garden+=plants;people+=amount
            opening=int(2*(rows[i-1]['ledger']['water']['cap']if i else rows[0]['ledger']['water']['open']))
            need=people-supply+garden-opening
            if best is None or need*best[1]>best[0]*people:
                best=(need,people,i+1,t,opening,supply,garden,people);ties=1
            elif need*best[1]==best[0]*people:
                ties+=1
                if best[3]==t:best=(need,people,i+1,t,opening,supply,garden,people)
        raw=Q(best[0],best[1]);ratio=max(Q(0),raw)
        answer[t]=dict(bindingRawFraction=str(raw),bindingWindows=ties,criticalFraction=str(ratio),criticalPercent=float(100*ratio),bindingStart=best[2],bindingEnd=best[3],
             bindingOpeningLimitKg=best[4]/2,bindingAvailableMiningKg=best[5]/2,bindingGreenhouseKg=best[6]/2,
             bindingResidentGrossKg=best[7]/2,intervals=t*(t+1)//2)
    return answer

def scan(rows,p,bounds):
    rates=[Q(i,200) for i in range(160,199)]
    replays={r:trial(rows,p,r)for r in rates}
    result=[]
    for n in [250,500,750,1000]:
        folder=prefix(n);signed=parse(folder+'validated.json');research=parse(folder+'research.json');f=rows[n-1]
        check(signed['result']=='PASS' and [signed[k]for k in ('sol','people','beds','installed','fields')]==[n,f['population'],f['beds'],f['moduleCount'],44*n],'signed counts')
        check(signed['stateSha256']==research['source']['sha256']and signed['odsFormulas']==parse(folder+'sheet-check.json')['saved']['formulas'],'signed inputs')
        check(signed['recoveryTrials']==39 and research['scan']['count']==39,'trial count')
        check(research['population']==dict(start=4,end=f['population'],personSols=sum(a['population']for a in rows[:n]),
            finalBeds=f['beds'],modules=f['moduleCount']),'resident totals')
        for k,val in research['baseline'].items():
            levels=[d['ledger'][k]for d in rows[:n]]
            check(val['unit']==('kWh'if k=='energy'else 'kg'),'unit '+k)
            for key in ['delivered','produced','recycled','demand','used','loss','spill','shortfall']:
                close(val[key],math.fsum(d[key]for d in levels),k+'.'+key)
            close(val['open'],levels[0]['open'],k);close(val['close'],levels[-1]['close'],k)
            close(val['minimum']['value'],min(d['close']for d in levels),k)
            check(val['minimum']['firstWithinToleranceSol']==next(i+1 for i,d in enumerate(levels)if abs(d['close']-val['minimum']['value'])<=1e-5),'minimum '+k)
        for rate,printed in zip(rates,research['scan']['rows']):
            y=replays[rate][n-1]
            check(printed['recovery']==float(rate) and printed['isBaseline']==(rate==Q(93,100)),'scan grid')
            check(printed['fullySupplied']==(not y['firstShortfallSol']and not y['firstPower']),'joint feasibility')
            for k in ['grossDemandKg','grossServedKg','grossShortfallKg','netMakeupDemandKg','netMakeupShortfallKg','recycledKg','extractedKg','shortfallDays','firstShortfallSol','closeKg']:
                close(printed['water'][k],y[k],(n,rate,k))
            for k in ['demandKWh','extractionKWh','shortfallKWh','closeKWh']:
                close(printed['energy'][k],y[k],(n,rate,k))
            close(printed['energy']['firstShortfallSol'],y['firstPower'],'first energy gap')
        if n>250:
            frontierRows=parse(folder+'frontier.json')['rows'];check(len(frontierRows)==n,'Frontier length')
            for j,e in enumerate(frontierRows,1):
                m=bounds[j]
                check(Q(e['criticalFraction'])==Q(m['criticalFraction']),'binding fraction '+str(j))
                if Q(m['criticalFraction'])>0:
                    for k in ['bindingStart','bindingEnd','bindingOpeningLimitKg','bindingAvailableMiningKg','bindingGreenhouseKg','bindingResidentGrossKg']:
                        close(e[k],m[k],('bound',j,k))
        food=[d['ledger']['food']for d in rows[:n]]
        external=food[0]['open'];local=used=necessaryExternal=necessaryLocal=0
        for daily in food:
            external+=daily['delivered'];local+=daily['produced'];used+=daily['used']
            necessaryExternal=max(necessaryExternal,used-local);necessaryLocal=max(necessaryLocal,used-external)
        dep=dict(usedKg=used,localProducedKg=local,initialPlusDeliveredKg=external,minimumExternalConsumedKg=necessaryExternal,
          maximumExternalConsumedKg=used-necessaryLocal,minimumLocalConsumedKg=necessaryLocal,minimumExternalShareOfUse=necessaryExternal/used,
          maximumExternalShareOfUse=(used-necessaryLocal)/used,localOutputOverUse=local/used,externalShareOfAllInflows=external/(external+local),
          lastSolLocalOutputOverDemand=food[-1]['produced']/food[-1]['demand'])
        for k,x in dep.items():
            if n<1000 and k in ('maximumExternalConsumedKg','minimumLocalConsumedKg'):
                check(k not in research['foodDependency'] and necessaryLocal==0,'Early archive dependency schema')
            else:close(x,research['foodDependency'][k],k)
        bound=bounds[n];rr=Q(bound['criticalFraction']);exact=trial(rows[:n],p,rr)[-1]
        check(exact['firstShortfallSol']is None and exact['firstPower']is None and exact['closeKg']==0,'Exact bound replay')
        ceiling=-(-rr.numerator*100000//rr.denominator)
        below=trial(rows[:n],p,Q(ceiling-1,100000))[-1];above=trial(rows[:n],p,Q(ceiling,100000))[-1]
        check(below['firstShortfallSol'] and not above['firstShortfallSol']and not above['firstPower'],'neighbor checks')
        result.append(dict(through=n,people=f['population'],beds=f['beds'],modules=f['moduleCount'],stock={k:v['close']for k,v in f['ledger'].items()},
             bound=bound,atBoundary=exact,gridBelow=dict(percent=(ceiling-1)/1000,**below),gridCeiling=dict(percent=ceiling/1000,**above),
             trial90=replays[Q(9,10)][n-1],externalFood=dep,rateCases=39,formulaCells=signed['odsFormulas']))
    return result,replays

def omitted(rows,sol,n):
    stock=rows[0]['ledger']['food']['open'];miss=0;lost=[]
    for d in rows[:n]:
        food=d['ledger']['food']
        fresh=stock+food['produced']+(food['delivered']if d['sol']!=sol else 0)
        if fresh<food['demand']:
            gap=food['demand']-fresh;lost.append((d['sol'],gap));miss+=gap
        stock=max(fresh-food['demand'],0)
    return dict(omitSol=sol,through=n,unservedKg=miss,shortDays=len(lost),first=lost[0][0]if lost else None,
                firstGap=lost[0][1]if lost else None,last=lost[-1][0]if lost else None,physicalClosingKg=stock)

def fixed_day(row,p,people,factor):
    # A static ratio only. There is deliberately no later date, no future state and no change to other demands.
    ration=Q(str(p[15]))*Q(str(p[8]))/86400
    stock=Q(str(row['ledger']['food']['close']));harvest=ration*row['mature']*p[23]*Q(str(factor))
    net=ration*people-harvest
    return dict(sourceSol=row['sol'],people=people,harvestFactor=str(factor),stockKg=float(stock),demandKg=float(ration*people),
        harvestKg=float(harvest),netDepletionKg=float(net),fullDays=(stock//net if net>0 else None),
        boundary='仅按第 1000 日库存除以所列固定净耗。净耗非正时无有限耗尽日。未重算人员变化的氧、水、住房、能源、作物或日历。')

def tables(rows,p,events,bounds,replays):
    checks=[];manual=[]
    def record(n,line,col,s,x,source='日账公式',rule='按所列显示精度'):
        if isinstance(x,(list,tuple)):
            vals=s.split('/');check(len(x)==len(vals),(s,x))
            for v,q in zip(vals,x):rounded(v.strip(),q)
        elif isinstance(x,str):check(s==x,(s,x))
        else:rounded(s,x)
        checks.append(dict(through=n,line=line,column=col,printed=s,expected=(float(x) if isinstance(x,Q) else x),source=source,rule=rule))
    def audit_event_ledger(n):
        d=prefix(n);v=parse(d+'validated.json');clock=parse(d+'integrity.json')['clock']
        check(clock['frames']==v['clockFrames'] and clock['sols']==n and clock['fps']==24 and
              clock['sourceSamples']==clock['frames']*2000 and clock['events']==len(v['eventProof']),'Milestone clock')
        check(v['independentComparisons']==55*n and v['fields']==44*n,'Signed field count')
        fragments=[]
        for e in events:
            if e['start']>n:continue
            key=e['id']
            path=d+key+'.json'
            if not (ROOT/path).is_file():path=f"evidence/{(e['start']+99)//100:02}/"+key+'.json'
            details=parse(path)
            check(key in v['eventProof'] and details['sha256']==v['eventProof'][key],('event receipt',n,key,path))
            check(len(details['records'])==details['frames'],'Event count')
            for f in details['records']:
                a=rows[f[2]-1]
                check(f[2]<=n and f[5:9]==[a['population'],a['moduleCount'],'|'.join(a['offline']),'|'.join(a['eventIds'])],'Event evidence '+key)
                fragments.append(f[0])
        return dict(through=n,frameCount=clock['frames'],samplesPerChannel=clock['sourceSamples'],events=clock['events'],
                    fragmentFrames=len(fragments),uniqueFrames=len(set(fragments)),fields=v['fields'],caught=v['caught'])
    signatures=[]
    for n in [250,500,750,1000]:
        signatures.append(audit_event_ledger(n))
        filename=prefix(n)+'brief.md';data=markdown(filename)
        expect={250:12,500:5,750:7,1000:5}
        check(len(data)==expect[n],('brief row count',n,len(data)))
        if n==250:
            check(data[0][1]==['日','可用冰矿','采水 kg','用水 kg','期末 kg','状态'],'250 units')
            notes=['按需取冰','I02 停机','事件末日','I02 恢复且 G03 投运','回到满仓']
            for (line,val),s,note in zip(data[1:6],[227,228,235,236,237],notes):
                d=rows[s-1];w=d['ledger']['water']
                for c,x in enumerate([s,d['waterCapacity']/p[20],w['produced'],w['demand'],w['close'],note]):
                    record(n,line,c+1,val[c],x)
            check(rows[227]['offline']==['I02']and not rows[235]['offline']and rows[235]['commissioned']==['G03'],'Fault calendar')
            check(data[6][1]==['部位','复验范围','可读记录'],'250 audit headers')
            z=prefix(n);stack=parse(z+'stack.json');pallet=parse(z+'pallet-contact.json')
            pads=sum(pallet['probes'][k]['pairs']/pallet['frames'] for k in ['deck / foot pads','lower case / stack pads'])
            close(stack['wheelOverhead'],pallet['overheadM'],'wheel clearance')
            sub=parse(z+'guide-geometry.json')['reports']
            crew=parse(z+'passenger-support.json')['flight'];boots=parse(z+'boots.json')
            drag=next(x for x in parse(z+'browser.json')['checks']if x['name']=='Continuous unbroken range drag')['detail']
            specs=[('两层货箱',[pads,stack['wheelOverhead']*1000],'pallet-contact.json + stack.json'),
                   ('卸货车',[sub[e][k]for k in ['firstRailContact','firstWheelVertexMotion']for e in ['E02','E04']],'guide-geometry.json'),
                   ('舱内外人员',[sum(x['boots']for x in crew.values()),sum(x['corners']for x in crew.values()),len(boots['stations']),boots['standings']],'passenger-support.json + boots.json'),
                   ('离线调参',[len(drag)-1,100*p[7]],'browser.json + C7'),
                   ('可见改动',[signatures[0]['fragmentFrames'],signatures[0]['uniqueFrames']],'E01…E05 records')]
            for (line,cells),(label,values,src)in zip(data[7:],specs):
                check(cells[0]==label,(line,label))
                nums=re.findall(r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?',re.sub(r'E\d+','',cells[1]))
                check(len(nums)==len(values),(line,nums,values))
                for k,(s,x)in enumerate(zip(nums,values)):record(n,line,'2.'+str(k+1),s,x,src)
                urls=re.findall(r'\]\(([^)]+)\)',cells[2])
                manual.append(dict(through=n,line=line,category=label,links=urls,
                           historicalOnly=[s for s in urls if not (ROOT/z/s).is_file()],
                           note='历史动作及“全部字段一致”须以原复验为准。拖动次数按相邻输入值变化计算。'))
        elif n==500:
            check(data[0][1]==['回收率','首次水欠供','全期未满足的总用水量','累计净补水缺口','期末水量'],'500 period and units')
            for (line,val),rate in zip(data[1:],[Q(93,100),Q(90,100),Q(90001,100000),Q(90002,100000)]):
                s=trial(rows[:500],p,rate)[-1]
                for c,y in enumerate([100*rate,s['firstShortfallSol']or'无',s['grossShortfallKg'],s['netMakeupShortfallKg'],s['closeKg']]):
                    record(n,line,c+1,val[c],y,'整数净水平衡')
        elif n==750:
            check(data[0][1]==['核对项','第 700 日','第 750 日','解释'],'750 dates')
            labels=['人口 / 常住床位','模块','储氧 kg','净水 kg','干粮 kg','储电 kWh']
            for j,(line,val)in enumerate(data[1:]):
                check(labels[j]==val[0],labels[j])
                for c,s in enumerate([700,750],2):
                    d=rows[s-1];x=[(d['population'],d['beds']),d['moduleCount']]+[y['close']for y in d['ledger'].values()]
                    record(n,line,c,val[c-1],x[j])
            check([x for d in rows[700:750]for x in d['commissioned']]==['H09','P08','G09','L05'],'New units')
            check(rows[705]['commissioned']==['H09']and rows[717]['commissioned']==['P08'],'Installation dates')
            check(not sum(x['ledger']['food']['delivered']for x in rows[700:750]),'No shipments')
            for i,v in [(1,[706]),(4,[750,rows[749]['ledger']['water']['produced'],rows[749]['waterGreenhouseUsed']]),
                        (5,[50,rows[699]['ledger']['food']['close']-rows[749]['ledger']['food']['close']]),(6,[718])]:
                line,val=data[i]
                nums=re.findall(r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?',re.sub(r'[A-Z]\d+','',val[3]))
                check(len(nums)==len(v),(line,nums,v))
                for k,(s,x)in enumerate(zip(nums,v)):record(n,line,'4.'+str(k+1),s,x)
        else:
            check(data[0][1]==['日末','人 / 床','模块','氧 kg','水 kg','干粮 kg','储电 kWh'],'1000 labels')
            for (line,val),s in zip(data[1:],[250,500,750,1000]):
                d=rows[s-1];x=[s,(d['population'],d['beds']),d['moduleCount']]+[y['close']for y in d['ledger'].values()]
                for k,y in enumerate(x):record(n,line,k+1,val[k],y)
    return dict(values=checks,total=len(checks),rows={250:10,500:4,750:6,1000:4},receipts=signatures,archiveDependencies=manual)

def weather(rows,p):
    # Keep actual dispatch and capacities on each day. Remove only today's dust term.
    tests=[];labels=['光伏电量','全部发电','成熟温室干粮','总负载']
    targets=[(355,348,365),(936,928,945)]
    for peak,start,end in targets:
        pair=[]
        for d in rows[start-1:end]:
            s=d['solar'];base=d['basePower'];g=d['ledger']['food']['produced'];z=d['ledger']['energy']['demand']
            sun=s/(1-d['dust']);bright=g/(1-d['dust']*p[24]);clear=z-d['population']*p[31]*d['dust']
            pair.append([[sun,s],[sun+base,s+base],[bright,g],[clear,z]])
        aggregate=[[[pair[peak-start][k][i]for i in (0,1)],
                   [math.fsum(day[k][i]for day in pair)for i in (0,1)]]for k in range(4)]
        tests.append(dict(peak=peak,day=rows[peak-1]['dust'],start=start,end=end,
             dayAndInterval=dict(zip(labels,aggregate)),
             pvPercentLoss=100*rows[peak-1]['dust'],allPowerPercentLoss=100*(1-aggregate[1][0][1]/aggregate[1][0][0]),
             harvestPercentLoss=100*(1-aggregate[2][0][1]/aggregate[2][0][0]),extraLoadKWh=aggregate[3][0][1]-aggregate[3][0][0]))
    table=[(i,z)for i,z in markdown('docs/DUST.md')if z[0]in labels]
    check(len(table)==4,'DUST reference count')
    for n,z in table:
        for i,cell in enumerate(z[1:]):
            nums=re.findall(r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?',cell)
            a,b=tests[0]['dayAndInterval'][z[0]][i];expected=[a,b]
            if len(nums)==3:expected.append(100*(1-b/a))
            check(len(nums)==len(expected),(n,cell))
            for raw,y in zip(nums,expected):rounded(raw,y)
    return tests

def additional(rows,p,replays,clocks,milestones):
    # Check quantities in prose where the formula and period can be identified unambiguously.
    tests=[]
    def value(n,token,x):
        check(token in text(prefix(n)+'brief.md'),('statement missing',n,token))
        rounded(token,x);tests.append(dict(prefix=n,printed=token,recomputed=x))
    def loss(day,k):return rows[day-1]['ledger'][k]
    daily=loss(228,'water');during=rows[227:235]
    for token,x in [('446.4',daily['recycled']),('4.6',daily['open']-daily['close']),('36.8',loss(227,'water')['close']-loss(235,'water')['close']),
     ('2.3%',100*(1-loss(235,'water')['close']/loss(227,'water')['close'])),('1,448',min(z['closeKg']for z in replays[Q(9,10)][227:235])),
     ('1,915.2',replays[Q(9,10)][249]['extractedKg']-replays[Q(93,100)][249]['extractedKg']),
     ('4,213.44',replays[Q(9,10)][249]['demandKWh']-replays[Q(93,100)][249]['demandKWh']),
     ('1.5',replays[Q(85,100)][249]['netMakeupShortfallKg']),('97.94',loss(250,'food')['close']/(loss(250,'food')['used']-loss(250,'food')['produced'])),
     ('81.61',loss(250,'food')['close']/loss(250,'food')['used'])]:value(250,token,x)
    f=milestones[1]['externalFood']
    for token,x in [('8,882.950',f['usedKg']),('1,554.972',f['localProducedKg']),('17.51%',100*f['localOutputOverUse']),('12,000',f['initialPlusDeliveredKg'])]:value(500,token,x)
    a=omitted(rows,670,750);b=omitted(rows,872,1000);c=omitted(rows,967,1000)
    t=milestones[2]['externalFood']
    for token,x in [('34.51',a['firstGap']),('295',math.ceil(a['unservedKg'])),('18.73%',100*t['localOutputOverUse']),
             ('85.05%',100*t['externalShareOfAllInflows']),('81.27%',100*t['minimumExternalShareOfUse']),
             ('2,898',(750-728+1)*(p[33]+p[32])),('34.5',23*p[17]),('4,974',sum(d['waterGreenhouseUsed']for d in rows[:750])),
             ('2.048',milestones[2]['gridBelow']['netMakeupShortfallKg']),('3.6616',milestones[2]['gridCeiling']['closeKg'])]:value(750,token,x)
    y=milestones[-1];last=loss(1000,'food')
    for token,x in [('15.289',last['produced']),('81.542',last['used']),('18.75%',100*last['produced']/last['used']),
                   ('110.221',loss(936,'energy')['spill']),('3,371.703',c['physicalClosingKg']),('475.708',b['unservedKg']),
                   ('106,535',y['trial90']['grossShortfallKg']),('444',y['trial90']['shortfallDays']),('500,500',y['bound']['intervals']),
                   ('800,960',y['bound']['bindingResidentGrossKg']),('71,988',y['bound']['bindingOpeningLimitKg']+y['bound']['bindingAvailableMiningKg']-y['bound']['bindingGreenhouseKg'])]:value(1000,token,x)
    check(a['first']==744 and b['first']==958 and b['last']==966 and c['unservedKg']==0,'Cargo date counterexamples')
    return dict(printedValues=tests,omissionChecks=[a,b,c])

def film_audit(state,rows,p,trials,events):
    for f in ['film/timeline.js','film/identity.js','film/water.js','tools/titles.py','tools/conform.mjs',
              'engine/index.js','engine/calendar.js','engine/water-boundary.js','scene/motion.js','scene/kit.js','package.json','ui/panels.js']:read(f)
    js="""
import {readFileSync} from 'node:fs';
import {FPS,FRAMES,shots,atFrame,frameOf} from './film/timeline.js';
import {cameraLabel} from './film/identity.js';
import {waterPair} from './film/water.js';
import {cabinSpec,cabinStation} from './scene/motion.js';
const state=JSON.parse(readFileSync('data/state.json'));
const frames=Array.from({length:FRAMES},(_,f)=>atFrame(f));
console.log(JSON.stringify({fps:FPS,shots,sols:frames.map(k=>k.sol),targets:frames.map(k=>k.shot.target),
ids:frames.map(k=>cameraLabel(state,k)).filter(Boolean),
water:frames.map(k=>waterPair(state,k)).filter(Boolean),
capacity:cabinSpec.capacity,seats:Array.from({length:cabinSpec.capacity},(_,i)=>cabinStation(i)),
endpoints:state.days.map(d=>[frameOf(d.sol),frameOf(d.sol,1)])}));
"""
    a=subprocess.run(['node','--input-type=module','-e',js],cwd=ROOT,capture_output=True,timeout=60,check=True)
    film=json.loads(a.stdout);sols=film['sols'];fps=film['fps'];check(fps==24 and len(sols)==3456 and len(film['shots'])==92,'Editorial clock')
    check(sols==sorted(sols) and set(sols)==set(range(1,1001)),'Sol order')
    for f,s in enumerate(sols):
        check(film['targets'][f]in rows[s-1]['active'],'Uncommissioned frame subject')
        first,last=film['endpoints'][s-1]
        check(first<=f<=last and sols[first]==sols[last]==s,'Clock map')
    check(film['capacity']==16 and len({(x['x'],x['z'])for x in film['seats']})==16 and max(e['people']for e in events)==16,'Seats')
    check('capacity:16' in text('scene/motion.js'),'Cabin layout')
    a=Counter();homes={}
    for q in film['ids']:
        t=q['frame'];s=sols[t];d=rows[s-1]
        check(q['sol']==s,'Label time');a[q['kind']]+=1
        if q['kind']=='visor':
            check(d['arrivals'][q['n']-1]==q['id']and len(d['arrivals'])==q['manifest']and q['event']in d['eventIds'],'Visor manifest')
        elif q['kind']=='homes':
            check(sum(g['n'] for g in q['groups'])==next(e['people']for e in events if e['id']==q['event']),'Home event size')
            for group in q['groups']:
                names=[p0['id'] for p0 in state['crew'] if p0['event']==q['event'] and p0['home']==group['home']]
                check(names==group['members'] and len(names)==group['n'] and group['home']in d['active'],'Home group')
                homes[q['event']+'/'+group['home']]=len(names)
        else:raise ValueError('New screen identity')
    for pair in film['water']:
        s=pair['sol'];check(pair['unit']=='kg'and pair['label']=='日末存水' and s==sols[pair['frame']],'Water caption')
        for item,rate in zip(pair['items'],[Q(93,100),Q(90,100)]):
            current=trials[rate][s-1];previous=trials[rate][s-2];check(float(rate)==item['rate'],'Compared rates')
            for k,x in dict(stored=current['closeKg'],missing=current['dailyGrossShort'],ice=current['dailyMining'],
                            net=rows[s-1]['ledger']['water']['demand']-(current['recycledKg']-previous['recycledKg']),
                            energy=current['dailyMining']*p[21]).items():close(x,item[k],('film water',k))
    check('日末存水' in text('tools/titles.py') and 'v[0]<=f<v[1]' in text('tools/titles.py'),'Display clock convention')
    labels=parse('film/reading.json');voices=parse('film/voice.json')
    check(len(labels)==30 and len(voices)==17,'Reading and voice counts')
    voicesBy={}
    for k,v in enumerate(voices,1):
        related=[w for w in labels if w[2]==k]
        check(' '.join(w[3]for w in related)==v[3],('spoken English differs',k))
        voicesBy[k]=dict(sourceInSeconds=v[0],sourceOutSeconds=v[1],filmInSeconds=v[2],filmOutSeconds=v[2]+v[1]-v[0],
                   english=v[3],chinese=v[4],chineseReading=''.join(w[4]for w in related))
    classes=[
      ('动作重建','机械闭合镜头，日账不验证气密性能。'),
      ('日账','第 1–7 日 4 人，T01 为唯一居住帐篷。提问不等于新增名额。'),
      ('过程假设','取冰与 CO₂ 制氧指生产来源，不推定现场可采量和尾气处理。'),
      ('模型规则','G01 第 40 日投运，第 75 日首获。中间 35 个日结供能。'),
      ('物流设定','第 88 日 E02 带 8 人和 850 kg 预置干粮。后半句为回顾。'),
      ('床位设定','B01 第 151 日投运，常住床不增。地质位置为假设。'),
      ('时段叙述','I02 在第 228–235 日停机。听感为编辑表达。'),
      ('事后回顾','第 236 日起回顾 8 日共动用 36.8 kg 库存，不能理解为连续欠供。'),
      ('同日无尘对比','90% 专指第 355 日光伏少发比例；基荷在线，全站降幅约 10.70%。'),
      ('本期运行','O02 第 446–454 日停机，其余产能与库存满足本段用氧。'),
      ('情景承载','第 535 日 D02 投运，两坪并存；每船为 16 个站立约束位。没有载人认证结论。'),
      ('供电时段','第 631–636 日三路停发，第 637 日已回充，字幕边界另测。'),
      ('恢复状态','第 637 日供电恢复，储电直到第 638 日才回满。'),
      ('单变量观察','93% 与 90% 相差 3 个百分点，非相对降幅 3%。实际比较从第 1 日分别重算。'),
      ('情景响应','第 936 日模型以 d=0.96 计，作物当日少收 43.2%，居民额外热控增加。'),
      ('货单核对','E18 第 967 日到达 16 人与 3000 kg 干粮，3 吨只指干粮净质量。'),
      ('有条件推断','128 人为已发生人数。按当前净耗持续运行且无其他变化才需再补给，未排定下一批日期或重量。')]
    table=[];overlaps=[];prev=0
    for i,(start,end,k,en,cn)in enumerate(labels,1):
        v=voices[k-1]
        check(prev<=start<end<=len(sols)and end-start>=24 and start/24>=v[2]-.21 and end/24<=v[2]+v[1]-v[0]+.51,'Reading span')
        prev=end
        lo=sols[start];hi=sols[end-1];case,explain=classes[k-1]
        table.append({'字幕段':i,'旁白段':k,'起帧':start,'出帧不含':end,'首日':lo,'末日':hi,'中文字幕':cn,'英文字幕':en,
                       '类型':case,'可转述范围':explain})
        if k==12 and '储备电' in cn:
            tail=[f for f in range(start,end)if rows[sols[f]-1]['ledger']['energy']['close']>=rows[sols[f]-1]['ledger']['energy']['open']]
            if tail:overlaps.append(dict(key='BATTERY',start=tail[0],endInclusive=tail[-1],frames=len(tail),seconds=len(tail)/24,
                 sol=sols[tail[0]],caption=cn,assessment='现在时字幕进入恢复日，日账已为净回充。若逐帧同步，出帧应不晚于回充首帧。'))
    d=lambda s:rows[s-1]
    check(all(d(s)['population']==4 and d(s)['active'].count('T01')==1 for s in range(1,8)),'Arrival')
    check(all(not d(s)['mature']and d(s)['powerLoads']['greenhouse']==120 for s in range(40,75))and d(75)['mature']==1,'First harvest')
    check(d(88)['ledger']['food']['delivered']==850 and d(151)['beds']==d(150)['beds'],'First and third events')
    check(all(d(s)['offline']==['I02'] for s in range(228,236))and not d(236)['offline'],'Eight dates')
    close(d(227)['ledger']['water']['close']-d(235)['ledger']['water']['close'],36.8,'Draw')
    check(d(355)['dust']==.9 and d(355)['basePower']>0 and d(936)['dust']==.96,'Dust')
    check(all(d(s)['offline']==['O02']and d(s)['ledger']['oxygen']['shortfall']==0 for s in range(446,455)),'Compressor')
    check(len([v for v in d(535)['active']if v[0]=='D'])==2,'Pad')
    check(all(len(d(s)['offline'])==3 and d(s)['ledger']['energy']['open']>d(s)['ledger']['energy']['close']for s in range(631,637)),'Battery draw')
    check(d(637)['offline']==[]and d(637)['ledger']['energy']['close']<d(637)['ledger']['energy']['cap'] and d(638)['ledger']['energy']['close']==d(638)['ledger']['energy']['cap'],'Return')
    check(d(967)['ledger']['food']['delivered']==3000 and len(d(967)['arrivals'])==16 and d(1000)['population']==128,'Final manifest')
    check(len(film['water'])>0 and set(a)=={'visor','homes'},'Screen data coverage')
    tab('narration-scope.tsv',table)
    return dict(fps=fps,frames=len(sols),shots=len(film['shots']),days=len(set(sols)),subtitles=len(table),
        voices=voicesBy,identityFrames=dict(a),assignedHomes=homes,waterPairFrames=len(film['water']),waterPairSamples=2*len(film['water']),
        waterPairFirst=film['water'][0]['frame'],waterPairLast=film['water'][-1]['frame'],overlaps=overlaps)

def extra_checks(rows,p):
    t=Q('88775.244')/86400
    raw=Q('1.027491251')
    rounded('759.07',779.94/float(t));rounded('0.658',.64*float(t));rounded('986.39',40*float(t)*24)
    rounded('3.65787',3.56*float(t));rounded('0.85282',.83*float(t));rounded('0.86309',.84*float(t));rounded('0.63704',.62*float(t))
    rounded('13.17',120*3.56*float(t)*.03)
    for q in ('95.32%','635 Pa','0.83','0.62','88775.244','668.5921','0.86','1.5','2.2','0.45','0.22','2.6','35','32','120','33','13','40'):
        check(q in text('SPEC.md'),'SPEC token '+q)
    return dict(seconds=float(t*86400),exactEarthDaysPerSol=str(t),decimalEarthDaysPerSol=float(t),citedApproximation=float(raw),
        differencePerSolMicroseconds=float((raw-t)*86400*10**6),differenceIn1000SolsSeconds=float((raw-t)*86400*1000),
        beverageOnly120PeopleAdditionalMakeupKg=120*3.56*float(t)*.03,
        modeledTotal120PeopleAdditionalMakeupKg=120*p[16]*.03,
        G09TrialSol728Through750=dict(growingPowerKWh=23*p[33],standbyKWh=23*p[32],bothKWh=23*(p[33]+p[32]),netWaterKg=23*p[17]),
        oxygenPerSolKg=.83*float(t),MOXIEPeakScaledKgPerSol=.012*float(t)*24,
        solarClearKWhPerStation=200*.22*2.6,steadyKWhPerStation=40*.86*float(t)*24,
        fixedRecoveryExperiment='同样 120 人，饮食子集较 93% 多补约 13.17 kg；模型全周转的满供情景多补 72 kg。两数不可叠加。')

def sheet_milestones(rows,p,trials):
    needed={}
    with zipfile.ZipFile(io.BytesIO(read('analysis/SOL-1000.ods')))as z,z.open('content.xml')as xml:
        for e,node in ET.iterparse(xml,events=['start','end']):
            key=node.tag.split('}')[-1]
            if key=='table'and e=='start':
                t=next(v for k,v in node.attrib.items()if k.endswith('}name'));number=0
                if t not in ('简报','节点'):break
            if key=='table-row' and e=='end':
                number+=1
                if number>=5:
                    needed[t,number]=[(''.join(c.itertext()),next((v for k,v in c.attrib.items()if k.endswith('}formula')),None))for c in node[1:]]
    n=0;formulas=0
    def same(t,num,values,where=()):
        nonlocal n,formulas
        data=needed[t,num]
        check(len(data)==len(values),(t,num,len(data),len(values)))
        for k,((cell,formula),expected)in enumerate(zip(data,values)):
            if isinstance(expected,str):check(expected==cell,(t,num,k,expected,cell))
            else:close(expected,float(cell),(t,num,k))
            n+=1
            if formula:formulas+=1
            if where and k>0:check(formula and all(part in formula for part in where[k-1]),('reference',t,num,k))
    same('节点',5,['节点','Sol','居民','模块','余床','氧 kg','水 kg','粮 kg','电 kWh','试验欠水 kg'])
    labels=sorted({1,250,750}|set(range(100,1001,100)))
    for k,i in enumerate(labels,6):
        d=rows[i-1];label='首日'if i==1 else ('阶段 '+str(i//100).zfill(2) if i%100==0 else '里程碑')
        if not i%500:label+=' / 里程碑'
        j=i+5
        same('节点',k,[label,i,d['population'],d['moduleCount'],d['beds']-d['population'],
             *[x['close']for x in d['ledger'].values()],trials[Q(9,10)][i-1]['grossShortfallKg']],
             [[f"'运行'.B{j}"],[f"'运行'.C{j}"],[f"'运行'.D{j}"],[f"'运行'.E{j}",f"'运行'.C{j}"],
              *[[f"'{sheet}'.K{j}"]for sheet in ('氧气','用水','干粮','供电')],[f"'回收对照'.J{j}","'参数'.$G$6"]])
    d=rows[-1];l=d['ledger']
    same('简报',6,[1000,d['population'],d['moduleCount'],d['beds'],18,p[7],p[6],'欠供',d['beds']-d['population']])
    for j,(label,k)in enumerate(zip(['氧气 kg','用水 kg','干粮 kg','供电 kWh'],l),11):
        x=[z['ledger'][k]for z in rows]
        same('简报',j,[label,x[0]['open'],*[math.fsum(v[t]for v in x)for t in ('delivered','produced','recycled','used','spill')],
                         min(v['close']for v in x),x[-1]['close']])
    for j,(label,r)in enumerate([('基准',Q(93,100)),('仅改回收率',Q(9,10))],19):
        z=trials[r];v=z[-1]
        same('简报',j,[label,float(r),v['extractedKg'],min(w['closeKg']for w in z),v['grossShortfallKg'],v['demandKWh'],v['shortfallKWh'],
                    v['firstShortfallSol']or '无',v['closeKg']])
    same('简报',25,['自产或产能减需求',*[d['margins'][k]for k in ('beds','oxygen','water','food','energy')],
        l['food']['produced']/l['food']['demand'],'无',l['food']['close']/l['food']['demand']])
    return dict(stageRows=len(labels),stageFormulaLinks=9*len(labels),checkedCells=n,formulaCacheValues=formulas,
        limits='逐项复查工作簿节点及简报显示缓存、节点单元格依赖。公式数不代替 Calc 清缓存实算；后者按各期 sheet-check.json 单列。')

def milestone_csv(rows,p,bounds,replays,events):
    # Reconstruct each food stock and work out its possible origin by cumulative inequalities.
    fixed=[];delivered=650;production=consumption=needExternal=needLocal=0
    for j,d in enumerate(rows,1):
        f=d['ledger']['food'];take=f['used'];made=f['produced'];s=f['close'];net=take-made
        delivered+=f['delivered'];production+=made;consumption+=take
        needExternal=max(needExternal,consumption-production);needLocal=max(needLocal,consumption-delivered)
        fixed.append(dict(sol=j,stockKg=s,consumptionKgPerSol=take,harvestKgPerSol=made,netDepletionKgPerSol=net,
            staticNetCoverSols=s/net,completeNetCoverSols=math.floor(s/net),stockOverGrossDemandSols=s/take,lastSolLocalShare=made/take,
            usedKg=consumption,producedKg=production,openingPlusDeliveredKg=delivered,localCoverage=production/consumption,
            externalDrawKg=consumption-production,minimumExternalShareOfUse=needExternal/consumption,
            maximumExternalShareOfUse=1-needLocal/consumption,externalShareOfAllInflows=delivered/(production+delivered),
            minimumExternalUsedKg=needExternal,maximumExternalUsedKg=consumption-needLocal,deliveredTodayKg=f['delivered'],dust=d['dust'],
            residents=d['population'],mature=d['mature'],**{k:bounds[j][k]for k in ('criticalFraction','criticalPercent','bindingStart','bindingEnd','bindingWindows')}))
    def field(s,x,k):
        if isinstance(x,dict):check(json.loads(s)==x,k)
        elif x is None:check(s=='',(k,s,x))
        elif isinstance(x,bool):check(s==str(x).lower(),(k,s,x))
        elif isinstance(x,str):check(s==x,(k,s,x))
        else:close(s,x,k)
    verified=[]
    for n in [500,750,1000]:
        root=prefix(n);term=Q(bounds[n]['criticalFraction']);eps=Q(1,1000000)
        daytable=records(root+'daily.csv');iv=parse(root+'interval.json')
        check(sha(read(root+'daily.csv'))==iv['dailySha256'] and len(daytable)==n,'Daily table receipt')
        tests=dict(base93=replays[Q(93,100)],comparison90=replays[Q(9,10)],test85=replays[Q(85,100)],test85_5=replays[Q(855,1000)],
            exactCritical=trial(rows[:n],p,term),aboveCritical=trial(rows[:n],p,term+eps),belowCritical=trial(rows[:n],p,term-eps))
        for j,x in enumerate(daytable):
            expect=fixed[j].copy()
            for label,trialTable in tests.items():
                t=trialTable[j]
                for key,k in [('waterKg','closeKg'),('grossGapKg','dailyGrossShort'),('primaryGapKg','dailyNetShort'),('batteryKWh','closeKWh'),('powerGapKWh','dailyPowerGap')]:
                    expect[label+'_'+key]=t[k]
            check(x.keys()==expect.keys(),'Daily columns')
            for k,val in expect.items():field(x[k],val,(n,j,k))
        for name in (['frontier','cargo']if n>500 else ['frontier']):
            q=parse(root+name+'.json');sheet=records(root+name+'.csv')
            check(len(q['rows'])==len(sheet)and sha(read(root+name+'.csv'))==q['csvSha256'],'Receipt '+name)
            for j,(csvrow,original)in enumerate(zip(sheet,q['rows']),1):
                for k,val in csvrow.items():
                    d=original
                    for part in k.split('.'):d=d.get(part)if isinstance(d,dict)else None
                    field(val,d,(n,name,j,k))
                if name=='cargo':
                    day=original['arrivalSol'];e=next(g for g in events if g['start']==day and g['kind']=='supply')
                    check(original['id']==e['id']and original['peopleUnchanged']==e['people']and original['pad']==e['targets'][0],'Shipment identity')
                    c=omitted(rows,day,n);m=max(0,e['food']-min(v['ledger']['food']['close']for v in rows[day-1:n]));late=c['first']or n
                    for key,want in dict(minimumRequiredKg=m,maximumReductionKg=e['food']-m,minimumWholeKg=math.ceil(m),
                      requiredShare=m/e['food'],firstShortfallIfOmittedSol=c['first'],totalUnservedIfOmittedKg=c['unservedKg'],
                      closingIfOmittedKg=c['physicalClosingKg'],delayCensored=not c['first'],latestVerifiedArrivalSol=late,
                      verifiedDelaySols=late-day).items():close(original[key],want,(n,day,key))
            verified.append(dict(through=n,name=name,rows=len(sheet),fields=len(sheet[0]),csvToJsonCells=len(sheet)*len(sheet[0])))
        verified.append(dict(through=n,name='daily',rows=n,fields=len(daytable[0]),formulaCheckedCells=n*len(daytable[0])))
    return verified

def frontier_crosscheck(rows,p,bounds):
    # A CSV/JSON match can hide a common mistake. Replay all distinct prefix and neighbour rates independently.
    raw=parse(prefix(1000)+'frontier.json')['rows'];needed={}
    step=Q(1,100000)
    for j,rec in enumerate(raw,1):
        rr=Q(bounds[j]['criticalFraction']);grid=step*math.ceil(rr/step)
        for k,value in [('critical',rr),('below',rr-step if rr>=step else None),('above',rr+step),('gridBelow',grid-step if grid else None),
                        ('gridAtOrAbove',grid),('base93',Q(93,100)),('comparison90',Q(9,10))]:
            v=rec[k]
            if value is None:check(v is None,(j,k));continue
            check(Q(v['rateFraction'])==value,(j,k,value))
            needed.setdefault(value,{}).setdefault(j,[]).append(k)
    matched=steps=0
    for r,wanted in needed.items():
        end=max(wanted);steps+=end
        flow=trial(rows[:end],p,r);mins={}
        for j,t in enumerate(flow,1):
            for label,key in [('Water','closeKg'),('Battery','closeKWh'),('EnergyMargin','powerMargin')]:
                if label not in mins or t[key]<mins[label][0]-1e-10:mins[label]=(t[key],j)
            if j not in wanted:continue
            row=rows[j-1];l=row['ledger']
            expected=dict(rateFraction=str(r),percent=float(r)*100,fullySupplied=not(t['firstShortfallSol']or t['firstPower']),
                firstWaterShortSol=t['firstShortfallSol'],firstPowerShortSol=t['firstPower'],oxygenKg=l['oxygen']['close'],
                foodKg=l['food']['close'],waterKg=t['closeKg'],batteryKWh=t['closeKWh'],
                oxygenMarginKg=row['margins']['oxygen'],foodMarginKg=row['margins']['food'],
                waterMarginKg=row['waterCapacity']-row['waterGreenhouseUsed']-float(1-r)*row['waterResidentUsed'],energyMarginKWh=t['powerMargin'],
                grossGapKg=t['grossShortfallKg'],netGapKg=t['netMakeupShortfallKg'],greenhouseGapKg=0,powerGapKWh=t['shortfallKWh'],
                todayGrossGapKg=t['dailyGrossShort'],todayNetGapKg=t['dailyNetShort'],todayPowerGapKWh=t['dailyPowerGap'])
            for label,unit in [('Water','Kg'),('Battery','KWh'),('EnergyMargin','KWh')]:
                expected['min'+label+unit],expected['min'+label+'Sol']=mins[label]
            for key in wanted[j]:
                v=raw[j-1][key];check(v.keys()==expected.keys(),('frontier fields',key))
                for name,x in expected.items():
                    if isinstance(x,str):check(v[name]==x,name)
                    else:close(x,v[name],(j,key,name))
                matched+=1
    previous=0
    for n in (500,750):
        prior=parse(prefix(n)+'frontier.json')['rows'];check(prior==raw[:n],'Frontier prefix '+str(n));previous+=n
    return dict(rates=len(needed),noExtrapolation=True,daySteps=steps,trialCells=matched*len(expected),
                trialRows=matched,allPrefixRows=1000,earlierRowsUnchanged=previous)

def main():
    global ROOT,OUT,used
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--trial-rate',type=str,default='0.90')
    ap.add_argument('--resident-count',type=int,default=128)
    ap.add_argument('--harvest-factor',type=str,default='1')
    a=ap.parse_args();ROOT=a.project.resolve();OUT=a.output.resolve();used={}
    check(ROOT!=OUT and not any(ROOT/d in (OUT,*OUT.parents)for d in ('analysis','data','evidence','ui','engine','tools','film','scene')),'Use dedicated output')
    check(a.resident_count>=0 and Q(a.harvest_factor)>=0 and 0<=Q(a.trial_rate)<=1,'Probe range')
    OUT.mkdir(parents=True,exist_ok=True)
    state=parse('data/state.json');registry,p,book=params()
    refs=extract_sources();manifest,events=read_calendar(state)
    t=make_table(registry,refs,manifest,events)
    tab('parameter-origins.tsv',t)
    csvcheck=csv_audit(state)
    rows=reconstruct(manifest,events,p)
    check(len(state['days'])==len(rows)==1000,'Recorded day count')
    diff=dict(numeric=0,other=0,maxAbsoluteDifference=0)
    for i,(x,y) in enumerate(zip(rows,state['days']),1):compare(x,y,str(i),diff)
    bounds=frontier(rows);milestones,replays=scan(rows,p,bounds)
    print('Core',len(t),diff,book['formulaCells'],[(m['through'],m['bound']['criticalFraction'])for m in milestones],flush=True)
    tabs=tables(rows,p,events,bounds,replays)
    storms=weather(rows,p)
    extras=additional(rows,p,replays,None,milestones)
    movie=film_audit(state,rows,p,replays,events)
    probe=dict(waterRate=str(Q(a.trial_rate)),water=trial(rows,p,Q(a.trial_rate))[-1],food=fixed_day(rows[-1],p,a.resident_count,Q(a.harvest_factor)))
    book.update(sheet_milestones(rows,p,replays))
    archived=milestone_csv(rows,p,bounds,replays,events)
    print('Milestone CSV verified',archived[-1],flush=True)
    live=frontier_crosscheck(rows,p,bounds)
    scope=dict(archivedCsv=archived,frontierReplay=live,script=sha(Path(__file__).read_bytes()),schema='claims-v1',through=1000,sourceHashes=used,parameterRows=len(t),ods=book,csv=csvcheck,
               dailyChecks=diff,milestones=milestones,milestoneTables=tabs,prose=extras,weather=storms,film=movie,comparison=extra_checks(rows,p),
               testedRateCases=39*4,thresholdRows=500+750+1000,uniqueIntervals=500500,probe=probe,
               sameRateStaticFood=fixed_day(rows[-1],p,128,1),noHarvestStaticFood=fixed_day(rows[-1],p,128,0),
               outputHashes={k:sha((OUT/k).read_bytes())for k in ('parameter-origins.tsv','narration-scope.tsv')},
               limits='基准四环、显示数量、字幕身份与已封表项重新计算。文献原文位置按本地既有引文转录，未联网、未重演影像、未重听混音、未证明实地安全。')
    for k,h in used.items():check(sha((ROOT/k).read_bytes())==h,'Source changed '+k)
    printf('claims.json',scope)
    print('Details',len(used),'inputs',tabs['total'],'table values',len(extras['printedValues']),'prose checks',movie['waterPairFrames'],'water pair frames',movie['identityFrames'],'identity frames',movie['overlaps'])
if __name__=='__main__':main()
