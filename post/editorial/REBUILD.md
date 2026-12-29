# 编辑、回套与复建

> 在 GitHub 阅读本文件时，先按[入口](README.md)取 `red-day-editorial.zip`。下文的 11 个包内链接按 `Mars-1000-Editorial` 的目录编排，原始有声代理另发。

命令从解压后的套装根目录运行。打开现成 Blender 工程只要 Blender。校验清单、生成 OTIO 与 FCPXML、编排字幕只用 Python 标准库。画面交叉验证、透明图文和字层替换需本机 FFmpeg 及 [Python 依赖](requirements.txt)。工程不在运行时联网。

实测环境为 Blender 5.2.1 LTS、CPython 3.9.6、FFmpeg 7.1。Blender 脚本使用 5.2 视频编辑接口。可通过环境变量 `BLENDER_BIN` 指定程序，也可以对含 Blender 的命令追加 `--blender` 和可执行文件路径。在 macOS 上，路径须指向应用包内的 `Contents/MacOS/Blender`。选择新的输出路径，保留原包作为核对基准。

## 1　校验与常用操作

```sh
python3 tools/edit.py verify
python3 tools/edit.py proof --quick --out ../test-open
```

第 1 条检查原始文件指纹、剪点、字幕及故障样本。第 2 条实际重开 4 份工程并导出测试静帧。在编辑副本里主动改过文字或镜头会使原包校验报错，回到完整原包验证即可。需要重新打包未改动的套装可运行 `python3 tools/pack.py --out ../Mars-1000-Editorial.zip`。

- 轨道编号按 Blender 自下而上排列。分轨版通道 1–4 为配乐、环境、拟音、对白，5–6 为画面和图文。Text 版另有通道 7 的原生字幕。单混版只用 1–3。
- 同时移动画面和图文时要一起选择两层。Text 版的字幕有自己的入出点。多个动画镜头之间没有额外拍摄余量。配乐、环境、拟音、对白按原片头对齐，片段式重剪需同时切分相应声轨。
- 字幕与 HUD 分开。Text 工程里的 `Labels-*.mov` 只含日期、身份、剖视和数据标注等。主版的 `Titles-*.mov` 还含口播字幕和对应的排字底色。两类文件均为全长透明 QuickTime Animation，按直通 Alpha 解释。所有日期与仪表图文来自随附的帧表和逐日账。

## 2　保留已有剪点回套 4K

```sh
python3 tools/edit.py relink --input Mars-Text-zh-Hans.blend --native "../赤昼-4K剪辑底片.mov" --out ../Text-4K.blend
```

用需要回套的工作副本替换输入路径。每个 V1 媒体引用换成经 SHA-256 确认的 ProRes 底片，V2 换成同版原生 4K 字层。Text 字号按像素翻倍，保留已改文字和位置。回套先读源文件，再新建解码器，并核对原有切点、滑动入点、静音和增益。新建的 4K 工程通过相对路径引用原媒体，使用时保留套装与底片。

保留工程里的 `mars_layer` 属性。脚本服务于普通剪切、原生字幕和分轨编辑。带变速或片段修改器的画面会在回套前中止。额外叠片、关键帧特效、嵌套序列和自制素材的布局应在 4K 工程中另行核对。先回套再替换自制整条 V2，可避免覆盖编辑过的图文。

## 3　字幕、数据标注与字层

- 直接编辑 Text 工程里的字即可快速改稿。更换字幕文件时，可复制一份 [简中 SRT](subtitles/zh-Hans.srt)，保留 30 个编号和时间，只改每段一行文字。下方假定副本名为 `new.srt`。英语稿用 `--language en` 和 `--speech en`。
- 使用 `--speech none` 可生成只带数据图文的透明字层。字号与布局的源码在 [source/tools/titles.py](source/tools/titles.py)，标题和图卡在 [source/film/graphics.json](source/film/graphics.json)，两种口播文本在 [reading.json](source/film/reading.json)。保留图文中对日期、模块和账目的核对。
- 自带 Sol Sans 为 1,005 个字符的字体子集。文字超界或缺字将中止重绘。请在工作副本改用满足所需字形且获授权的字体。使用原生 Text 时则需在编辑器中自行检查新字。

