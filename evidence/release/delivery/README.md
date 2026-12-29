# 赤昼 · 接片与归档复核

**先试 4 秒**　[接点前后 96 帧](../../../post/guide/handoff/take/compare.mp4) · [时间线与相机](../../../post/guide/handoff/README.md) · [下载与断点续传](../../../post/guide/RECOVER.md)。这组记录核对 1080p 代理剪接、研究页和离线归档。Git 与发行草稿的远端读回见[源码三方比对](inventory/git.json)，匿名访问需另查公开发行记录。

## 拿到文件先验证

1. 在解压的 `SOL1000-restore` 文件夹运行 `python3 -IB restore-release.py verify all --dir ../red-day`，把最后的路径改成完整恢复目录。全量下载可见[目录](inventory/red-day-catalog.json)，工具和目录封入了[续传包](inventory/red-day-resume.zip)。续传包 SHA-256 为 `893ed4365546baa93f9b9309344c46af1bfad1040601907544763b5dc2d3b692`。
2. 在完整归档根目录运行 `python3 -IB check-delivery.py --manifest-sha256 b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f`，逐项核实[总表的 600 行](inventory/archive.sha256)。脚本无网络依赖。摘要由项目提供，须与可信副本比对。
3. 第 600 项 `接片与复算.zip` 解压后打开 `SOL1000-kit/index.html`。包内 `check-kit.py` 复核 40 项。另取单件时 `red-day-kit.zip` 与此包相同，48,346,950 字节，SHA-256 为 `a39e3e09dbe934b75a89fdaca41dc0d1e033f7322d8252f2ea155e60114c30d6`。

|计数对象|合计|如何对上|
|---|---:|---|
|运输文件|208 件 / 29,391,181,789 B|无字 HEVC 为 23 片，事件复验为 40 片，其余 145 件无需拼接。2 组 ProRes 各 61 卷，共用 3 件说明和工具。|
|恢复件|147 件|以上 2 组合为 2 文件。146 件直接进入总表，另 1 个入口 ZIP 解出 454 个文件和总表。|
|归档|600 项 / 29,432,023,359 B|不计总表自身。续传目录还会保留分片和入口包。合并两部 ProRes 另需约 25 GB。|

[辅助下载摘要](inventory/transfer.sha256) 为原有 67 行，覆盖 63 片、入口包、续传包、运输目录和工具。其余未分片的项目见运输目录及总表。不要把单件附件和已从入口包解出的同一文件相加。

## 复核范围

|读者|可重验的结论|版本与限制|
|---|---|---|
|[原归档](archive/notes.md)|初次读回 599 项，逐页离线验收|初版总表 SHA-256 `f915e44669ddcd7d2e6b25af0dcffbc8d572004df59938ea1b031eabfc7fa147`，与最终总表前 599 行相同。|
|[换镜](picture/report.md)|从离线 3D 现场另拍，回套两个 OTIO，解码 3,456 帧和 5 轨|原始导出 720p，接入 1080p 代理。正文提到的 `reconform.py` 在[接片目录](../../../post/guide/handoff/)。|
|[独立预审](pickup/notes.md) → [修订版复看](pickup-final/notes.md)|旧版末帧时长 0、窄屏操作后离屏，修订后可见 7,474.6 kWh 且视频窗口完整 4 秒|按旧版及最终版散列区分。窄屏为浏览器模拟。|
|[独立收件终验](receiver/notes.md)|重制比较视频、包与页面，核验 147 件与 600 项，误配、损坏、断点等反例|修订版仅对本地实物负责。历史脚本需要旧测试包和检验 MOV，发行归档不含被否决的包。|
|[归档独立复算](research/notes.md)|用有理数和整数复算基准、补给、回收率与恢复日|不执行原模型。末日回收边界要分清净补水缺口和毛用水欠供。|
|[旧研究试验](edition-review/notes.md) → [修订后重跑](editions/notes.md)|同一组资料在两个相对路径下复原，逐项比对 8 组结果，9 项破坏试验|`editions/replay.py` 用含完整历史的 Git 仓库和旁边的旧收据。|

## 从现有公开材料复核

从源码根目录执行，输出写在归档之外。下例假设恢复的归档名为 `red-day`，与源码目录并排。第二条独立复算研究表。第三条另需带完整历史的仓库。

```sh
python3 -IBS tools/verify-release.py
python3 -IBS evidence/release/delivery/research/archive-replay.py ../red-day > ../research-check.json
python3 -IBS evidence/release/delivery/editions/replay.py ../red-day ../red-day/接片与复算.zip . evidence/release/delivery/edition-review/checks.json > ../editions-check.json
```

源码包 `red-day-source.zip` 锁在 `613cb53`。后续工作树增加交接工具和证据。GitHub 自动生成的打包文件可能有不同目录名、元数据和压缩格式，取固定发行包作字节校验。旧版收据与脚本保留供核对当时的方法，路径以各次复验所用工作目录为准。
