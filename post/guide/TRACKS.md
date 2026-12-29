# 赤昼｜声音、字幕和时钟

把 24 fps 时间线的首帧放在 00:00:00:00，不丢帧，不做速率转换。片长 144 秒。所有 WAV 都从零点开始，每条 6,912,000 个立体声采样帧，48 kHz、24 位整数 PCM，1 帧画面对应 2,000 个采样帧。左声道在前。

## 两种用法

- 保留封版声音时仅启用 `mix.wav`。已包含虚构英语工作通话、现场拟音、环境与配乐。
- 自行混音时关闭 `mix.wav`，把 `dialogue.wav`、`foley.wav`、`ambience.wav` 和 `score.wav` 对齐首帧。分别是对白、接触和机械声、环境、原创器乐。重混后复测响度和真峰值。不要把总混与分轨同时放出，也不要把各轨单独归一化。混音处理和 24 位量化的结果详见 `mix.json` 与项目混音脚本。

## 对时

- 在无字底片上导入 `read-zh-Hans.srt` 或 `read-en.srt`，每种语言各 30 个字幕区间。浏览器播放器可选对应的 WebVTT。带字片已有简体中文字幕。英语通话是合成表演，文字用于阅读。没有另录中文声轨。
- `frames.csv` 的 frame 从 0 到 3455。sol 指当天日末账，tc 为时分秒帧。`shots.csv` 标镜头，`portrait.csv` 对应单独构图的竖版，`brief-to-source.csv` 将汇报片的 720 帧映回正片，不能把长片总混直接铺到汇报片上。汇报版另有工程。
- 章节可读 `chapters.txt`，封装可用 `chapters.ffmeta`。照相机、接触和声场记录可从 CSV 和 `sound-cues.json` 等追查。全套代码及四版时间线见[项目](https://github.com/Kzggzk/mars-colony-1000-days)。
- 在解压目录运行 `shasum -a 256 -c SHA256SUMS` 可复核。发行与改编请保留 `NOTICE.md`、`LICENSE`，外部文献仅用于查证。
