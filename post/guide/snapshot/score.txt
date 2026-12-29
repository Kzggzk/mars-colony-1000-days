# SOL 1000｜验收成绩

起算 2026-12-28 09:38:17 UTC。总时长取墙钟差，并行时间不相加。凝缩比为实际制作秒数÷正片秒数。未取得令牌或费用账单时标未知。数值、场景、事件、密度分别满分 10，分数属于制作方评价，硬核验依据另列。

|节点|人数|模块|日账|渲染|批评|评分|记录|
|---|---|---|---|---|---|---|---|
|Sol 250|24|18|11,000 字段|1,087 帧核时|5 事件|9.0 / 8.3 / 8.9 / 8.5 = 34.7|[简报](evidence/milestones/0250/brief.md) · [验收](evidence/milestones/0250/validated.json) · 0b43bbe|
|Sol 500|60|32|22,000 字段|1,834 帧核时|10 事件|9.3 / 8.8 / 9.2 / 8.9 = 36.2|[简报](evidence/milestones/0500/brief.md) · [验收](evidence/milestones/0500/validated.json) · 50d7e5b|
|Sol 750|84|48|33,000 字段|2,467 帧核时|14 事件|9.5 / 9.2 / 9.5 / 9.4 = 37.6|[简报](evidence/milestones/0750/brief.md) · [验收](evidence/milestones/0750/validated.json) · 5427145|
|Sol 1000|128|62|44,000 字段|3,456 帧核时|18 事件|9.7 / 9.5 / 9.8 / 9.6 = 38.6|[简报](evidence/milestones/1000/brief.md) · [验收](evidence/milestones/1000/validated.json) · e0e393f|

全程 10/10 单元，1,000/1,000 sol。4 环库存和未满足需求分开检查。原案欠供为 0，10 批外来补给在内。[独立千日核账](evidence/audit-1000.json)逐项复算。[故障注入试验](evidence/mutations-1000.json)识别 255 个错误。[早期版本复查](evidence/10/prefix1000-audit.json)比较 11 个前缀，原读数不回填。演示模型的主观评分不作可靠性概率。后期制作只报告实际测量，不上调里程碑分数。

## 从开工到最后一个长片版本封装

2026-12-28 UTC 09:38:17 至 21:32:49.446。42,872.446 s ÷ 144 s = 297.725319 倍。采用最后一份完整 HEVC 无字版任务返回时刻。正片保持原生 3,840 × 2,160、24 帧/秒。原生分辨率不等同于所有中间环节保留 10 位。光照和曝光在 HDR 缓冲内计算，底片是 8 位 RGB PNG，最终母版 10 位 ProRes 422 HQ、Rec.709、PCM。未主张 HDR 成片。

|有记录的制作期命令|实数|解释|
|---|---:|---|
|完整退出|244|包括 8 次非零退出，结论以修订后验证为准|
|原命令历时合计|17,516.005 s|有并行重叠，不能用作总时长|
|115 个互不重叠工作区间|6,548.318 s|按每条 UTC 时段求并集。策划、研究、审片及其他未打点工作不外推|
|进程累计 CPU|43,372.448 s|包含多个 CPU 核心同一秒的工作|
|单个进程树采样 RSS 峰|6,783,549,440 B|采样有间隔，共享页会重复，非系统总峰值|
|横版 / 竖版底片|35,127,601,383 / 8,302,371,418 B|每版 3,456 帧，最后一轮重出内部重试均为 0|
|GPU / 令牌 / 费用|未知|本机 ANGLE Metal、Apple M5 Max。没有逐任务 GPU 核时或平台账单|

原始[时间和命令记录](evidence/release/jobs)由 [measure.py](tools/measure.py) 生成。[去重与切点](tools/ledger.py)按实际结束时刻分组，另列编码验收后的工作。`geo-0600` 仅有开始记录，未填补终点。第 600 日有 [r4](evidence/release/jobs/geo-0600-r4.json) 和 [r5](evidence/release/jobs/geo-0600-r5.json) 复跑。`picture` 与 `post` 有可能在墙钟上交叠，两者的区间时长不可直接相加。复算所有计量并检查原始记录散列可在项目根运行 `python3 -B tools/ledger.py --verify evidence/release/time.json`。

[测试结果](evidence/release/tests.log) · [发行时工程核验](evidence/release/source.json) · [成片记录](evidence/release/print) · [时间汇总](evidence/release/time.json)

## 截至无字母版复印的补充计量

两次复建占用有记录的墙钟区间共 1,390.467 秒，CPU 累计 3,340.346 秒。首次从无底片的隔离目录输出有字 4K ProRes 和竖屏 MP4，第二次复用已核对横版底片输出无字 ProRes。三个文件的字节数合计 24,579,526,356。实际摘要见[复印分项](evidence/release/restore/replicas.json)。环境为同一台 Mac，不代表其他驱动与编码器也逐字节一致。

截至 2026-12-29 03:08:07.269 UTC，开工后经过 62,990.269 秒。合并原始计量和以上两次复印，有 259 份完整记录，8 次非零退出，另有 1 份缺结束时刻。120 个去重后区间合计 8,139.436 秒，CPU 合计 47,429.776 秒。复印和传输均不改变 297.725319 倍的制作凝缩比。此节不含未计量的审片、之后的修订和跨网耗时。

`python3 -B tools/delivery-time.py --verify evidence/release/restore/measured.json` 可先核对原始算式，再加两份回执重算。[累计实测](evidence/release/restore/measured.json) · [首次完整复印](evidence/release/archive/rebuild-cost.json) · [无字版重印](evidence/release/restore/clean-cost.json)
