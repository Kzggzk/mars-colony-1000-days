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

[独立核算](../../evidence/release/guide/findings.md) · [断网浏览器实测](../../evidence/release/guide/local-browser.json) · [便携版实际解包后的查证](../../evidence/release/guide/pocket-readings.json)

## 单列声音和完整离线档案

- 另交总混与分轨的要点见 [TRACKS.md](TRACKS.md)。重新打包可使用 `python3 -IB post/guide/tracks.py --mix ../sol-work/sound --conform ../sol-work/conform --out ../new-tracks.zip`。
- [ARCHIVE.md](ARCHIVE.md) 给出完整目录与发行文件名。原样取齐后先将主发行的各个媒体与压缩包放入新文件夹 `../archive`，把母版分卷放在其 `母版分卷` 下。再运行 `python3 -IB post/guide/assemble.py --kind archive --dest ../archive --conform ../tracks`。它会加入入口、4 个网页、档案说明、查证材料、分卷工具和 SHA256SUMS。组装只使用新目录，不覆盖已完成的入口。
- 两份母版每份 61 个分卷。脚本与校验方法在 [MASTERS.md](MASTERS.md)。`check-delivery.py` 对比本地清单，清单本身要用可信的独立摘要核对。生成档案时，清单另收录全部分卷和成片，无需先合并。
