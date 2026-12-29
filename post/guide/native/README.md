# 把浏览器保存的机位重绘成原生 4K 插片

**已有原生插片，想直接改片**　先读下载包内的 `说明.md` 或本页下半部。只看接点，可打开包内的 `index.html`，选择“跨日结账”和“三路复电”各切一次前后帧。看的是两条时间线实际解码的 4K 帧，浏览用 JPEG 同尺寸压缩。截帧不含原声。

需要 **相机 JSON 和原工程**。脚本读取 3D 场景直接出图，输入中没有代理视频。专用验收脚本另读旧画面作对照。示例在 P07 储能柜前缓慢转动 12°，从原片第 2252 帧起连续 48 帧。新的浏览器导出也可用于同一工具。

## 出片与续跑

解压源码和离线依赖包。需要 Node 22+、Python 3.9+、Chrome 或 Chromium、FFmpeg 和 ffprobe。先按依赖包说明在**新的源码副本**恢复依赖。已安装匹配版本时省略第一行。将本目录放在源码的 `post/guide/native`，在源码根目录执行。

```sh
node ../portable/recover.mjs install .
python3 -IBS post/guide/native/run.py --camera post/guide/handoff/take/take.camera.json --out ../P07-native
python3 -IBS post/guide/native/run.py --camera post/guide/handoff/take/take.camera.json --out ../P07-native --check
```

- 初版源码包没有示例轨迹。解压完整归档的 `接片与复算.zip`，把上面两处相机参数改为 `--camera ../SOL1000-kit/take/take.camera.json`。使用自己的轨迹时，选择演示器保存的 `sol1000.camera.1` 文件。工具放在源码外时，用 `python3 -IBS 驱动目录/run.py --root 源码目录` 开头。
- 可追加 `--chrome`、`--ffmpeg`、`--probe` 指定可执行文件。Windows 可用 `py -3`。macOS 默认使用正片同款 VideoToolbox，其他平台使用 `prores_ks`。需要软件编码时给所有命令加 `--profile prores-sw`。两条路径均为 ProRes 422 HQ。
- 指定全新目录。示例建议预留 2 GB，6 秒镜头建议 5 GB。一次使用一个浏览器。中断后原命令重跑，按同一时序预热、检查和补帧。改机位、源码版本、显卡或编码器时新建输出目录。只读复验使用 `--check`。手动练习可加 `--stop-after 3`，退出码 3 表示有意中断，随后去掉它续跑。
- 工具按原片收据核对三维、时钟、材质及摄影代码。原工程有改动时，先用干净源码副本。原片模式使用导演镜头，其他模式采用演示器的自由相机入口。自由机位保留真实场景运动与景深，沿用该入口的单帧投影，不外加原片剪点处的相机运动模糊。

## 导入剪辑软件

`Pickup-4K.mov` 为 3840 × 2160、24p、10-bit 4:2:2、Rec.709 限幅的无字视频，带独立时码轨。以首帧为 0，在原片时间线 **00:01:33:20** 覆盖至 **00:01:35:20** 前一帧，最后一帧为 00:01:35:19。保持原声音和字层，勿插入额外时长。其他轨迹按各自收据的 `range` 覆盖，含起点、不含终点。

`plates/02252.png` 至 `02299.png` 是浏览器直接绘制的底片。影像时间从 0 起，源时码来自 MOV 的 tmcd。相机文件与实际观察矩阵在 `camera.json`、`frames.json`。逐帧恢复依据在 `records/` 与 `session.json`。编码完成后 `receipt.json` 记录视频包指纹、时码、颜色、全片逐帧解码与底片比较结果。不要把中断时的临时文件交给剪辑师。

## 复验示例

```sh
python3 -IBS post/guide/native/faults.py --root . --take ../P07-native --out ../faults.json
python3 -B post/guide/native/audit.py --root . --take ../P07-native --out ../audit.json
```

第一条在临时目录中制备 5 帧短轨，检查中断、坏帧、错轨、受损收据、损坏 MOV 与恢复，再以原导演机位核对首尾两帧的封存摘要。不同 GPU 或驱动可能不逐字节相同，工具会据实报错。第二条需要 NumPy，专用于本例。可加 `--reference ../SOL1000-kit/take` 指向旧版浏览器样例，另加 `--master ../赤昼-4K剪辑底片.mov` 对照原片。验收只在共同的 1280 × 720 尺寸比较构图。灯位直接在 4K 解码图上读数。

本机复验 48 帧的渲染目标和像素缓冲均为 3840 × 2160，4 倍多重采样，使用正片 B 版材质、半浮点内部渲染目标、36 mm 画幅、28 mm 焦距及 f/6。逐帧核对亮度 PSNR 最低 54.60 dB。7 个馈线灯共 336 次取样，P04–06 在 f2266 同帧由橙转青。两次原机位对照的 PNG 摘要与正片一致。这些结果限本机的实测版本，其他环境的画面以其自身收据为准。

## 用原字层重印本例

