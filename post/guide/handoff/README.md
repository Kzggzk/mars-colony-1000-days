# 赤昼 · 接片与复算

先取完整归档的 `all` 组，在根目录解压 `接片与复算.zip`，原剪辑工程 `red-day-editorial.zip` 就在旁边。只下载 `editing` 组时请另取接片包。也可以单独下载文末的 2 个 ZIP。

**先看 4 秒。** 在已解压的接片包内双击 `index.html`。选“对照表盘”，第 637 日的 7,474.6 kWh 在两个视角读同一笔日末储电。窄屏上点“电表特写”可核对局部。点“新机位首帧”和“回到原片”，用左右键核前后帧。这个文件夹可以移走，内部层次要保留。仅拿到 Git 源码时，先看 `take/compare.mp4`。网页和 35.5 MB 的对时插片随成品包提供。

## 拿到现成时间线

把接片包和原剪辑工程下载到同一个目录。只解压接片包，进入 `SOL1000-kit`。本步骤需 Python 3.9+，无需联网、FFmpeg、浏览器插件或全套母版。使用新目录，预留 500 MB。以下命令假定原工程文件在上一级。本地交付版原工程名为 `赤昼-完整剪辑工程.zip`，可代入第 2、3 行。

```sh
python3 -IBS check-kit.py
python3 -IBS install.py ../red-day-editorial.zip ../P07-edit
python3 -IBS install.py ../red-day-editorial.zip ../P07-edit --verify
```

进入 `P07-edit`。`Mars-Edit-Pickup.otio` 用 4 条分轨，`Mars-Mix-Pickup.otio` 用 1 条总混。选其一，不要同时叠加。无 Pickup 后缀的是对照原版。新的 `media/Pickup.mov` 有原片时码且无音轨。不要把它单独移开。可用支持 OpenTimelineIO 的编辑器读取时间线。这里实测了引用、入出点和渲染结果，没有实测每款剪辑软件的导入行为。原工程里另有 Blender 等交接文件。

|原片范围，出点不含|动作|插片内部偏移|
|---|---|---|
|2252–2256|接入 28C 末段|0–4|
|2256–2270|保留 29A 切点|4–18|
|2270–2300|覆盖 29B 前段|18–48|
|从 2300 起|回到原有 29B|不再使用插片|

**接入**用 `00:01:33:20`，**接回**用 `00:01:35:20`。MP4 自己从 0 秒起算。请用同一次操作导出的相机 JSON，取 `start` 和 `last + 1`，按 24 fps 非丢帧覆盖 V1。不要挪动后面的镜头。保留 V2 字幕层，原混音照放，关闭新 MP4 的声音。新视角可能遮挡原本要展示的细节，定剪前还要看字幕与实物是否挡住彼此。

## 用自己的机位重做

以下操作另需完整归档和带 libx264 的 FFmpeg。命令从 `SOL1000-kit` 执行。`../red-day` 指含 `index.html` 和 `SHA256SUMS` 的完整归档，换成本机实际路径。预留 4 GB。浏览器方式另需 Node 22+、桌面 Chrome 和 WebGL 2。

```sh
python3 -IBS reconform.py --archive ../red-day --out ../test-pickup --take take/take.mp4 --camera take/take.camera.json
python3 -IBS reconform.py --archive ../red-day --out ../test-pickup --verify-only
```

- 换成自己的成对文件。网页可在任意帧导出，此脚本面向替换视角，校验 24 fps、同一个种子、起点日期、片段长度和原始素材。先核对镜头与相机文件确为同次导出。文件名或时长相同无法单独证明配对正确。
- 要现场重导示例，去掉 `--take` 和 `--camera`，指定新的 `--out`。默认从 f2252 拍 P07，缓慢环绕 2 秒。也可以选已投运的对象，用 `--start 2252 --id P07 --view inspection --style orbit --seconds 2` 调整。临近片尾按实际末帧截短。
- 输出的 `check.mov` 仅供核对 V1 与各路声音，含 5 个独立音流，默认播放总混。二次验收会重新解码。`picture/proof.json` 来自现场导出，`picture/from-saved-take.json` 来自上述已保存原片。两次检验 MOV 的 SHA-256 一致。原插片是 720p，回套目标为 1080p 代理，不能代替 4K 摄影机重渲。
- 若要从检验 MOV 另制 4 秒比较文件，安装 NumPy 后运行 `python3 -B compare.py ../test-pickup ../compare-new`。此命令专门复验本例的 f2252–2299。左右声道偏移均实测为 0 个采样。`take/compare.json` 逐帧列出原时码、日、目标和储电。

