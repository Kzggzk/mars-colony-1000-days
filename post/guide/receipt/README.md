# 本机核对一件文件或 600 项归档

取[独立收件单](../../../docs/赤昼-收件单.html)，在 GitHub 文件页点 **Download raw file**。直接用桌面 Chrome 打开下载的 HTML。也可从本地配套放映页的“查文件与核对收件”进入。文件正文与目录均由读者手动选择。核对无需服务器，不上传、不留存文件，不调用外部脚本。浏览器关闭后清空结果，需要保留时点“保存结果”下载 JSON。

## 三种核法

1. **选一个文件**。把文件拖到绿色区域，或点“选择文件”。核对大小与 SHA-256。若改过文件名，内容仍可能匹配，页面会显示“名称不同”。请逐一确认。这里也能查合成后的 4 部 4K 长片。
2. **指定应收到的文件**。在“查文件和校验值”中选归档或发行文件，搜索 `SOL1000-master.mov.061` 或摘要的前几位。点“比对这项”，即使交来同名同大小的另一件也会按指定位置的摘要判定。600 项和 216 个发行文件有交集，请勿相加。
3. **核对完整目录**。点“核对整个归档”，选包含 `SHA256SUMS`、`index.html` 和 `母版分卷` 的那一层。浏览器可能把选择目录称为“上传”，本页内容安全策略禁用网络连接。页面核对总表自身和表中 600 条完整相对路径。对清单外文件只计数，不读内容。未通过项置顶。单件和手动多选仅报告所选文件，不代表整目录通过。

**两份同名总表不同。** 发行页下载的 `SHA256SUMS` 只有 67 行，用于运输片、入口和恢复工具。完整归档的 `SHA256SUMS` 有 600 行，由入口 ZIP 恢复。两者不应互相覆盖。收件单可分别识别。

大文件每次最多读取 8 MiB。点“取消核对”会终止当前 Worker，重新选择后从头检查。这个操作不会动磁盘上的原件。需要的是**断点续传**时，请[下载恢复程序](../RECOVER.md)，使用 `fetch`。有字和无字 ProRes 的合并步骤见[母版说明](../MASTERS.md)。想打印结论、时码和出处，另取[一页查证 PDF](../../../docs/赤昼-一页查证.pdf)。

## 离线复核与重建

- 如果无法使用目录选择器，或要核对符号链接，直接在归档目录运行下面的命令，只读、无需联网。信任的摘要应通过独立途径取得。相互吻合的文件和清单不能独立证明发布者身份。

```sh
python3 -IBS check-delivery.py --manifest-sha256 b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f
```

- 生成页面只需 Python 3.9+ 和主线 Git 仓。封存的 `red-day-source.zip` 在这项附加工具之前打包。以下命令在**主线源码根**运行。`public` 版可放在任意位置，`local` 版另外链接本次本机交付的 45 个配套文件及其归档目录，需维持同层结构。`--check` 逐字节比较，不覆盖现有页面。

```sh
python3 -IBS post/guide/receipt/build.py public docs/赤昼-收件单.html --check
python3 -IBS post/guide/receipt/build.py public ../receipt.html
```

- 核验程序和浏览器实验独立。使用项目已有的 Node、Chrome 和 playwright-core，并先解压[恢复工具](../RECOVER.md)。下面的目录示例分别是 `fetch all` 后的归档和解压的恢复包。测试不触碰系统剪贴板，分别用模拟写入和写入受阻复核文字及手动选择。

```sh
node post/guide/receipt/check-reader.mjs docs/赤昼-收件单.html ../red-day ../SOL1000-restore ../reader-result.json
node post/guide/receipt/check-all.mjs docs/赤昼-收件单.html ../red-day ../folder-result.json
```

`local-guide.py` 从既有的本机放映页生成带 4 个入口的新版，`--undo` 可逐字节退回。两版的片源、查证项与日账保持一致。开箱 ZIP 和完整归档里原有入口的内容与 SHA-256 均不改变。

[实测、分组口径和反例](../../../evidence/release/receipt/README.md) · [Worker 构建、来源与许可](worker/README.md) · [使用声明](../../../NOTICE.md)
