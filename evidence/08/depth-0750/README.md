# 750 日 · 可见度补正

现场和已发布的 750 日三版粗剪均未修改。用提交 5427145 的源码和状态复原 4 个原镜头，替换为第 8 阶段结尾的两件读图工具。输出图与原胶片视图逐字节比对。文件名均以该次命令为准。

```sh
node tools/identity.mjs masks 3840 2160 1:whole 750:whole 2383:film 2443:film
python3 -B tools/label-check.py masks frame-clock.csv 1:whole 750:whole 2383:film 2443:film
```

运行位置为上述 750 日快照，须先在该快照准备其依赖、拷入本目录的 frame-clock.csv，以及第 8 阶段提交中的 tools/identity.mjs 和 tools/label-check.py。核后在同一快照运行第 8 阶段的 tools/identity0800-probe.py 指向快照与 masks 目录，射线脚本放在它旁边。

第一版 f2383 把车、船记作 D02。[原始射线](identity0800-legacy.json)在采样中发现 145 个误归的面。[新图](2383-film-ids.png)保留所有原掩码的并集，拆为 D02 2,389,728、船 1,504,901、车 108,254 像素，合计 4,002,883。D02 固定设备本身仍有投影。两个版次的正常画面均为同一张图，其余 3 张标签图逐字节一致。基地主视图、账、本体数和方向结论不变。

[新版像素统计](visible.json) · [960 根分层射线](identity0800-v3.json) · [第 2 版遗漏项](identity0800-challenge-v2.json) · [第 3 版 16 个反例](identity0800-witness-v3.json)
