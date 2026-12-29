# 赤昼 · 收件人视角的增量查验

实查 2026-12-29 01:17 UTC 本地工作树及完整归档。证据为同目录 `checks.json`。上次交接后的新材料按文件散列和实际 ZIP 成员查验。没有重渲、重解码或访问网络。

## 仍需注意的 3 项

1. **交接快照与工作树存在差异。** 实查时本地 HEAD 为 `3e97d2a`。当时 `post/rebuild/run.py`、`post/editorial/REBUILD.md`、`evidence/release/archive/rebuild-full.json` 尚未进入该提交。`README.md:55` 的三个新入口只能在带这些文件的后续快照中复现。最终入库后用该提交的干净归档重查这 3 项、86 份锁表输入和源内相对链接。`evidence/release/archive/checked-before-first-push.json` 的 reference 仍是 d1a9da4，只作当时检查证据，不能替代新材料终检。
2. **剪辑入口要分清源码和工程包。** `README.md:55` 的“剪辑工程说明”指向目录 `post/editorial`，目录内只有 REBUILD.md，没有默认 README。建议直链 `post/editorial/REBUILD.md`，并在链接旁明确常规收件人应先解压 `red-day-editorial.zip`。REBUILD.md:32、33、48、67、79 的 11 个包内链接在源码目录不存在，完整工程包内全部存在。不要为此把未修改的大素材复制进源码。
3. **原始有声代理没有随普通剪辑包交付。** `post/editorial/REBUILD.md:67,69–75` 的扩展检查与从制作源重建示例需要外置 `clean-hd.mp4`。完整归档根目录及剪辑 ZIP 内均未见该原文件。包内 `media/Colony-HD.mp4` 为去声的画面代理，见 `post/editorial/tools/stage.py:33`。两者不能代换。常规打开、套装自建和无此代理的检查仍然可用。建议在第 67 行旁写明原有声代理为选配，并指向从锁定底片执行 `post/rebuild/run.py --out ../sol-work --full --view wide --profile hd --clean` 的复建途径。对原身份的复查仍需先比对原 SHA-256 `631a042135339028946f3647667aa4685ea4d63b0e48cf35540e5dc976889c9f`，不能承诺异机再压制后容器相同。该命令为建议路径，本次未执行长渲染。

## 证据已支持的范围

- 上轮 E13 基准恢复日、PCM 与 WAV 轨道口径、255 项注错直接证据和旧参考文件路径均已修订。README、SCORE、SOURCES、复建说明及旧问题相关 3 份子文档的本地内联链接未见缺件。SOURCES 本轮未新增需重新核验的主张，未连网核文献。
- `post/rebuild/lock.json` 内 86 份输入逐个核 SHA-256，全部匹配。全长回执使用 `prores`，22 帧短段使用默认 `prores-sw`。全长新生成两画幅各 3,456 帧，输出散列对应实际接收的 4K 母版与手机片。主张只限该次实测，不推至异机和所有参数组合。默认软件编码的 144 秒整片没有由这份回执举证。
- 归档内 6 部单文件成片重新核 SHA。另将两组各 61 个分卷按清单顺序流式读取，逐个核文件长度、偏移、散列，再对合并字节求 SHA-256。母版 12,199,141,366 字节，剪辑底片 12,192,311,856 字节，两组全部通过。未生成新副本。
- 剪辑 ZIP 共 111 项，实际文件 SHA-256 与 handoff.json 相同，源码内剪辑工具与包内同名成员逐项一致。本轮只验证交接身份和文档入口，未替代真实剪辑软件的界面导入测试。
