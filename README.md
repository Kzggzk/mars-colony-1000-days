# 赤昼 · 火星殖民地 1000 天

**SOL 1000**　可交互 3D 模拟重建　·　1,000 个火星日　·　4 → 128 人　·　62 个模块　·　18 起事件

第 1,000 日，基地还有 20 张空床、6,371.703 kg 干粮。能取消一船补给吗？取消最后一批 3,000 kg，在这个时间窗内仍有余粮。但如果第 872 日的 6,100 kg 没有送到，**第 958 日首次缺粮**。到下一船第 967 日抵达前，9 天累计少供 475.708 kg。[逐日证据](evidence/milestones/1000/last-batch.md) · [改变一项条件](analysis/LAB-GUIDE.md)

![第 1000 日全站 62 个模块，其中 8 个节点按次序响应。正片画面。](docs/frames/final.jpg)

[单文件 3D 演示器](demo/赤昼-离线演示器.html)　[决策实验台](demo/赤昼-决策实验台.html)　[研究与反证](demo/赤昼-研究与反证.html)　[逐日复算表](analysis/SOL-1000.ods)　[发行文件](https://github.com/Kzggzk/mars-colony-1000-days/releases)

**放映和复查**　[30 秒汇报](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-brief.mp4)　[1080p 正片](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-1080p.mp4)　[手机版](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-portrait.mp4)　[开箱即用包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-start.zip)　[一页查证 PDF](docs/赤昼-一页查证.pdf)　[下载与断点续传](post/guide/RECOVER.md)　[归档索引](post/guide/ARCHIVE.md)　[接手指南](HANDOFF.md)

解压开箱包，双击 `SOL1000/index.html`。可从 13 个结论定位镜头、查看对应日的 4 环明细与原文、进入同一帧的三维现场。[逐帧与原声复核](post/guide/review/findings.md) · [浏览器复看](evidence/release/restore/reader/notes.md) · [7 部长片与汇报片审查](evidence/release/final-review/REPORT.md) · [下载与合并 4K 母版](post/guide/MASTERS.md)

**核对收到的文件**　[下载离线收件单](docs/赤昼-收件单.html) · [操作和命令](post/guide/receipt/README.md) · [实测结果](evidence/release/receipt/README.md)。在文件页点 **Download raw file**，保存后双击打开。可选单件核内容，或选包含 `SHA256SUMS` 的归档文件夹，逐项核 600 条完整路径。无需上传。打印用[一页 PDF](docs/赤昼-一页查证.pdf) 另取，开箱包不含纸版。

**试着换一个镜头**　[4 秒对照](post/guide/handoff/take/compare.mp4) · [接片与复算](post/guide/handoff/README.md) · [独立复核](evidence/release/delivery/README.md)。第 636 日换到 P07 从侧面看，跨到第 637 日，电表回到 7,474.6 kWh。第 2,300 帧按零基序号接回原片，后面的声音和画面不挪动。

**换镜版 4K**　[有字包，193.2 MB](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-master.zip) · [无字包，193.8 MB](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-native-clean.zip) · [接点和实测](evidence/release/native/README.md)。解压后打开 `index.html`，按方向键看三路合闸的前后两帧。每包有 2 秒原生插片，另配对应的原始 ProRes 可还原 144 秒长片。用[自己的机位](post/guide/native/README.md)重新出图，或[生成可改的 Blender 工程](post/guide/native/VSE.md)。

**直接用源码**　下载演示器的原始 HTML，用带 WebGL 2 的桌面 Chrome 打开，点“观看正片”。运行时不访网。GitHub 文件页只显示源码。把决策实验台和演示器放在同一个目录，保留两个中文文件名，试验后可回看原版同日场景。无需先安装依赖。

## 成绩账

|时间点|人数 / 床位|投运模块|连续日账已查字段|阶段评分，满分 40|
|---|---:|---:|---:|---:|
|[Sol 250](evidence/milestones/0250/brief.md)|24 / 40|18|11,000|34.7|
|[Sol 500](evidence/milestones/0500/brief.md)|60 / 64|32|22,000|36.2|
|[Sol 750](evidence/milestones/0750/brief.md)|84 / 112|48|33,000|37.6|
|[Sol 1000](evidence/milestones/1000/brief.md)|128 / 148|62|44,000|38.6|

- **建造**　1,000 / 1,000 sol，10 / 10 阶段。18 起事件含 10 批补给、3 次扩建里程碑、3 次故障和 2 次尘暴。终局有居住 13、温室 12、水冰矿 7、制氧 7、能源 10、熔岩管避险 5、发射坪 2、实验室 6。[模块](data/modules.csv) · [名册](data/crew.csv) · [事件](data/events.csv)
- **四环**　原案未满足需求为 0，无负库存。末日氧 1,520 kg、水 3,600 kg、粮 6,371.703 kg、储电 13,200 kWh。[原账](data/ledger.csv) · [独立复算](evidence/audit-1000.json) · [注入 255 个错误](evidence/mutations-1000.json)
- **制作时长**　UTC 2026-12-28 09:38:17 至 21:32:49.446，覆盖预检到最后一份全长成片编码验收。11 小时 54 分 32.446 秒 ÷ 144 秒 = **297.73 倍**。后续独立审片、归档和下载验证另计。
- **烧量**　令牌、费用、GPU 核时均未知。制作期内取得 244 条完整命令计量，墙钟区间并集 6,548.318 秒，累计 CPU 43,372.448 秒，单任务进程树最高采样 6.78 GB。仅代表有完整起止记录的任务。8 次非零退出已保留，另有 1 次缺结束记录，未计时。[计算口径与原始账](SCORE.md) · [定版计量](evidence/release/time.json) · [含两次整片复印的累计实测](evidence/release/restore/measured.json)
- **影像**　144 秒，24 fps，92 个镜头，11 章，横版原生 3840 × 2160，竖版独立 1080 × 1920。各 3,456 帧，按实际文件哈希各有 3,456 个不同画面。相同时间线配英文合成通话及中文字幕。4 条分轨和 1 条总混分别交付 48 kHz、24 位双声道 WAV，起点与长度相同。每部 4K MOV 内为 1 组双声道 PCM，长版 MP4 为双声道 AAC。[横版底片](evidence/release/plates/final-4k.json) · [竖版底片](evidence/release/plates/final-phone.json) · [编码收据](evidence/release/print)

评分是制作方按数值可信、场景真实、事件逻辑、细节密度的判断。日账、几何和复验另有机器记录。[成绩明细](SCORE.md) · [10 个单元](progress.md) · [失败与改法](FAILURES.md)

## 暂停后查 4 个地方

|时码 / 帧|可操作的现场|能推翻什么|
|---|---|---|
|00:16:20 · f404|[G01 温室](docs/frames/greenhouse.jpg)，选微距看通电，再查粮环|接通不代表当日就有收成。[安装日与间隙](evidence/release/geometry/installation.json)|
|01:33:20 · f2252|[P07 电柜](docs/frames/blackout.jpg)，看断路器和储电表|原案第 637 日恢复。试验恢复日从 644 改为 645，第 644 日开始缺电 756.424 kWh。[复算](analysis/LAB-GUIDE.md)|
|01:48:16 · f2608|[I06 水表](docs/frames/water.jpg)，片中比较 93% 与 90%，再去实验台比较 91.012% 与 91.013%|本方案临界值约 91.012285%。降至 90% 的首次缺水在第 498 日。[区间推导](evidence/milestones/1000/brief.md)|
|02:08:08 · f3080|[C128 头盔](docs/frames/pov.jpg)，在 E18 进入四屏，逐帧看到许可|降落、坡板接通、首车停稳、许可和当日入册分属不同时间。[批评与复验](evidence/10/gate.md)|

J / K / L 可倒放、暂停、正放。按 S 在原片与现场声间切换。输入人员或设备编号、点选三维对象、近看、切剖面或自由运镜。导出自选镜头后可按原时码接回。实际 MP4 导出取决于浏览器的 H.264、AAC 和 WebCodecs 支持。[现场实测](evidence/release/field) · [3 组试验](analysis/decision)

## 先复核数值，再决定是否重建影片

下载本仓库并解压，在根目录运行下面 1 条命令。只需要 Python 3.9+ 和 Node 22+。无需安装 npm 依赖，运行过程中不访问网络。原始输入、原案和水回收对照均保持只读。实验测试会在源码旁创建一次性副本，完成后移除。

```sh
python3 -IBS tools/verify-release.py
```

[核验程序](tools/verify-release.py)先用原引擎重新生成并比较 5 张原始表和 90% 水回收率的千日对照，再调用独立的十进制日账复算、64,000 项对照、255 组故障注入、8 组单因素试验和计量复核。它只核工程与账目。[实测记录](evidence/release/restore/verification.json)　[干净源码和误字试验](evidence/release/restore/audit-reader/README.md)　[查声画](evidence/release/final-review/REPORT.md)　[核发行包](post/guide/RECOVER.md)

## 本地构建

需要 Node.js 22+、npm、Python 3.9+。三维画面、日账和脚本均可独立读取。以下命令在项目根目录运行，演示器使用随附 MP3，可在安装依赖后离线生成。

```sh
npm ci
npm test
python3 -B tools/audit.py --end 1000
python3 -IBS analysis/verify-samples.py
node tools/build.mjs index.html
python3 -B tools/ledger.py --verify evidence/release/time.json
```

- [模拟规格](SPEC.md) · [不可变阶段表](PLAN.md) · [引擎](engine) · [场景](scene) · [镜头](film) · [界面](ui) · [坐标与时钟](docs/INTERFACE.md)
- [研究资料复建](analysis/REBUILD.md)需要本机 LibreOffice Calc。[重建并逐字节复核 8 组样例](analysis/VERIFY.md)只需 Python 和 Node。改变参数用[单变量命令](analysis/LAB-GUIDE.md)，输出写入新目录。
- [从源码重渲原生 4K 及竖屏](post/rebuild) · [3 份成片复印实测](evidence/release/restore/replicas.json) · [取得剪辑工程](post/editorial/README.md) · [编辑与回套](post/editorial/REBUILD.md) · [只改一镜](post/editorial/recipes) · [30 秒汇报版](post/brief) · [可编辑模型](post/exchange) · [材质对照](tools/finish-check) · [叶轮曝光](evidence/release/rotors)
- [声音与字幕](post/guide/TRACKS.md) · [组装和复查放映页](post/guide) · [档案与命令纠错](evidence/release/handoff/FINDINGS.md)
- 起始规格提交 `f60b6bd`，完整千日验收 `e0e393f`，终版场景 `d1a9da4`。历史验收绑定当时的输入，复验时要检出相应提交。

## 结论边界

模拟采用阿卡迪亚平原假想站址。局部地形、熔岩管、可开采冰层、备用能源、近火轨道预置船队和连续补给为建模条件。末日 12 座成熟温室仅覆盖当天干粮需求的 18.75%。日级闭合无法证明小时级峰值、人员安全、选址、发射窗口或设施寿命。设备尺寸、材料、舱内声场和遮挡为可重演的视觉与听觉重建。

[原始来源与冲突](SOURCES.md) · [关键选择](DECISIONS.md) · [边界试验](analysis/README.md) · [MIT 许可](LICENSE) · [字体、生成声音及第三方声明](NOTICE.md) · [独立收件单的 hash-wasm 来源及许可](post/guide/receipt/worker/README.md)
