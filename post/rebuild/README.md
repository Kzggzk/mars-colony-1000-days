# 赤昼 · 从源码复建锁定的镜头

这套脚本通过项目原有的 Three.js、Chromium 和 FFmpeg 出片，可跳过 Blender。它重建导演相机、灯光、实体姿态、快门、原片英文口播和配乐。横版先按 **3840 × 2160** 渲染，竖版独立按 **1080 × 1920** 投影。两版共用 24 fps 时钟和 48 kHz 立体声总混。

**先测 3 帧，再跑 22 帧带声片段。** 同一命令可重复执行。工作目录放在源码目录之外，下文假设脚本位于项目的 `post/rebuild/`，命令从项目根目录执行。

## 开始前

- 使用与 [lock.json](lock.json) 对应的源码。测试基线为 `Source-3e97d2a.zip` 中的项目文件。向源码目录增加本套脚本无需重写任何原始生产文件。
- 需要 Node.js 22 或以上、Python 3.9–3.12、FFmpeg、ffprobe 以及支持 WebGL 2 的 Chrome 或 Chromium。Python 依赖按项目根目录 `requirements.txt` 安装。测试使用 Python 3.9.6、NumPy 2.0.2、SciPy 1.13.1、Pillow 11.3.0、fontTools 4.60.2、FFmpeg 7.1 和 Node.js 26.8.1。
- 可先在项目外准备虚拟环境。已有相应环境可略过。

```sh
python3 -m venv ../sol-python
. ../sol-python/bin/activate
python3 -m pip install -r requirements.txt
```

- 项目已有按 `package-lock.json` 安装的 `node_modules` 时会复制到工作区。也可追加 `--deps ../runtime/node_modules` 使用现有安装。全新目录没有依赖时，只在首次调用追加 `--install`，由 npm 在工作区执行 `ci`。该选项需要可用的 npm 源。准备完依赖后，渲染页面使用离线浏览器上下文。
- 找不到可执行文件时，使用 `--probe` 指定 ffprobe 路径，`--chrome` 指定浏览器路径。对应环境变量为 `FFPROBE`、`CHROME`。驱动、锁表和仓库分开放置时，用 `python3 -B <驱动目录>/run.py --root <源码目录>` 代替下面的脚本入口。
- **不同 GPU、浏览器或驱动可能产生不同像素。** 发布基准使用 Chrome 159.0.8154.113 和 Apple M5 Max 的 ANGLE Metal。锁片模式逐帧比对已发布 PNG 的 SHA-256。若不同，报告给出首批差异帧，保留渲染记录并中止合成。不会偷偷切换画幅、简化快门或采用旧底片。

## 三个入口

下列示例假定已有 Node 依赖。若仅持有源码且允许安装，第一次运行前述命令时把 `--install` 放在参数末尾。

```sh
python3 -B post/rebuild/seek.py --out ../sol-work --frames 53,2252,3264
python3 -B post/rebuild/run.py --out ../sol-work --clip 2248-2269
python3 -B post/rebuild/run.py --out ../sol-work --full
```

- 抽帧和自行指定的小段优先用 [seek.py](SEEK.md)。它先在实际渲染环境绘制并核验第 0 帧，固定两组接地阴影的首次排序。准备帧不会进入导出。原封存的 2248–2269 片段与整片仍可按上面命令复建。可查[原始差异](../../evidence/release/restore/difference.json)、[修复](../../evidence/release/restore/seek/repaired-original.json)及[原工具再验](../../evidence/release/restore/seek/rechecked-original.json)。
- `--frames` 接受逗号分隔的整数和连续区间，支持 `f53` 写法。重建完整的剪辑表和声音，渲染并核查指定底片，无拼接视频。
- `--clip` 只接收一个连续区间。帧号从 0 开始，首尾均含。示例保留 P04–P06 复位动作，画面共 22 帧，原片声音范围为每声道第 4,496,000 到第 4,539,999 个样本。片段时间从零开始，画面状态、字幕和声音仍使用原片时钟。
- `--full` 覆盖第 0 至 3,455 帧、11 章、144 秒。默认一次完成两画幅，先横后竖。整部双画幅建议预留至少 100 GB 空间，并根据本机首批文件体积留出余量。请勿用两个进程同时操作一个工作目录。
- 所有导出位于 `../sol-work/prints/`。示例片段为 `wide-02248-02269-prores-sw.mov` 和 `phone-02248-02269-phone.mp4`。可在输出目录的 `latest.json` 查看结果与实际文件名。

## 选择交付规格

横版默认 `--profile prores-sw`，使用 `prores_ks` 编码 10 位 ProRes 422 HQ 和 24 位 PCM。具备 Apple ProRes 硬件编码器的机器可按主片方式使用 `--profile prores`。竖版固定为 AVC 与 AAC。可以分别重建无字版、1080p 版和其他输出，复用已验证的高分辨率底片。

