# 非连续抽帧复建

本目录的 `seek.py` 与原 `run.py` 配套。沿用原复建所需的 Python、Node、Chrome 和依赖。在源码根目录运行一次即可，输出目录须独立于源码。若依赖放在别处，加 `--deps /path/to/node_modules`。

```sh
python3 -B post/rebuild/seek.py --out ../sol-work --frames 53,2252,3264
```

原命令可直接续跑。只查现有文件时追加 `--verify-only`。带声片段可把 `--frames 53,2252,3264` 换成 `--clip 3264-3267`，需要 ffprobe。整片的 `--full` 仍走原流程。每个工作目录同时只跑一个命令。

### 复建会做什么

- 每个画幅独立处理。每批最多 64 个请求帧，临时目录中固定由 1 个浏览器工作进程真实首绘 f0，即使已有有效 f0 也会重做准备。其他可用缓存从本次工作目录独立复制，交由原始渲染器核验。换页、丢失上下文或发生重试会停止，重跑原命令即可。
- 预备批经原渲染器重新读盘，逐帧校对源文件签名、相机、日号、时码、字节数和发行 PNG 的 SHA-256。仅安装请求中通过的新增或修复帧。未请求的 f0 随临时目录销毁，不进入镜头、时长或音频。旧坏件移至本次日志的 `rejected/`。
- 最后按原选择重新跑 `render` 和 `audit`。在 `latest.json` 看 `status`、`seek.<画幅>.batches` 的 `drawn / installed / retained`，以及 `segments.<画幅>.verifiedRows / mismatchedCount`。最终回读若需额外出图会报错。普通回读使用命令选定的 workers，准备批始终为 1。
- 不读其他工程的图像，不改锁定输入，也不改变 SHA 判据。设备或驱动差异仍可能使画面与发行版不一致，此时会明确失败。

### 问题复核

竖版 f3264 在全片中由首先画过 f1 的进程接手。原双工抽帧若由先画 f53 的进程接手，命中发行图。如果由先画 f2252 的进程接手，13 个像素变化，每个通道最大差值 1，原校验正确拒绝。详见 `observed.json`、`proof.json`。

`scene/surface.js` 中两批透明接地阴影的排序层级相同。Three.js 首次真实绘制时缓存实例包围球，随后更新实例矩阵，包围球中心仍用于投影深度排序。f53 → f2252 → f3264 的 feet 和 plinth 深度依次为 384.227、379.489，先画 feet。交换前两帧变为 369.952、374.094，先画 plinth。两种路径的相机、接地实例矩阵及其余绘制次序一致。

`cause.json` 的 12 组独立诊断表明，单独预走 f0 的 CPU 状态仍失配。额外只计算这两批实例的包围球即可命中，逆向在 f2252 重算可恢复失配。诊断在独立浏览器上下文中进行，不参与正式复建。用横竖版各 3456 个整帧的相机矩阵计算，f0 和 f1 两种起点对这两批阴影的相对排序一致。这是排序计算，未重新渲染全片。

### 实测与复查

- 本机 Chrome 159.0.8154.113、Apple M5 Max、ANGLE Metal。双画幅各抽 3 帧，新增 f0、全缓存复跑、只缺竖版 f3264、错误图与错误本地收据相互吻合、相机收据损坏、乱序含重复的 11 帧都通过预期检查。两项负例在只查模式被拒绝，复建仅替换坏件。横版 ProRes 与竖版带声小段 f3264–3267 均为 4 帧，横版 8000 样本逐字节一致，竖版 AAC 零时差相关系数 0.999789。
- [跨批实测](../../evidence/release/restore/seek/batch.json)另测 68 个逆序输入的竖版帧，f3264 为第 2 批首个请求。已有 4 帧未动，补 64 帧。复跑两批各只绘准备帧，68 对图像及收据的修改时间均未变。
- 发行使用只需 `seek.py`。可选的 `exercise.py` 在新的隔离目录重复小样和损坏试验。可选的 `why.mjs` 只对已有的隔离复建工作目录做诊断，不保存图像。

```sh
python3 -B post/rebuild/exercise.py --root . --out ../seek-test
node post/rebuild/why.mjs ../seek-test/job > ../seek-test/cause.json
```

检查脚本需要可用的 ffprobe。若软件不在 PATH，给第一条命令添加 `--probe /path/to/ffprobe`。这些实测覆盖上述本机案例，不代表所有驱动、任意组合均已逐帧测试。

[首次绘制对照](../../evidence/release/restore/seek/observed.json) · [12 组归因试验](../../evidence/release/restore/seek/cause.json) · [故障与声音复核](../../evidence/release/restore/seek/proof.json)
