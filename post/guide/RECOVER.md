# 赤昼｜下载、续传与校验

**只想先看一遍**　下载 [red-day-start.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-start.zip)，解压后用桌面 Chrome 打开 `SOL1000/index.html`。也可直接看 [30 秒汇报](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-brief.mp4)。单文件版本可在[发行页](https://github.com/Kzggzk/mars-colony-1000-days/releases/tag/v1.0.0)按名下载。历史 R1 只保留初版导览的复查用途，未纳入交付清单。

## 保留进度，按用途取件

下载 [red-day-resume.zip](https://github.com/Kzggzk/mars-colony-1000-days/releases/download/v1.0.0/red-day-resume.zip) 并解压。工具只需 Python 3.9 及以上的标准库。切换到解出的 `SOL1000-restore` 目录，在同一目录执行命令。先看文件名和精确字节，再决定是否联网。Windows 可把 `python3` 换为 `py -3`。

```sh
python3 -IB restore-release.py list start
python3 -IB restore-release.py fetch start --dir ../red-day
python3 -IB restore-release.py verify start --dir ../red-day
```

现在可以解压 `../red-day/red-day-start.zip`。只取一部影片可用 `python3 -IB restore-release.py fetch movies --only red-day-1080p.mp4 --dir ../red-day`。单件命令只证明该文件。`all`、`master`、`clean` 要求整组验证，不能使用 `--only`。要取其他组，把上面的 `start` 换为下表的选择。后续可以复用同一个下载目录。

|选择|取得的文件|从哪里开始|
|---|---|---|
|`start`|便携包，含汇报片、720p、4 个交互页面和随片证据|解压便携包，打开 `SOL1000/index.html`|
|`movies`|30 秒汇报、720p、1080p、手机版、4K 有字与无字 HEVC|`red-day-1080p.mp4`|
|`source`|封存源码、离线构建依赖和 Python 复建工具|解压 `red-day-source.zip`，先读 `README.md` 及 `HANDOFF.md`|
|`editing`|剪辑工程、无字有声代理、模型、独立 5 轨与字幕、30 秒工程|解压 `red-day-editorial.zip`，进入 `Mars-1000-Editorial`|
|`research`|交互页与复算表、2 组可见面证据、独立批评录像、试验工具与到货边界|解压 `red-day-interactive.zip`|
|`master` 或 `clean`|带字或无字 ProRes 422 HQ 的 61 卷、说明与合并工具|见下文。只下载一份并合并，建议预留 26 GB|
|`all`|所有组及入口索引包|建议先留出 32 GB。再合并 2 部母版另需约 25 GB，重渲和解压工程另计|

**只取无字 4K HEVC**　若发行页列有多片，执行 `python3 -IB restore-release.py fetch movies --only red-day-clean-4k.mov --dir ../red-day` 自动下载、合并并校验。文件为 `../red-day/red-day-clean-4k.mov`。本组与 `clean` 组的 ProRes 剪辑底片分开。

## 完整恢复

```sh
python3 -IB restore-release.py list all
python3 -IB restore-release.py fetch all --dir ../red-day
python3 -IB restore-release.py verify all --dir ../red-day
```

最后显示 `PASS all` 后，在 `../red-day` 打开 `index.html`。`fetch all` 会将 `red-day-archive-index.zip` 中的入口和查证记录原样放入下载目录，核对 `SHA256SUMS` 自身以及其中每个文件。若已自行下载整套发行文件，将 `SOL1000-*.mov.*`、`join-masters.py`、`README.md`（母版说明）和 `red-day-masters.json` 放在 `../red-day/母版分卷`，若 `list` 出现“合并为”，可直接放入已核对的完整件，或把它列出的全部 `.partNNN` 分片按原名放在 `../red-day/parts`，其余清单内的发行件放在 `../red-day`。`list` 同时列合并后的数量、传输文件数、每一件的保存路径、字节数与 SHA-256。以 `join all` 代替 `fetch all` 可断网装配。已经接收完整本地档案且文件夹里有 `index.html`、`check-delivery.py` 和 `SHA256SUMS` 时，只需在档案目录执行 `python3 -IB check-delivery.py`，无需再取得运输用的索引包。

## 合并一部可精剪的无字母版

```sh
python3 -IB restore-release.py fetch clean --dir ../red-day
python3 -IB ../red-day/母版分卷/join-masters.py verify clean
python3 -IB ../red-day/母版分卷/join-masters.py join clean --out ../movies
```

结果是 `../movies/赤昼-4K剪辑底片.mov`。要取得有字母版，将三行中的 `clean` 都换为 `master`。合并会复核每卷和整部成片。单卷不能单独播放，输出磁盘须支持大于 4 GB 的单个文件。

## 中断、版本与核验范围

- 网络中断时保留 `.download`，再执行同一行 `fetch`。服务器返回完整文件时从头写临时件，回应分段时核起止范围。若工具指出已有文件、临时件或 `.assembling` 异常，先保留在别处，再重试。不要让两个写入进程共用同一下载目录。
- `list`、`verify`、`join` 不联网。`verify` 只读取，校验失败即停止。`fetch` 只访问指定 GitHub 发行页及其文件转址，逐项比较长度和 SHA-256，复用匹配件。工具拒绝覆盖已有不同文件。
- 发行版 `restore-release.py` 内置同包 `red-day-catalog.json` 的摘要。请用发布记录中的摘要先核 `red-day-resume.zip`。工具和清单来自同一位置时，二者互相匹配只能证明版本一致。运行源码仓的通用版脚本联网前，还要明确传入 `--catalog` 和从可信发布记录取得的 `--sha256`。
- [完整归档说明](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/post/guide/ARCHIVE.md) · [母版说明](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/post/guide/MASTERS.md) · [来源与许可](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/NOTICE.md)
