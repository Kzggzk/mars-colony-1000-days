# 赤昼｜4K 剪辑母版

这 2 部片均为 3840 × 2160、24 fps、3,456 帧、144 秒、10 位 ProRes 422 HQ、Rec.709、双声道 48 kHz / 24 位 PCM。两者的混音相同。源画面为原生 4K 的 8 位 RGB 底片。无字版保留设备本身的铭牌、指示灯和物理表盘。没有 HDR 调色。

| 选择 | 编号 | 输出文件 | 合计字节 |
|---|---|---|---:|
| master | SOL1000-master.mov.001 至 .061 | 赤昼-4K母版.mov | 12,199,141,366 |
| clean | SOL1000-clean.mov.001 至 .061 | 赤昼-4K剪辑底片.mov | 12,192,311,856 |

每组 61 个顺序字节分卷，前 60 卷各 192 MiB。保留文件名和开头的 0。它们不能单独播放，也不用压缩软件打开。下载 1 组再合并，需要至少 25 GB 空间。两组的原始数据和合并文件一起保留约需 49 GB。请使用支持超过 4 GB 单文件的磁盘。

## 从完整归档合并

将命令行切到本说明所在目录，使用 Python 3.9 或更高版本，只需标准库。这里演示无字底片。要有字版把 clean 换成 master，想要两份使用 both。

```sh
python3 -IB join-masters.py list both
python3 -IB join-masters.py verify clean
python3 -IB join-masters.py join clean --out ../movies
```

合并会重查每个分卷的大小、偏移和 SHA-256，最后再完整复读成片。已合格的同名文件原样留存。使用外部编辑软件时直接引用合成的 MOV。若在已开始的完整归档内核验，movies 目录内新增文件不属于原始清单。

## 从公开发行取件

到[母版发行页](https://github.com/Kzggzk/mars-colony-1000-days/releases/tag/masters-v1.0.0)取 `join-masters.py`。将其放入新的工作目录，在这一目录内运行下列命令。需要联网，脚本只访问项目的 GitHub Release 和 GitHub 下载节点。若已随源码取得脚本，也可从项目根运行 `python3 -IB tools/join-masters.py fetch master --dir ../parts`，随后的 join 同样传 `--dir ../parts`。

```sh
python3 -IB join-masters.py fetch master
python3 -IB join-masters.py join master --out ../movies
```

清单 `red-day-masters.json` 的 SHA-256 为 `30968256c91b260221571f49ea4676b95ee2d62f627e6b20a8c17d9b80baeb6c`。网络中断时保留 `.part`，再次执行同一条 fetch。服务器接受 Range 时可断点续传。若已下载的某卷损坏，把它移出当前目录，再取一遍。遇到断电遗留的 `.joining`，先把它移开再合并。脚本不会删除原始卷，也不会覆盖一份不同的同名成片。

## 外部复核

- 有字整片 SHA-256　`b356b1cc3ec7cba49f93388850ce3e6a07d649b2fae4ef6f6d56f822b6c7953b`
- 无字整片 SHA-256　`3e1d091c66856a6d0318f876c22cdac893c152dd8f72cffabee0c50b8517b9b7`
- [母版封装记录](https://github.com/Kzggzk/mars-colony-1000-days/tree/main/evidence/release/print) · [更小的放映文件和声音分轨](https://github.com/Kzggzk/mars-colony-1000-days/releases/tag/v1.0.0) · [许可及合成声音说明](https://github.com/Kzggzk/mars-colony-1000-days/blob/main/NOTICE.md)
