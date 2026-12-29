# 赤昼｜改动一个镜头

**第一次打开**　取 [red-day-editorial.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-editorial.zip)，完整解压。进入 `Mars-1000-Editorial`。这个 359,701,634 字节的套装包括工程、无声画面代理、透明图文、字幕、4 条独立声轨及总混、相对路径和原始指纹。源码里的本目录只放工具、使用说明和 1 组练习。

|要做的事|在解压包内打开|
|---|---|
|直接看剪点、调单条声轨|`Mars-Edit.blend`|
|保留总混，替换画面|`Mars-Mix.blend`|
|直接改一条中文或英文字幕|`Mars-Text-zh-Hans.blend`、`Mars-Text-en.blend`|
|把改好的剪辑接到 4K|先打开 `REBUILD.md` 第 2 节，准备无字 ProRes 底片。保留 24 fps 和原来的 0 起点。|
|检查第三方剪辑交换|先用实际接收软件导入 OTIO 或 FCPXML 试一段，检查字体、叠层、入出点和声轨。|

从源码看[编辑、回套与复建](REBUILD.md)时，文中的媒体、字幕、检查和字形目录均相对完整解压包。[只改 13B 一镜](recipes/README.md)附 3 秒预览、可运行脚本与复验结果。实际重开了改稿的 Blender 时间线，检查改动段和前后邻帧，比较合成画面与 4 条声轨。预览是这次练习的带声低码率副本。

## 两个用途不同的 1080p 代理

一般剪辑只用工程自带的 `media/Colony-HD.mp4` 和 WAV。选做第 5 节的双源逐帧复核，需要另取 [red-day-clean-hd.mp4](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-clean-hd.mp4)。这是有声的无字代理，11 章。原文件 SHA-256 为 `631a042135339028946f3647667aa4685ea4d63b0e48cf35540e5dc976889c9f`。请把 `--proxy` 后面的路径指向它。在[母版说明](../guide/MASTERS.md)里选 clean 即可取得原生底片。

## 验收范围

[实测](../../evidence/release/editorial/crosscheck.json)覆盖 Blender 5.2.1 LTS 中带中文和空格的新目录回读，原包 111 项，剪点、声画和交换文件。主版剪辑叠层和字幕编辑版的字形光栅化路径不同。仅完成过文件解析和 DTD 校验的交换格式，尚未在 Final Cut Pro 或 Resolve 实机导入。实际作品为模拟重建，英文通话与原创音乐来自生成工具，改编时请保留[来源说明](../../NOTICE.md)。
