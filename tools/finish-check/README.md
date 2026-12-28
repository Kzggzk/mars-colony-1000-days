# P01 表面工艺与复核

生产实现位于工程的 `scene/finish.js` 和 `scene/index.js`。影片、演示器、自选机位、单独抓帧共用同一个入口，默认使用 B。

```js
const world = createWorld(THREE, state)               // 默认 B
const original = createWorld(THREE, state, {finish:'A'})
world.setFinish('A')                                 // 直接恢复原材质引用
world.setFinish('B')
console.log(world.finish, world.finishReport())
```

改动只作用于 252 个固定表面批次。大面积陶瓷、金属和发射坪按原顶点颜色与三角形面积分类，新增 1 字节顶点权重。舱壁接缝使用真实筒半径、约束环和窗缘坐标，尘斑与细磨纹按世界和零件坐标锁定，线宽与凹凸响应随像素覆盖调整。地表按在役基座轮廓计算间接照度衰减，并叠加固定坐标的风积纹。颜色、金属粗糙度与法线留在三维材质中。原有磨耗、风尘体积、舱窗和镜面仍沿用其原渲染路径。无新贴图下载、位移顶点、碰撞面、额外文字、字牌替换或后期覆盖。C 是工作区保留的高强度对照，不进生产入口。

## 如何复测

运行 `sh tools/finish-check/release.sh`。使用项目锁定的 Node 依赖和本机 Chromium，可设置环境变量 `CHROME` 指定浏览器路径。完整 PNG 哈希受图形后端、驱动与 PNG 编码器影响。参考设备用 macOS、Chrome、ANGLE Metal。其他机器应保留差异再检查原始 RGB、深度、身份与几何，不能以驱动不同为由改自己的标准。

历史表面研究固定在 ad49997。需同时复核两版时，在已装好 node_modules 的仓库根目录运行以下命令。

```sh
mkdir -p .cache
hist=$(mktemp -d .cache/coat-base.XXXXXXXX)
git archive ad49997 | tar xf - -C "$hist"
ln -s "$PWD/node_modules" "$hist/node_modules"
sh tools/finish-check/release.sh "$hist"
```

[最初的表面研究](../../evidence/release/surface/accept.json)及原 `references.json` 保留。画面后来改过电柜构图、转子快门、偏轴和温室接线。[直接拿发行版同旧图样比较](../../evidence/release/surface/delta-to-P01.json)能检出差异。[历史复验](../../evidence/release/surface/historical-recheck.json)使用原图样和历史提交。[发行版参照](../../evidence/release/surface/P05.json)由 `witness.mjs` 独立建场，以 2 倍采样记录切换材质的对照，以 4 倍采样逐帧与 12 个真实原生底片样本比较。脚本将同一个比较器和已封存的发行版参照复制到新的隔离目录，用全新浏览器复验，不会自动回写参照。第二次取样及[比较器结果](../../evidence/release/surface/P05-recheck.json)均通过。

以下是 P01 原始研究数据，文件在 [evidence/release/surface](../../evidence/release/surface)。计时只反映这一台设备。

- `accept.json` 审核生产默认值、切回原材质、3,544 对静态几何的位置索引颜色法线和 UV、19 帧 38,410 个可见节点矩阵、4,524 个发光节点、128 人及两组航天器。未改变位置属性或索引。新顶点标记不参与深度计算。
- 浏览器量测 11 组电影和 6 组实时机位，复用工程 `tools/identity.mjs` 内的身份着色函数，以 WebGL 的真实深度纹理打包 24 位值。A/B 身份 PNG、深度 PNG、视点元数据、217 次点选的 201 命中和 16 空点、回切原图均吻合。该项针对画布，不包括外层 DOM 字体排版。f2252 的控制表 4K 画面 A/B/C 完全相同。
- 4K 正片截面取 f21、71、72、329、566、2006、2252、2897、3034、3168、3358、3384。A 对应 `print-A-*.png`，B 对应合入前独立冷启动 `cold-B-*.png`。同一访问顺序 24 张和直跳 f3358 的原生 PNG 均逐字节通过。直跳参考为 `instant-B-3358.png`。
- `print-B-*.png` 为先进入 A，再在同一场景临时新装材质的早期试验。f3358 与冷启动 B 在外围交接的 1,841/8,294,400 像素存在差异。先绘制外围地貌的临时诊断复现了绝大部分差异，尚有残差，详见 `studyOrder`，不据此声称完美复现。另一个较小差异见 `directVsSequence`，从空页直跳 f3358 与按样本顺序进入相比，127 个像素有最大 1/255 的通道差。独立样机和生产版均复现，两种访问路径各自重复仍逐字节相同。
- 定量记录见 `comparison.json` 和 `bench.json`。在 Apple M5 Max 的 ANGLE Metal 上，10 镜按场景中位耗时相加，A 为 140.70 ms，B 为 152.40 ms，C 为 153.15 ms。B 增加 8.32%，C 增加 8.85%。三轮交错，每镜每版保留 18 次同步渲染，剔除首次编译和预热，未含 PNG 压缩与视频编码。B 稳态绘制次数与三角数不变。新标记 862,998 字节，含 mip 层的两张数据纹理约 5.34 MiB，另有 7 种编译组合和驱动开销。
- `flow.json` 中对 5 镜各作相对焦平面 ±0.375 像素的微移。先剔除 A 版静态高对比边缘，再测亮度二阶差，B 的 99 分位为 2–4/255。高频闪动不能由一个指标排除。C 在舱壁和双门的高差点比例更高，因此选 B。5 组 A 和 5 组 B 回取 PNG 分别逐字节相同。
- 物理界限是目视重建。接缝、孔蚀、弱风痕为材质响应，不提供实际热分析或微观计量。地表衰减按基座外廓近似，不能替代完整多次散射或逐片结构遮挡。计时结果仅代表本机该场景样本。
