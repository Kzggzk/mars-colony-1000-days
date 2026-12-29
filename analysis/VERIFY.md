# 从干净源码复核 8 组单因素样例

在可信源码的根目录运行。需 Python 3.9+ 和 Node.js 22+，实测 macOS arm64、Python 3.9.6、Node 26.8.1。只用标准库，无需网络、npm 安装、浏览器或视频文件。辅助脚本放在 `analysis/verify-samples.py`。

```sh
python3 -IBS analysis/verify-samples.py
```

看到“复算一致。10 个输出文件逐字节匹配”即通过。10 份文件含 8 张逐日表、索引和回执。应有 3 组满供和 5 组有意欠供。比如三路供电第 644 日恢复可满供，推到第 645 日，第 644 日先少 756.424 kWh。样例出现预期的 `FAIL` 属于通过条件。

## 原命令为何在源码包里报缺文件

`analysis/samples/receipt.json` 记录了 12 个模型输入和 5 个片表的 SHA-256。源码包省去生成缓存，直接运行旧的 `--verify analysis/samples` 会如实报告这 5 项缺失并返回 3。辅助入口只在独立临时目录调用原版 `node tools/conform.mjs .cache/conform`，对齐 5 项摘要后，原样执行 `analysis/scenario-lab.py --verify analysis/samples`。退出时移除临时副本，源码、样例及原缓存保持不变。

默认临时目录建在工程旁边。若该位置只读，加 `--scratch` 指向工程外已有的可写目录。脚本单独存放时，可用 `--project` 指向源码根目录。

**已有对应片表时**，可指定目录。只读取 `frames.csv`、`events.csv`、`bus.json`、`water-pair.json` 和 `read-zh-Hans.srt`，不修改原件。

```sh
python3 -IBS analysis/verify-samples.py --conform ../conform
```

不带参数时，若工程已有 `.cache/conform`，优先核该目录。文件残缺或摘要不匹配会返回 3，保留现场供排查。请明确指定一份同版片表，或用另一份干净解包重建。原样例不允许用 `--no-film` 跳过片表。

**新做纯数值样例时**，另选尚不存在的输出目录。原命令仍可直接复核。

```sh
python3 -IB analysis/scenario-lab.py --examples --no-film --out ../lab-numeric
python3 -IB analysis/scenario-lab.py --verify ../lab-numeric
```

辅助入口也支持 `--verify ../lab-numeric`，自动沿用原回执的核验范围。要验证损坏保护，加 `--probe`。它仅在临时副本追加一个空格，原核验须返回 3，再还原并重跑。加 `--json` 可输出可存档的检查结果。这里核验片表及其日账对应关系，画面和音频母版需另行校验。