从工程根目录运行。演示器导出的 720p 代理只用于构图比较。无字与有字的输入为同一组重新绘制的 3,840 × 2,160 PNG。有字版先在 RGB 中叠加正片的原始字形、图标和暗边，再做一次 Rec.709 矩阵和范围转换。中间 PNG 为 8 位 RGB，输出为 10 位 4:2:2，面向 SDR 播放。

```sh
python3 -IBS post/guide/native/print_insert.py --native ../P07-native --out ../P07-titles
```

在 Python 3.9–3.12 中安装工程根目录 `requirements.txt` 固定的依赖。制字进程使用 NumPy 2.0.2、Pillow 11.3.0 和 fontTools 4.60.2。可从离线 Python 复建包恢复匹配平台的依赖。需要 Node 22+、FFmpeg、ffprobe。本命令自动重建时码表并核对源指纹。输出为 `Pickup-4K-Titles.mov` 和 `titles.json`。脚本只接受随片示例的相机文件及匹配范围，以免将绑定原视角的叠字直接贴在新视角上。

## 只用 Python 将 2 秒实接进 144 秒

解压所需的 4K 换镜包，在包内运行以下命令。原片须为同一发行版的 ProRes，两个命令组任选一个。若以本仓库为起点，在本目录中执行，并在命令末尾加 `--insert 实际插片路径`。输入与输出使用不同路径。仅使用 Python 3.9+ 标准库。解开包和合好原片后，每生成一份长片另需约 13 GB 空间。

```sh
python3 -IBS remount.py master "../赤昼-4K母版.mov" "../赤昼-4K换镜版.mov"
python3 -IBS remount.py master "../赤昼-4K母版.mov" "../赤昼-4K换镜版.mov" --verify
```

```sh
python3 -IBS remount.py clean "../赤昼-4K剪辑底片.mov" "../赤昼-4K换镜底片.mov"
python3 -IBS remount.py clean "../赤昼-4K剪辑底片.mov" "../赤昼-4K换镜底片.mov" --verify
```

- 脚本限定为随片的两组文件，对原片、插片及结果分别按整件 SHA-256 验证。不同机器重渲、不同编码器或重新封装可能改变字节。若要换成自己拍的画面，使用可编辑时间线，以新相机文件的 `start` 和 `last + 1` 覆盖原画面，检查取景和字幕后另行输出。不要把原摘要改成新素材的数值来通过验收。
- 两部原片均为一帧一个视频块。程序仅替换 f2252–2299 的 48 个视频样本，改写 48 个样本长度、后续块的文件偏移和媒体数据总长。音频、字幕已合成的其余原画、章节与其他元数据保留。格式依据见 Apple 的[样本长度表](https://developer.apple.com/documentation/quicktime-file-format/sample_size_atom)和[绝对块偏移表](https://developer.apple.com/documentation/quicktime-file-format/chunk_offset_atom)。插片的 tmcd 用于确定入点，原长片无该轨，仍按从 0 起的 24 帧/秒非丢帧计时。
- 输出前读回整片。中断后从同一命令重启，会先逐字节核对已写入的 `.part`。坏前缀不续写，另选新路径或恢复正确前缀。最终改名需要支持硬链接的磁盘，推荐 APFS、NTFS 或 ext4。若报已校验但不能建立硬链接，复核 `.part` 与预期成片的 SHA-256 后再手动去掉文件名末尾的 `.part`。已有文件不会被覆盖。
- 可另用 `test_remount.py master 原片路径 --insert 插片路径 --scratch 临时目录` 复现中断、位翻转、拒绝覆盖和回读试验。该脚本会在指定临时目录内生成一部长片、终止自己启动的子进程、核结果并清理临时副本。请预留 13 GB。

[在 Blender 中打开可编辑的 4K 时间线](VSE.md)需要原片及相应插片。主片原混音保持，听点沿用原版。换机位之后若要声音也服从新的视点，请重新设计对应的声场。这里的核对目标是整段原声完全连续。

## 重做双画面核对页

用含 `evidence/release/native` 证据的最新仓库，在根目录运行。第一条读取两部长片，对选出的原生 10 位解码帧逐张核对独立记录，再生成浏览用 JPEG。第二条不再读取电影。两版用各自的原片和新片，分别给出新的目录和文件名。无字版把版本参数换成 `clean`。需支持 MJPEG 的 FFmpeg。默认生成页面及相邻的 `frames` 文件夹，一起移动即可离线使用。

```sh
python3 -IBS post/guide/native/inspect4k.py master --original ../赤昼-4K母版.mov --result ../赤昼-4K换镜版.mov --out ../P07-contact
python3 -IBS post/guide/native/inspect4k.py master --out ../P07-contact --html ../P07-index.html
node post/guide/native/test-viewer.mjs ../P07-index.html ../P07-browser master
```

检查 `index.html` 里的邻接文件时，将页面放回相应解压包根目录，并在第 3 条命令后加 `check`。另给第 2 条命令增加 `--local` 时，生成将图像嵌入文件的本地独立页，导览链接使用本机交付文件名。预览所用的 JPEG 摘要、原生帧摘要和整件摘要分别列示。发布记录以独立读取的实际文件为准。
