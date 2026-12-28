# 在 250 日快照复验

使用成绩账中 Sol 250 的提交，整仓检出到独立目录。下述命令在仓库根运行。后续分期有自己的状态文件与校验值，先确认 data/state.json 的 SHA-256 为 `59faa2a91be465469d38f80f68a7a92a00b62213a28ca8c12452c0923535aebf`。以 93% 基准和 90% 对照验收。勿运行默认的 1,000 日导出命令覆盖本快照。

## 检查基础状态与真实几何

安装 Node.js 22+、Python 3.9–3.12、FFmpeg 及 Chromium。核查工程内 package-lock.json、requirements.txt。Python 虚拟环境可放在工程外，复验使用独立目录。Chrome 未自动找到时设置 CHROME 为本机可执行文件路径。

```sh
npm ci
python3 -m pip install -r requirements.txt
mkdir -p .cache
D=evidence/milestones/0250
node --test tests/*.test.mjs
node tools/world-audit.mjs 250 >.cache/world-0250.json
python3 -B "$D/runway/recheck.py"
for item in contact clearance ice-contact wedge stack boots
do
  node "tools/$item.mjs" ".cache/$item.json"
done
for item in guide-geometry pallet-contact passenger-support stance-drift
do
  node "$D/$item.mjs" . >".cache/$item.json"
done
```

## 视听和离线交互

```sh
node tools/conform.mjs .cache/conform
python3 -B tools/mix.py --conform .cache/conform --out .cache/sound
node tools/check-sync.mjs
node tools/build.mjs .cache/player.html
node tools/browser.mjs .cache/player.html .cache/qa
node tools/reels.mjs .cache/events E01 E02 E03 E04 E05
python3 -B tools/integrity.py --root . --end 250
python3 -B tools/milestone.py 250
```

第一套命令在当前栈重算。第二套最后一行查验随提交封存的输入、账目和过程证据。两者用途不同。跨 GPU、编解码器、浏览器或系统，视频及 JPEG 的二进制值可能变化。逐日账、样本数、动作时码、接触点、客货名单和镜头目标仍有确定的通过标准。案例的修订历史与对应实片哈希见 [独立审片](critique.md)，以末次签收为准。
