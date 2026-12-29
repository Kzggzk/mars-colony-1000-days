# 赤昼开箱包 · 离线使用复核

**供电、干粮两条路径均可从短片进入正片，核对 3D、实验和原文，最后手动恢复原版。** 仅用 `red-day-start.zip` 在新目录解压。454 个文件，210,579,292 字节，压缩包 SHA-256 为 `c63ab2a7bec1beeec56615b2c1b870d1ce7a47ae26d59bbadaf0637855d2e9dc`。

桌面 1440×960 与 390×844 触控模拟都从 `SOL1000/index.html` 点“汇报”播放至 30 秒自然结束，各解码 720 帧及音轨。Chrome 159 离线，页面 HTTP 请求与脚本异常均为 0。点击“逐镜查证”后，按下表复走。

| 路线 | 正片与“在 3D 里看这一帧” | “只改 1 项试试”与还原 |
|---|---|---|
| 桌面第 8 项“再晚 1 日” | [正片](desktop-cue.jpg)与 [3D](desktop-same3d.jpg) 均到 f2252，01:33:20。第 636 日 P07 表显 5,302.8 kWh。 | [645 日恢复](desktop-counter.jpg)会在第 644 日先缺 756.424 kWh。点[最迟 644](desktop-limit.jpg)仍满供。再点[原版 637](desktop-restore.jpg)，第 638 日回满。 |
| 窄屏第 10 项“撤掉这船粮” | [正片](phone-cue.jpg)与 [3D](phone-same3d.jpg) 均到 f2750，01:54:14。第 872 日 D02 铭牌 16/16。 | [0 kg](phone-counter.jpg) 仍接人，第 958 日首缺 27.228 kg，累计欠 475.708 kg。点[最低 476 kg](phone-limit.jpg)满供，再点[少 1 kg](phone-minus.jpg)第 966 日缺 0.708 kg。点[原版](phone-restore.jpg)恢复 6,100 kg。 |

时码末段为帧，24 fps。两处 3D 都可继续播放和暂停。“查第 N 日收支”另开原案当天总览。原账 CSV 复算与画面相符，见[第 636 日储电](desktop-ledger.jpg)、[第 872 日运入](narrow-delivery.jpg)与[期末](narrow-balance.jpg)。实验台改动只用于试算，影片与 3D 保留原案。

## 给收件人的两条提醒

- 整个文件夹解压后再开首页。包内有原账 CSV、复算表 ODS 和依据摘编，**未含 PDF 或一页查证 HTML**。若需打印一页查证，须另取该文件。
- 手机宜先读[查本项依据](phone-proof.jpg)。两条“本地原文”实际可开，摘要与原文行吻合，供电为 `LAB-GUIDE.md` 第 3 行，干粮为 `arrival-margin.md` 第 11、21、30 行。窄屏 Chrome 将 [Markdown 原文](narrow-original.jpg)按 980 像素排版，右侧需[横滑](narrow-scrolled.jpg)。核整表宜用桌面。手机的日账在画面下半部，向上滑可看结算。

仅测试上述两条路径与短片完整播放。窄屏为浏览器触控模拟，未覆盖手机系统解压、实机播放、扬声器听感、全部 13 项或 ODS 重算。

## 离线复验

把脚本放入空工作目录，另备压缩包、本地 Chrome、Python 3、Node 及可解析的 `playwright-core`。脚本通过浏览器点击、轻触与滑动操作界面。运行时不需源工程或服务端。浏览器采样时刻及截图字节随环境有差异。

```sh
python3 -B open-start.py red-day-start.zip fresh > extraction.json
node reader.cjs fresh/SOL1000 desktop
node reader.cjs fresh/SOL1000 phone
node narrow.cjs fresh/SOL1000
python3 -B confirm.py fresh/SOL1000 > checked.json
```
