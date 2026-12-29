# 从文件反查交付过程

|要核对的事实|证据范围|
|---|---|
|3 部成片的独立重印|[逐件指纹](replicas.json)。第一次用解包的 3e97d2a 生成两组底片及 2 部电影，[原回执](../archive/rebuild-full.json)。第二次先用 04ad971 复验前 2 部，再复用原生横版底片[单独封装无字版](rebuild-clean.json)。|
|非连续抽样的 13 个像素|[首次失败](seek-first.json)、[差异位置](difference.json)、[12 组归因](seek/cause.json)、[补 1 帧](seek/repaired-original.json)、[原工具复核](seek/rechecked-original.json)。[批间恢复](seek/batch.json)另测 68 帧。|
|日账与可复算试验|[5 个原案文件和水回收率对照](verification.json)、[干净源码故障试验](audit-reader/README.md)、[洁净室内生成片表](verify-clean.json)。第一轮约 2,469 个文件的索引副本不含此记录本身。|
|随片导览|[R6 独立复看](reader/notes.md)，所用界面和 R7 的逻辑一致。[两包差异](r7/delta.json)和 [R7 全帧核验](../../../post/guide/review/findings.md)分别查文件与时码。[R7 实操](r7/receipt.json)、[弹窗和原文](r7/readings.json)、[单页跳转](r7/clicks.json)。|
|单件和整档恢复|[独立试装](recovery-reader/README.md)和[覆盖的错误种类](fixtures.json)。机器报告中的旧试装内容、7 片样例和片数只用于重演故障。正式文件以相应发行的运输目录和各自的 SHA256SUMS 为准。|
|实耗|[去重计量](measured.json)含原始命令与两次复印。校验脚本见[计算口径](../../../SCORE.md)。|

## 对照版本时

- `r4` 保存中间运行。`r6` 保存修正尾段证据日后的验证。`reader` 是批评人的独立 R6 截图和原始操作。`r7` 加上与当前成绩账匹配的原件。`r6/index-after-score.json` 对应 R7 更新前先生成的本地页面，现行校验以 `r7` 为准。
- `tree.json`、`links.json`、`portable-04ad971.json` 和 `archive-review.json` 来自 04ad971 的试装，`assembled-browser.json` 来自对应的重新装配。终版交付资料的 ZIP、页内统计字节和文件总数会变动。每次出版时从实际目录重建外部页并复查。页面摘要变化并不改变电影、原始曲线和证明用的数值。
- `fixtures-initial.json`、`fixtures-listing.json` 和 `fixtures.json` 分别记录恢复试验、单件取出和主表交叉核对。旧版测试和故障样本均保留。任何新失败不能由旧版通过抵消。
