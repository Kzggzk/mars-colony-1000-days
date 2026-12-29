# 赤昼｜把工程交给下一位读者

从 [README](README.md) 看成绩和影片。使用本地完整归档时打开顶层 `index.html`。需要恢复媒体时，见[按用途下载和断点续传](post/guide/RECOVER.md)。只取源码时，先双击 [赤昼-离线演示器.html](demo/赤昼-离线演示器.html)，再打开同目录 [决策实验台](demo/赤昼-决策实验台.html)。在 GitHub 上先下载原始文件。浏览器支持 WebGL 2 才可实时显示。所有非外部查证操作均可离线。

**先在源码根运行 `python3 -IBS tools/verify-release.py`。** 这一步无需外部 Python 包、npm、图形环境或成片。需要逐帧核图时再读[非连续抽帧复建](post/rebuild/SEEK.md)。初看供给约束可直接读[一页镜头索引](docs/赤昼-一页查证.pdf)。

## 先验收手里的文件

在 GitHub 上打开[离线收件单](docs/赤昼-收件单.html)，点 **Download raw file**。双击保存的 HTML，选中已有的文件。若已收到整个归档，选含 `SHA256SUMS` 的那层目录。通过时看到“完整归档通过 · 600 项和总表均相符”，可保存一份 JSON。对多个同名文件，按完整路径复查。需要补件时，选 8 种用途之一或精确到一部片，复制对应命令到解压的 `SOL1000-restore` 目录执行。[两份总表的区别](post/guide/receipt/README.md) · [断网验收记录](evidence/release/receipt/README.md)

## 哪份结果可以作为基线

|范围|已封存的结果|证据|
|---|---|---|
|模拟与审核|4 名首批成员到 128 人。62 个唯一功能单元、8 类、18 起重大事件。日结连续 1,000 日，未发生欠供。10 / 10 阶段，4 / 4 里程碑。最后评分 38.6 / 40。|[原始规则](SPEC.md) · [阶段](progress.md) · [原账](data/ledger.csv) · [独立复算](evidence/audit-1000.json)|
|演示|24 fps、144 秒、92 镜。独立的 30 秒汇报版。画面、听点、动作、仪表、登记表按编号和时码追查。|[声画验收](evidence/release/final-review/REPORT.md) · [时间与账目](evidence/release/guide/findings.md)|
|编辑|影片原底、5 条 WAV、中英字幕和章节。4 份 Blender 时间线及交换格式。6 组模型示例和静态全站。|[改一镜并导出](post/editorial/recipes) · [装配](evidence/release/geometry/installation.json) · [交接问题与修订](evidence/release/handoff/FINDINGS.md)|
|复建|独立解包输出两组 3,456 帧及有字 4K ProRes、手机竖版。另一次复用底片重印无字 4K ProRes。3 份文件与原片一致。断网重建演示器，故障后补损。|[两次复印](evidence/release/restore/replicas.json) · [复建说明](post/rebuild) · [演示器自测](evidence/release/archive/test.json)|
|可查证的限制|第 1,000 日尚有 20 个床位，温室只覆盖当天干粮需求的 18.75%。取消第 872 日干粮会先在第 958 日不足。|[证据](evidence/milestones/1000/brief.md) · [到货边界](analysis/arrival-margin.md) · [外部资料与假设](SOURCES.md)|

原始连续状态为 `data/state.json`，SHA-256 为 `f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330`。第一阶段地基 `f60b6bd`，第 10 阶段验收 `e0e393f`，P05 成片工程 `d1a9da4`，首个公开源码基线 `3e97d2a`。早期审片带当时的字号和镜头。对照时按同一批输入和相应提交复验，避免把旧试片当成最终底片。

## 3 条最短操作路径

**只看一处机制**　放映页点“再晚 1 日”并定位镜头。第 636 日 P07 读数为 5,302.8 kWh。点击进入 3D 同帧，切换剖面和总控。回到结论，点“只改 1 项试试”。最晚可在第 644 日恢复，改第 645 日后观察前一天的 756.424 kWh 缺口。没有悄悄降载。还原会回到原案第 637 日。

**在干净目录复建网页**　有依赖包时进入解压的 `portable` 目录，保证 `red-day-source.zip` 在其上一层。运行 `node recover.mjs rebuild "../red-day-source.zip" "../rebuilt" --clip`。需要预先安装 Node 22+ 和 Chrome。使用 npm 则按 [README](README.md) 的命令操作。打包演示器 SHA-256 为 `57e85a7a0f1ab249049a375e7843755f33901422e3c8279bfaced555b6643415`。重建原生画面先从 3 帧开始，命令见[复建说明](post/rebuild/README.md)。合并母版不需渲染，按[分卷说明](post/guide/MASTERS.md)在新目录工作。

