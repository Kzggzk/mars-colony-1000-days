# 赤昼｜来源与证据边界

核对日期 2026-12-28 UTC。S 组是环境及四环，W 组是地貌与设计参照，A 组是声音、时间和软件。引用外部链接供查原件，图像、录音与品牌不随包再分发。情景参数全部回到 [SPEC.md](SPEC.md)。需核实同一观测时明确同源，不能把两篇报道当成两台仪器。

## 环境与生命保障的证据表

查阅于 2026-12-28 UTC。表中 d 代表 24 小时，sol 代表火星平均太阳日。气候基准、飞行实测、地面试验与工程推算分列。资料支持条件和数量级，定时事件及设施的逐日读数由情景模型生成。原始链接供核查，离线复算无需网络，也未打包网页、照片或录音。

### 火星时钟、空气与光

| 编号与出处 | 原文位置与口径 | 用途与边界 |
|---|---|---|
| S01 · [Allison & McEwen，NASA NTRS 20000097895](https://ntrs.nasa.gov/api/citations/20000097895/downloads/20000097895.pdf#page=26)，预印本登记 1999-01-01 | 表 4，平均太阳日 24 h 39 min 35.244 s ≈ 1.027491251 d，回归年 668.5921 sol，恒星年 668.5992 sol。 | 日账按太阳日。季节用回归年。动力学中恒星自转周期约 24 h 37 min，若把它当作 sol，1,000 日会累计约 37 小时误差。 |
| S02 · [ESA，Mars Express 长云观测](https://www.esa.int/media/return-of-the-extremely-elongated-cloud-on-mars)，2020-07-29 | 日期说明后的 sol 定义，24 h 39 min 35 s，约 687 地球日一年。 | 独立机构给出的取整时长与 S01 相符。S04 的 24 h 37 min 接近恒星日，只用作自转背景。 |
| S03 · [NASA GSFC，Mars Fact Sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html)，可读表内未标首发日期 | Bulk parameters、Orbital parameters、Martian Atmosphere。平均重力 3.73 m/s²，赤道加速度 3.69 m/s²，轨道偏心率 0.0935，倾角 25.19°，太阳辐照度 586.2 W/m²，地火会合周期 779.94 d。平均半径处压力 6.36 mb，季节变化 4.0–8.7 mb，CO₂ 体积分数 95.1%，大气均温约 214 K（−59 °C）。 | 1 mb = 100 Pa。按 779.94 / 1.027491251 得约 759.07 sol。不同地点的压力、风、地表温度随地形和季节变化。重力的均值与赤道值对应不同定义。 |
| S04 · [ESA，Facts about Mars](https://www.esa.int/Science_Exploration/Space_Science/Mars_Express/Facts_about_Mars)，2003-04-15 | Quick-look facts。地表气压 6.35 mbar = 635 Pa，CO₂ 95.32%，均温 −55 °C，冬季极区 −133 °C，夏季高端 +27 °C。 | 635 和 636 Pa 相差约 0.16%。CO₂ 的差约 0.22 个百分点，概述可写约 95%。均温保留两种资料口径，不捏造场址气象站。 |
| S05 · [NASA/JPL，Mars 2020 Landing Press Kit](https://science.nasa.gov/wp-content/uploads/2024/03/45585_mars_2020_landing_press_kit.pdf#page=15)，2021 年 2 月着陆任务版 | Quick Facts 列出地表均温约 −53 °C，极夜与近日点赤道正午 −128 至 +27 °C。Mission Overview 中 Launch 段提到约每 26 个月有一次较短转移航程的发射机会。 | 特定时刻地表温度与大气均温分开。频繁到货只能解释为预置货物的分批投送或近火接驳。跨行星运输能力需单独论证。 |
| S06 · [NASA TM 100470，Environment of Mars, 1988](https://ntrs.nasa.gov/api/citations/19890004816/downloads/19890004816.pdf#page=38)，1988-10-01 | PDF 第 38 页太阳辐照小节。历史基准 590 W/m²，近日点 718，远日点 493，另分直射与漫射。 | 用 S03 较新基准及轨道反平方律，近远端约 713 与 490 W/m²。两套常数相差约 1%。大气顶通量仍须考虑入射角、昼夜、尘埃和电气损失，不能当成地面平均发电功率。 |

### 尘暴、辐射与供电风险

| 编号与出处 | 原文位置与口径 | 用途与边界 |
|---|---|---|
| S07 · [NASA Ames，The B Regional Dust Storm](https://ntrs.nasa.gov/citations/20230015679)，2023-10-30 | 摘要。TES/MCS 合计约 12 个火星年的观测，南半球 A/B/C 区域尘暴常见于近日点季，太阳黄经 Ls = 180°–360°。 | Ls 表示从北半球春分起的轨道季节角。季节风险给出时间范围，无法预言某地某日必有风暴。 |
| S08 · [ESA，Mars dust storm](https://www.esa.int/media/mars-dust-storm)，2018-07-19 | 影像说明第 1–5 段。4 月局地卷尘，另一次 5 月末起的风暴数周内扩展至全球。南半球夏季光照和温差有利于扬尘。 | 视觉参考为远景消隐、低反差、散射和光伏失能。低压下不套用地球飓风的破坏表现。 |
| S09 · [NASA/JPL，InSight 2022-10-08 电量](https://science.nasa.gov/blogs/insight/2022/10/10/nasa-insights-power-level-as-of-oct-8-2022/)，2022-10-10；[10-22 更新](https://science.nasa.gov/blogs/insight/2022/10/25/nasa-insights-power-level-as-of-oct-22-2022/)，2022-10-25 | 首段飞行记录。区域尘暴使发电量从 430 降到 275 Wh/sol，10 月 8 日为 300 Wh/sol，22 日为 280 Wh/sol，地震仪经历停机与恢复。 | 275 / 430 ≈ 64%。这是单个着陆器的日能量比。基地阵列面积、故障、风暴曲线与应急调度为情景设定。 |
| S10 · [Hassler 等，Science 343, 1244797](https://doi.org/10.1126/science.1244797)，2014-01-24 刊期；[DLR 辐射输运比较，表 2](https://elib.dlr.de/103350/1/ME-SBA-2016-Matthiae-Berger_swsc150074.pdf#page=5)，2016 | 原文表 1–3。盖尔坑 RAD 于 2012-08-07 至 2013-06-01 的银河宇宙线当量剂量率 0.64 ± 0.12 mSv/d，约 0.658 mSv/sol。表 3 的覆盖层结果来自输运模型。 | DLR 复用了同一台仪器的数据。覆盖层面密度、几何和次级粒子会改变剂量，不能用单一固定折扣宣称避难所安全。 |
| S11 · [NASA，Curiosity 早期结果](https://www.nasa.gov/news-release/nasa-rover-results-include-first-age-measurement-on-mars-and-help-for-human-exploration/)，2013-12-09 | 地表辐射一段以 0.67 mSv/d 概括宇宙线与太阳粒子环境。 | 新闻汇总与 S10 同源，不能相加，也不能当作独立现场复测。S10 表 2 将太阳事件剂量单列为每次事件的量，不能按日重复收取。 |
| S12 · [NASA，Fission Surface Power](https://www.nasa.gov/exploration-systems-development-mission-directorate/fission-surface-power/)，页脚更新 2025-09-08 | Kilopower 之后的设计目标为至少 40 kW，计划先在月面验证。 | 40 kWe 连续 1 sol 理论输出约 986.39 kWh。火星部署、可用率、储电和散热均属推演。日能量守恒仍不能证明峰值功率或夜间安全。 |

### 水冰、制氧与种植

| 编号与出处 | 原文位置与口径 | 用途与边界 |
|---|---|---|
| S13 · [NASA/JPL，SWIM 浅冰图](https://www.nasa.gov/solar-system/nasa-is-locating-ice-on-mars-with-this-new-map/)，2023-10-26；[ESA，MARSIS 赤道冰候选体](https://www.esa.int/media/possible-water-ice-at-mars-s-equator)，2024-01-18 | SWIM 图注与 HiRISE 撞击坑段描述上部约 1 m 的可能浅冰。ESA 剖面说明另一地貌单元在干沉积物下有疑似富冰层。 | 遥感是找矿线索。两种位置、埋深和置信度不能混用，无法证明同址兼具可采冰、稳定熔岩管及适宜着陆面。 |
| S14 · [NASA JSC，Mars Rodwell Experiment Final Report](https://ntrs.nasa.gov/citations/20205011353)，2020-10-01 | 摘要。Rodriguez 井以换热器、潜泵和回流形成冰内水腔，在地面设施模拟部分火星环境。 | 井的流量、除杂、处理损失、热功和可持续产能属于设计假设。深层块冰井与直接挖取浅层含冰土需要不同工艺。 |
| S15 · [MIT，MOXIE 阶段实测](https://news.mit.edu/2022/moxie-oxygen-mars-0831)，2022-08-31；[NASA，MOXIE 终期数据](https://science.nasa.gov/resource/the-sound-of-moxie-at-work-on-mars/)，2023-09-06 | MIT 第 2 段及过程说明涉及截至 2021 年的 7 次运行，目标 6 g/h。NASA 总结为累计 122 g，峰值 12 g/h，纯度至少 98%。过滤、压缩、固体氧化物电解后分离 O₂，并产生 CO 副产物。 | 同一实验的两个阶段。峰值假想连续运行也仅约 0.296 kg/sol，低于 1 人的基准耗氧。若全由 CO₂ 分解，理想反应 2 CO₂ → 2 CO + O₂，每 1 kg O₂ 需约 2.75 kg 净 CO₂，排出约 1.75 kg CO。 |
| S16 · [NASA，Current NASA Plans for Mars ISRU](https://ntrs.nasa.gov/api/citations/20180002086/downloads/20180002086.pdf#page=62)，2018-02-20；[Rapp & Hinterman](https://spj.science.org/doi/10.34133/space.0041)，2023-06-09；[Rapp，Space Sci. Technol. 表 3](https://spj.science.org/doi/full/10.34133/space.0188)，2024-08-02 | NASA 第 62 页给出推进剂制氧需求 2.2–3.5 kg/h。论文以 3 kg/h 为模型工况，表 3 平均 22.2 kW，含压缩、电解、预热与液化。 | 22.2 / 3 ≈ 7.4 kWh/kg 是大规模设计估算。实际采用的单耗和安全余量见 SPEC。液氧工厂与居住舱供气有不同储运及净化要求。 |
| S17 · [NASA KSC，Wheeler](https://ntrs.nasa.gov/api/citations/20200002230/downloads/20200002230.pdf#page=2)，2020-03-01；[NASA JSC，Human Space Exploration](https://ntrs.nasa.gov/api/citations/20210010980/downloads/ICCL%20Webinar%202.pdf#page=20)，2021-03-05 | KSC 第 2 页引用 SPP 30262，每人每天氧 0.83 kg、干食 0.62 kg、饮食用水 3.56 kg，另有约 26 kg 卫生及洗涤。JSC 第 20 页列氧 0.84 kg、干食 0.62 kg，食物水、备餐水、饮水 1.15 + 0.79 + 1.62 = 3.56 kg。 | 按 S01 换算，每人每 sol 氧约 0.85282 或 0.86309 kg、干食约 0.63704 kg、饮食水约 3.65787 kg。对干食额外配给水，避免把食物内水重复计入。卫生用水及农业用水应区分总周转和净补水。 |
| S18 · [NASA，ISS 水回收演示](https://www.nasa.gov/missions/station/iss-research/nasa-achieves-water-recovery-milestone-on-international-space-station/)，2023-06-20 | Brine Processor Assembly 段。增加浓盐水处理前总回收率约 93%–94%，加装后演示达到 98%。 | 98% 限于收集和处理边界。农业蒸散、泄漏、不可收集废水、开机损失及净补给需另行说明。逐日账中回收水与采冰产水分列。 |
| S19 · [NASA KSC，Contributions to Vertical Farming](https://ntrs.nasa.gov/citations/20205008832)，2020-10-01 | 摘要。光合有效辐射 30–40 mol/(m²·d) 条件下，作物冠层约 20–25 m² 可为 1 人供氧，约 50 m² 可满足 1 人的膳食热量。 | 若用 S17 干食等热值粗估，100 m² 有效冠层约 1.27 kg/sol 干食等价。实际取决于作物、照明、收获指数和周期。不能把热量折算当作新鲜蔬菜重量、完整营养或经证实的火星产量。 |

### 如何复算

将每人地球日消耗乘以 1.027491251 和当日实际人口再结算。拿发电功率乘以工况小时数得到 kWh，光伏日能量还要乘面积和净效率。若回收率由 93% 降至 90%，仅每人 3.65787 kg/sol 的饮食用水一项，120 人每日额外补水约 13.17 kg。这是边界敏感性示例，实际模拟采用的参数、其他用水项、入库顺序、压力测试与库存受限情况以 SPEC 和逐日账为准。

## A · 取景、动力学与计算工具

- A01｜[NASA GISS Mars24 技术说明](https://www.giss.nasa.gov/tools/mars24/help/notes.html) 的 Mars Solar Time 与 [JPL InSight 环境简表](https://www.jpl.nasa.gov/news/press_kits/insight/launch/facts/mars-at-a-glance/) 的 Orbit 和 Environment，2018 年发射资料。核对平均太阳日、人眼日光、地表气压以及大气成分。NASA 表内的约数和 ESA S04 的 24 h 37 min 不混作同一个量。程序采用 S01 的太阳日。
- A02｜[NASA/JPL 2022-04-01 火星声音分析](https://www.jpl.nasa.gov/news/what-sounds-captured-by-nasas-perseverance-rover-reveal-about-mars/) 的声速分段与 [Maurice 等，Nature 605, 653–658](https://doi.org/10.1038/s41586-022-04679-0)，2022。Perseverance 同批测量，低频约 240 m/s、高频约 250 m/s，远处高频衰减明显。声场重建按听点和距离控制，以结构拾音与无线电作为创作层。不能把声道混响当作该地实录。
- A03｜[NASA 火星任务机会](https://nssdc.gsfc.nasa.gov/planetary/mars/marslaun.html) 首段及 S03、S05，约 26 个月为跨行星窗口。定期着陆不代表有 10 次地火直飞。
- A04｜开源工具采购核查，访问日 2026-12-28。[Three.js r180](https://github.com/mrdoob/three.js/tree/r180) 的 [MIT 许可](https://github.com/mrdoob/three.js/blob/r180/LICENSE)，场景与摄影共用同一渲染器。[esbuild](https://github.com/evanw/esbuild) 0.28.2，MIT，离线打包。[Playwright](https://github.com/microsoft/playwright) core 1.65.0，Apache-2.0，隔离运行时截图和逐帧采集。依赖精确值以锁文件和包内 LICENSE 为准。版本依据 npm 元数据和本地可装包。
- A05｜比较 [Mars Simulation Project](https://github.com/mars-sim/mars-sim) 及 [NASA Trick](https://github.com/nasa/Trick) 的 README 和许可。前者 GPL-3.0、Java 多主体，后者 NOSA 1.3。为逐日审计及单文件内复算，选用本项目原创的离散时间引擎，不引入其代码、资产或背书。另评估 [Blender](https://github.com/blender/blender) 5.2.1，GPL，第二套独立几何和时钟会增加漂移风险。
- A06｜调用本机 [FFmpeg 7.1](https://github.com/FFmpeg/FFmpeg/tree/n7.1) 编码与解码检查。参见 [LICENSE](https://github.com/FFmpeg/FFmpeg/blob/n7.1/LICENSE.md) 及 [滤镜手册](https://ffmpeg.org/ffmpeg-filters.html) 中 ebur128、astats、blackdetect、signalstats 等。二进制不入包。

## W · 选址、地貌、光照与工程形态

核查日为 2026-12-28。W01–W13 是视觉与选址证据，W14–W16 是渲染方案调研。下表中的日期为来源发布日或标出的更新日。探测任务的 sol 是各自的任务日，与模拟时钟独立。除另注外，图号链接指向附有仪器、日期与图注的原始发布页。只提供出处与设计依据，不把参考图片、机构徽标或第三方造型资产打入项目。

### 站址的证据边界

| 编号与原件 | 原文位置与口径 | 用于本项目的判断 |
| --- | --- | --- |
| W01 · [Morgan 等，Nature Astronomy，USGS 论文记录](https://www.usgs.gov/publications/availability-subsurface-water-ice-resources-northern-mid-latitudes-mars) · [DOI](https://doi.org/10.1038/s41550-020-01290-z) · 2021-02-08 | 摘要末段。阿卡迪亚平原及 Deuteronilus Mensae 的冰川网络同时满足多类地下冰遥感判据。 | 用北半球中纬度平原作为选址原型。具体地层、产量、能耗和通达性还需要钻探。 |
| W02 · [NASA/JPL PIA26046 · SWIM](https://www.jpl.nasa.gov/images/pia26046-distribution-of-buried-ice-on-mars/) · 2023-10-26 | 图注第 1–3 段。3 个轨道任务共同估计表层约 1 m 内的可能含冰区。图上撞击坑是另一种验证手段。图注的 3 ft 和 1 m 为约数，3 ft 严格换算为 0.9144 m。 | W01、W02 同属 SWIM 研究链。不能把两者当成两次独立钻井，更不能给某个点位赋 1 m 的确定冰深。 |
| W03 · [NASA/JPL PIA26321 · 阿卡迪亚撞击坑](https://www.jpl.nasa.gov/images/pia26321-mars-mysteries-unveiling-the-icy-craters/) · 2024-03-26 | HiRISE 图注第 1–4 段。直径约 13 m 的坑内和溅射物中露冰，暗区从中心延伸接近 850 m。图像投影约 25 cm/px。 | 这是与遥感合成图不同的直接露冰证据。可见暗斑和零星亮点，冰暴露后会升华。施工区保持土色，避免画成大面积常年裸冰。 |
| W04 · [ESA Mars Express · Pavonis Mons 熔岩管](https://www.esa.int/articles/about-us/directorates/science/mars-express/lava-tubes-on-pavonis-mons) · 2006-05-23 | HRSC 第 902 轨，约 0.6°S、246.4°E、14.3 m/px。透视图前后两段将长洼地、坑链解释为可能的熔岩管坍塌痕迹。一条线性地貌超过 59 km，宽度从约 1.9 km 变到不足 280 m。 | 借鉴暗色开口、局部塌缘和延伸走向。可见地表槽宽无法等同于可用地下净宽。这个地点与阿卡迪亚不在一起。 |
| W05 · [Cushing，USGS · Candidate cave entrances on Mars](https://www.usgs.gov/publications/candidate-cave-entrances-mars) · 2012-10-06 | 摘要第 1–2 段，DOI 10.4311/2010EX0167R。候选入口可联系熔岩流、火山构造裂缝或坑穴，地下贯通长度尚难由轨道资料确定。 | 同一虚构站址中的含冰层与可通行熔岩管、洞室净空、加固、气密内舱、辐射防护和启用日均属故事及工程假设。不得将其当成实地安全评估。 |

### 视觉对照卡

| 编号与原件 | 原文位置与观察 | 核验场景时关注的可见后果 |
| --- | --- | --- |
| W06 · [NASA/JPL PIA16800 · 同景 3 种色彩](https://www.jpl.nasa.gov/images/pia16800-raw-natural-and-white-balanced-views-of-martian-terrain/) · 2013-03-18 | 第 1–3 段。好奇号 sol 19。左图原始信号，中图校正的近似自然色，右图模拟地球式照明白平衡。 | 日景对照中图。暗褐碎石、低饱和赭黄土，地平线层次比近石柔和。色板、曝光和地形本身都是创作参数。 |
| W07 · [NASA/JPL PIA11242 · 沙纹尺度](https://www.jpl.nasa.gov/images/pia11242-textures-where-curiosity-rover-studied-a-martian-dune/) · 2017-05-04 | 图注第 1–4 段。好奇号 sol 1647，Bagnold 沙丘。较大纹脊间距数米，次级纹脊间距约为前者的 1/10，局部有基岩和碎砾。 | 仅在沙积区叠加多尺度脊纹，碎砾成簇。整平的建筑基底、通道和沙丘应有不同粗糙度。该图取自盖尔坑，无法证明假设矿区也有相同纹理。 |
| W08 · [NASA/JPL PIA22520 · 尘暴远景](https://www.jpl.nasa.gov/images/pia22520-curiositys-view-of-the-june-2018-dust-storm/) · 2018-06-13 | 图注首段。好奇号 sol 2074 与 2077 拍摄同一坑缘，3 个 sol 内远景对比度显著降低。 | 暴风期间以远处地形先消隐、近处仍可辨认表现能见度变化。 |
| W09 · [NASA/JPL PIA22330 · 尘暴近景](https://www.jpl.nasa.gov/images/pia22330-duluth-after-dust-storm/) · 2018-06-20 | Duluth 对照图及其下 4 段。sol 2058 与 2084 的曝光从 7.3 ms 变到 66 ms，约 9.04 倍。后图红光更强，阴影较浅。 | 雾量、主光与漫射占比同步改变。相机曝光包含拍摄条件差异，9.04 不能直接当作光伏发电或辐照衰减倍数。W08 与 W09 是同场尘暴的两类观察。 |
| W10 · [NASA/JPL PIA19400 · 盖尔坑落日](https://www.jpl.nasa.gov/images/pia19400-sunset-in-mars-gale-crater/) · 2015-05-08 | 第 1–3 段。好奇号 sol 956，Mastcam 左眼，蓝色集中在太阳方向，低太阳高度下效果更明显。 | 低角度逆光可以在近太阳方向加入局部冷晕，天空余部保留暖灰。 |
| W11 · [NASA/JPL PIA24935 · 毅力号落日](https://www.jpl.nasa.gov/images/pia24935-mastcam-zs-first-martian-sunset/) · 2021-11-17 | 第 1–2 段。毅力号 sol 257，Mastcam-Z 所见的低尘落日色彩更弱。 | 两辆探测车得到的不同蓝晕强度说明必须保留条件差异。避免把强蓝色铺满全天空。 |

### 栖居概念与工具

| 编号与原件 | 原文位置与口径 | 从参考到实现的边界 |
| --- | --- | --- |
| W12 · [NASA Langley · Mars Ice Home](https://www.nasa.gov/centers-and-facilities/langley/nasalangley100-sojourning-to-mars/) · 2017-06-30 · [概念图与署名](https://www.planetary.org/space-images/mars-ice-home-concept) | Mars Ice Home 段及图注。NASA / Clouds AO / SEArch 的环形充气构想，外有水冰壳，讨论了机器人预部署、遮蔽与透光。 | 参考鼓胀围护层、外骨架分段、气闸和工作区比例。舱体为原创建模，冰壳和燃料转换均不可直接计入水账或防护收益。 |
| W13 · [NASA CHAPEA · Habitat](https://www.nasa.gov/humans-in-space/chapea/habitat/) · 更新 2025-05-27 | “3D printed Mars surface habitat analog”“Habitat Print Stats”及功能清单。地球上的 4 人模拟舱，占地 1,700 ft²，按 0.09290304 m²/ft² 换算约 157.94 m²，起居与工作分区。 | 参考生活、试验、作物、医疗及出舱分区。地球设施的面积与驻留实验不能推出火星承压能力、单位容积或 120 人承载能力。 |
| W14 · [Three.js r180](https://github.com/mrdoob/three.js/releases/tag/r180) · [package.json](https://github.com/mrdoob/three.js/blob/r180/package.json) · [LICENSE](https://github.com/mrdoob/three.js/blob/r180/LICENSE) | 版本文件 version 为 0.180.0，许可为 MIT，保留原版权与许可文本。此处为选型核查，最终安装与版本以工程锁文件为准。 | 通过本地打包在同一场景中支持离线交互、任意帧及机位重放。制作机器或浏览器的实际吞吐量须另测。 |
| W15 · [r180 WebGLRenderer](https://github.com/mrdoob/three.js/blob/r180/src/renderers/WebGLRenderer.js#L58) · [InstancedMesh](https://github.com/mrdoob/three.js/blob/r180/src/objects/InstancedMesh.js#L15-L23) · [MeshStandardMaterial](https://github.com/mrdoob/three.js/blob/r180/src/materials/MeshStandardMaterial.js#L7-L12) | 类说明。渲染器使用 WebGL 2，重复几何体可共享实例，标准材质使用金属度和粗糙度。 | 外围碎石、肋骨和板片适合实例化。模块与人口的稳定标识需独立于 draw call、LOD 和镜头。 |
| W16 · [NASA Images and Media](https://www.nasa.gov/nasa-brand-center/images-and-media/) · 访问 2026-12-28 | NASA 内容使用说明及第三方权利、标识限制。 | 项目只引用对照材料的链接与事实。所有参考图保持在原发布方，机构未为本模拟背书。 |

### 离线导出 · 核对 2026-12-28 UTC

- A20 · [W3C WebCodecs](https://www.w3.org/TR/webcodecs/)，VideoEncoder、AudioEncoder、VideoFrame 与 AudioData 的构造、时间戳、刷新与释放。浏览器可用性用 isConfigSupported 与实际导出分开验证。
- A21 · [mp4-muxer 源码和许可](https://github.com/Vanilagy/mp4-muxer)，npm 5.2.2 的 LICENSE、build/mp4-muxer.d.ts 及容器时间轴代码核对。库已被维护者列为弃用，固定小版本及 SHA-512 完整性。只用于离线封装自产片段，终版母版和批量编码由 FFmpeg 完成。
- A22 · [Apple 的 AAC 同步说明](https://developer.apple.com/documentation/quicktime-file-format/the_timing_and_synchronization_problem)，前滚与同步小节。具体延迟以本机导出样本的相关峰为准，不能从文档直接推断每台机器必有 2,112 个样本。

## 扩展复核 · 遮光、积尘和生产

[D1–D7 的逐项链接、时间、图号、单位和适用边界](docs/DUST.md)补足了 S06–S09 与 W08、W09。涉及好奇号、勇气号、机遇号、洞察号的实测及 2 组地球温室研究。环境尘埃的光学厚度、积尘损失、面板电量和温室收获须分别测量。风暴系数用于压力情景，不能用温室论文倒算火星收成。

## 字体

[Noto Sans CJK SC 2.004](https://github.com/notofonts/noto-cjk/tree/Sans2.004/Sans/OTF/SimplifiedChinese) 的 Regular 与 Bold。2026-12-28 UTC 核对字库内版权、版本及 SIL OFL 1.1。[源文件散列和直接链接](film/type/type.json)。以工具选取所需字符，子集另名 Sol Sans 并保留[许可](film/type/OFL.txt)和 Adobe 版权声明。