```sh
python3 tools/captions.py --edit ../new.srt --language zh-Hans --out ../new-cues
python3 tools/titles.py --size hd --speech zh-Hans --reading ../new-cues/reading.json --out ../new-HD.mov
python3 tools/edit.py overlay --input Mars-Edit.blend --title ../new-HD.mov --out ../new-HD.blend
```

后两步针对主版或单混版。替换 V2 的每个源引用，不覆盖滑动剪辑、静音或音量。4K 版先回套，再将 `--size` 改为 `uhd`、`--input` 改为回套后的文件。只想导出两种语言的 SRT 与 WebVTT，可运行 `python3 tools/captions.py --out ../captions`。原生 Text 修改不会自动写回字幕文件。

## 4　OTIO、FCPXML 与 CMX

- 直接使用包内 OTIO 文件，可读取 V1、V2、互斥的声音方案及章点。时间基固定为 24。按路径重连时选择同目录下的 `media`。4K 时若接收端自动带入底片音频，应停用该音频，只保留 WAV 轨。
- 部分接收端要求文件 URI。在本机生成导入文件后再导入 `.fcpxml`。本机文件含本机媒体位置，不宜作为对外发布件。下面从发行剪点生成两种声音方案。该步骤不会读取改过的 Blender 副本。
- [main.edl](edit/main.edl)、[ink.edl](edit/ink.edl) 各 92 段。卷号 `MARS4K` 指向 V1，`INK` 指向 V2。5 份声音 EDL 各记录一个立体声源。CMX 不携带完整的层叠、透明解释或章节。另附 [帧表](source/conform/frames.csv) 与 [章节文本](source/conform/chapters.txt)。

```sh
python3 tools/edit.py local --out ../import-HD
python3 tools/edit.py local --out ../import-4K --native "../赤昼-4K剪辑底片.mov"
```

OpenTimelineIO 与 CMX 解析器已实测。FCPXML 通过 1.11 版官方 DTD 与时钟核对。未在 Final Cut、Premiere 或 Resolve 的界面内导入验收。

## 5　从零复建与复验

包内包含重建时间线所用的素材和数据。在新目录重建工作工程时，默认复用现成透明层。若加入 `--redraw`，会从文字源重绘 HD、UHD 各两种字层并比对原始 RGBA 摘要。不同字体光栅库可能使摘要不一致。复建目录里的 `proof` 只记录该次运行，不继承发行归档里的实测结论。

```sh
python3 tools/edit.py build --out ../recreated
python3 tools/edit.py build --redraw --out ../redrawn
python3 tools/edit.py proof --native "../赤昼-4K剪辑底片.mov" --out ../audit
```

最后一条会实际渲染抽查静帧、导出分轨、切换字层、测试故障并回套 4K。请预留约 12 GB 临时空间。只检查代理时可省略 `--native`。需要同时核对原始有声代理、11 章和双源逐帧关联时，加入 `--proxy ../clean-hd.mp4`，有声代理在单独的 `red-day-clean-hd.mp4` 中，请将命令里的 `../clean-hd.mp4` 改成实际路径。若本机装有 [可选解析器](checks-optional.txt)，可加 `--otio-python` 指定环境解释器，加 `--dtd` 指定本机 FCPXML 1.11 的 DTD 文件。外部软件和 DTD 不随套装分发。

保有原制作项目及最终出片文件时，还可从锁定项目复建。下方的项目目录、原始有声代理和 4K 底片均由使用者在本地指定。

```sh
python3 tools/edit.py build --project ../mars-colony-1000-days --proxy ../clean-hd.mp4 --native "../赤昼-4K剪辑底片.mov" --out ../fresh
```

默认读取项目内的 `.cache/conform-p05` 与 `.cache/sound-p04`。如另放，可用 `--conform` 和 `--sound` 明确指定。原项目模式须能读取这两组出片数据，套装自身复建不要求它们。套装只引用 4K 文件，不复制 12 GB 底片。

## 6　材料边界

画面、声音、字幕及状态数据来自本项目的锁定版本。本套装不另行授予额外许可，材料使用范围遵循项目总说明。字体保留 [SIL OFL](source/film/type/OFL.txt) 和[子集来源](source/film/type/type.json)。依赖、渲染器和商业软件均不随包附送。
