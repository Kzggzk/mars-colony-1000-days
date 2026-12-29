# 赤昼｜放映页的组装与复核

打开成品只需解压 [red-day-start.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-start.zip) 并在桌面 Chrome 打开其中的 `SOL1000/index.html`。本目录用于重建入口。模板必须由脚本填入片表、原始记录与路径后才能工作。

## 13 个结论怎样接回现场

1. 正片播放时按视频解码帧时间寻址。汇报片先把 0 至 719 的帧号映成原片帧，再按正片帧找 sol。暂停的前后步进以 24 fps 为准。日结读数使用对应原始行的双精度值，只在显示时做一次舍入。
2. 仪表下的“在 3D 里看这一帧”跟随播放头。结论栏显示该项自身的时间、原案数据、现场、原文和复算，不把末日实验结论提前写入实景。点“定位镜头”停在结论的长片帧。汇报版用同一按钮会切回长片。
3. 查证弹窗按原文件行号填入 28 行记录、SHA-256 和 13 张收支表。工作簿和日账可独立打开。供电、水回收和干粮试验传给决策台的变量为 E13、W、E16 或 E18，每次只传 1 个。其余点跳到 3D 机位。实验台回看的是原案镜头。
4. `index.html#frame=2252` 直接查看 P07。`index.html#brief=1&frame=168` 对应短片第 168 帧。`index.html#cue=food` 直接打开第 872 日的供粮证据起点。地址栏时间码写作分、秒、帧。

## 从已有发行文件重装便携包

以下均从仓库根目录运行。先按[双画幅复建说明](../rebuild/README.md)得到时钟与声音目录，或直接从 `red-day-tracks.zip` 解出 `frames.csv` 供 `build.py` 与 `assemble.py` 使用。便携包还需要原版 `red-day-brief.mp4` 和 `red-day-preview.mp4`，把它们按此命名放在 `../movies`。脚本逐片对比封存指纹。它不会接受时长相同的另一版画面。请使用新的结果路径。

```sh
python3 -IB post/guide/assemble.py --kind pocket --dest ../portable-view --assets ../movies --conform ../tracks --zip ../start.zip
python3 -IB ../portable-view/check-delivery.py
node post/guide/test.mjs ../portable-view/index.html .cache/verify-reader
```

`check-delivery.py` 和组包只使用 Python 3.9+ 标准库。浏览器测试使用原项目的 Node 依赖与本机 Chrome。每次都在独立的断网浏览器环境下读取实际媒体、查询点、原文、清单、可复制载荷和单步寻址。剪贴板自动路径使用测试替身，以免改写用户剪贴板。手工复制会另测回退窗口。

## 精确核验和错误注入

以下假定有上游 `../sol-work/conform` 的完整拍摄、运动和接触表。`--probe` 使用隔离的临时目录，文件系统须允许符号链接。脚本只对本工程交付、可信的 HTML 运行。它会执行其中的 JavaScript。

```sh
mkdir -p .cache/guide-injections
python3 -IB post/guide/guide-review.py . ../portable-view/index.html --kind pocket --conform ../sol-work/conform --probe .cache/guide-injections
```

当前便携版为 R7，共 453 个受核文件加 `SHA256SUMS`。ZIP 共 210,579,292 字节，SHA-256 为 `c63ab2a7bec1beeec56615b2c1b870d1ce7a47ae26d59bbadaf0637855d2e9dc`。R6 到 R7 仅换入当期成绩账、4 份复印计量记录及对应摘要和字节数。放映逻辑、影片与 3D 交互页均未更改。[逐件对照](../../evidence/release/restore/r7/delta.json) · [独立补验](review/findings.md) · [解包后浏览器复验](../../evidence/release/restore/r7/receipt.json) · [末轮读数](../../evidence/release/restore/r7/readings.json)

早期入口的[独立核算](../../evidence/release/guide/findings.md) · [断网浏览器实测](../../evidence/release/guide/local-browser.json) · [便携版实际解包后的查证](../../evidence/release/guide/pocket-readings.json)

## 便携包的版本边界

