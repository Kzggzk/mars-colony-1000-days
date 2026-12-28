# 使用、改编与来源

本仓库是虚构火星基地的模拟重建。项目使用 SOL 1000 作为署名。未获任何航天机构背书。地形和人物按程序构建，工程假设、推算与现实观察分开记录。申请工程认证、人员保障、选址、运载或投资决策均须另行取得实测、审查和授权。

## 项目原创内容

- 项目自编的代码、文档、日账、三维模型、材质、运动、镜头、界面、自产图表、声效和本项目可许可的视听编排采用 [MIT](LICENSE)。改编或再次分发时保留许可及声明。随附的第三方内容仍按各自许可使用。
- 片中虚构工作通话与原创无歌词音乐由 Sound 根据本项目的指令生成，分别位于 `film/sources/dialogue.flac` 和 `film/sources/score.flac`。旁白为生成声音，没有模仿特定真人。拟音、环境和混音由项目代码制作，预览 MP3 含同一混音。随片交付的生成素材可在项目方享有且能转授的范围内按上述条款使用和重剪。未声称生成素材具有独占权。请在改编品中保留合成声音说明，不要把工作通话说成现场录音。
- [来源表](SOURCES.md)链接的研究、照片、机构标志和概念设计归各自权利人。它们用作研究参照，未打包作片中素材。引用按原始文献署名。本项目不向第三方转授原文或原图的使用权。
- 已公开的重演脚本、试验矩阵、历史批评、失败记录及带散列的对照结果，可用于验证。个人设备标识不用于署名。

## 字体和运行依赖

|内容|版本与作用|许可|
|---|---|---|
|Sol Sans Regular / Bold|从 Noto Sans CJK SC 2.004 裁字并改名，用于中英片头、读数和字幕。[原路径与指纹](film/type/type.json)|[SIL Open Font License 1.1](film/type/OFL.txt)|
|Three.js|0.180.0，三维运行时|[MIT](docs/licenses/three-MIT.txt)|
|earcut|3.0.1，Three.js 内嵌的多边形三角剖分|[ISC](docs/earcut-LICENSE.txt) · [上游](https://github.com/mapbox/earcut/tree/v3.0.1)|
|mp4-muxer|5.2.2，自选机位离线录制封装|[MIT](docs/licenses/mp4-muxer-MIT.txt)|
|esbuild|0.28.2，打包器及对应平台二进制|[MIT](docs/licenses/esbuild-MIT.txt)|
|playwright-core|1.65.0，本机浏览器检查|[Apache 2.0](docs/licenses/playwright-Apache.txt) · [NOTICE](docs/licenses/playwright-NOTICE.txt)|

单文件内包含所用浏览器运行库的许可。Three.js 的 Triangle.closestPointToPoint 采用 Christer Ericson《Real-Time Collision Detection》5.1.5 节的算法，Morgan Kaufmann 出版，© 2005 Elsevier Inc.。完整依赖按 [npm 锁文件](package-lock.json)和 [Python 固定版本](requirements.txt)安装。离线工具包附单独的组件清单、包内许可和版本校验值。外部浏览器、Blender、LibreOffice、Git、FFmpeg 等由使用者的系统提供。不同软件自带的编码与解码能力可能不同。
