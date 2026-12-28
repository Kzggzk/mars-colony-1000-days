#!/usr/bin/env python3
"""编译离线决策实验台。Python 3.9+ 标准库。可选 --guide 路径用于与原版 Node 引擎交叉复算。"""
import argparse
import base64
import csv
import hashlib
import html
import io
import json
import math
from pathlib import Path
from fractions import Fraction as F
import runpy
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
V=SimpleNamespace(**runpy.run_path(str(HERE/'verify-decision.py')))
H=V.H
out_name='赤昼-决策实验台.html'
WE=100000
EN=165000000
FO=8800000000000
CROSS=[
    ('E13',637),('E13',644),('E13',645),('W',91013),('W',91012),('W',90000),
    ('E16',476),('E16',475),('E16',0),('E18',0)]
GUIDE_HASH='ab23538b9d1c26e455c9199aae48ebca02b17061d72f521feee6a3650e49440a'
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(value,why):
    if not value:raise ValueError(str(why))
def integer(x,m):
    n=x*m
    safe(int(n)==n,'非整数定标')
    return int(n)
def compact(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
def inputs(root):
    return {k:(root/k).read_bytes()for k in V.PINS}
def static_threshold(m,base):
    # 仅用日历和设备能力，求所有区间的蓄水约束。
    n=0
    lo=(0,1,1,1)
    R=[0];A=[0];G=[0];C=[900]
    for t,row in enumerate(base,1):
        R.append(R[-1]+40*row['people'])
        A.append(A[-1]+64*(row['installed']['I']-sum(k.startswith('I') for k in row['off'])))
        G.append(G[-1]+3*row['g'])
        C.append(2*row['a']['water']['cap'])
        for j in range(t):
            n+=1
            r=R[t]-R[j]
            loss=r-(C[j]+A[t]-A[j]-G[t]+G[j])
            if lo[0]*r<loss*lo[1]:
                lo=loss,r,j+1,t
    rate=F(lo[0],lo[1])
    safe(str(rate)=='182243/200240' and n==500500,'水临界率变化')
    return dict(exact=str(rate),minValue=math.ceil(rate*WE),intervals=n,start=lo[2],end=lo[3],
                residentGross=lo[1]//2,netSupply=(lo[1]-lo[0])//2)
def power_windows(base):
    # 在原日需求下逐个改变恢复日期。各次从前一日收仓量开始。
    passed=[];rejected=[]
    for ret in range(632,H+1):
        bat=integer(base[629]['a']['energy']['close'],EN)
        for day in base[630:]:
            count=day['installed']['P']-(3 if day['s']<ret else 0)
            available=bat+count*integer(day['unit'],EN)
            load=integer(day['a']['energy']['demand'],EN)
            if available<load:
                rejected.append([ret,day['s'],(load-available)/EN]);break
            bat=min(available-load,EN*day['a']['energy']['cap'])
        else:passed.append(ret)
    safe(passed==list(range(632,645))and len(rejected)==356 and
         all((t,g)==(644,756.4238968)for _,t,g in rejected),'三路停机临界日变化')
    return dict(start=631,original=637,first=632,last=1000,latest=max(passed),
            tested=len(passed)+len(rejected),passCount=len(passed),failCount=len(rejected),
            oneDayOver=dict(first=rejected[0][1],short=rejected[0][2]))
def food_windows(m,base):
    out={}
    for key,event in m['loads'].items():
        s=event['start'];nominal=event['food'];post=base[s-1:]
        lowest=min(post,key=lambda x:x['a']['food']['close'])
        required=max(0,nominal-lowest['a']['food']['close'])
        first_gap=next((e['s']for e in post if e['a']['food']['close']<nominal),None)
        floor=math.ceil(required)
        # Validate the integer threshold against direct delivery/withdrawal accounting.
        for amount in sorted({0,max(0,floor-1),floor,nominal}):
            qty=integer(post[0]['a']['food']['open'],FO)
            missing=None
            for day in post:
                f=day['a']['food']
                qty+=integer(f['produced']-f['demand']+(amount if day['s']==s else f['delivered']),FO)
                if qty<0:missing=day['s'];break
            safe((missing is None)==(amount>=floor),'单批减载边界失配')
            if not amount:safe(missing==first_gap,'缺口日期失配')
        out[key]=dict(sol=s,nominal=nominal,count=event['people'],floor=floor,
            mass=float(required),exact=str(required),zeroFirst=first_gap,binding=lowest['s'])
    return out
def material(base):
    result=[]
    for row in base:
        a=row['a'];f=a['food'];installed=row['installed']
        # kg scaled by 1e5, kWh by 165,000,000, food by 8,800,000,000,000 (BigInt in JS).
        result.append([row['people'],row['g'],a['water']['cap'],installed['I']-sum(k[0]=='I'for k in row['off']),
            installed['P'],integer(row['fixed'],EN),integer(row['unit'],EN),
            str(integer(f['produced'],FO)),str(integer(f['demand'],FO)),f['delivered'],
            '|'.join(k for k in row['off']if not k.startswith('P')),installed['O'],installed['O']-sum(k[0]=='O'for k in row['off'])])
    safe(max((d[6]*10+d[5]+13200*EN+224*WE*3630)for d in result)<2**53,'JS 整数安全范围')
    return result
def cross_test(m,base,lab):
    checks=[]
    for kind,value in CROSS:
        metric,_=V.setting(m,kind,value)
        x=V.replay(m,kind,value)
        end=x[-1];first=end['first']
        record=dict(kind=kind,value=value,first=first,through=len(x),daysPassed=(first-1 if first else H),
            close=float(end['a'][metric]['close']),gap=float(end['cum']),net=float(end['cumNet']))
        if lab is not None:
            arg=('e13',str(value))if kind=='E13'else ('water',format(value/1000,'.3f'))if kind=='W'else ('food',kind+'='+str(value))
            test,tsv=lab.experiment(*arg)
            accepted=test['fullSupplyThrough']
            safe(accepted==record['daysPassed'] and len(x)==test['tsv']['rows'],'引擎首缺不符')
            cols=list(csv.DictReader(io.StringIO(tsv.decode('utf-8-sig')),delimiter='\t'))
            for row,d in zip(cols,x):
                card=d['a'][metric]
                for actual,expected in [('实验日末',card['close']),('当日毛欠供',card['shortfall']),
                    ('累计毛欠供',d['cum']),('净补水缺口_kg',d['net']),('实验发电_kWh',d['a']['energy']['produced']),
                    ('实验用电需求_kWh',d['a']['energy']['demand'])]:
                    safe(abs(F(row[actual])-expected)<=F('.00000001'),('实操脚本与独立复算不同',kind,value,d['s'],actual))
        checks.append(record)
    return checks
def generate(root,out,guide):
    safe(root not in (out,*out.parents),'输出请放在工程外的新目录')
    source=inputs(root)
    m=V.model(source)
    base=V.replay(m,baseline=True)
    power=power_windows(base);water=static_threshold(m,base);food=food_windows(m,base)
    lab=None;guide_sha=None
    if guide:
        guide_sha=sha(guide.read_bytes())
        safe(guide_sha==GUIDE_HASH,'试验脚本版本不符')
        module=runpy.run_path(str(guide))
        lab=module['Lab'](module['inputs'](root,True))
    references=cross_test(m,base,lab)
    source['verify-decision.py']=(HERE/'verify-decision.py').read_bytes()
    source['说明.md']=HOW.encode()
    fingerprints={k:sha(v)for k,v in source.items()}
    files={k:v.decode('utf8')for k,v in source.items()}
    payload=dict(schema=V.SCHEMA,raw=files,hashes=fingerprints,header=V.HEAD,
        energyScale=EN,waterScale=WE,foodScale=str(FO),rows=material(base),water=water,power=power,
        batches=food,baseProbe=references,guideHash=guide_sha)
    packed=compact(payload)
    body_hash=sha(packed.encode())
    policy=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
    raw=PAGE.replace('@@STYLE@@',STYLE).replace('@@BODYHASH@@',body_hash).replace('@@POLICY@@',policy)
    raw=raw.replace('@@JS@@',JS).replace('@@PAYLOAD@@',packed)
    safe('@@PAYLOAD@@'not in raw and '/Users/'not in raw and 'http://'not in raw.replace('http://www.w3.org/2000/svg',''),'本机路径或资源泄漏')
    proof=dict(schema=V.SCHEMA,html=out_name,bytes=len(raw.encode()),sha256=sha(raw.encode()),
        payloadSha256=body_hash,scriptSha256=sha(Path(__file__).read_bytes()),clientSha256=sha(JS.encode()),
        inputSha256=fingerprints,guideSha256=guide_sha,engineCrossCheck=bool(lab),
        checkedAgainstGuideRows=sum(r['through']for r in references)if lab else 0,
        references=references,power=power,water=water,batches=food,
        baselineNumericAndNullFields=H*44,baselineSources=['data/ledger.csv','data/state.json'],
        check='Python 分数独立重算全部原始日账。按日输入重算每个恢复日、连续供水区间和每批整千克减载边界。')
    if lab:proof['modelSha256']={k:sha(v)for k,v in lab.src.items()}
    for k,h in V.PINS.items():safe(sha((root/k).read_bytes())==h,'原始输入变化')
    out.mkdir(parents=True,exist_ok=True)
    (out/out_name).write_bytes(raw.encode())
    (out/'decision-proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf8')
    print(out_name,len(raw.encode()),'bytes. Checked',proof['checkedAgainstGuideRows'],'reference rows.')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project',type=Path,default=Path('.'))
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--guide',type=Path,help='使用同版 scenario-lab.py 复验十个参考组')
    a=p.parse_args()
    generate(a.project.resolve(),a.out.resolve(),a.guide.resolve()if a.guide else None)

HOW="""# 赤昼 · 单条件实验记录

本包含 1 至 1,000 日原始数据、项目规格、选定条件、试验逐日差额和 Python 核验器。
在解压目录执行 python3 -IB verify-decision.py。只需 Python 3.9 或更新版本，无须联网。
也可以用保留的可信脚本核验 ZIP，命令为 python3 -IB verify-decision.py 本次实验.zip。
退出 0 表示回执及逐日数据与独立分数复算一致。输出中的 passed 才代表该组假设能否保持每日满供。

## 怎样复算

decision.json 的 kind 与 value 只指定一项调整。E13 用第一天恢复供电的整数 Sol，
W 用回收百分数乘 1,000（91013 即 91.013%），补给编号用到货干粮总量 kg。
其他条件一律保持原版。first 是首次不足日，空值表示千日内没有不足。
through 表示试验算到哪天。首次缺电后停止，日账后段只保留原版。
首次缺餐后只列固定收成与到货的干粮算术，后续入库不冲销缺餐。
水回收试验保留有欠供的对照值。净补水量和毛用水量不可相加。

## 数据

用 UTF-8 和制表符打开 daily.tsv，四环物料单位 kg，能量单位 kWh，时间为火星日。
日末差额是试验减原版。空白表示无该容量限制、未计算或不适用。
日末等于日初加送达、生产和回收，再减实供、损耗和弃置。未供等于需求减实供。
数值用小数显示。Python 以精确分数重建，并检验 59,000 格日账和 44,000 个原始账户字段。
正缺口即欠供。小数比较误差上限 1e-8，不据此把正数归为零。
原始 CSV 保留浮点结账的微小尾数。逐日对照另按整数定标，氧气以 1/80,000,000 kg 计，
例如 Sol 573 的原始弃氧约 1.14×10⁻¹³ kg。独立分数式按需生产，精确弃氧为 0。

data/ 提供原版四份 CSV 和全状态 JSON。SPEC.md 保留公式和设计假设。
原始输入使用 SHA-256 匹配。没有数字签名，请与可信副本比对再执行代码。
任何试验都不改动原片或已验收模型。没有推演第 1,000 日以后的库存、实际航线或瞬时功率。
未经独立核实的工程假设不可据此当作实际基地安全证据。本包不附影片、字体或声轨的再发行许可。
"""

PAGE=r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-@@POLICY@@'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="decision-source" content="@@BODYHASH@@">
<meta name="decision-start" content="E13=644&amp;sol=643&amp;span=focus">
<title>赤昼 · 千日决策实验台</title>
<style>@@STYLE@@</style>
</head>
<body>
<header><div class="wrap top">
 <div class="brand"><svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true"><defs><clipPath id="sun"><circle cx="20" cy="20" r="18"/></clipPath></defs><g clip-path="url(#sun)"><circle cx="20" cy="20" r="18" fill="#bc4829"/><path d="M-2 27C8 24 16 23 26 19S42 9 47 8M-1 32C13 28 27 27 44 15M-1 37C15 34 30 30 45 22" fill="none" stroke="#fffbf5" stroke-width="2.6"/></g></svg><strong>赤昼</strong><i></i>决策实验台<small id="mobileNote">单项试验 · 条件不叠加</small></div>
 <div class="toolbar" hidden>
  <button id="copy"><svg viewBox="0 0 20 20" aria-hidden="true"><rect x="6" y="6" width="10" height="11" rx="1.5"/><path d="M4 13H3V3h10v1"/></svg>复制结论</button>
  <button id="save"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2v10m-4-4 4 4 4-4M3 13v4h14v-4"/></svg>保存本页</button>
  <button id="print"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 7V3h10v4M5 14H2V7h16v7h-3m-10-3h10v6H5zM14 9h2"/></svg>打印</button>
  <button id="bundle" class="primary"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2 5h6l2 2h8v10H2zM10 9v5m-2-2 2 2 2-2"/></svg>数据包 <span>ZIP</span></button>
 </div>
</div></header>
<section id="init" class="wrap" role="status">正在离线核对原始日账和输入指纹。若此提示一直停留，请用支持本地脚本的浏览器打开完整 HTML。<noscript>请用支持 JavaScript 的浏览器打开本地 HTML。</noscript></section>
<main id="lab" class="wrap" hidden>
 <div class="routes">
  <nav aria-label="选择一个独立条件">
   <button data-mode="power" aria-pressed="true"><em>01</em>恢复供电</button>
   <button data-mode="water" aria-pressed="false"><em>02</em>水回收率</button>
   <button data-mode="food" aria-pressed="false"><em>03</em>干粮减载</button>
  </nav>
  <small><i></i>独立试验 · 每次只改一项</small>
 </div>
 <div class="lead">
  <h1 id="question">三路停发，最迟哪天要恢复？</h1>
  <p id="premise"></p>
 </div>
 <section class="console">
  <div class="knob">
   <div id="shipment" hidden><label for="batch">补给批次</label><select id="batch"></select></div>
   <div class="line minor"><label id="fieldLabel" for="param"></label><span id="scope"></span></div>
   <div class="stepper">
    <button id="minus" aria-label="减一档">−</button>
    <div class="spin"><input id="param" type="text" inputmode="numeric" maxlength="12" autocomplete="off" spellcheck="false" aria-describedby="hint"><span id="suffix"></span></div>
    <button id="plus" aria-label="加一档">+</button>
   </div>
   <p id="inputError" class="warn" role="alert" hidden></p>
   <div id="sliderBox">
    <div class="slider"><div><i id="fill"></i><b id="marker"></b></div><input id="slider" type="range" step="1" aria-label="按刻度调整条件"></div>
    <div class="line scale"><span id="lo"></span><button class="plain" id="expand"></button><span id="hi"></span></div>
   </div>
   <div id="presets" class="chips"></div>
   <p id="hint" class="hint"></p>
   <aside id="counterBox"><h2 id="edgeLabel"></h2><p id="counterText"></p><button id="reverse" class="action"></button></aside>
  </div>
  <div class="mainPanel">
   <div class="verdict" aria-live="polite" aria-atomic="true"><span id="status"></span><strong id="decision"></strong></div>
   <div id="metrics" class="metrics"></div>
   <div class="line chartHead">
    <h2 id="chartName"></h2>
    <div class="segment" role="group" aria-label="选择图表范围"><button id="focus">关键日</button><button id="all">全部千日</button></div>
   </div>
   <div class="line chartLegend">
    <div><span class="baseTag">原版</span><b id="lbase"></b><span class="trialTag">本次</span><b id="ltrial"></b></div>
    <div class="seekDay"><span id="lDay"></span><button class="plain" id="find">查指定日 ↓</button></div>
   </div>
   <div id="chart" tabindex="0" role="slider" aria-label="选择火星日，左右方向键逐日移动，上下方向键移动十日" aria-valuemin="1" aria-valuemax="1000"></div>
   <div class="line chartFoot"><span id="chartNote"></span><span class="hintNav">点选或按 ← → 查日账</span></div>
  </div>
 </section>
 <section id="ledgerCard" class="readout">
  <div class="line selectDay">
   <div class="datepick">
    <label for="probe">查日账</label>
    <div class="dayEntry"><button aria-label="上一日" id="previous">‹</button><span>Sol</span><input id="probe" type="text" maxlength="4" inputmode="numeric" autocomplete="off" aria-describedby="findError"><button id="next" aria-label="下一日">›</button></div>
   </div>
   <div class="chips" id="cue"></div>
   <a id="go" title="需同目录的赤昼-离线演示器.html，只定位原版" href="赤昼-离线演示器.html#sol=643&amp;tab=life" target="_blank" rel="noopener noreferrer">看当天原版 3D ↗</a>
  </div>
  <p id="findError" class="warn" role="alert" hidden></p>
  <div class="daybody">
   <div>
    <div class="line sheetTitle"><h2 id="sheetTitle"></h2><button id="more" class="plain"></button></div>
    <table><thead><tr><th scope="col">当日收支</th><th scope="col">原版</th><th scope="col">本次</th><th scope="col">差额</th></tr></thead><tbody id="entries"></tbody></table>
    <div class="line sheetFoot"><span>差额按本次减原版计算</span><button id="tsv" class="plain">下载千日对照表</button></div>
   </div>
   <div class="reason">
    <div><h2 id="interpret"></h2><p id="explanation"></p></div>
    <div class="receipt"><h3 id="equationTitle"></h3><p id="equation"></p><p id="boundary"></p></div>
    <span class="guide" id="filmNote"></span>
   </div>
  </div>
 </section>
 <details id="criteria">
  <summary>计算依据、适用范围与离线核查</summary>
  <div class="support">
   <div><h3>按火星日结账</h3><p>日初库存加到货、生产和回收，减去实供、损耗与弃置，得到日末库存。需求超过实供的部分记为欠供。只要有 1 日有正缺口，就不能算千日满供。显示值经过舍入，判定使用整数定标。</p><p id="method"></p></div>
   <div><h3>怎样独立复算</h3><p>下载数据包并解压，在解压目录执行下列命令。只用 Python 3.9 以上标准库。核验器从原始日历与名册按分数重建账本，逐项核对试验表。</p><code>python3 -IB verify-decision.py</code><p>核验通过说明复算一致。能否千日满供，仍看 <code>passed</code>。请先确认脚本来自可信工程。</p></div>
   <div><h3>怎样分享</h3><p>“保存本页”生成带当前参数和选日的独立 HTML。只分享这个文件即可重做试验。若还想跳到原版 3D，请把 <b>赤昼-离线演示器.html</b> 放在同一目录。</p><p>这里不修改原工程、成片或已有验收。没有推算航线、夜间峰值供电或第 1,000 日之后的生存时间。</p></div>
  </div>
  <div id="fingerprint"></div>
 </details>
 <footer><span>赤昼　/　Sol 1–1,000　·　情景模拟</span><span id="seal"></span></footer>
</main>
<dialog id="manual"><h2>复制以下纯文本</h2><textarea id="copyText" readonly></textarea><button id="close" class="primary">关闭</button></dialog>
<div id="message" role="status" hidden></div>
<script type="application/json" id="payload">@@PAYLOAD@@</script>
<script id="core">@@JS@@</script>
</body>
</html>
'''
STYLE=r''':root{--ink:#152b32;--body:#364d52;--muted:#566a6d;--line:#d8dedb;--wash:#f6f7f2;--white:#fff;--paper:#eff1ec;--warm:#fcf1e5;--orange:#b34126;--teal:#086952;--signal:var(--teal);--pale:#dff2e9;--base:#697897;--mono:"SFMono-Regular","Cascadia Mono",Consolas,"Liberation Mono",monospace;--gap:clamp(14px,2.3vw,32px)}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;color:var(--ink);background:var(--paper);font:15px/1.56 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
body.fail{--signal:#b13620;--pale:#fbe4dc}
button,input,select,textarea{font:inherit;color:inherit;min-width:0}
button,select,a,input[type=range],summary{cursor:pointer;touch-action:manipulation}
button,a{transition:color .15s,background-color .15s,border-color .15s}
button{border:1px solid var(--line);border-radius:7px;background:white;display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:8px 13px;font-weight:540;line-height:1.35;white-space:nowrap}
button:disabled{opacity:.4;cursor:default}
button:hover:not(:disabled){border-color:#73868a;color:#101d25;background:#f1f4f1}
button.primary{color:white;background:var(--ink);border-color:var(--ink)}
button.primary:hover:not(:disabled){background:#26434e;color:white}
button.plain{background:none;border:none;text-decoration:underline;text-decoration-color:#adb6af;text-underline-offset:4px;padding:0 1px;border-radius:0;white-space:normal}
:focus-visible{outline:3px solid #cb6036;outline-offset:3px}
h1,h2,h3,p,figure{margin:0}
h1,h2,h3{line-height:1.35;text-wrap:balance}
h1{font-size:clamp(28px,2.65vw,40px);font-weight:710;letter-spacing:-.045em}
h2{font-size:18px;font-weight:620}
h3{font-size:15px;font-weight:650}
a{color:var(--ink);text-decoration-color:#819498;text-underline-offset:4px}
a:hover{color:var(--orange)}
small{font-size:13px}
code{font:14px/1.7 var(--mono);word-break:break-all}
.wrap{width:min(1220px,100% - 2*var(--gap));margin:auto}
header{background:#fbfcf9;border-bottom:1px solid #ced6d0}
.line,.top,.brand,.toolbar,.routes,.routes nav,.stepper,.spin,.chips,.chartLegend>div,.datepick,.dayEntry,.metrics,.verdict,footer{display:flex;align-items:center}
.line,.top,.routes,footer{justify-content:space-between;gap:10px}
.top{min-height:72px}
.brand{gap:11px;font-size:17px;font-weight:600;white-space:nowrap}
.brand strong{font-size:24px;letter-spacing:.1em;font-weight:750}
.brand i{display:block;height:19px;width:1px;background:#b8c3c1;margin:0 2px}
.toolbar{gap:7px}
.toolbar button{font-size:14px;padding:8px 12px}
.toolbar button span{font-size:12px;letter-spacing:.06em;font-family:var(--mono);opacity:.82}
.toolbar svg{fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;width:18px;height:18px}
#init{margin-top:48px;padding:24px;border:1px solid var(--line);background:var(--white)}
.routes{border-bottom:1px solid #cad3ce;min-height:62px}
.routes nav{gap:clamp(18px,3.3vw,48px)}
.routes nav button{position:relative;font-size:16px;min-height:60px;border:none;border-radius:0;background:none;color:var(--muted);padding:0;gap:10px}
.routes nav button:hover:not(:disabled){color:var(--orange);background:none}
.routes nav button[aria-pressed=true]{color:var(--ink);font-weight:680}
.routes nav button[aria-pressed=true]::after{content:"";position:absolute;inset:auto 0 -2px;height:3px;background:var(--orange)}
.routes em{font:13px/1 var(--mono);color:#687c7c}
.routes nav button[aria-pressed=true] em{color:var(--orange)}
.routes small{color:var(--muted)}
.routes small i{display:inline-block;width:7px;height:7px;margin-right:7px;background:var(--teal);border-radius:50%;vertical-align:2px}
.lead{padding:26px 0 21px}
.lead p{color:var(--body);margin-top:4px;font-size:15px}
.console,.readout,details{overflow:hidden;background:var(--white);border:1px solid #cdd6d1;border-radius:14px}
.console{display:grid;grid-template-columns:minmax(280px,29%) 1fr;box-shadow:0 4px 18px #263c3b06}
.knob{background:#fafbf8;padding:clamp(20px,2.15vw,30px);border-right:1px solid var(--line);display:flex;flex-direction:column;min-width:0}
.knob label{font-size:16px;font-weight:640}
#shipment{margin-bottom:14px}
#shipment label{font-size:14px;color:var(--muted)}
#shipment select{margin-top:5px;display:block;width:100%;border:1px solid #becbc8;border-radius:7px;padding:8px 7px;background:white;font-size:15px}
.minor span,.hint,.scale,.chartFoot,.sheetFoot,.guide,footer,#fingerprint{color:var(--muted);font-size:13px}
.stepper{margin-top:15px;gap:6px;border-radius:10px;padding:9px 10px;background:#fff;border:1px solid #c5d0cc}
.stepper button{width:36px;height:40px;flex:none;font:23px/1 var(--mono);padding:0;color:var(--body);background:#f5f7f4}
.spin{flex:1;justify-content:center;min-width:0;gap:4px}
.spin input{text-align:center;font:650 clamp(30px,2.65vw,38px)/1.3 var(--mono);letter-spacing:-.07em;padding:0;background:none;border:0;color:var(--ink);width:var(--field,3.7ch);max-width:calc(100% - 28px);border-radius:3px}
.spin span{font:15px/1.2 var(--mono);color:var(--muted)}
body[data-mode=water] .spin input{font-size:clamp(26px,2.1vw,31px)}
.slider{height:33px;display:flex;position:relative;align-items:center;margin:11px 0 1px}
.slider>div{position:relative;width:calc(100% - 20px);margin-left:10px;background:#d6dfdc;height:5px;border-radius:4px}
.slider i{display:block;height:100%;background:var(--signal);border-radius:4px}
.slider b{position:absolute;display:block;top:-5px;width:2px;height:15px;background:var(--ink);opacity:.9}
.slider input{-webkit-appearance:none;appearance:none;background:transparent;position:absolute;width:100%;height:100%;margin:0;border:0;padding:0;accent-color:var(--signal)}
.slider input::-webkit-slider-thumb{appearance:none;height:20px;width:20px;background:var(--signal);border-radius:50%;border:3px solid white;box-shadow:0 0 0 1px var(--signal),0 1px 5px #0002}
.slider input::-moz-range-thumb{height:16px;width:16px;background:var(--signal);border-radius:50%;border:2px solid white;box-shadow:0 0 0 1px var(--signal)}
.scale span{font:13px var(--mono)}
.chips{gap:6px;flex-wrap:wrap}
.chips button{font-size:13px;padding:7px 10px;font-weight:500}
.chips button[aria-pressed=true],.segment button[aria-pressed=true]{border-color:var(--ink);background:var(--ink);color:white}
#presets{margin-top:19px}
.hint{margin:13px 0 21px;line-height:1.65}
#counterBox{margin-top:auto;padding:17px 18px;border-radius:9px;background:#f8ede3}
body.fail #counterBox{background:#eaf3ed}
#counterBox h2{font-size:15px;color:#813b24}
body.fail #counterBox h2{color:#155942}
#counterBox p{line-height:1.62;margin-top:5px;color:#4c4037;font-size:14px}
body.fail #counterBox p{color:#344d42}
button.action{margin-top:11px;background:transparent;border:0;padding:2px 0;font-size:14px;color:#963e1f;font-weight:620;text-align:left;white-space:normal}
button.action:hover:not(:disabled){background:transparent;text-decoration:underline;text-underline-offset:4px}
body.fail button.action{color:var(--teal)}
.mainPanel{padding:clamp(20px,2vw,30px) var(--gap) 18px;min-width:0;display:flex;flex-direction:column}
.verdict{gap:12px;min-height:38px}
#status{font-size:14px;letter-spacing:.02em;display:inline-flex;align-items:center;gap:7px;flex:none;color:var(--signal);background:var(--pale);border-radius:7px;font-weight:650;line-height:1.6;padding:5px 10px}
#status::before{content:"";width:7px;height:7px;border-radius:100%;background:var(--signal)}
#decision{font-size:clamp(20px,1.9vw,28px);letter-spacing:-.035em;line-height:1.34;font-weight:660}
.metrics{margin:19px 0 16px;padding-bottom:17px;border-bottom:1px solid var(--line);align-items:flex-start}
.metrics>div{flex:1;min-width:0;padding:0 0 0 20px}
.metrics>div:not(:first-child){border-left:1px solid var(--line)}
.metrics>div:first-child{padding-left:0}
.metrics span{display:block;font-size:13px;color:var(--muted)}
.metrics b{font:590 clamp(20px,2vw,27px)/1.4 var(--mono);letter-spacing:-.06em}
.metrics i{font:14px/1.2 var(--mono);font-style:normal;margin-left:5px;color:var(--body)}
.chartHead{margin-bottom:8px}
.chartHead h2{font-size:16px}
.segment{padding:3px;background:#f3f5f3;border-radius:8px}
.segment button{font-size:13px;font-weight:540;border-color:transparent;background:none;border-radius:6px;padding:5px 11px;color:var(--body)}
.chartLegend,.chartLegend div{flex-wrap:wrap;gap:8px}
.chartLegend span{font-size:13px;color:var(--muted)}
.chartLegend b{font:600 14px/1.5 var(--mono)}
.chartLegend #lDay{font:600 14px/1.5 var(--mono);color:var(--ink)}
.chartLegend span:before{content:"";display:inline-block;width:18px;vertical-align:.25em;margin-right:5px;border-top:3px solid var(--signal)}
.chartLegend .baseTag:before{border-top:2px dashed var(--base)}
.chartLegend .trialTag{margin-left:12px}
#lDay:before{display:none}
#ltrial{color:var(--signal)}
#chart{position:relative;display:block;width:100%;min-width:0;min-height:224px;flex:1;margin:5px 0 1px;cursor:crosshair;touch-action:pan-y}
#chart svg{display:block;position:absolute;inset:0;width:100%;height:100%;user-select:none}
#chart text{font:12px var(--mono);fill:#566767}
#chart .tip{font:12px -apple-system,"PingFang SC",sans-serif;fill:var(--ink)}
#chart .cap{font:600 12px var(--mono);fill:white}
#chart .axis{stroke:#dbe1df;stroke-width:1}
#chart .cursor{stroke:#637677;stroke-width:1;stroke-dasharray:3 2}
#chart .baseline{fill:none;stroke:var(--base);stroke-dasharray:5 4;stroke-width:2.1}
#chart .experiment{fill:none;stroke:var(--signal);stroke-width:2.6;stroke-linejoin:round}
#chart .baseOnTop{stroke-width:1.7;stroke:var(--base);stroke-dasharray:3 4;fill:none}
.chartFoot{align-items:baseline;font-size:12px}
.hintNav{white-space:nowrap}
.warn{font-size:13px;color:var(--orange);margin-top:5px}
.readout,details{margin-top:17px}
.selectDay{padding:17px var(--gap);border-bottom:1px solid var(--line);flex-wrap:wrap}
.datepick{gap:16px}
.datepick label{font-size:18px;font-weight:640}
.dayEntry{border:1px solid #c8d2d0;border-radius:7px;min-height:38px;overflow:hidden}
.dayEntry button{border:0;padding:0;width:35px;height:37px;font:24px/1 var(--mono);border-radius:0;background:#f6f7f5}
.dayEntry span{font:13px var(--mono);margin-left:10px;color:var(--muted)}
.dayEntry input{width:55px;font:600 17px var(--mono);padding:0;border:0;text-align:center}
.dayEntry input:focus-visible{outline-offset:0}
#go{font-size:14px;color:var(--teal);white-space:nowrap}
#findError{padding:0 var(--gap)}
.daybody{display:grid;grid-template-columns:minmax(0,1.34fr) minmax(0,1fr);gap:clamp(20px,4vw,64px);padding:22px var(--gap) 24px}
.sheetTitle{font-size:13px}
.sheetTitle h2{font-size:16px}
.sheetTitle button{font-weight:500;color:var(--muted)}
table{width:100%;border-collapse:collapse;margin:11px 0 12px;line-height:1.38}
th,td{padding:7px 4px;text-align:right;border-bottom:1px solid #e2e7e3}
th{font-size:13px;font-weight:530;color:var(--muted)}
th:first-child{text-align:left}
td{font:14px/1.36 var(--mono);letter-spacing:-.03em}
td:nth-child(3){color:var(--signal);font-weight:600}
tr.total th,tr.total td{background:#f1f5f2;font-weight:650}
tr.missing td:nth-child(3){color:var(--orange)}
body.exact td{font-size:12px}
.reason{display:flex;flex-direction:column;gap:17px}
.reason h2{font-size:19px}
.reason p{font-size:15px;line-height:1.76;color:var(--body);margin-top:8px}
.reason .receipt{padding:15px 17px;background:#f5f7f4;border:1px solid #e2e7e2;border-radius:9px}
.reason .receipt p{font-size:14px}
#equation{font:14px/1.6 var(--mono);letter-spacing:-.015em;color:var(--ink);overflow-wrap:anywhere}
.guide{line-height:1.66}
details{padding:17px var(--gap);background:#f8f9f7}
summary{font-size:15px;font-weight:600}
.support{display:grid;grid-template-columns:1fr 1fr 1fr;gap:var(--gap);margin:20px 0}
.support p{font-size:14px;line-height:1.7;margin-top:8px;color:var(--body)}
.support code{font-size:13px}
.support div>code{display:block;line-height:1.6;background:#e6edeb;padding:6px 9px;margin-top:8px;border-radius:4px}
#fingerprint{padding-top:10px;border-top:1px solid var(--line);overflow-wrap:anywhere;font:12px/1.9 var(--mono)}
footer{padding:16px 0 24px}
dialog{border:1px solid #bac8c5;padding:22px;border-radius:12px;width:min(92%,550px)}
dialog textarea{display:block;width:100%;min-height:240px;padding:12px;margin:12px 0;border:1px solid #a7b8b6;border-radius:8px}
dialog::backdrop{background:#14282c80}
#message{position:fixed;bottom:28px;left:50%;transform:translateX(-50%);background:#122930;color:white;border-radius:8px;padding:11px 18px;font-size:15px;z-index:10;max-width:92%;width:max-content;pointer-events:none}
@media(max-width:1050px){
 .console{grid-template-columns:285px 1fr}
 .knob{padding:20px}
 .mainPanel{padding:18px}
 .metrics>div{padding-left:13px}
 .metrics i{font-size:12px}
 .metrics b{font-size:21px}
 .daybody{gap:24px;grid-template-columns:minmax(0,1.42fr) minmax(0,1fr)}
 .hintNav{display:none}
 .toolbar button{font-size:13px}
 .selectDay{gap:12px}
 #cue{order:3;width:100%}
}
@media(max-width:800px){
 .console,.daybody,.support{grid-template-columns:1fr}
 .console{display:grid;overflow:visible}
 .knob{border:0;border-bottom:1px solid var(--line);padding:18px;background:none;display:grid;grid-template-columns:minmax(225px,.9fr) minmax(255px,1fr);gap:9px 20px;align-items:center}
 .minor,.stepper,#sliderBox,#shipment,#inputError{grid-column:1}
 #presets,.hint,#counterBox{grid-column:2}
 #presets{grid-row:1/3}
 .hint{grid-row:3}
 #counterBox{grid-row:4/6;margin:0;padding:12px 15px}
 #shipment,#presets,.hint,.stepper,.slider{margin:0}
 .toolbar{gap:4px}
 .toolbar button{padding:8px}
 .toolbar svg,.toolbar button span{display:none}
 .brand{font-size:15px;gap:7px}
 .brand strong{font-size:21px}
 .brand svg{width:32px}
 .routes nav{gap:24px}
 .routes nav button{gap:6px}
 .lead{padding:18px 0}
 .lead p{font-size:14px}
 #chart{min-height:210px}
 .mainPanel{padding:20px}
 .metrics b{font-size:24px}
 .daybody{padding:18px}
 .reason{gap:12px}
}
@media(max-width:650px){
 :root{--gap:14px}
 .top{flex-wrap:wrap;gap:4px 6px;min-height:0;padding:10px 0}
 .brand{font-size:14px}
 .brand svg{height:33px}
 .toolbar{flex-wrap:wrap;margin-left:auto}
 .toolbar button{min-height:35px;font-size:12px;padding:7px 8px}
 #print{display:none}
 .routes{min-height:0}
 .routes nav{gap:0;justify-content:space-between;width:100%}
 .routes nav button{font-size:15px;min-height:50px}
 .routes small{display:none}
 .lead h1{font-size:clamp(23px,5.5vw,29px);letter-spacing:-.035em}
 .lead p{font-size:13px;margin-top:6px}
 .knob{display:flex;gap:0;align-items:stretch;padding:14px 16px}
 #shipment{display:flex;align-items:center;gap:10px;margin-bottom:10px}
 #shipment label{white-space:nowrap}
 #shipment select{margin:0}
 .knob label{font-size:14px}
 .stepper{margin-top:7px;padding:6px}
 .stepper button{width:44px;height:38px}
 .spin input{font-size:30px}
 .slider{height:28px;margin:6px 0 0}
 .scale{font-size:12px}
 #presets{margin:10px 0 6px}
 .chips{gap:5px}
 .chips button{padding:7px 9px;font-size:12px}
 .hint{font-size:12px}
 #counterBox{margin-top:10px;padding:10px 12px}
 #counterBox h2{font-size:13px}
 #counterBox p{font-size:13px;margin-top:2px;line-height:1.52}
 button.action{font-size:13px;margin-top:5px}
 .mainPanel{padding:15px 15px 13px}
 .verdict{gap:8px;align-items:flex-start;min-height:0}
 #decision{font-size:19px}
 #status{font-size:12px;padding:4px 7px;line-height:1.55}
 #status::before{display:none}
 .metrics{margin:14px 0 12px;padding-bottom:13px}
 .metrics>div{padding-left:10px}
 .metrics b{font-size:clamp(17px,4.7vw,21px)}
 .metrics i{font-size:11px;margin-left:3px}
 .metrics span{font-size:12px}
 .chartHead{margin-bottom:5px}
 .chartHead h2{font-size:15px}
 .segment button{font-size:12px;padding:5px 9px}
 .chartLegend,.chartLegend div{gap:4px}
 .chartLegend b,.chartLegend span,.chartLegend #lDay{font-size:12px}
 .chartLegend .trialTag{margin-left:5px}
 .chartLegend span:before{width:12px;margin-right:3px}
 #chart{min-height:180px}
 #chart text{font-size:10px}
 #chart .tip,#chart .cap{font-size:10px}
 .readout,details{margin-top:12px}
 .selectDay{gap:10px;flex-wrap:wrap;justify-content:space-between;padding:13px}
 .datepick{gap:8px}
 .datepick label{font-size:15px}
 #go{font-size:12px}
 .dayEntry span{margin-left:5px}
 .dayEntry input{width:46px}
 .dayEntry button{width:28px}
 .daybody{padding:14px 12px}
 th,td{padding:7px 2px}
 th{font-size:12px}
 td{font-size:clamp(11px,3.1vw,14px)}
 body.exact td{font-size:clamp(9px,2.45vw,12px);overflow-wrap:anywhere}
 body.exact table{table-layout:fixed}
 body.exact th:first-child{width:22%}
 .reason h2{font-size:17px}
 .reason p,.reason .receipt p{font-size:14px}
 .sheetFoot{font-size:12px}
 .guide{font-size:12px}
 footer{font-size:12px;flex-wrap:wrap;gap:4px}
}
@media(max-width:420px){
 .top{padding:8px 0 10px}
 .brand{width:100%}
 .toolbar{width:100%;justify-content:space-between;margin:2px 0 0}
 .toolbar button{flex:1}
 #print{display:inline-flex}
 .routes nav button{font-size:14px}
 .routes nav em{font-size:11px}
 .lead{padding:15px 0}
 .metrics>div{padding-left:7px}
 .metrics i{display:inline-block}
}
@media(max-width:360px){
 :root{--gap:10px}
 .toolbar button{font-size:11px;padding-inline:4px}
 .chartHead h2{font-size:14px}
 .segment button{padding:4px 7px}
 .metrics i{display:block;margin:0}
 .dayEntry span{display:none}
 .chartLegend #lDay{display:none}
 .routes nav button{font-size:13px}
 .datepick label{font-size:14px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@page{size:A4 portrait;margin:11mm 12mm}
@media print{
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
 body{background:white;font-size:10pt}
 .wrap{width:100%;max-width:none}
 header,.top{background:white;border:0;padding:0}
 .top{min-height:32px}
 .brand{font-size:13pt}
 .brand strong{font-size:15pt}
 .brand svg{width:32px;height:32px}
 .toolbar,.routes,.stepper button,.segment,#presets,#sliderBox,.hintNav,.action,#cue,#go,.datepick button,.sheetTitle button,.sheetFoot button,details,#message,.warn,dialog,#shipment,.hint{display:none!important}
 .lead{padding:7px 0 10px}
 h1{font-size:20pt}
 .lead p{font-size:10pt}
 .console{display:grid;grid-template-columns:28% 1fr;break-inside:avoid;overflow:hidden}
 .knob{display:flex;align-items:stretch;gap:8px;padding:14px 11px;background:#f8f9f6;border:0;border-right:1px solid var(--line)}
 .knob label{font-size:11pt}
 .knob .minor{flex-wrap:wrap;gap:2px}
 .stepper{padding:6px;margin:0}
 .spin input,body[data-mode=water] .spin input{font-size:18pt}
 #counterBox{margin-top:4px;padding:10px}
 #counterBox p{font-size:9pt}
 .mainPanel{padding:12px}
 #status{font-size:9pt}
 #decision{font-size:14pt}
 .metrics{margin:9px 0;padding-bottom:9px}
 .metrics b{font-size:14pt}
 .metrics span,.metrics i,.chartLegend b,.chartLegend span{font-size:9pt}
 #chart{height:155px;min-height:155px;flex:auto}
 .chartFoot,.guide{font-size:8pt}
 .selectDay{padding:8px 12px}
 .dayEntry{border:0;min-height:0}
 .dayEntry input{font-size:11pt}
 .readout{break-inside:avoid;margin-top:9px}
 .daybody{display:grid;grid-template-columns:55% 1fr;padding:11px;gap:15px}
 .sheetTitle h2,.datepick label,.reason h2{font-size:11pt}
 .sheetFoot{font-size:8pt}
 .reason{gap:9px}
 .reason p,.reason .receipt p,#equation{font-size:9pt;line-height:1.5}
 .reason .receipt{padding:10px}
 table{margin:5px 0 6px;table-layout:auto!important}
 th,td,body.exact td{padding:4px 2px;font-size:8pt;overflow-wrap:anywhere}
 .reason h3{font-size:10pt}
 footer{padding:8px 0;font-size:8pt}
}
#mobileNote{display:none}
.seekDay button{font-size:12px;color:var(--muted)}
.seekDay{gap:12px}
@media screen and (max-width:650px){
 .top{flex-wrap:wrap}
 .toolbar #print{display:inline-flex}
 .brand{width:100%;white-space:nowrap}
 #mobileNote{display:block;color:var(--muted);font-size:11px;font-weight:500;margin-left:auto}
 .toolbar{width:100%;justify-content:space-between;gap:6px}
 .toolbar button{flex:1;padding:8px 4px}
 .console{display:flex;flex-direction:column}
 .knob{display:contents}
 .knob>.minor,.knob>.hint,#shipment,#presets,.stepper,#sliderBox,#inputError{margin-left:15px;margin-right:15px}
 .knob>.minor,#shipment{margin-top:12px}
 #shipment:not([hidden])+.minor{margin-top:0}
 .mainPanel{order:1;margin-top:12px;border-top:1px solid var(--line)}
 #counterBox{order:2;margin:0 13px 14px}
 .verdict{align-items:center}
 .lead h1{font-size:24px}
 .seekDay button{font-size:12px}
 .seekDay #lDay{display:none}
 .metrics b{font-size:clamp(15px,4.6vw,19px)}
 .metrics>div{display:block;padding-left:6px}
 .metrics i{font-size:10px}
 .hint{line-height:1.48}
 #message{font-size:13px;padding:8px 12px}
}
@media screen and (max-width:373px){
 #mobileNote{font-size:10px}
 .brand{gap:5px;font-size:13px}
 .brand strong{font-size:19px}
 .lead h1{font-size:22px}
 .metrics>div{flex-wrap:wrap}
 .metrics b{font-size:15px}
 .metrics i{display:block;margin:0}
 #presets button{padding:7px 7px}
}
@media print{#find,#mobileNote{display:none!important}}'''
JS=r''''use strict';
const $=id=>document.getElementById(id);
const set=(id,val)=>{$(id).textContent=String(val)};
const expect=(b,s)=>{if(!b)throw Error(s)};
const enc=s=>new TextEncoder().encode(s);
const digest=async x=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',typeof x==='string'?enc(x):x))).map(n=>n.toString(16).padStart(2,'0')).join('');
const bounded=(x,min,max)=>Math.max(min,Math.min(max,x));
const scaleText=(v,n=3)=>v===null||v===undefined?'—':v.toLocaleString('zh-CN',{maximumFractionDigits:n,useGrouping:true});
const nstring=v=>v==null?'':Number(v.toPrecision(15)).toString();
const show=(v,d=3)=>v==null?'—':v!==0&&Math.abs(v)<Math.pow(10,-d)?scaleText(v,Math.max(d,7)):scaleText(v,d);
const signed=(v,d=3)=>v==null?'—':(v>0?'+':'')+show(v,d);
function locked(text){
 $('lab').hidden=true;$('init').hidden=false;
 document.querySelector('.toolbar').hidden=true;
 set('init',text);
 document.documentElement.dataset.ready='error';
}
window.addEventListener('error',()=>locked('本地数据或脚本无法读取。请核实文件完整性，当前结果已停止显示。'));
const EPS=1e-8,MAX=1000;
const names={energy:'储电',food:'干粮',water:'存水'};
const title={energy:'电',water:'水',food:'干粮'};
const ids=['oxygen','water','food','energy'];
const keys=['open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap'];
const kindOf=k=>k==='E13'?'power':k==='W'?'water':'food';
const primary=k=>k==='E13'?'energy':k==='W'?'water':'food';
const units=k=>k==='E13'?'kWh':'kg';
const pValue=(k,x)=>k==='W'?String(x/1000):String(x);
const P=JSON.parse($('payload').textContent),file=P.raw;
const original=JSON.parse(file['data/state.json']);
const master='<!doctype html>\n'+document.documentElement.outerHTML;
const EN=P.energyScale,W=P.waterScale,F=BigInt(P.foodScale);
const forecast=P.rows.map(([people,garden,cap,mines,stations,fixed,unit,harvest,foodDemand,imported,off,installedO,onlineO])=>({
 people,garden,cap,mines,stations,fixed,unit,harvest:BigInt(harvest),foodDemand:BigInt(foodDemand),imported,off,installedO,onlineO
}));
let base=null;
const qty=x=>Number(x)/Number(F);
function limits(k) {
 if(k==='E13')return {min:632,max:1000,nominal:637,edge:P.power.latest,tight:[632,650],step:1};
 if(k==='W')return {min:0,max:99999,nominal:93000,edge:P.water.minValue,tight:[90950,91070],step:1};
 const b=P.batches[k];expect(b&&Object.hasOwn(P.batches,k),'未知补给事件');
 return {min:0,max:b.nominal,nominal:b.nominal,edge:b.floor,tight:[Math.max(0,b.floor-50),Math.min(b.nominal,b.floor+50)],step:1};
}
function model(k,value){
 const l=limits(k);
 expect(Number.isInteger(value)&&value>=l.min&&value<=l.max,'实验条件超界');
 const res=primary(k),rate=k==='W'?value:93000,restore=k==='E13'?value:637;
 const batch=P.batches[k],share=base!==null;
 const O=80000000;let o=180*O;
 let trace=[null],w=450*W,f=650n*F,b=1200*EN,unfed=0n,underPower=0;
 let gardenMiss=0,personMiss=0,cum=0,net=0,missDays=0,first=null,change=null;
 let low=Infinity,lowSol=null,refill=null,energyDelta=0,iceDelta=0;
 for(let i=0;i<MAX;i++){
  const s=i+1,x=forecast[i],prior=share?base.trace[s]:null;
  const fault=s>=631&&s<restore;
  const off=fault?'P04|P05|P06':x.off;
  let oxygen,water,energy,food,netToday=0,ice;
  if(!share){
   const cap=(260+180*x.installedO)*O,demand=x.people*68225419;
   const made=Math.min(x.onlineO*1972783200,cap-o+demand);
   const close=o+made-demand;
   expect(Number.isSafeInteger(close)&&close>=0&&close<=cap,'氧气整数账不平');
   oxygen={open:o/O,delivered:0,produced:made/O,recycled:0,demand:demand/O,used:demand/O,loss:0,spill:0,close:close/O,shortfall:0,cap:cap/O};
   o=close;
  }else oxygen=prior.a.oxygen;
  if(!share||k==='W'){
   const residents=x.people*20,crops=x.garden*150000;
   const need=crops+residents*(W-rate);
   ice=Math.min(x.mines*32*W,x.cap*W-w+need);
   const available=w+ice,uncovered=Math.max(0,need-available);
   const cropGap=Math.max(0,crops-available),rGap=uncovered-cropGap;
   const usedCrops=(crops-cropGap)/W,usedPeople=residents-rGap/(W-rate);
   const grossGap=cropGap/W+rGap/(W-rate);
   const close=available-Math.min(available,need);
   water={open:w/W,delivered:0,produced:ice/W,recycled:usedPeople*rate/W,demand:residents+crops/W,
    used:usedPeople+usedCrops,loss:0,spill:0,close:close/W,shortfall:grossGap,cap:x.cap};
   w=close;netToday=uncovered/W;
   gardenMiss+=cropGap;personMiss+=rGap;net=(gardenMiss+personMiss)/W;
   if(res==='water')cum=gardenMiss/W+personMiss/(W-rate);
  }else{
   water=prior.a.water;ice=Math.round(water.produced*W);
  }
  if(!share||!batch){
   const inc=(x.stations-(fault?3:0))*x.unit;
   const demand=x.fixed+ice*3630,available=b+inc,used=Math.min(available,demand);
   const cap=(x.stations+1)*1200,close=Math.min(cap*EN,available-used);
   expect(Number.isSafeInteger(available)&&Number.isSafeInteger(demand),'储电单位越界');
   energy={open:b/EN,delivered:0,produced:inc/EN,recycled:0,demand:demand/EN,used:used/EN,loss:0,
    spill:(available-used-close)/EN,close:close/EN,shortfall:(demand-used)/EN,cap};
   b=close;
   if(res==='energy'){underPower+=demand-used;cum=underPower/EN}
   if(!refill&&s>=restore&&close===cap*EN)refill=s;
  }else energy=prior.a.energy;
  if(!share||batch){
   const shipment=batch&&s===batch.sol?value:x.imported;
   const have=f+x.harvest+BigInt(shipment)*F;
   const fed=have<x.foodDemand?have:x.foodDemand;
   food={open:qty(f),delivered:shipment,produced:qty(x.harvest),recycled:0,demand:qty(x.foodDemand),used:qty(fed),
    loss:0,spill:0,close:qty(have-fed),shortfall:qty(x.foodDemand-fed),cap:null};
   f=have-fed;
   if(res==='food'){unfed+=x.foodDemand-fed;cum=qty(unfed)}
  }else food=prior.a.food;
  const a={oxygen,water,food,energy},q=a[res];
  if(s>=631&&k==='E13'||k==='W'||batch&&s>=batch.sol){
   if(q.close<low){low=q.close;lowSol=s}
  }
  if(q.shortfall>0){first??=s;missDays++}
  expect(energy.shortfall===0||k==='E13','试验触发额外供电约束');
  if(share){
   const old=prior.a[res];
   if(!change&&(old.close!==q.close||old.produced!==q.produced||old.recycled!==q.recycled||old.delivered!==q.delivered||off!==prior.off))change=s;
   energyDelta+=Math.round(energy.produced*EN)-Math.round(prior.a.energy.produced*EN);
   iceDelta+=ice-Math.round(prior.a.water.produced*W);
  }
  trace.push({s,a,off,first,cum,netToday,net});
  if(energy.shortfall>0)break;
 }
 const through=trace.length-1;
 const result={kind:k,value,res,trace,through,first,firstGap:first?trace[first].a[res].shortfall:0,
  low,lowSol,cum,net,missDays,change,refill,close:trace[through].a[res].close,
  energyDelta:energyDelta/EN,iceDelta:iceDelta/W};
 expect((first===null)===(k==='E13'?value<=l.edge:value>=l.edge),'解析界与日账不一致');
 return result;
}
function audit(){
 base=model('E13',637);
 expect(base.through===MAX&&original.days.length===MAX&&base.first===null,'基准未满一千日');
 for(let s=1;s<=MAX;s++){
  const row=base.trace[s],d=original.days[s-1];
  expect(s===d.sol&&row.off===d.offline.join('|'),'基础日历异常');
  for(const k of ids)for(const key of keys){
   const q=row.a[k][key],x=d.ledger[k][key];
   expect(q===null?x===null:Number.isFinite(q)&&Math.abs(x-q)<=EPS,'日账不符 '+s+' '+k+' '+key);
  }
 }
 for(const r of P.baseProbe){
  const q=model(r.kind,r.value);
  expect(q.first===r.first&&q.through===r.through&&Math.abs(q.close-r.close)<=EPS&&
   Math.abs(q.cum-r.gap)<=EPS&&Math.abs(q.net-r.net)<=EPS,'对照不符 '+r.kind);
 }
}
function scope(row,kind){
 if(!row)return '仅原版';
 if(row.first===null)return '满供';
 if(kind==='E13')return '拒绝当日供电核算';
 if(kind==='W')return '欠供对照';
 return '固定干粮收支';
}
const state={kind:'E13',value:644,sol:643,span:'focus',expanded:false,exact:false,band:null};
let trial=null,range=null,ready=false;
const mine=()=>trial.trace[state.sol];
const actual=()=>base.trace[state.sol].a[trial.res];
const here=()=>mine()?.a[trial.res];
const originalAt=s=>base.trace[s].a[trial.res];
function focusDay(run){
 if(run.first)return run.first;
 if(run.kind==='W')return 1000;
 return run.lowSol;
}
function decide(k,v){
 const b=P.batches[k],limit=limits(k),pass=!trial.first;
 if(k==='E13'){
  return pass?(v===644?'最迟第 644 日恢复供电':'比最迟恢复日早 '+(644-v)+' 日'):'第 '+trial.first+' 日首次缺电';
 }
 if(k==='W')return pass?'第 1,000 日仍有 '+show(trial.close,4)+' kg 水':'第 '+trial.first+' 日首次缺水';
 return pass?(limit.edge===0?'这批干粮可全减，千日内仍够用':'本批至少要带 '+show(b.floor)+' kg 干粮'):'第 '+trial.first+' 日首次缺粮';
}
function summaryMetrics(){
 const {kind:k,value:v}=state,r=trial,b=P.batches[k],fail=!!r.first;
 if(k==='E13')return fail?
  [['首日欠电',r.firstGap,'kWh',3],['已满供至',r.first-1,'日'],['最迟恢复日',644,'日']]:
  [['停发时长',v-631,'日'],['故障后最低储电',r.low,'kWh',3],['重新满电日',r.refill,'日']];
 if(k==='W')return fail?
  [['首日毛缺口',r.firstGap,'kg',3],['首日净缺口',r.trace[r.first].netToday,'kg',4],['欠供天数',r.missDays,'日']]:
  [['最低达标值',91.013,'%',3],['回收率差额',(v-93000)/1000,'百分点',3],['累计采水差额',r.iceDelta,'kg',1]];
 return fail?
  [['首日缺餐折粮',r.firstGap,'kg',3],['累计欠供',r.cum,'kg',3],['整千克下限',b.floor,'kg']]:
  [['比原版少带',b.nominal-v,'kg'],['到货后最低余粮',r.low,'kg',3],['末日余粮',r.close,'kg',2]];
}

function fieldConfig(){
 const k=state.kind,v=state.value,b=P.batches[k],lim=limits(k);
 document.body.dataset.mode=kindOf(k);
 document.body.classList.toggle('fail',!!trial.first);
 document.querySelectorAll('[data-mode]').forEach(btn=>btn.setAttribute('aria-pressed',btn.dataset.mode===kindOf(k)));
 $('shipment').hidden=!b;
 if(b)$('batch').value=k;
 const props=k==='E13'?
  ['三路停发，最迟哪天要恢复？','P04、P05、P06 从第 631 日起停发。储电仍可用，恢复当天重新发电。','恢复发电首日','Sol','原版第 637 日恢复。这里改恢复日期，其他设备照原计划运行。']:
  k==='W'?
  ['居民用水至少要回收多少？','从第 1 日起采用同一个回收率。优先满足温室净补水，采水量和用电量跟着变化。','居民用水回收率','%','原版为 93%。每格 0.001 个百分点。回收率按居民实际拿到的水量计算。']:
  ['这批干粮，最多能少带多少？',k+' 在第 '+b.sol+' 日接入 '+b.count+' 人。只减这批干粮，人员、日期、其他到货与温室收成固定。','实际到货总量','kg','原版装载 '+scaleText(b.nominal)+' kg。填 0 仍接人。按整千克减载，未推算飞船载重上限。'];
 ['question','premise','fieldLabel','suffix','hint'].forEach((id,i)=>set(id,props[i]));
 const vText=pValue(k,v);
 $('param').value=vText;
 $('param').inputMode=k==='W'?'decimal':'numeric';
 $('param').style.setProperty('--field',Math.max(3.6,vText.length+.8)+'ch');
 $('minus').disabled=v===lim.min;$('plus').disabled=v===lim.max;
 $('param').setAttribute('aria-label',props[2]+'，'+props[3]);
 set('scope',pValue(k,lim.min)+' – '+pValue(k,lim.max));
 const extent=lim.tight[1]-lim.tight[0];
 const local=bounded(v-Math.floor(extent/2),lim.min,lim.max-extent);
 const fixed=state.band&&state.band[0]<=v&&v<=state.band[1];
 const [lo,hi]=state.expanded?[lim.min,lim.max]:fixed?state.band:v<lim.tight[0]||v>lim.tight[1]?[local,local+extent]:lim.tight;
 state.band=[lo,hi];
 const slider=$('slider');
 slider.min=lo;slider.max=hi;slider.value=v;
 slider.setAttribute('aria-valuetext',vText+' '+props[3]);
 $('fill').style.width=100*(v-lo)/(hi-lo)+'%';
 $('marker').hidden=lim.edge<lo||lim.edge>hi;
 $('marker').style.left=100*bounded((lim.edge-lo)/(hi-lo),0,1)+'%';
 set('lo',pValue(k,lo));set('hi',pValue(k,hi));
 set('expand',state.expanded?'收窄刻度':'展开全范围');
 const presets=k==='E13'?[[637,'原版 637'],[644,'最迟 644'],[645,'延至 645']]:
 k==='W'?[[93000,'原版 93%'],[90000,'90%'],[91013,'91.013%'],[91012,'91.012%']]:
 [[b.nominal,'原版'],[b.floor,'最低 '+b.floor+' kg'],...(b.floor?[[b.floor-1,'少 1 kg'],[0,'全减']]:[])];
 $('presets').innerHTML=presets.map(([x,label])=>'<button data-value="'+x+'" aria-pressed="'+(x===v)+'">'+label+'</button>').join('');
 const fail=!!trial.first;
 set('status',fail?'出现欠供':'千日满供');
 set('decision',decide(k,v));
 $('metrics').innerHTML=summaryMetrics().map(([name,x,unit,d])=>'<div><span>'+name+'</span><b>'+show(x,d??0)+'</b><i>'+unit+'</i></div>').join('');
 let reverse,ask,answer,cta;
 if(k==='E13'){
  reverse=fail?644:645;
  ask=fail?'怎样才能守住供电？':'再晚 1 日会怎样？';
  if(!fail&&v!==644)ask='最迟第 644 日恢复';
  answer=fail?'最迟第 644 日恢复。第 643 日结束时仅余 69.6235 kWh，挪后一天就不够。':
   '第 645 日才恢复，第 644 日就会先缺 756.4239 kWh。';
  cta=fail?'改到第 644 日':'试第 645 日';
 }else if(k==='W'){
  reverse=fail?91013:91012;
  ask=fail?'还差多少才够？':'把回收率调低一格';
  if(fail)ask='可输入的最低达标值';else if(v!==91013)ask='临界值下方的反例';
  answer=fail?'按 0.001 个百分点一档，91.013% 可满供，末日还剩 5.7248 kg。':
   '降到 91.012%，第 1,000 日首次缺净补水 2.2848 kg，对应居民毛缺口约 25.42 kg。';
  cta='试 '+pValue(k,reverse)+'%';
 }else if(b.floor){
  reverse=fail?b.floor:b.floor-1;
  ask=fail?'回到全期够用的下限':'比最低货量少 1 kg';
  const counter=model(k,reverse);
  answer=fail?'最少带 '+b.floor+' kg，可比原版少带 '+scaleText(b.nominal-b.floor)+' kg，其他条件不变。':
   '若只带 '+(b.floor-1)+' kg，第 '+counter.first+' 日会先缺 '+show(counter.firstGap,4)+' kg。';
  cta='改成 '+reverse+' kg';
 }else{
  reverse=v===0?b.nominal:0;
  ask='千日内看不到失效点';
  answer='即使这批不带干粮，末日仍余 '+show(model(k,0).close,3)+' kg。只能判断到第 1,000 日。';
  cta=reverse===0?'试试全减':'恢复原货量';
 }
 set('edgeLabel',ask);set('counterText',answer);set('reverse',cta+' →');
 $('reverse').dataset.value=reverse;
 clearError('inputError');
}
function defaultWindow(){
 const k=state.kind,b=P.batches[k];
 if(state.span==='all')return [1,MAX];
 let lo,hi;
 if(k==='E13'){lo=626;hi=652}
 else if(k==='W'){
  const t=trial.first??1000;
  lo=Math.max(1,t-75);hi=Math.min(MAX,t+30);
  if(t>980)lo=915;
 }else{
  const t=trial.first||trial.lowSol;
  lo=Math.max(1,Math.min(b.sol,t)-14);hi=Math.min(MAX,Math.max(b.sol,t)+20);
 }
 if(state.sol<lo||state.sol>hi){
  const pad=k==='E13'?14:48;
  lo=Math.max(1,state.sol-pad);hi=Math.min(MAX,state.sol+pad);
 }
 return [lo,hi];
}
function plot(){
 if(!trial||$('lab').hidden)return;
 const k=state.kind,s=state.sol,r=trial.res,box=$('chart');
 const [lo,hi]=defaultWindow();const width=Math.max(box.clientWidth,225),height=Math.max(box.clientHeight,155);
 const compact=width<525;
 const left=width<395?42:56,right=width-(compact?12:20),top=26,bottom=height-26;
 const x=t=>left+(t-lo)*(right-left)/(hi-lo);
 const gap=Math.max(1,(right-left)/(hi-lo));
 const value=(run,t)=>run.trace[t]?.a[r].close??null;
 let max=0;
 for(let d=lo;d<=hi;d++)max=Math.max(max,value(base,d),value(trial,d)??0);
 const unit=max>10000?1000:max>3000?500:max>700?100:max>150?50:max>25?10:1;
 const ceiling=Math.max(4,Math.ceil(max/unit)*unit);
 const y=v=>bottom-v*(bottom-top)/ceiling;
 const point=(a,b)=>a.toFixed(2)+','+b.toFixed(2);
 range={lo,hi,left,right,width,height};
 let grid='',lines='',marks='';
 const text=(xx,yy,caption,style='',anchor='middle')=>'<text class="'+style+'" x="'+xx+'" y="'+yy+'" text-anchor="'+anchor+'">'+caption+'</text>';
 const stroke=(x1,y1,x2,y2,cls)=>'<line class="'+cls+'" x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'"/>';
 const tickCount=width<440?2:4;
 for(let j=0;j<=tickCount;j++){
  const v=ceiling*j/tickCount;
  grid+=stroke(left,y(v),right,y(v),'axis');
  grid+=text(left-7,y(v)+4,compact?nstring(v):scaleText(v,2),'','end');
 }
 const count=Math.max(2,Math.min(8,Math.floor((right-left)/(compact?60:80))));
 for(let i=0;i<=count;i++){
  const d=Math.round(lo+(hi-lo)*i/count);
  grid+=text(x(d),height-6,i===0?'Sol '+d:d,'',i===0?'start':i===count?'end':'middle');
 }
 if(k==='E13'&&hi>=631&&lo<state.value){
  const a=Math.max(x(631)-gap/2,left),b=Math.min(right,x(Math.min(state.value-1,trial.through))+gap/2);
  if(b>a)grid='<rect x="'+a+'" y="'+top+'" width="'+(b-a)+'" height="'+(bottom-top)+'" fill="#f5eee2"/>'+grid;
 }
 if(k==='E13'&&trial.first&&trial.first<hi){
  const bx=bounded(x(trial.first),left,right);
  grid='<rect x="'+bx+'" y="'+top+'" width="'+(right-bx)+'" height="'+(bottom-top)+'" fill="#f0f2f3"/>'+grid;
  if(right-bx>94)marks+=text((bx+right)/2,top+21,'试验已停止','tip');
 }
 const segments=(tr)=>{
  const a=[];
  for(let d=lo;d<=hi;d++){const v=value(tr,d);if(v!==null)a.push(point(x(d),y(v)))}
  return a.join(' ');
 };
 const basePts=segments(base),trialPts=segments(trial);
 lines='<polyline class="baseline" points="'+basePts+'"/>';
 if(trialPts){
  if(trial.first&&trial.first<=hi&&lo<=trial.through&&k!=='E13'){
   const start=bounded(x(trial.first)-gap/2,left,right);
   grid='<rect x="'+start+'" width="'+(right-start)+'" y="'+top+'" height="'+(bottom-top)+'" fill="#fceee9"/>'+grid;
  }
  lines+='<polyline class="experiment" points="'+trialPts+'"/>';
  let coincident='';
  for(let d=lo;d<=hi;d++){
   const v=value(trial,d);
   if(v!==null&&Math.abs(v-value(base,d))<EPS)coincident+=point(x(d),y(v))+' ';
   else if(coincident){lines+='<polyline class="baseOnTop" points="'+coincident+'"/>';coincident=''}
  }
  if(coincident)lines+='<polyline class="baseOnTop" points="'+coincident+'"/>';
 }
 if(trial.first&&trial.first>=lo&&trial.first<=hi){
  const px=x(trial.first),py=y(value(trial,trial.first));
  marks+='<path d="M'+point(px,py-6)+' l6,6 -6,6 -6,-6Z" fill="#af3d26" stroke="#fff" stroke-width="1.5"/>';
  if(Math.abs(x(s)-px)>110)marks+=text(bounded(px,left+33,right-38),15,'首缺 '+trial.first,'tip');
 }
 const px=x(s),py=y(value(base,s)),ty=value(trial,s);
 const arrow=bounded(px,left+30,right-30);
 marks+=stroke(px,top-3,px,bottom+2,'cursor');
 marks+='<rect x="'+(arrow-30)+'" y="1" width="60" height="20" rx="4" fill="#243a3f"/>'+text(arrow,15,'Sol '+s,'cap');
 marks+='<circle cx="'+px+'" cy="'+py+'" r="5" stroke="var(--base)" stroke-width="2.4" fill="white"/>';
 if(ty!==null)marks+='<circle cx="'+px+'" cy="'+y(ty)+'" r="4.6" stroke="white" stroke-width="1.5" fill="var(--signal)"/>';
 box.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+width+' '+height+'" preserveAspectRatio="none" aria-hidden="true">'+grid+lines+marks+'</svg>';
 box.setAttribute('aria-valuenow',s);
 box.setAttribute('aria-valuetext','第 '+s+' 日，原版 '+show(value(base,s),4)+'，本次 '+(ty===null?'未结算':show(ty,4))+' '+units(k));
 set('chartName','日末'+names[r]+' · '+units(k));
 set('lbase',show(value(base,s),2));set('ltrial',ty===null?'未结算':show(ty,2));set('lDay','Sol '+s);
 let note=k==='E13'?'浅褐区为三路停发期。':'虚线与实线重合时，两组库存相同。';
 if(k==='E13'&&(hi<631||lo>=state.value))note='所选时段在计划停发期之外。';
 if(trial.first)note=k==='E13'?'试验在第 '+trial.first+' 日首次缺电，之后只画原版。':k==='W'?'首缺之后仅为欠供对照。':'首缺之后仅为固定收支下的余粮。';
 set('chartNote',note);
 $('all').setAttribute('aria-pressed',state.span==='all');
 $('focus').setAttribute('aria-pressed',state.span==='focus');
}

function condition(k=state.kind,v=state.value){
 return k==='E13'?'三路电源第 '+v+' 日恢复':k==='W'?'居民用水回收率 '+pValue(k,v)+'%':k+' 装载 '+v+' kg 干粮';
}
function sceneNotes(){
 const r=trial,k=state.kind,b=P.batches[k];
 if(k==='E13'){
  set('method','三路从第 631 日停发。电池容量按已安装电站计。逐一重算全部 369 个恢复日，只有 632 至 644 日可全程满供。改变负载、储电容量或故障目标后，边界须重算。');
  set('filmNote','原版第 637 日恢复，638 日回满。改日期会影响合闸、字幕和回充时序。3D 链接只打开原版当天。');
 }else if(k==='W'){
  set('method','按全部 500,500 个连续区间计算，最紧的是第 573 至 1,000 日。居民毛需求 800,960 kg，可用净补水 71,988 kg，解析下限为 182243 / 200240。千分之一个百分点的输入精度下，最低可填 91.013%。');
  set('filmNote','原片并列展示 93% 与 90% 两条路径。改回收率会改变实采水量和电力需求。3D 链接只打开 93% 基准。');
 }else{
  set('method','从该批到货日起，在所有原版日末库存中取最小值。原装载量减去该值，若为负则取 0。整千克下限再向上取整。该算法要求其他批次、人员和每日收支不变，且干粮仓无固定上限。');
  set('filmNote',k==='E18'?'原片中 3 吨指原版 E18 干粮。改载量后该字幕不能直接沿用。3D 只打开原版。':
   '只改 '+k+' 的干粮。人员和其他到货不变。第 967 日仍有 3 吨干粮到货。3D 只打开原版。');
 }
}
function sheet(){
 const s=state.sol,k=state.kind,r=trial.res,row=mine(),a=actual(),t=here(),unit=units(k);
 const fine=state.exact?6:3;
 $('probe').value=s;$('previous').disabled=s===1;$('next').disabled=s===MAX;
 $('go').setAttribute('href','赤昼-离线演示器.html#sol='+s+'&tab=life');
 const cue=[],seen=new Set();
 const mark=(d,name)=>{if(d&&!seen.has(d)){cue.push('<button data-sol="'+d+'" aria-pressed="'+(d===s)+'">'+name+' '+d+'</button>');seen.add(d)}};
 if(k==='E13')mark(631,'停发');
 if(P.batches[k])mark(P.batches[k].sol,'到货');
 if(trial.change&&trial.change!==1)mark(trial.change,'首变');
 if(trial.first)mark(trial.first,'首缺');
 else mark(trial.lowSol,'最低');
 if(k==='E13'&&!trial.first){mark(state.value,'恢复');mark(trial.refill,'回满')}
 if(k==='W'){mark(498,'90% 首缺');mark(573,'约束起点')}
 mark(MAX,'末日');
 $('cue').innerHTML=cue.join('');
 document.body.classList.toggle('exact',state.exact);
 set('more',state.exact?'简明数值':'最多 6 位小数');
 set('sheetTitle','第 '+s+' 日 · '+(r==='water'?'用水':r==='energy'?'供电':'干粮')+' / '+unit);
 let rows='';
 function push(label,x,y,cls=''){
  const delta=y==null?null:y-x;
  rows+='<tr class="'+cls+'"><th scope="row">'+label+'</th><td>'+show(x,fine)+'</td><td>'+show(y,fine)+'</td><td>'+signed(delta,fine)+'</td></tr>';
 }
 const line=(label,col,cls)=>push(label,a[col],t?.[col],cls);
 line('日初库存','open');
 if(k==='W')line('实际回收','recycled');
 if(r==='food')line('当日到货','delivered');
 line(r==='food'?'温室收成':r==='water'?'矿站实采':'当日发电','produced');
 line(r==='water'?'用水毛需求':'需求','demand');
 line('实际供应','used');
 if(r==='energy')line('弃电','spill');
 line('日末库存','close','total');
 line(k==='W'?'当日毛缺口':'当日未供','shortfall',t?.shortfall?'missing':'');
 if(k==='W')push('净补水缺口',0,row?.netToday);
 push(k==='W'?'累计毛缺口':'累计未供',0,row?.cum);
 $('entries').innerHTML=rows;
 let heading,explanation,boundary,equation;
 if(!row){
  heading='第 '+trial.first+' 日已无法满足需求';
  explanation='第 '+s+' 日仍能查到原版日账。试验从首次缺电后停止，后续采水、制氧、温室用电与库存都没有验证。表中横线表示未结算。';
  equation='首缺 '+show(trial.firstGap,7)+' kWh';
  boundary='可回到第 '+trial.first+' 日看供需差，或把首个恢复日改为第 644 日再试。';
 }else{
  if(k==='E13'){
   const available=t.open+t.produced;
   heading=t.shortfall?'当日储电不足':t.close<t.open?'这一天动用了储电':t.close>t.open?'储电正在回补':'供电有余量';
   explanation='日初 '+show(t.open,4)+' kWh，加上发电 '+show(t.produced,4)+' kWh，可供 '+show(available,4)+' kWh。';
   if(t.shortfall)explanation+='需求 '+show(t.demand,4)+' kWh，尚缺 '+show(t.shortfall,4)+' kWh。试验在此停止。';
   else if(t.close<t.open)explanation+='当日发电低于需求，电池补上 '+show(t.open-t.close,4)+' kWh。';
   else if(t.spill>0)explanation+='储电达到 '+show(t.cap)+' kWh 后，多余的 '+show(t.spill,4)+' kWh 记作弃电。';
   else explanation+='扣除实际负载，日末还存 '+show(t.close,4)+' kWh。';
   if(s>=642&&s<=649)explanation+='第 642 日 I05 水冰矿投运，实采从 112.8 增至 160 kg，首日总负载多了 109.84 kWh。';
   equation='日初 + 发电 − 实供 − 弃电 ≈ '+show(t.close,6)+' kWh';
   boundary='最迟第 644 日恢复。前 13 日停发结束时只余 69.6235 kWh。日结满供不保证每小时都够电。';
   if(state.value===644)boundary+='这一方案累计少发 '+show(-trial.energyDelta,3)+' kWh，弃电等量减少。';
  }else if(k==='W'){
   heading=t.shortfall?'回收量随实供一起减少':row.first?'当天水量恢复，旧缺仍在':'回收率会改变取水用电';
   explanation='本日采水 '+show(t.produced,4)+' kg，用电 '+show(t.produced*2.2,4)+' kWh。原版采水 '+show(a.produced,4)+' kg。居民回收量按实供计，温室优先拿到净补水。';
   if(row.netToday)explanation+='本日缺 '+show(row.netToday,6)+' kg 净补水，对应毛缺口 '+show(t.shortfall,6)+' kg，不能相加。';
   equation='日初 + 实采 + 回收 − 实供 ≈ '+show(t.close,6)+' kg';
   boundary='千日满供要求至少回收约 91.01228526%。本次累计缺净补水 '+show(trial.net,6)+' kg。欠供后的数值仅供对照。';
  }else{
   const b=P.batches[k];
   heading=t.shortfall?'当天缺餐，库存不透支':row.first?'后来的粮食不能补回旧缺':s<b.sol?'本批还没抵达':'按实际库存供餐';
   explanation='日初 '+show(t.open,4)+' kg，当天到货 '+show(t.delivered,4)+' kg，温室收获 '+show(t.produced,4)+' kg，实际供应 '+show(t.used,4)+' kg。';
   if(row.first)explanation+='此前或当天已有欠供，之后仅按固定收支继续计算。';
   equation='日初 + 到货 + 收成 − 实供 ≈ '+show(t.close,6)+' kg';
   boundary=b.floor?k+' 不缺餐至少需要 '+show(b.mass,6)+' kg。只按整千克装载，最多可减 '+scaleText(b.nominal-b.floor)+' kg。':'本批全部减载也能维持到第 1,000 日。观察在这里结束，无法从这段日历得出之后还可延迟多久。';
  }
 }
 set('interpret',heading);set('explanation',explanation);
 set('equationTitle',!row?'试验停止位置':scope(row,k)+' · 日末核算');
 set('equation',equation);set('boundary',boundary);
}
function anchor(){
 return state.kind+'='+pValue(state.kind,state.value)+'&sol='+state.sol+'&span='+state.span;
}
function sync(){
 const key='#'+anchor();
 if(location.hash!==key){
  try{history.replaceState(null,'',key)}catch(_){/* file previews may disallow hash changes */}
 }
}
function chosen(s,keepFocus=false){
 state.sol=bounded(Math.round(s),1,MAX);
 clearError('findError');sheet();plot();sync();
 if(keepFocus)$('chart').focus({preventScroll:true});
}
function redraw(k,v,sol,span='focus',expanded=false,band=null){
 const q=model(k,v);
 state.kind=k;state.value=v;state.sol=sol??focusDay(q);state.span=span;state.expanded=expanded;state.band=band;
 trial=q;
 fieldConfig();sceneNotes();chosen(state.sol);
}
function parseValue(kind,s){
 let x;
 if(kind==='W'){
  if(!/^(?:0|[1-9]\d?)(?:\.\d{1,3})?$/.test(s))return null;
  const [a,b='']=s.split('.');
  x=Number(a)*1000+Number(b.padEnd(3,'0'));
 }else{
  if(!/^(?:0|[1-9]\d{0,4})$/.test(s))return null;
  x=Number(s);
 }
 const limit=limits(kind);return x>=limit.min&&x<=limit.max?x:null;
}
function readRoute(){
 const raw=location.hash.slice(1)||document.querySelector('meta[name=decision-start]').content;
 const p=new URLSearchParams(raw),allowed=['E13','W',...Object.keys(P.batches)];
 const found=[...p.keys()].filter(k=>allowed.includes(k));
 if(found.length!==1||[...p.keys()].some(k=>!allowed.includes(k)&&k!=='sol'&&k!=='span')||
   p.getAll('sol').length>1||p.getAll('span').length>1)return null;
 const k=found[0],text=p.get(k),value=text?parseValue(k,text):limits(k).edge;
 const date=p.get('sol'),span=p.get('span')||'focus';
 if(value===null||date!==null&&(!/^\d{1,4}$/.test(date)||+date<1||+date>MAX)||
    !['focus','all'].includes(span))return null;
 return [k,value,date===null?null:+date,span];
}
function route(){
 const values=readRoute();
 if(values)redraw(...values);
 else{redraw('E13',644);notify('入口参数无效，已恢复到第 644 日示例。')}
}
let msgTimer;
function notify(content){
 set('message',content);$('message').hidden=false;
 clearTimeout(msgTimer);msgTimer=setTimeout(()=>{$('message').hidden=true},3700);
}
function clearError(id){$(id).hidden=true;$(id).textContent=''}
function invalid(id,text){set(id,text);$(id).hidden=false}
function commitValue(){
 const k=state.kind,value=parseValue(k,$('param').value.trim());
 if(value===null){
  const l=limits(k);
  invalid('inputError','请填 '+pValue(k,l.min)+' 至 '+pValue(k,l.max)+(k==='W'?' 的百分数，至多 3 位小数。':' 的整数。')+' 未应用这次输入。');
  $('param').value=pValue(k,state.value);return;
 }
 clearError('inputError');
 if(value!==state.value)redraw(k,value);
 else $('param').value=pValue(k,state.value);
}
function commitDate(){
 const v=$('probe').value.trim();
 if(!/^\d{1,4}$/.test(v)||+v<1||+v>MAX){
  invalid('findError','请填 1 至 1,000 的整数。已保留之前的日期。');$('probe').value=state.sol;return;
 }
 chosen(+v);
}
function moveParam(step){
 const l=limits(state.kind),v=bounded(state.value+step,l.min,l.max);
 if(v!==state.value)redraw(state.kind,v,null,'focus',state.expanded,state.band);
}
function rangePick(px){
 const x=px-$('chart').getBoundingClientRect().left;
 return bounded(Math.round(range.lo+(x-range.left)/(range.right-range.left)*(range.hi-range.lo)),range.lo,range.hi);
}
function bind(){
 $('batch').innerHTML=Object.entries(P.batches).map(([id,b])=>'<option value="'+id+'">'+id+' · 第 '+b.sol+' 日 · '+b.count+' 人</option>').join('');
 document.querySelectorAll('[data-mode]').forEach(btn=>btn.onclick=()=>{
  const k={power:'E13',water:'W',food:'E16'}[btn.dataset.mode];
  if(btn.dataset.mode!==kindOf(state.kind))redraw(k,limits(k).edge);
 });
 $('batch').onchange=e=>redraw(e.target.value,limits(e.target.value).edge);
 $('minus').onclick=()=>moveParam(-1);$('plus').onclick=()=>moveParam(1);
 $('param').onchange=commitValue;
 $('param').onkeydown=e=>{
  if(e.key==='Enter'){e.preventDefault();commitValue();$('param').select()}
  if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();moveParam(e.key==='ArrowUp'?1:-1)}
 };
 $('slider').oninput=e=>redraw(state.kind,+e.target.value,null,'focus',state.expanded,state.band);
 $('expand').onclick=()=>{
  state.expanded=!state.expanded;state.band=null;fieldConfig();
 };
 $('presets').onclick=e=>{const b=e.target.closest('[data-value]');if(b)redraw(state.kind,+b.dataset.value)};
 $('reverse').onclick=e=>redraw(state.kind,+e.currentTarget.dataset.value);
 $('probe').onchange=commitDate;
 $('probe').onkeydown=e=>{
  if(e.key==='Enter'){e.preventDefault();commitDate();$('probe').select()}
  if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();chosen(state.sol+(e.key==='ArrowUp'?1:-1))}
 };
 $('previous').onclick=()=>chosen(state.sol-1);$('next').onclick=()=>chosen(state.sol+1);
 $('find').onclick=()=>{$('probe').focus();$('probe').select();$('ledgerCard').scrollIntoView({block:'start'})};
 $('more').onclick=()=>{state.exact=!state.exact;sheet()};
 $('cue').onclick=e=>{const b=e.target.closest('[data-sol]');if(b)chosen(+b.dataset.sol)};
 $('all').onclick=()=>{state.span='all';plot();sync()};
 $('focus').onclick=()=>{state.span='focus';chosen(focusDay(trial))};
 let dragging=null;
 const c=$('chart');
 c.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0)return;
  dragging=e.pointerId;c.setPointerCapture(e.pointerId);chosen(rangePick(e.clientX),true);
 };
 c.onpointermove=e=>{if(e.pointerId===dragging)chosen(rangePick(e.clientX))};
 c.onpointerup=c.onpointercancel=c.onlostpointercapture=()=>{dragging=null};
 c.onkeydown=e=>{
  const d=({ArrowLeft:-1,ArrowRight:1,ArrowUp:10,ArrowDown:-10,Home:1-state.sol,End:MAX-state.sol})[e.key];
  if(typeof d==='number'){e.preventDefault();chosen(state.sol+d,true)}
 };
 window.addEventListener('hashchange',route);
 window.addEventListener('beforeprint',plot);window.addEventListener('afterprint',plot);
 if(typeof ResizeObserver==='function')new ResizeObserver(()=>plot()).observe(c);
 else window.addEventListener('resize',plot);
 $('copy').onclick=copyText;
 $('close').onclick=()=>$('manual').close();
 $('save').onclick=savePage;
 $('print').onclick=()=>window.print();
 $('tsv').onclick=()=>saveBlob(new Blob([tsv()],{type:'text/tab-separated-values;charset=utf-8'}),'赤昼-'+keyText()+'-日账.tsv');
 $('bundle').onclick=downloadAll;
}

function textSummary(){
 const run=trial,k=state.kind,d=state.sol,u=units(k),b=P.batches[k];
 const lines=['赤昼 · 火星基地 1,000 日单条件试验',condition()+'。其他条件沿用原版。'];
 if(run.first)lines.push('出现欠供。第 '+run.first+' 日首次缺 '+show(run.firstGap,8)+' '+u+'，此前连续满供 '+(run.first-1)+' 日。');
 else lines.push('按本次条件可满供 1,000 日。Sol 1,000 日末'+names[run.res]+' '+show(run.close,8)+' '+u+'。');
 if(k==='E13'){
  lines.push('第 631 日起三路停发。最迟第 644 日恢复，再晚 1 日会先缺 756.4238968 kWh。');
  if(!run.first)lines.push('停发后最低储电 '+show(run.low,7)+' kWh，位于第 '+run.lowSol+' 日。第 '+run.refill+' 日回满。');
  else lines.push('第 '+run.first+' 日仅作供需核算，之后停止试验。');
 }else if(k==='W'){
  lines.push('回收率精确界 182243 / 200240。按 0.001 个百分点步长，91.013% 可满供。');
  lines.push('累计毛缺口 '+show(run.cum,7)+' kg，净补水缺口 '+show(run.net,7)+' kg，不可相加。');
 }else{
  lines.push('第 '+b.sol+' 日到货。原装载 '+b.nominal+' kg，保供整数下限 '+b.floor+' kg。');
  lines.push('累计欠供 '+show(run.cum,8)+' kg。末日物理余粮 '+show(run.close,8)+' kg。旧缺不因新到货而抵销。');
  if(!b.floor)lines.push('即使撤去本批干粮，观察期内也没触底，无法推断之后的情形。');
 }
 lines.push('第 '+d+' 日末'+names[run.res]+'，原版 '+show(actual().close,8)+' '+u+'，本次 '+
  (here()?show(here().close,8)+' '+u+'，差额 '+signed(here().close-actual().close,8)+' '+u:'未结算')+'。');
 lines.push('按火星日汇总。出现欠供后的记录仅供固定收支对照。实验不改变成片或原验收。');
 lines.push('复查参数 #'+anchor(),'原始日账 SHA-256 '+P.hashes['data/ledger.csv']);
 return lines.join('\n');
}
async function copyText(){
 const content=textSummary();
 try{
  await navigator.clipboard.writeText(content);
  notify('已复制当前结论、选日和日账指纹');
 }catch(_){
  $('copyText').value=content;$('manual').showModal();
  $('copyText').focus();$('copyText').select();
 }
}
function keyText(){return state.kind+'-'+pValue(state.kind,state.value)+'-Sol'+state.sol}
function saveBlob(blob,name){
 const a=document.createElement('a'),link=URL.createObjectURL(blob);
 a.href=link;a.download=name;a.hidden=true;
 document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(link),30000);
}
function savePage(){
 const which=anchor().replaceAll('&','&amp;');
 const output=master.replace(/<meta name="decision-start" content="[^"]*">/,'<meta name="decision-start" content="'+which+'">');
 saveBlob(new Blob([output],{type:'text/html;charset=utf-8'}),'赤昼-试验-'+keyText()+'.html');
 notify('已生成可独立打开的当前试验副本');
}
function tsv(){
 const out=[P.header.join('\t')];
 for(let s=1;s<=MAX;s++){
  const row=trial.trace[s],k=trial.kind,r=trial.res;
  const orig=base.trace[s].a,a=row?.a[r],ref=orig[r].close;
  const eligible=!row?[]:!row.first||k==='W'?ids:[r];
  const wh=eligible.includes('water'),el=eligible.includes('energy');
  const fields=[s,scope(row,k),title[r],units(k),ref,a?.close,a?a.close-ref:null,a?.shortfall,row?.cum,
   wh?row.netToday:null,wh?row.net:null,orig.energy.produced,orig.energy.demand,orig.energy.close,
   el?row.off:''];
  for(const kind of ids)for(const key of keys)fields.push(eligible.includes(kind)?row.a[kind][key]:null);
  expect(fields.length===P.header.length,'日账列数');
  out.push(fields.map(x=>typeof x==='number'?nstring(x):x??'').join('\t'));
 }
 return '\ufeff'+out.join('\r\n')+'\r\n';
}
const crcTable=Uint32Array.from({length:256},(_,x)=>{
 let r=x;for(let i=0;i<8;i++)r=(r>>>1)^((r&1)?0xedb88320:0);return r>>>0;
});
function zip(files){
 // Stored ZIP. Raw UTF-8 file names and deterministic DOS epoch.
 const entries=[],central=[];let start=0,total=0;
 const block=n=>new DataView(new ArrayBuffer(n));
 for(const [name,value]of Object.entries(files)){
  const nn=enc(name),data=enc(value);
  let crc=-1;for(const byte of data)crc=(crc>>>8)^crcTable[(crc^byte)&255];crc=(crc^-1)>>>0;
  const local=block(30),desc=block(46);
  local.setUint32(0,0x04034b50,true);local.setUint16(4,20,true);
  local.setUint16(6,0x0800,true);local.setUint16(12,33,true);local.setUint32(14,crc,true);
  local.setUint32(18,data.byteLength,true);local.setUint32(22,data.byteLength,true);local.setUint16(26,nn.byteLength,true);
  desc.setUint32(0,0x02014b50,true);desc.setUint16(4,20,true);
  new Uint8Array(desc.buffer).set(new Uint8Array(local.buffer,4,26),6);
  desc.setUint32(42,start,true);
  entries.push(local,nn,data);central.push(desc,nn);
  start+=30+nn.byteLength+data.byteLength;total+=46+nn.byteLength;
 }
 const last=block(22),count=Object.keys(files).length;
 last.setUint32(0,0x06054b50,true);last.setUint16(8,count,true);last.setUint16(10,count,true);
 last.setUint32(12,total,true);last.setUint32(16,start,true);
 return new Blob([...entries,...central,last],{type:'application/zip'});
}
async function downloadAll(){
 const btn=$('bundle');btn.disabled=true;
 const fileName='赤昼-实验数据-'+keyText()+'.zip';
 try{
  const data={...file,'daily.tsv':tsv(),'结论.txt':textSummary()+'\n'};
  const record={schema:P.schema,kind:trial.kind,value:trial.value,sol:state.sol,anchor:anchor(),
   primary:trial.res,first:trial.first,passed:trial.first===null,through:trial.through,
   shortTotal:trial.cum,netTotal:trial.net,sha256:{}};
  for(const [path,body]of Object.entries(data))record.sha256[path]=await digest(body);
  data['decision.json']=JSON.stringify(record,null,2)+'\n';
  saveBlob(zip(data),fileName);notify('已生成可独立核验的数据包');
 }catch(err){notify('数据打包失败，请单独下载日账或检查浏览器的本地文件权限。')}
 finally{btn.disabled=false}
}
async function start(){
 expect(window.crypto?.subtle&&window.BigInt,'请使用支持本地 SHA-256 与 BigInt 的浏览器');
 expect(await digest($('payload').textContent)===document.querySelector('meta[name=decision-source]').content,
        '输入指纹已改变，请重新获取完整 HTML');
 await Promise.all(Object.entries(P.hashes).map(async ([name,h])=>expect(await digest(file[name])===h,'原件校验失败 '+name)));
 expect(P.schema==='chizhou-decision-1','数据版本不符');
 audit();bind();
 $('fingerprint').innerHTML='原版日账 SHA-256 · '+P.hashes['data/ledger.csv']+'<br>规格 SHA-256 · '+P.hashes['SPEC.md'];
 set('seal','本地复算 · 10 组对照通过');
 $('lab').hidden=false;$('init').hidden=true;document.querySelector('.toolbar').hidden=false;route();
 ready=true;
 document.documentElement.dataset.ready='true';
}
start().catch(err=>{
 locked('无法核验本页。'+err.message+'。未给出决策结果。');
});'''

if __name__=="__main__":main()
