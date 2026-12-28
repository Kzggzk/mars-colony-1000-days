# 坐标、时间和接口

目录从仓库根算。ES modules，浏览器端不访网。工程作者只写各自的工种目录，质检只读生成品。所有人使用同一 state，场景作者给出布局表，镜头与查询从该表读取坐标，不自行复制。

## engine / data

引擎独占 engine/ 与 data/。engine/index.js 无 DOM 与 Node 专有依赖，同步纯 JS，导出 simulate(endSol=1000,recovery=.93) → {days,modules,events,crew,seed,recovery}。生成只限阶段已准许的 endSol，不跑未来。engine/export.js 接收 endSol 单个整数，打印摘要并写 data/state.json、data/ledger.csv、data/crew.csv、data/modules.csv、data/events.csv。比较实验证明之外，主 UI 以序列化 state 为准。
 
- days 按日，索引 sol−1。每项 {sol,population,beds,moduleCount,active:[已投运ID含停机],offline:[停机ID],eventIds:[ID],ls,temp,dust,solar,basePower,mature,oxygenCapacity,waterCapacity,ledger:{oxygen,water,food,energy}}。容量 oxygenCapacity、水 waterCapacity 是在线日产能上限。每个 ledger 条目显式含 SPEC 的 10 个字段及 cap（不限则 null）。温室、产量、入库皆按日末。 
- modules 为截点前投运的 {id,type,sol,name}，type 为单字母，name 中文类型名。crew 是 {id,sol,home,event}，home 为有床位的永久住房 ID。events 是 {id,kind,start,peak,end,targets:[ID],title,description,people,food}，kind 从 expansion、supply、fault、storm 选择。输入参数与输出不共享可变引用。模拟不能依赖场景。
 
## scene

scene/index.js 使用 three，导出 createWorld(THREE) 及 layout，layout[id] = {x,z,y?,yaw?,radius}。createWorld(THREE) 返回 {scene,update,objects,anchors,dispose}。scene 是 THREE.Scene。objects 为 Map<id,THREE.Object3D>，子树可沿 parent.userData.moduleId 命中。anchors[id] = {center:[x,y,z], macro:[x,y,z], eye:[x,y,z], ...} 均为绝对米制坐标，macro 指有动作的细节视点目标，eye 指第一视角相机位置。额外锚点按需补文档。update(day,seconds,options={}) 接收当日日账、绝对剪辑秒（含小数）及 {selected,section,quality,phase}。section 为布尔，quality 为 film 或 live，phase 为当日 0…1。更新独立于历史和真实时间。故障、恢复、落货与建设反馈可见。牵涉镜头遮挡和物理尺寸的改动需通知导演。导演创建 WebGLRenderer、摄影机、音轨及 UI。
