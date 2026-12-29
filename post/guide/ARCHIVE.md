# 赤昼 · 完整归档

在源码目录阅读时，本页是完整归档里的说明模板。正文的相对路径以完整归档的顶层目录为起点。也可以直接查阅[项目首页](https://github.com/Kzggzk/mars-colony-1000-days)和[母版还原方法](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/post/guide/MASTERS.md)。

**第一步，直接打开 `index.html`。** 请保留目录层次，用桌面 Chrome 打开，影片为虚构的英语工作通话和中文字幕。播放、逐帧、查本地依据、进入 3D、推演和检索均可离线。打开外部资料和 GitHub 需要网络。

**查证页**　同目录的 `赤昼-一页查证.html` 可按 13 个时码直接跳到影片或弹出原文。`赤昼-一页查证.pdf` 供打印，页内的放大原帧和原文链接指向 GitHub。需要单独取件时，见[按用途下载与断点续传](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/post/guide/RECOVER.md)。

### 从 3 个问题开始

|想弄清的事|操作|
|---|---|
|停电还能撑多久|把正片定位到 01:33:20。表盘的 5,302.8 kWh 为第 636 日末结余。只改恢复日，比较 644 和 645。|
|回收率差 0.001 个百分点会怎样|在决策台依次输入 91.012% 和 91.013%。看第 1,000 日的新水缺口和余量，再回看正片的 93% / 90% 对照。|
|库房还有存粮，能不能少送一船|在补给推演里分别取消 E16 和 E18 的干粮，保留人员和其他航次。观察第 958–966 日。模型只覆盖到第 1,000 日。|

### 文件用途

|用途|文件与入口|
|---|---|
|只看画面|`red-day-brief.mp4` 30 秒，`red-day-preview.mp4` 720p，`red-day-1080p.mp4` 高清正片，`red-day-portrait.mp4` 竖版。|
|4K 看片|`red-day-4k.mov` 与 `red-day-clean-4k.mov`。10 位 HEVC、PCM。无字版保留物理标牌。|
|4K 精剪|读 [母版分卷/README.md](母版分卷/README.md)，合并有字或无字 ProRes 422 HQ。`red-day-clean-hd.mp4` 是供剪辑复核的无字有声代理，不要把它当成底片。|
|交给同事独立看|`red-day-start.zip` 含便携放映、4 个交互页和查证资料。更小的 `red-day-interactive.zip` 只含交互、复算表和许可，不含整部影片。|
|剪辑和改声|`red-day-editorial.zip` 解压至 `Mars-1000-Editorial`，其中 4 个 Blender 时间线和交换文件有各自的说明。`red-day-tracks.zip` 含等长 48 kHz、24 位 WAV 共 5 条、字幕和章节。`red-day-brief-project.zip` 内 `Brief/index.html` 用来改 30 秒版本。|
|场景或模型|`red-day-hardware.zip` 含 Blender 场景、6 组示例和 GLB。全基地的逐日动作、相机、人员和实时逻辑请在源码内编辑。|
|复算|`research/analysis/SOL-1000.ods`、`research/data/ledger.csv`、`red-day-lab.zip`、`red-day-food.zip`。小包中的批量试验示例在 `examples` 目录，源码内对应 `analysis/samples`。|
|查镜头|`red-day-visible.zip` 是原生像素抽核。`red-day-native-coverage.zip` 含全套可见面证据，`red-day-critique.zip` 保留 18 起事件的独立批评、返修与复看录像。|
|从零重建|`red-day-source.zip`、`red-day-offline-deps.zip`、`red-day-python-rebuild.zip`。依次阅读源码根的 `README.md`、`HANDOFF.md`、`post/rebuild/README.md` 和各依赖包内的入门文档。|

### 核验和恢复

- 在当前目录运行 `python3 -IB check-delivery.py` 检查全包。先看 1080p 可运行 `python3 -IB check-delivery.py --only red-day-1080p.mp4`。校验是只读的。清单 `SHA256SUMS` 覆盖生成时的文件，清单自身单独核对，后来自行解压的目录不参与校验。
- 转交 ZIP 时建议用支持 UTF-8 的工具。若系统解压器报中文路径错误，改用 `python3 -IB -m zipfile -e red-day-source.zip ../source`，使用新的目标目录。不得把单独缺失的文件当作已验证。下载中断时先检查已有件，只续缺件。
- 依赖包面向已经具备相应运行环境的使用者。离线构建演示器需要 Node 和桌面 Chrome。Python 复建工具提供带指纹的依赖准备方式，未附所有平台的可执行程序或二进制依赖。完整渲染还需 FFmpeg、ffprobe、支持 WebGL 2 的浏览器和空间充足的工作盘。
- [使用、来源与改编](NOTICE.md) · [许可](LICENSE) · [来源表](SOURCES.md) · [成绩账](research/SCORE.md) · [分卷说明](母版分卷/README.md) · [GitHub](https://github.com/Kzggzk/mars-colony-1000-days)

本工程是模拟重建。库容、产能、场地、低光关系、近火轨道船队和航次均含设计假设。原案四环每天结清，未声称能在真实火星环境保障人员安全或长期自给。