**有意改动**　试验先用 [scenario-lab.py](analysis/scenario-lab.py) 或决策实验台，在实验副本内做单因素变更。需修改世界本身时，另建分支或副本。先复核末 10 日，再查看 [接口](docs/INTERFACE.md)、[阶段表](PLAN.md)、[决定](DECISIONS.md) 和 [失败记录](FAILURES.md)。对改动点前后一帧、后续日账与相关里程碑重复检查。保留原 `SPEC.md`、原状态、验收脚本和出片记录，用新场景名和新输出目录记录差异。现有锁表用于逐项复现旧版，不能拿旧验收为改版背书。

## 在现成时间线上换机位

从完整归档根目录解开 `接片与复算.zip`。单独取件时下载 [red-day-kit.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-kit.zip) 及 [red-day-editorial.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-editorial.zip)。单取 `editing` 组的 5 件不含接片包，取 `all` 时已包括。解压接片包，打开 `SOL1000-kit/index.html`，先看 4 秒的同帧对照。进入该文件夹，原剪辑工程 ZIP 留在上一层。

```sh
python3 -IBS check-kit.py
python3 -IBS install.py ../red-day-editorial.zip ../P07-edit
python3 -IBS install.py ../red-day-editorial.zip ../P07-edit --verify
```

打开 `P07-edit/Mars-Edit-Pickup.otio` 可修改 4 条分轨，使用总混时改开 `Mars-Mix-Pickup.otio`。请保留与媒体的相对目录。原版与换镜版分开。[自己导出新画面和相机](post/guide/handoff/README.md) · [逐帧和逐轨核对](evidence/release/delivery/picture/report.md) · [独立收件记录及版本说明](evidence/release/delivery/README.md)

## 把同一段换到 4K

[有字包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-master.zip)和[无字包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-clean.zip)是主归档 600 项以外的补充。解压其中一份，运行 `python3 -IBS check-delivery.py`，直接打开 `index.html` 逐帧查接点。两个包互相独立。合成整片时，另需[同版未换镜的 ProRes 母版](post/guide/MASTERS.md)，不能混用 HEVC 观看版。按各自的 `说明.md` 运行 `remount.py`，另写约 12.2 GB 的新片。至少预留 13 GB，使用支持大文件和硬链接的磁盘。原文件保留。中断后对照说明续写。

两个版本都保留 3,408 帧原画、全部 PCM 和章节。机位只在 f2252–2299 改变，保留原监听位置，f2300 接回。要修改轨迹或换一段，先从演示器导出，[按原时钟生成原生插片](post/guide/native/README.md)，在[独立时间线](post/guide/native/VSE.md)上编辑。随包脚本按摘要验收这一个示例。[逐帧和复印证据](evidence/release/native/README.md)

## 尚未验证的事

- 现场无实测矿床、洞穴、产率、住人安全、舱体承压、辐射屏蔽或运输可行性证据。日期和补给来自假想预置船队。日级账目不验证小时级峰值和控制稳定性。末日之后没有模拟。
- 视觉与机械演出是程序模拟。画面底片 8 位 RGB，封装为 10 位 ProRes 或 HEVC。无 HDR 宣称。英文工作通话和配乐为生成素材。合成听点使用距离、方位等模型，未做真实舱内声学标定。
- 手机版经过全帧与响度审查。单声道折合、窄带手机和耳机试听使用数字滤波测试。未由真实手机外放、耳机和多个独立机型的听众签收。其他操作系统的浏览器、图形驱动和商业 NLE 需在目标机试验。CPU、内存与并行时间只统计有原始记录的任务。
- 完整源码和媒体分开归档。请以[发行页](https://github.com/Kzggzk/mars-colony-1000-days/releases)的当前清单与实物为准。已列出文件名不代表下载成功，下载后用 SHA-256 验证。缺件先查[档案索引](post/guide/ARCHIVE.md)，已过校验的卷保留，按卷续取。

## 最值得继续验证的假设

先实测第 631 至 644 日逐小时的负载峰值与电池放电功率，再判断“延后恢复仍可过关”的日级结论可否落地。若时内峰值超过可用功率，即便日账有余也应推翻它。温室问题则优先核实有效冠层和滚动收获率。任何实测参数替换都要保留原版作为对照。
