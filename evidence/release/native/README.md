# P07 · 只换 48 帧，接回原生 4K 长片

第 636 日，电池正在放电。第 637 日的日账先更新，P04、P05、P06 到 f2266 同时合闸。第 638 日末回满 9,600 kWh，电表仍显示 IN。到第 639 日日初、日末都满，才转为 HOLD。换一个机位重新看这段，能分清每日结算、触点动作和满电后的保持。

![合闸前后两次采样，3 条馈线由橙转青。](picture/reference-v2/lamp-lines.jpg)

**有字原片**选 [有字换镜包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-master.zip)（193,185,867 B）。**无字剪辑底片**选 [无字换镜包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-clean.zip)（193,752,807 B）。这两份是主归档之外的独立补充。原始 600 项、30 秒与手机版和 4K 原片均未替换。

- **只看**　解压后保留 `frames` 目录，双击 `index.html`，点“放大灯列”，切换 f2265 和 f2266。图像按 3,840 × 2,160 导出成 JPEG，保留 6 对相邻时点。跨组会跳时。网页不包含音频。
- **改片**　另取对应的[原始 4K ProRes](../../../post/guide/MASTERS.md)。在包内运行 `python3 -IBS check-delivery.py`，按 `说明.md` 拼成 144 秒整片或[生成 Blender 工程](../../../post/guide/native/VSE.md)。不必重新编码原片。
- **自己换机位**　在[演示器](../../../demo/赤昼-离线演示器.html)中暂停、选中对象，保存相机 JSON，用[原生重绘工具](../../../post/guide/native/README.md)在原时钟重绘。固定摘要脚本用于原样复现随片实例。自己的导出需另行编辑和复验。
- **复建本例**　封存的 `red-day-source.zip` 是 `613cb53`。取主线的 `post/guide/native`，或用换镜包内的 `native` 目录，参照[干净重建记录](restore/README.md)。输入为封存源码、离线依赖和接片包。[换镜包自身重建收据](restore/received.json)与[独立复验](restore/receipt.json)得到相同画面和同一对 ProRes。两份工具清单与暂存总量不同。

## 检查记录

|检验对象|实测结果|复查|
|---|---|---|
|原生绘制|48 张独立 4K PNG。物体状态、运动与时间轴继续推进，替换相机沿 P07 转动 12°。首尾切到原导演机位重新绘制，两张原画均与封存一致。|[逐帧位姿](retake/frames.json) · [机位核验](retake/audit.json) · [5 帧恢复](retake/faults.json)|
|合成与编码|24 fps，每帧占 48,000 分之 2,000 秒。无字版直接出片，有字版从原字表重印。两件均为 10 位 ProRes 422 HQ、Rec.709。底片 PNG 是 8 位 RGB。|[无字](retake/receipt.json) · [有字](retake/titles.json)|
|两部长片|每片 3,456 帧。仅 f2252–2299 取自新机位，外侧 3,408 个原视频包逐字节相同。起点 00:01:33:20，f2300 即 00:01:35:20 接回。|[有字逐帧](audio/master-ledger.csv) · [无字逐帧](audio/clean-ledger.csv) · [实际接点核对](picture/review.md)|
|声音、章节|每声道 6,912,000 个 PCM 样本及 11 章都与原片一致，保留原混音听点。另核原片记录，56 项故障测试和两份损坏的原片记录均拒绝。|[逐包独立审查](audio/README.md) · [双重读取](remount/independent.json)|
|开关、物理读数和字幕|每版 336 处灯态、144 行数字均正确。包含实际移轴的 14 个原片参考点命中对应灯条。字幕亮字与最下排数字最近约 49.8 个原生像素。|[参考点勘误和重跑](picture/reference-v2/reference-v2.md) · [切点前后](picture/master-joins.jpg)|
|Blender 5.2.1|两版各抽 13 帧，重开后 4 条引用均为相对路径，切点移动 1 帧后还原，回放图像一致。显示转换的最大整帧 RGB 平均绝对差为 0.539/255。|[有字](blender/master.json) · [无字](blender/clean.json) · [错误输入](blender/negative.json)|
|离线查证页|核对 12 个时点的原生解码摘要与 44 张不同 JPEG。另从页面图像解读数字、灯态、充放标记。整套页面在 320、390、768、1,440 宽的 Chrome 视窗实点。|[独立读图](reader/README.md) · [有字解压后](browser/master-received.json) · [无字解压后](browser/clean-received.json) · [本地页](browser/local.json)|
|错误恢复|有字版实际中断在 8,003,166,774 字节，无字版在 7,996,233,840 字节。翻转其中 1 位后拒绝续写，复原前缀可接续，检查最后一字节的损坏也能发现。|[有字恢复](remount/faults.json) · [无字恢复](remount/faults-clean.json) · [包内清单](tests/shipment.json)|

Blender 内部显示变换和单独导出混音与原样封装要区分。实测 Blender 混音 WAV 末尾补了 256 个零样本，有效区间一致。使用 `remount.py` 生成的两部长片保留原 PCM，尾部也无增加。未在商业剪辑软件中实导。手机尺寸为浏览器模拟。

[补充计量](measured.json)仅覆盖 18 条有起止的命令，墙钟区间并集为 283.826 秒，CPU 共 461.18 秒。包括重绘复印、打包、修订和故障注入。未并入主片制作凝缩比。[单条记录](metrics)

## 交付范围及整件校验值

|对象|字节|SHA-256|
|---|---:|---|
|有字换镜包|193,185,867|`1690cdb2c90ea19a03a52534a802b3234bf7bee9759df584bcbfa3de3fbd5c6b`|
|无字换镜包|193,752,807|`59142facc2e6faf7737c2f1094d5e59a242b455b185d178d539a8a35dd1665d7`|
|有字换镜长片|12,200,236,390|`d9ec23cf03131794de39e512d5d5fb640350119f1de05c70fc35396a314eb7ac`|
|无字换镜长片|12,188,885,968|`e6adb0f456e9e8f909a8fc514530ca15b49a92656f74a1f5193f1b7d5e6af7b7`|

每份换镜包含 73 项和 1 份总表。原始 4K 长片是主要交付。换镜版另交 2 秒插片和生成整片的程序，避免再次下载约 24.39 GB 重复画面。[有字版生成记录](remount/master.json) · [无字版生成记录](remount/clean.json) · [有字压包](remount/pack-master-v3.json) · [无字压包](remount/pack-clean-v3.json)

最早的内嵌预览属于测试版。离线页面里的纯色区域在 Base64 编码后形成了重复的凭据格式候选。逐个回读后，所有命中均来自有来源可复算的 JPEG 片段。发行包改用同层文件夹提供原样 JPEG，原扫描规则未改。[旧结果和逐张回查](tests/rejected-inline.json) · [发行包扫描](tests/shipment.json)。中文单文件本地预览单独记录，不进入两个 ZIP。`remount/pack-master.json`、`remount/pack-clean.json` 和 `browser/*-inline.json` 只指旧版。题材为模拟重建，改编时请保留[使用和来源声明](../../../NOTICE.md)。