放映页内的研究目录固定在该版放映页封存时。`snapshot` 保存当时的 3 份制作记录，分别为 `progress.md`、`SCORE.md`、`evidence/release/source.json`。因此后续补交的工具与外部发行状态不会写回片中资料。正文查证的 12 个文档仍逐个核实原始行号和摘要。当前交付信息见[最新交接](../../HANDOFF.md)和[主成绩账](../../SCORE.md)。

## 单列声音和完整离线档案

- 另交总混与分轨的要点见 [TRACKS.md](TRACKS.md)。重新打包可使用 `python3 -IB post/guide/tracks.py --mix ../sol-work/sound --conform ../sol-work/conform --out ../new-tracks.zip`。
- [ARCHIVE.md](ARCHIVE.md) 给出完整目录与发行文件名。原样取齐后先将主发行的各个媒体与压缩包放入新文件夹 `../archive`，把母版分卷放在其 `母版分卷` 下。再运行 `python3 -IB post/guide/assemble.py --kind archive --dest ../archive --conform ../tracks`。它会加入入口、4 个网页、档案说明、查证材料、分卷工具和 SHA256SUMS。组装只使用新目录，不覆盖已完成的入口。
- 两份母版每份 61 个分卷。脚本与校验方法在 [MASTERS.md](MASTERS.md)。`check-delivery.py` 对比本地清单，清单本身要用可信的独立摘要核对。生成档案时，清单另收录全部分卷和成片，无需先合并。

## 查证点和可打印单页

长片的查证卡覆盖 13 组论据。卡上日期指向被引用的记录，当前画面下的日期与 4 环读数跟随播放头。切到其他镜头时区分关联和前段回看。短片第 357 帧切到末批进场，第 453 帧切到粮带。长片第 3,144 帧开始交代入住和粮食，直到第 3,264 帧才到千日原镜。末段有 20 个空床的判断以第 988 日增加 H12 为条件。每个辅助跳转都停在实际指定帧，标作过程的请继续播放。

1. 提取原片画面时，使用实际交付的 1080p 版与新的空目录。`python3 -IB post/guide/stills.py ../archive/index.html ../archive/red-day-1080p.mp4 ../frame-sample`。仓库已带 [13 张画面及对应帧号](../../docs/stills/frames.json)。导出时对来源、原文与帧号分别核验。
2. 在本地打印版生成流程中先创建 `.cache/sheet`。下列示例中 `../archive` 为完整档案的**工作副本**，输出写到外部目录。单页本地跳转按源放映页的同级路径解释，离线使用时随放映页一起移动。
3. [PDF](../../docs/赤昼-一页查证.pdf) 的图片链接指向仓库实帧。原文按 `04ad971` 固定行号，联网可看。交付版 HTML 的行号可直接离线弹出本地摘录。全文和影像仍在原文件内。

```sh
mkdir -p .cache/sheet
python3 -IB post/guide/map.py ../archive/index.html .cache/sheet/print.html --paper
node post/guide/paper.mjs ../archive/赤昼-一页查证.html .cache/sheet/print.html .cache/sheet/check.pdf .cache/sheet
node post/guide/test-map.mjs ../archive/赤昼-一页查证.html ../archive/index.html
```

## 发行清单

收件人可直接看[下载与恢复](RECOVER.md)。维护者在已有完整目录并完成 `check-delivery.py` 后，执行 `python3 -IB post/guide/catalog.py --input ../archive --dest ../published`。工具重新读取文件，封装小型放映索引、校验目录与绑定清单摘要的传输工具。按组恢复时，`red-day-archive-index.zip` 只在 `all` 组使用。若实际需要把某个对象进一步拆分，可在发包前增加 `--divide 文件名 --mib 64`。新清单、分件、辅助脚本和整包指纹要一起换版。

`python3 -IB post/guide/test-recovery.py` 在临时目录中模拟传输中断、断点错位、分片损坏、同名目标、错版清单和路径错误。测试会创建符号链接，勿禁用 Python 断言。[本地试验记录](../../evidence/release/restore/fixtures.json)
