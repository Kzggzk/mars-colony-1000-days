# 独立复建 2 秒原生 4K 插片

这项复验从交付压缩包解压开始。使用当前源码的 `post/guide/native/` 补上换镜工具。封存的 `613cb53` 源码不含这套新工具或 P07 新机位。脚本不读旧工程的渲染缓存、既有插片、长片或临时底片。

## 运行

把这 3 个文件放在同一目录。文件名保持原样。

|输入|用途|
|---|---|
|`red-day-source.zip`|原三维场景、时钟、台账、字体、字层程序及封存收据|
|`red-day-offline-deps.zip`|离线安装和检查对应平台的 Node 依赖|
|`接片与复算.zip`|提供 `SOL1000-kit/take/take.camera.json` 的真实浏览器轨迹|

从含新工具的源码根目录运行。输出路径必须尚不存在，预留 3 GB。可将脚本单独复制到别处，此时加 `--native 新工具目录`，指向完整的 `post/guide/native`。

```sh
python3 -IBS evidence/release/native/restore/restore.py --archives "../赤昼-完整归档" --out "../P07-rebuild"
```

需要 Node 22+、Python 3.9+、Chrome 或 Chromium、FFmpeg 和 ffprobe。可用 `--node`、`--chrome`、`--ffmpeg`、`--probe` 明确程序位置。字层由同一个 Python 另起 `-B` 进程运行。需已安装 NumPy、Pillow、fontTools。离线包恢复的是 Node 依赖，Python 库和可执行程序需本机已有。

## 检查范围

- 解包前核对 3 个输入的 SHA-256 和源码 ZIP 的 Git 提交注释。先按原始交接说明核对源码和相机包，再离线恢复依赖，复制新增工具并逐个核对原样。
- 从零重绘 f2252–2299，检查 48 张新图及无字 4K 插片。然后另起进程执行 `run.py --check`，复核全部原帧并逐帧解码电影。
- 调用 `print_insert.py` 从原始时钟自动复建字表和有字插片。另建一套字表，串流核对 48 层 RGBA、非透明像素和字体覆盖，再调用 `--conform` 重新印制。两次有字视频、包摘要及编码收据须相同。
- 独立检查每条视频包、二进制时码以及有字与无字版本的整件 SHA-256。两件均为 3840 × 2160、24p、Rec.709、ProRes 422 HQ，首帧时码 00:01:33:20，均无音轨。只覆盖这 48 帧，音频由原剪辑保留。

输出为 `P07-native/Pickup-4K.mov`、`P07-titles/Pickup-4K-Titles.mov` 和 `receipt.json`。保留 `P07-reprint/` 供第二次印字核对。脚本严格检查已封存字节，其他 GPU、驱动或编码器即使画面相近，仍可能无法得到相同摘要。

## 本机记录

输入来自提交 `613cb53c0512df04dd1ce16c2a92846f26d250fc` 的 2,489 个源码文件、39 个离线依赖包文件、41 个接片包文件和另附的 `post/guide/native`。新插片实际调用的 3 个程序为 `render.mjs`、`run.py`、`print_insert.py`，本脚本也校验它们的指纹。

本机为 macOS arm64、Apple M5 Max，使用 Chrome 159.0.8154.113、Three.js 0.180.0、Node 26.8.1、Python 3.9.6、FFmpeg 7.1、ffprobe n4.4.1、NumPy 2.0.2、Pillow 11.3.0、FreeType 2.13.3、fontTools 4.60.2。通过 `--probe` 指定本机已有的 ffprobe。未运行 npm 安装，未联网。浏览器运行于离线上下文，48 帧回执均记录 0 次 HTTP 请求。

|项目|复算值|
|---|---|
|无字插片|181,593,627 B，`ba092ac7f349f908e7dfd63f1c212761450d5999a69a15f5a300bb7728d4288a`|
|有字插片|181,270,459 B，`7622c016d737d2daedb122581f02f2aac44896511c12a7d46a3cd3c05189e703`|
|无字独立复验|48 帧完整解码，亮度 PSNR 最低 54.60 dB|
|字层独立复验|48 帧均有非透明像素，检查 34 个字形，第二次印字视频与收据相同|

本机输出与解包的全部内容合计约 1.89 GB。字层原始 RGBA 只在管道中流过。输入、软件、字表、视频包序列以及各帧字层覆盖量详见同目录 `receipt.json`。