```sh
python3 -B post/rebuild/run.py --out ../sol-work --full --profile prores --workers 2
python3 -B post/rebuild/run.py --out ../sol-work --full --view wide --profile prores --clean
python3 -B post/rebuild/run.py --out ../sol-work --full --view wide --profile hevc
python3 -B post/rebuild/run.py --out ../sol-work --full --view wide --profile hd
python3 -B post/rebuild/run.py --out ../sol-work --full --view phone
```

`--view` 可选 `wide`、`phone`、`both`，默认 `both`。`--workers` 可选 1–6，默认 2。内存紧张先减为 1，采样、投影和分辨率不变。默认合成原片中文字幕和信息层，`--clean` 去掉字层并保留声音。编码器版本可能影响最终容器字节。原生 4K 母版逐样本核对 PCM，AAC 版验证原范围对齐、有效时长和尾部填充。

## 如何接着跑

1. 用原参数重新运行。驱动复核源文件、30 份时钟与镜头文件、10 份声音资料、每帧图像及相机记录。缺件或损坏只补对应批次。时钟表和音轨分别按完整组重建，以保留原有平滑、延迟和限幅。
2. 一帧同时通过渲染器原检查、原始相机回读、尺寸与画面指纹检查才可复用。已有视频也要通过文件摘要、剪点、底片序列、音频和出片收据核验。保留同一工作目录中的 `project.json`、`.studio/`、`conform/`、`sound/`、`plates/`、`prints/` 和 `logs/`。
3. 单独核验时追加 `--verify-only`。它更新审查日志，不生成缺失画面、不修复、不编码。失败时先查看 `latest.json` 与对应 `logs/`，确认工作目录未被其他进程占用，再移除此参数续跑。
4. 改动字体、原相机、模型、时钟或声源后，锁片检查会拒绝把它们当作同一发行版。若只想剪辑新版本，可使用单独交付的剪辑工程。

```sh
python3 -B post/rebuild/run.py --out ../sol-work --clip 2248-2269 --verify-only
python3 -B post/rebuild/faults.py --job ../sol-work --out ../sol-damage-test
```

最后一行需要前面默认双画幅的 2248–2269 有字片段已完成。它只在全新的测试目录制造故障，校验原工作目录里所有 44 张选中底片未改动。使用外置脚本时也可给 `faults.py` 加 `--root`、`--probe` 和 `--chrome`。

## 本次实测

- [抽帧](frames.json) 覆盖 f53、f2252、f3264，两个画幅共 6 张，全与各自的发布底片哈希一致。
- [动作片段](clip.json) 覆盖双画幅 22 帧。4K 版每声道 44,000 个 PCM 样本逐字节一致，手机 AAC 零偏移相关系数 0.999370，解码尾部含 32 个填充样本。全片总混按原版四分轨重建，整数求和误差为 0。
- [故障与恢复](faults.json) 共 10 轮。模拟中断、位损坏、伪造局部校验、眼点偏移 10 mm、竖屏表、拟音、总混和手机成片损坏。44 张底片中重新生成 4 张，40 张未重写。最后复查全部复用。
- [来源核对](sources.json) 汇总源码、锁片层及独立出片资料的校验。以上测试范围是选帧和短段。整部生产由 `--full` 另行执行和记录。

## 从独立解包的源码完整复印

在同一台 Mac 上另解出 `3e97d2a` 的干净源码，使用锁定的 86 项输入、预装的 Node 模块和 Python 依赖，另设空输出目录。从相机表、混音、底片到输出，用 `--full --profile prores` 复建。驱动用时 1,049.954 秒，含外部启动与退出计量为 1,050.041 秒。两组各 3,456 张原生底片与封存指纹相同。这次输出带字 4K ProRes 和手机竖版。随后从 `04ad971` 解出的驱动复核封存输入与原生帧，另用 `--view wide --full --clean --profile prores` 复用 3,456 张横版底片重制无字 4K ProRes，驱动另用 340.257 秒。3 个文件分别和交付原片逐字节一致。该记录来自同主机的独立工作目录，不能外推其他 GPU、操作系统或软件编码器的逐字节结果。

[有字横版及竖版](../../evidence/release/archive/rebuild-full.json) · [无字横版](../../evidence/release/restore/rebuild-clean.json) · [3 个文件及摘要](../../evidence/release/restore/replicas.json) · [进程计量](../../evidence/release/archive/rebuild-cost.json) · [通过原生组合复建的入口](../guide/README.md)

制作时的相对路径已留在开工记录内。新机器直接使用上面的命令，独立安装 `ffprobe` 或用 `--probe` 指向它。新工作目录名和 `--profile` 须在后续续跑中保持一致。已签收的出片在改稿时先复制，在新目录工作。
