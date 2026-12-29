"""Assemble the portable film and evidence reader using only the frozen export tables."""
import argparse,base64,csv,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
REPO='https://github.com/Kzggzk/mars-colony-1000-days'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--conform',type=Path,default=ROOT/'.cache/conform')
p.add_argument('--brief-table',type=Path,default=ROOT/'evidence/release/brief/frames.csv')
p.add_argument('--kind',choices=['local','archive','pocket'],required=True)
p.add_argument('--out',type=Path,required=True)
o=p.parse_args()
def load(f):return json.loads((ROOT/f).read_bytes())
def csvrows(f):
    with Path(f).open(encoding='utf-8-sig',newline='')as a:return list(csv.DictReader(a))
def require(ok,note):
    if not ok:raise ValueError(note)
def hashed(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
files=load('evidence/release/print/release-hq.json')
require(hashed(o.conform/'frames.csv')==files['source']['frames.csv'],'different film clock')
state=load('data/state.json');days=state['days']
frames=csvrows(o.conform/'frames.csv')
brief=csvrows(o.brief_table)
require(len(frames)==3456 and len(brief)==720 and len(days)==1000,'time span')
slots=[]
last=None
for n,f in enumerate(frames):
    s=int(f['sol']);d=days[s-1];require(int(f['frame'])==n and d['sol']==s and int(f['people'])==d['population'] and int(f['modules'])==d['moduleCount'],'clock')
    for k in ('oxygen','water','food','energy'):
        raw=k+('_kWh' if k=='energy' else '_kg')
        require(abs(float(f[raw])-d['ledger'][k]['close'])<.000001,'cost')
    meta=[f['shot'],f['id'],f['rig']]
    if meta!=last:slots.append([n]+meta);last=meta
for n,f in enumerate(brief):
    require(n==int(f['frame']) and frames[int(f['src'])]['sol']==f['sol'],'short edit')
# All constraints apply only to the fixed model and its sequence of supplies.
# cue | sol | headline | what to look at | result | limitation | evidence | action | optional reference
cues=[
 (53,1,'只有 4 个床位','先看 T01 的锁扣和反馈灯，再沿接缝看向舱外。','4 名成员从 1 顶帐篷起步。氧、水和电先用预置库存，设备按日投运。','初始库存和近火轨道船队都是假设。','SPEC.md','setup',''),
 (404,40,'通电后还要等 35 日','看 G01 开关落下。到第 75 日再核粮环的第一笔产出。','每天都要供水、照明和温控。第一座温室在第 75 日才交出 1.274 kg 干粮。','产量与成熟期采用模型设定。','evidence/01/gate.md','grow','S19'),
 (741,151,'避难站不增加常住床位','进入 B01 的地下剖面，对照地表入口和床位数。','B01 投用后仍是 28 个常住床位。按投运日累计的居住舱与帐篷决定容量。','模型假设拟址附近有可用熔岩管。异地影像无法证实本站地下状况。','evidence/02/gate.md','cave','W04'),
 (1052,235,'I02 停采 8 日，水罐少 36.8 kg','听两口井的节拍。I02 停下后，I01 仍在供水。','第 228 到 235 日每天少补 4.6 kg 净水。库存从 1,600 降到 1,563.2 kg。','水罐补足差额，停机期间仍能满足当日需求。','evidence/milestones/0250/brief.md','mine','S13'),
 (1387,355,'光伏跌去 90%，电力仍有余量','同一个山脊被尘雾遮住，留意运转中的基荷设备。','光伏降至 45.76 kWh。当日发电仍比用量多 713.25 kWh。','风尘曲线是情景输入。全天有余量不保证小时级峰值。','docs/DUST.md','dust','S09'),
 (1614,446,'一台停转，制氧仍够用','O02 的转子制动。检查其他站的运行状态和供氧需求。','其余设备的制氧上限为 73.979 kg，当日 48 人所需 40.935 kg。','制氧上限与实际产量分列。系统尺寸来自设计假设。','evidence/05/gate.md','gas','S15'),
 (1875,535,'两个发射坪，共用一本日账','先看 D02 接电与自检，再看新坪首航和旧坪。','D02 在第 535 日投运。第 573 日迎来第一批 12 人，D01 仍保留。','接驳来自预置轨道库存，不代表地火发射周期。','evidence/06/gate.md','pad',''),
 (2252,636,'再晚 1 日，少 756.424 kWh','P07 表上的全站储电在第 636 日末为 5,302.755 kWh。回看三路隔离，再逐帧看合闸。','原案第 637 日恢复。试验最晚可推至第 644 日，再晚 1 日，第 644 日便缺电。','储量按日末统计。试验没有临时降载或增开电源。','analysis/LAB-GUIDE.md','power','S12'),
 (2608,798,'回收率相差 0.001 个百分点','这里是 I06 供水表。下一镜水量卡比较 93% 与 90%。进实验台可试临界值。','93% 的原案全程满足用水。第 1,000 日，91.012% 时净水缺 2.2848 kg，91.013% 时尚余 5.7248 kg。','本案精确下限约 91.012285%。这是给定采水、库容与需求下的结果。','evidence/milestones/1000/brief.md','water','S18'),
 (2750,872,'撤掉这船粮，第 958 日首次缺粮','追踪 E16 的卸货与放行。对照第 967 日才抵达的下一批。','撤掉第 872 日原有的 6,100 kg 干粮，第 958 至 966 日缺 475.708 kg。只改这一批，整千克至少需 476 kg。','不能把以后的到货追溯到缺口当天。其他条件保持不变。','analysis/arrival-margin.md','food','S17'),
 (2893,936,'第二次尘暴只剩 110.221 kWh 余量','看最密尘幕中仍在运转的设备。再查第 936 日发电和用电。','光伏衰减 96%。假设 10 路基荷都在线，当日发电超过当日用电 110.221 kWh。','这是当天的供需差额，电池日末库存另列。','evidence/milestones/1000/storm-load.md','lastdust','S08'),
 (3080,967,'接地后，仍要等放行','从 C128 的眼点看接地。去 3D 里切到四屏，比较坡板、载车和许可灯。','f3088 坡板接通，f3107 首车停稳，f3124 仍未许可。末批到达后日账记 128 人。','日内动作使用剪辑时钟，正式人口账是当天结账值。','evidence/10/gate.md','pov',''),
 (3264,1000,'第 1,000 日还有 20 张空床，食物仍靠补给','第 988 日 H12 投运，床位从 136 增至 148。千日终镜有 62 个模块。先看 8 个节点依次发信，再看 H01 的 8 盏灯倒序回传。','第 1,000 日温室产出 15.289 kg，128 人需 81.542 kg。当天自产占 18.75%。','至此 4 环没有欠供，但无法推出基地可脱离外部补给。','evidence/milestones/1000/brief.md','last','S17')]
extra={'power':'E13=645&sol=644','water':'W=91.012&sol=1000','food':'E16=0&sol=958','last':'E18=0&sol=1000'}
sources={}
for line in (ROOT/'SOURCES.md').read_text().splitlines():
    m=re.search(r'^\| ([WS]\d+) · \[([^\]]+)\]\((https://[^\s)]+)',line)
    if m:sources[m[1]]=[m[2],m[3]]
# Original line numbers allow an independent check even without Markdown rendering.
pins={
 'setup':('oxygen',[(7,'帐篷 4 床'),(14,'T01'),(31,'初存氧 180')]), 'grow':('food',[(6,'G01')]),
 'cave':('water',[(5,'28')]), 'mine':('water',[(7,'36.8'),(9,'期末'),(11,'1,600'),(12,'停机'),(13,'1,563.2'),(14,'恢复')]),
 'dust':('energy',[(46,'45.76'),(56,'713.25')]), 'gas':('oxygen',[(9,'|'),(12,'73.97937'),(16,'O02')]),
 'pad':('food',[(7,'D02'),(15,'573')]), 'power':('energy',[(3,'756.4238968')]),
 'water':('water',[(20,'91.012285')]), 'food':('food',[(11,'不送首缺日'),(21,'475.708'),(30,'958')]),
 'lastdust':('energy',[(3,'110.2207208'),(7,'0.96')]), 'pov':('food',[(15,'3124')]),
 'last':('food',[(3,'18.75'),(19,'3,371.703')])}
cols=['open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap']
loops=['oxygen','water','food','energy']
claims=[]
for f,sol,title,eye,finding,scope,link,k,ref in cues:
    require(frames[f]['sol']==str(sol)and (ROOT/link).is_file(),title)
    require(not ref or ref in sources,'unknown source '+ref)
    loop,expected=pins[k]
    lines=(ROOT/link).read_text(encoding='utf-8').splitlines()
    evidence=[]
    for line,token in expected:
        require(token in lines[line-1],k+' drift at line '+str(line))
        evidence.append([line,lines[line-1]])
    d=days[sol-1]
    values=[[d['ledger'][r][col] for r in loops] for col in cols]
    claims.append(dict(evidence=evidence,loop=loop,values=values,head=hashed(ROOT/link),f=f,sol=sol,title=title,eye=eye,finding=finding,scope=scope,proof=link,k=k,trial=extra.get(k),ref=sources.get(ref)))
def current_paths():
    folder=o.out.resolve().parent
    local=o.kind=='local';pocket=o.kind=='pocket'
    if local:wide='赤昼-1080p正片.mp4';short='赤昼-30秒汇报.mp4'
    else:wide='red-day-preview.mp4' if pocket else 'red-day-1080p.mp4';short='red-day-brief.mp4'
    repo='mars-colony-1000-days/' if local else 'research/'
    pages=['赤昼-离线演示器.html','赤昼-决策实验台.html','赤昼-研究与反证.html','赤昼-补给推演.html']
    titles=['离线 3D 演示器','决策实验台','研究与反证','逐批补给推演']
    entries=[('重演',n,t,'本地交互网页')for n,t in zip(pages,titles)]
    entries += [('观看',wide,'正片 · 2 分 24 秒','720p 预览' if pocket else '1080p · 中文字幕'),('观看',short,'30 秒汇报','决策与代价')]
    if not pocket:
        for cl,raw,dest,label,note in [
            ('观看','手机版.mp4','portrait.mp4','手机竖版','1080 × 1920 · 独立取景'),
            ('观看','4K正片.mov','4k.mov','4K 正片','HEVC 10 位 · 双声道 PCM'),
            ('观看','4K无字版.mov','clean-4k.mov','4K 无字版','保留设备上的物理标牌'),
            ('剪辑','1080p无字有声代理.mp4','clean-hd.mp4','剪辑复核代理','1080p · 无字有声 · 11 章'),
            ('剪辑','完整剪辑工程.zip','editorial.zip','剪辑工程 · 4 版','Blender / OTIO / FCPXML'),
            ('剪辑','汇报版工程.zip','brief-project.zip','30 秒汇报工程','透明字层、音轨与 8 项依据'),
            ('剪辑','可编辑模型.zip','hardware.zip','6 组模型','Blender 与 GLB 资产'),
            ('剪辑','声音字幕与章节.zip','tracks.zip','声音与字幕','5 条 WAV · 30 句双语字幕'),
            ('核实','4K可见面复核.zip','visible.zip','原生像素复核','查在场、可见和直接命中'),
            ('核实','4K可见面全证据.zip','native-coverage.zip','4K 全证据','原生身份与面片证据'),
            ('核实','事件独立复验.zip','critique.zip','18 起事件的复验','112 次提交 · 98 份不同录像'),
            ('重建','工程源码.zip','source.zip','源码与历史验收','含冻结规格和 10 个阶段'),
            ('重建','离线构建依赖.zip','offline-deps.zip','离线构建依赖','已有 Node 环境可重建演示器'),
            ('重建','Python复建工具.zip','python-rebuild.zip','Python 复建工具','含依赖来源、指纹与复算步骤')
        ]:entries.append((cl,('赤昼-'+raw if local else 'red-day-'+dest),label,note))
        if local:
            entries += [('剪辑','赤昼-4K母版.mov','4K 母版','ProRes 422 HQ · 含剪辑字层'),('剪辑','赤昼-4K剪辑底片.mov','4K 剪辑底片','ProRes 422 HQ · 无剪辑字层')]
        else:entries.append(('剪辑','母版分卷/README.md','4K ProRes 母版分卷','有字 / 无字 · 各 61 卷'))
    entries += [('核实',repo+'analysis/SOL-1000.ods','独立复算表','LibreOffice Calc · 13 张表'),('核实',repo+'data/ledger.csv','四环日账','1,000 个火星日 · 原始 CSV'),('核实',repo+'SOURCES.md','来源与边界','现实数据、假设及冲突'),('核实',repo+'SCORE.md','成绩与核时','里程碑评分、核算口径')]
    catalog=[]
    for c,h,t,n in entries:
        f=folder/h
        require(f.is_file(),str(f))
        catalog.append(dict(c=c,h=h,t=t,n=n,b=f.stat().st_size))
    for k in claims:require((folder/repo/k['proof']).is_file(),k['proof'])
    return dict(root=repo,wide=wide,short=short,pages=pages,files=catalog,pocket=pocket)
paths=current_paths()
poster=base64.b64encode((ROOT/'docs/frames/lock.jpg').read_bytes()).decode()
payload=dict(days=[[d['population'],d['beds'],d['moduleCount'],d['mature']]+[d['ledger'][k]['close']for k in ('oxygen','water','food','energy')]for d in days],
             slots=slots,clock=[int(r['sol']) for r in frames],short=[int(r['src'])for r in brief],claims=claims,links=paths,repo=REPO)
template=(HERE/'index.template.html').read_text()
src=template.replace('@@DATA@@',json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')).replace('@@POSTER@@',poster)
notes='' if o.kind=='pocket' else '<a href="赤昼-一页查证.html" class="textlink" target="_blank" rel="noopener">一页查证 ↗</a><a href="赤昼-一页查证.pdf" class="textlink" target="_blank" rel="noopener">打印 PDF ↗</a>'
src=src.replace('@@SHEET@@',notes)
require('@@' not in src,'tokens')
o.out.write_text(src,encoding='utf-8')
print(o.kind,o.out.name,len(claims),len(paths['files']),len(src.encode()),hashed(o.out))
