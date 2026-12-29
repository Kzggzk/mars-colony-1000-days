# 封存后的收件人复核

原检查对应 `3e97d2a`。保留下列报告原文，包含当时失败的路径和成功的补救。其结论与原快照绑定。后续改动仅涉及交接、模型元数据、辅助资料与分发工具。

|复核指出的问题|采取的措施|去哪里复查|
|---|---|---|
|决策台测试指向仓库外目录，生成遗漏 guideHash|生成时带 `--guide analysis/scenario-lab.py`，测试指向 `--demo demo/赤昼-离线演示器.html`|[命令](../../../analysis/decision/README.md) · [隔离复查](decision-compare.json)|
|小包和源仓样例路径不同|提交 10 个原样样例，保留试验包里的 examples 目录|[源码内样本](../../../analysis/samples) · [试验命令](../../../analysis/LAB-GUIDE.md)|
|尘暴引用找不到|源文改指第 9 期实物|[研究记录](../../../docs/DUST.md) · [实物](../../09/weather.json)|
|剪辑、模型和汇报说明中的媒体路径误读|入口点明 ZIP、解压目录和可直接打开的文件。包内模板的相对路径以它们各自的解压目录为准|[剪辑](../../../post/editorial/README.md) · [模型](../../../post/exchange/README.md) · [汇报](../../../post/brief/README.md)|
|有声代理缺席|另交 `red-day-clean-hd.mp4`。按原始有声画面及 11 章检查，不复用套装内已抽声代理|[指纹](../editorial/crosscheck.json) · [封装收据](../print/release-proxy.json)|
|4K 复建工具在源快照之外|驱动与锁表收入 `post/rebuild`，在独立解包的源码上完成全长双画幅复印|[记录](../archive/rebuild-full.json) · [自测](../archive/test.json)|
|易混淆的数值和范围|分清第 637 日原案、试验第 644 日与第 645 日，分清 WAV 与容器音轨，分开列出 255 个错误样例与原账|[成绩](../../../SCORE.md) · [导览实测](../guide/findings.md)|

[原收件人报告](notes.md) · [增量复查](pre-public/notes.md) · [独立发行审查](../final-review/REPORT.md)

`notes.md` 和 `pre-public/notes.md` 按原始检查当时的行号保留。上表说明差异，发布状态单独记入项目交接。
