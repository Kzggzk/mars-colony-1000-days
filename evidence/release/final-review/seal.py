#!/usr/bin/env python3
"""Aggregate separate passes without overwriting any evidence or changing RAW REVIEW states."""
import sys,json,hashlib
from pathlib import Path
w=Path(__file__).resolve().parent
def read(n):return json.loads((w/n).read_text())
def digest(path):return {'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
def save(n,v):
 p=w/n
 if p.exists():assert p.read_bytes()==v.encode(),str(p)
 else:p.write_text(v)
def js(n,v):save(n,json.dumps(v,ensure_ascii=False,indent=2)+'\n')
b=read('latest/bindings.json');assert b['status']=='PASS'
assert all(row['verified']for row in b['readback'])
results={}
for stage,prefix,sub,vid,names in [('P05',
'',
'printed/',
'stream/',['master-hq',
'final-uhd',
'final-1080',
'final-720',
'final-phone']),('release',
'latest/',
'latest/',
'latest/',['release-hq',
'release-uhd',
'release-hd',
'release-720',
'release-phone'])]:
 docs=read(prefix+'receipt-audio.json');m=read(prefix+'clean.json');pcm=read(prefix+'audio-pcm.json');windows=read(sub+'windows.json')
 assert all(v['status']=='PASS'for v in [docs,m,pcm,windows])
 assert pcm['sum_pcm24']['max_abs_lsb']==0 and not pcm['review']
 match={x['movie']['name']:x for x in windows['checks']}
 rows=[];table=[]
 for i in range(7):
  if i<5:
   key=names[i];doc=docs['films'][key];movie=doc['movie']
   v=read(vid+('early-phone'if key=='release-phone'else key)+'.json')
   st=read(sub+key+'-sub.json');assert st['status']=='PASS'and st['movie']==movie==v['movie'] and len(st['rows'])==30 and st['active']==1786
   assert len(st['issues'])==0 and st['minimumDelta']>=72 and st['minimumShare']>=.72 and st['maximumBoundaryDelta']<70
   assert doc['audio']['sample_frames']==6912000 and not doc['issues']
   if i<2:assert doc['audio']['decoded_sha256']==m['reference']['pcm24']
   else:assert doc['audio']['delta']['lagMaxAbs']==0 and not doc['audio']['delta']['windowAlerts']
  else:
   v=m['media'][i-5];movie=v['movie'];assert not v['different_samples']and v['pcm24_hash']==m['reference']['pcm24']
  assert v['status']in ['PASS',
'REVIEW']and not v['issues'] and v['frames_decoded']==v['unique_3planes']==3456 and v['pairs']==v['paired_order_support']==3455
  singles=[j[0]for j in v['single_nearer_other']]
  if singles:
   r=match[movie['name']];assert r['movie']==movie and r['frames']==singles and all(t['passed'] for t in r['windows'])
   assert all(any(q['first']<=i<=q['last']for q in r['windows'])for i in singles)
  elif v['status']!='PASS':raise AssertionError(movie)
  assert any(k['stage']==stage and k['product']==movie for k in b['readback'])
  typ=['横版原帧中带',
'母版全幅',
'母版缩制',
'母版缩制',
'竖版原帧中带',
'横版原帧全幅',
'横版原帧全幅'][i]
  ss=v['metrics']['ssim'];table.append('| '+movie['name'][3:]+' | '+typ+f" | {v['pooled_psnr']:.3f} | {ss['mean']:.6f} | {ss['min']:.6f} · f{ss['f']} | {len(singles)} |")
  rows.append(dict(movie=movie,reference=typ,raw=v['status'],status='PASS',frames=3456,unique=3456,exchanges=3455,single_ambiguous=singles,psnr=v['pooled_psnr'],ssim=ss))
 results[stage]=dict(status='PASS',length_frames=3456,decoded_frames=24192,adjacent_pairs=24185,ambiguous=sum(len(r['single_ambiguous'])for r in rows),films=rows)
 table=['| 发行文件 | 参照物 | 合并 PSNR dB | 平均 SSIM | 最低 SSIM 及帧 | 单帧歧义 |',
'|---|---|---:|---:|---:|---:|',*table]
 hashes=['- '+r['movie']['name']+'　`'+r['movie']['sha256']+'`' for r in rows]
 if stage=='P05':save('P05.md',
'\n'.join(['# P05 封存版独立审查',
'', '7 部旧片均通过。2026 年 12 月 28 日以 print-p05/previous 中原文件重新读取 SHA-256，与原审片一致。作为修复护套前的回归基准，不用于识别新发行片。',
'',*table,'',
'19 处单帧近似读数的 6 个窗口全通过一对一最小代价求解，换帧注入 6 次均报出原位变化。复查依据为 stream/、printed/windows.json、printed/ 中 5 份字幕报告以及本层 clean.json、clean-tiles.json、receipt-audio.json、audio-pcm.json。',
'', '5 个有字版本各 30 句、1,786 帧通过。7 个版本每部均解出 3,456 个不重复画面。PCM24 共同母混，AAC 相对源每秒双声道相关峰延迟 0 样本。轨道和画幅测量边界同 REPORT.md。',
'',*hashes,'']))
 else:tab=table;ids=hashes
brief=read('latest/brief.json');align=read('latest/brief-alignment.json')
assert brief['status']==align['status']=='PASS'and brief['program']==align['program'] and brief['program']['sha256']==b['readback'][-1]['product']['sha256']
assert read('latest/shotcheck.json')['count']==92 and read('latest/changes.json')['status']=='PASS'
results['brief']=dict(status='PASS',movie=b['readback'][-1]['product'],frames=720,cuts=align['cuts'])
js('verdict.json',dict(status='PASS',notes='P05 and final statuses preserve raw local ambiguity reports. Assignment checks in printed/windows.json and latest/windows.json resolve them.',editions=results))
save('REPORT.md',
'\n'.join(['# 赤昼 · 独立发行审查',
'', '## 结论',
'', '通过。已从 outputs 回读 7 部 144 秒成片和 30 秒汇报片，文件长度和 SHA-256 与实审版本全部一致。已从旧档回读 7 部 P05 对照。时码按 24 fps 从 f0 计。现场无外发。',
'',*tab,'', '两版分别全长解码 24,192 帧，逐帧核时间、画幅、扫描、色彩和三平面校验值。每版全长 24,185 对邻帧交换均增加误差。长片均为 11 个章节、48 kHz 双声道，每片 6,912,000 样本帧。',
'', '## 重点时码和处置',
'', '1. 00:00:04:20，f116。横版母版的最低中带 SSIM 出现在片名字边，含字像素进入比较区域。与整帧无字版的数值不能横向排名。',
'2. 00:00:17:01，f409。新旧底片按同镜同帧比对，横 806 帧、竖 869 帧中每帧均有 RGB 差异。最大变动面积分别为 0.444264% 和 0.350984%。G01、G04、G09、G11 近景护套的上口延入壁面。逐帧图差能证明投影修订。隐蔽面的机械连接仍需几何验证。',
'3. 00:00:55:17–00:00:59:13、00:01:08:01–02 及 00:02:20:05。尘雾淡变、停机、拉远处压缩让 20 个单帧比本帧更像邻帧。手机 5 个，1080p 1 个，720p 14 个。另取 6 个含前后余量的窗口，用第二次解码的原生 Y 平面比较所有排列，总误差最小解均为原序，最小次优差 0.184909。交换各窗一对邻帧后均正确检出。原始 REVIEW 保留在 latest，关闭依据为 windows.json 与 verdict.json。',
'4. 00:01:21:22、00:02:12:21–00:02:14:02，f1966 和 f3189–3218。温室骨架与叶片细纹在 720p 最容易糊合。18.75% 信息卡完整，精读作物和细杆宜看 4K。见 latest/clean-crops-tiles.png、detail-release-720-0.png。',
'5. 00:01:51:18–00:01:52:13，f2682–2701 完整留白。f2702 下一句落在舷窗，f2753 已能辨认 EXIT。手机 f2137 三路断开、f2255 储电 5302.8、f2497 两货箱、f3130 舱单 16/16 和 3000 KG 均可辨。f2255 左边缘 P06 标签局部裁掉，上一镜已交代完整编号，主读数无损。',
'6. 00:02:06:18，f3042 字幕先说最后一艘船，f3048 画面切着陆。提前 6 帧构成有声转接。汇报片此处单独重排了语音。',
'', '## 声音与字层',
'', '4 部 4K 内双声道 PCM 与总混逐样本相同。对白、动作、环境和音乐 4 个独立源相加与第 5 个总混轨相差 0 LSB。这里的 5 轨是源 WAV 层级，影片内只有一组双声道。总混 −15.9 LUFS、−3.5 dBTP、左右相关 0.982841、单声道折合变化 −0.037435 dB。3 部长片 AAC 的解码样本彼此相同，逐秒两声道相关峰都在 0 样本处，信噪比 40.724 dB。',
'', '实际从手机成片复听 29.75、89、109、126.40 秒各 6.25 秒，洞穴、停电、回收、末船词尾可辨。30.25 秒起的洞穴句与其他声音余量较小，建议展示时保留字幕。单声道、窄带手机和耳机代理为数字滤波测试，未作实机认证。',
'', '5 个有字成片各读 30 条实际字幕，覆盖每部 1,786 个有效帧和每句前后各 2 帧。以字芯与邻近暗描边的亮度差、稳定字芯比例检漏，最差分别为 153.025 和 99.74%，句外最大差 7.346。人工复看横版 1080p、720p、手机 30 句抽样与横竖 92 镜各自 SSIM 最低帧。该项不含逐帧 OCR 或实体设备观看。',
'', '## 30 秒汇报片',
'', '1920×1080、24 fps、720 帧均唯一。先盲比全长，再缩到避开信息卡的内区复核。汇报 f0、168、357、453 分别对应长片 f0、2116、3048、3189，片尾到 f3455。共 719 对邻帧，最小交换差 0.777562。f384–388 舷窗缩略图相近，二次对齐通过。',
'', '4 章起点为 0、7、14.875、22 秒。有效声音恰 1,440,000 样本帧，AAC 末包额外 768 样本仅属容器外填充。−15.4 LUFS、−4.2 dBTP，实听 30 秒未闻断词。末船对白相对于长版同帧画面延后 12,000 样本即 6 帧。f453 后对白延续，画面跳过 45 帧，故相对新镜变为 51 帧。着陆动作 f382–390 的拟音相关峰仍为 0 偏移。',
'', '## 口径和留档',
'', '原生像素比对沿用先前门槛，单帧 PSNR 28 dB、SSIM 0.86，合并 PSNR 32 dB、平均 SSIM 0.94。母版与手机因烧字，仅取原帧中心带 3840×800 和 1080×700 评估有损误差；其余三部有字发行版按分辨率和色度重采样母版后整帧核。两部无字均对原帧全幅。时钟和重复检测始终覆盖全画幅。数字为具体参照下的相似度，无跨片型优劣含义。',
'', 'P05.md 单列上一版。latest/bindings.json 为实际回读，index.json 绑定主要文件。preflight 只存早期检查器诊断。首次错误要求可选 field_order，后从解码帧逐帧检查逐行标志。旧 tpad 比邻帧前未重置时基，改后全重跑见 stream 和 latest。汇报第一次矩阵库警告后改用双精度平方欧氏距离重跑，测量和原结果相同。',
'',*ids,'- 赤昼-30秒汇报.mp4　`'+brief['program']['sha256']+'`',
'']))
files={p.relative_to(w).as_posix():digest(p)for p in sorted(w.rglob('*'))if p.is_file()and p.suffix in ('.json',
'.md',
'.png',
'.py',
'.cjs',
'.jpg')and p.name!='index.json'and 'preflight'not in p.parts}
js('index.json',dict(status='PASS',root='release/',entry='REPORT.md',ruling='verdict.json',archived='P05.md',files=files,external_scripts={'delivery/'+p.name:digest(p)for p in sorted((w.parent/'delivery').glob('*.py'))},products=b['readback']))
print('PASS',len(files),[(k,v.get('ambiguous',
'-'))for k,v in results.items()])
