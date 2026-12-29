# 赤昼开源交接复核

读取实际提交 `3e97d2a9ae2476376b90f5ce31147230f0251e55`，从 git archive 解包到独立目录，隔离 HOME、npm 缓存、临时目录。下列行号对应这次封存，不含主仓后续改动。未执行发布或外发，未重新解码 4K。

## 会卡住的复现路径

1. **决策台测试指向仓库外的演示器。** `analysis/decision/README.md:34–35`。在仓库根运行原文生成命令成功。紧跟的测试退出 1，报 `ENOENT copyfile ../赤昼-离线演示器.html`，见 `more.json`。仅把最后一项改为 `--demo demo/赤昼-离线演示器.html`，全量 136,179 个试验、16 个独立下载包、18 项损坏注入、触屏交互和原版同日链接都通过。另按第 38 行加 `--guide analysis/scenario-lab.py` 实测交叉核回 9,644 行，重建 HTML 才与仓库 demo 字节相同。普通生成仍能用，载荷只有 guideHash 与交付版不同。建议把带 guide 的命令放到首选示例。见 `decision-compare.json`。

2. **源码和完整解压包容易混淆。** `README.md:55` 跳转到 `post/exchange/README.md:4,46–49` 后，如果直接在该源码目录执行 `python3 tools/check.py`，实测缺 SHA256SUMS。源码目录也没有 index.html 和 assets，原文所说的解压目录是另发的完整模型包。建议链接旁补充对应发行包名和打开位置。类似的 `post/brief/使用说明.md:5` 起共 27 个链接只在成品工程包成立，源仓内没有 index.html、MP4、图文和剪辑资料。该目录的 `README.md:7,26–32` 已说明脚本需要额外依赖、原始 PNG 和声画缓存。试跑 `sh run.sh` 在隔离 Python 下先因缺 NumPy 退出，本轮没有补装及重做渲染。不可把这一步算为程序故障或重建通过。最有用的修订是在两份子目录入口明确区分取成品与重建源码，标出下载入口。

3. **三条仓内参考路径实际不存在。** `analysis/LAB-GUIDE.md:96` 的 samples/index.tsv 与 samples/receipt.json 缺失。第 92–93 行原命令实际输出在工程相邻的 lab-examples，10 个文件逐字节复验通过。可将两项改为命令生成后的明确本地路径，或提交匹配样本。另 `docs/DUST.md:51` 的 sol-0900/weather.json 缺失，对应材料在 `../evidence/09/weather.json`。本次查过 600 个 Markdown 内联本地路径，30 处不存在，含上一条的 27 个成品包专用路径。未验证网页外链、同文档锚点或非标准链接语法。详见 `links.json`。

## 易被过读的表述

- `README.md:35`。原案是第 637 日恢复，644 日是实验台默认反事实。应交代两个时间点，再写将试验日推至 645 后在 644 日出现 756.4238968 kWh 缺口。证据为 `data/events.csv` 的 E13、`analysis/LAB-GUIDE.md:3` 与 `subdocs.json`。
- `README.md:26`。48 kHz、24 位、5 条同步音轨指 4 条独立分轨和 1 条总混 WAV。每部 4K MOV 内是一组双声道 PCM，长版 MP4 为双声道 AAC。竖版为独立摄影机。演示器与成片的文字提示及渲染链不同。建议把源音轨与放映版的封装分开交代，勿让人预期 MOV 中能直接切 5 轨。沿用前轮逐轨实测，见独立发行报告。
- `SCORE.md:12`。链接的 audit-1000.json 只报告原账与对照结果。支持 255 个恶例的是 `evidence/mutations-1000.json:44` 的 caught。建议直接链接后者，保留两项测试分别可查。
- `post/brief/README.md:7` 的“工程自带的 Node”可改成“本机 Node 与 npm ci 安装的 playwright-core”。干净源仓不带 Node 可执行文件。

## 实际可走通的入口

- `README.md:45–51` 原样实跑。Node 26.8.1、npm 11.19.0、Python 3.9.6。依赖可安装，86 个测试全通过，千日独立核账、HTML 构建、计量验证均成功。新生成的 index.html 与 demo 内演示器均为 SHA-256 `57e85a7a0f1ab249049a375e7843755f33901422e3c8279bfaced555b6643415`。制作时长重现 42,872.446 秒、297.725319 倍。这里只复核计量记录，未推算令牌与费用。见 `checks.json`。
- 4 个 demo 入口均用本机 Chrome 新建断网上下文从 file 地址实际打开，未观测到 HTTP 请求或脚本错误。演示器可点击观看正片、K 暂停，决策台可改到 645 日并读到首缺电量。见 `demo.json`。这轮没有覆盖其他浏览器或物理设备。
- `analysis/LAB-GUIDE.md:12–13,23,54–56,92–93` 实跑。644 日与 91.013% 满供，645 日和 E16 475 kg 预期欠供并按说明退出 2。批量样例可重新复核。`analysis/REBUILD.md:10` 通过本机 Calc 完整重建，脚本报告已启用离线隔离。见 `subdocs.json`。未验证远端下载状态、媒体分卷与 Blender 软件导入。