## 核对研究口径

```sh
python3 -IBS editions.py ../red-day --out ../two-readers
python3 -IBS research/archive-replay.py ../red-day > ../checks-new.json
```

第一条从校准过的源码包取 23 项输入，分别在独立目录生成 2 份网页。`original` 与随片研究页逐字节相同，`source` 是提交 `613cb53` 当前路径下重建的版本。`docs/DUST.md` 在提交 `a42304d` 的旧链接为 `sol-0900/weather.json`，后来指向 `../evidence/09/weather.json`。这处路径变化使文档摘要改变。两个版本的 51 条资料卡和 7 张 CSV 相同。输出中两个链接都能打开相同的本地证据。

`lab-folder/analysis/LAB-GUIDE.md` 保留小包的原始说明，已把小包 `examples` 的 10 个文件按文中链接放进 `analysis/samples`。`source/analysis/LAB-GUIDE.md` 是源码版，只有第 96 行的目录说明不同。读表可直接点开。重跑 8 组模型试验请在完整源码根目录运行 `python3 -IBS analysis/verify-samples.py`，需要 Node 22+。这里的两个研究目录各自只带核对网页与样例所需的子集。

第二条独立用原始表复算，不执行归档内的程序。`research/notes.md` 记录独立读者发现的问题。两个解读取舍如下。

- 第 872 日只撤干粮，保留当批乘员。`cargo.csv` 是 10 批汇总，逐日反例见 `analysis/samples/cargo-E16-0.tsv`。第 958–966 日累计缺 475.707609 kg，按整公斤至少要留 476 kg。
- 第 1,000 日回收率 91.012% 时，2.2848 kg 指净补水缺口。居民毛用水欠供约 25.4206 kg。91.013% 时仓中还剩 5.7248 kg。两者都是模型边界。供电恢复日最晚可到第 644 日，若第 645 日才恢复，前一日先欠供 756.424 kWh。

## 重制对照页和接片包

从完整接片包运行下列命令，生成新的独立页面和接片包。使用尚不存在的输出文件。压缩器版本会影响 ZIP 文件本身的摘要，可解开后比对内部清单。要使独立页面的 3 个本地链接生效，把它放在与 `赤昼-接片与复算.zip`、`赤昼-完整剪辑工程.zip`、`赤昼-离线演示器.html` 相同的目录。接片包内的 `index.html` 自带一套包内链接。

```sh
python3 -IBS timing.py take/compare.mp4
python3 -IBS issue.py ../comparison-new.html
python3 -IBS issue.py ../kit-new.zip --pickup take/Pickup.mov
```

`timing.py` 检查 96 帧的时间戳、每包时长和音视频编辑窗口，2 条轨道均呈现 4 秒。浏览器额外验收脚本 `test-browser.mjs` 需使用含 `tools/launch.mjs` 的完整源码及其 Node 依赖，从最新仓库根目录执行 `node post/guide/handoff/test-browser.mjs 已解压的接片包/index.html 新验收目录 check-links`。只拿到初版源码 ZIP 时，可以先将本包此脚本放进该工程的 `post/guide/handoff/` 目录再执行。

## 版本与边界

本包追加在原 599 项归档之后，原 599 行摘要的 SHA-256 为 `f915e44669ddcd7d2e6b25af0dcffbc8d572004df59938ea1b031eabfc7fa147`。原件和历史回执保留。完整归档可用 `python3 -IB check-delivery.py` 全检。上述专用程序另核原 599 行、补充包与实际所需组件。校验清单能用于发现差异，公开下载后还应核对发行记录给出的独立摘要。

- [源码、研究与许可](https://github.com/Kzggzk/mars-colony-1000-days)
- [原剪辑工程](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-editorial.zip)
- [接片与复算包](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-kit.zip)
- [下载与断点续传](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/post/guide/RECOVER.md)
