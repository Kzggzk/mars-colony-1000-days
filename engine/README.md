# 日账引擎和复算入口

需要 Node.js 22+。纯计算与导出均只使用 JS 和 Node 内建库。可离线运行。工程根目录的 `SPEC.md` 是规则原件，`engine/calendar.js` 是投产日、到货和故障的唯一实现，`engine/index.js` 逐日结算。随机种子 240919 是世界标识，账本没有随机抽样，调整视点和跳读不会改变生产或反复加货。

## 从现有快照复算

在工程根目录执行下列命令。测试自动读取已导出的最后一天。只复算当前范围，不额外推进。

```sh
node --test tests/engine.test.mjs
node --input-type=module <<'JS'
import {readFileSync} from 'node:fs';
import {simulate} from './engine/index.js';
const baseline = JSON.parse(readFileSync('data/state.json','utf8'));
for (const r of [.93, .9, .85]) {
  const result = simulate(baseline.days.length, r);
  const first = result.days.find(d => !d.feasible);
  const last = result.days.at(-1);
  console.log({r, through:last.sol, waterKg:last.ledger.water.close,
    firstDeficitSol:first?.sol ?? null, deficitKg:last.cumulativeShortfall.water});
}
JS
```

导出命令为 `node engine/export.js N`，将 N 替换成已批准的末日整数。首次从 1 起算，之后重算并逐项比对每一天、每位成员和每个模块与事件，拒绝截短、改写已接受的历史或给旧日补加新对象。只有前缀相同才更新变动文件。脚本先写临时文件并回读，再逐个重命名，最后更新 JSON。合并和回放前还需整体验证。

若中断，重新运行同一个导出命令。已有 JSON 正确但某张 CSV 损坏时，只会改写损坏的表。若 JSON 缺损或校验失败，保留原文件，在独立空目录放入同一提交的 `package.json`、`engine/` 与 `tests/engine.test.mjs`，按已验证末日重建，先与可信清单比对，再切换读取位置。另做剧本实验也应在新目录导出，保留原前缀。

## 字段和证据边界

- `data/state.json` 为浏览器基线。首日即入账，按 `days[sol-1]` 查询。当天交付计入当日消耗之前。仓库不限量时，`cap` 为 null。电量以 kWh 计，其余三环以 kg 计。日表保留双精度值，界面负责显示精度。极小的溢出量可能由浮点加减产生，校验按 SPEC 的绝对误差上限执行。
- `data/ledger.csv` 一日一行，`oxygen_`、`water_`、`food_`、`energy_` 各 11 列。按 `open + delivered + produced + recycled − used − loss − spill` 对照 `close`，后一天 `open` 须与前一天 `close` 完全一致。缺供等于 `demand − used`。CSV 为 UTF-8、CRLF，多个 ID 以竖线分隔，空数组和 null 留空。
- `data/crew.csv` 的 `INITIAL` 表示首批 4 人。其余人员通过事件 ID 追到 `data/events.csv`。永久住处和事件目标关联 `data/modules.csv`。基地常住人数不等于镜头中可见的人数。
- `active` 含已投运但临时离线的模块，`offline` 是其中的停机子集。在线集合等于前者减后者。每日 `commissioned` 列出新增设施，`arrivals` 列出抵达人员。非尘暴事件的 `peak` 与 `start` 一致，持续故障在 `end + 1` 复机。尘暴的 `targets` 标明观测点，影响全场。
- `oxygenCapacity`、`waterCapacity` 是当天可运行设备的最大产量，`ledger.*.cap` 是已装仓储容量。空余产能不自动入库。毛循环居民水与温室净补水分别保存在 `waterResidentUsed`、`waterGreenhouseUsed`。居民回收率只作用于实际获供的那部分。
- `margins.beds` 为常住余床。氧、水的 `margins` 为在线产能减需求，水扣去满供时的居民回收量。食物和电分别为自产与发电减需求，忽略到货和储备。负裕量可由库存吸收，不自动等于缺供。能耗拆在 `powerLoads`，按居民、设施待机、温室、制氧和取冰拆开，单位 kWh/sol。
- 单参数实验仅改变回收率 r，闭区间 0…1。`cumulativeShortfall` 按资源累计所有已发生的缺供，`feasible` 一旦失供，此后一直为 false。实验仍沿用原投产计划、居民名单和理论生产任务，以追踪缺口。若出现缺电，此后显示的工艺任务只代表计划量，不能解读为实际可行的供给。基准一旦欠供即停止并报告出错日。
- 模拟的结算精度是 1 sol。各舱瞬态峰值、夜间供能、气密性、备用生命支持装置和真实飞行能力没有经过该日账认证。

## 导出验证契约

`tests/engine.test.mjs` 逐日核算四环、身份、投运、成熟、故障窗口、时钟、储量、能耗和到货，交叉检查不同长度前缀及单因子实验。它也复核 JSON 与 CSV 逐字节投影。修改检查脚本不会修复账目，出现误差时应查找日账或来源变动，并保留独立验收记录。

## 恰好用尽库存时的供给判定

只看浮点减法，水仓清空时可能把最后几个浮点位的误差认成居民欠供。每次运行都由 [water-boundary.js](water-boundary.js) 并行核算水量符号。若居民回收率为 p/q，以 1/(2q) kg 为整数单位，按已装仓容和在线采水上限调度，先供温室，再扣居民净补水。整数账分别判断库存是否已空、是否有未满足的需求。

为兼容直接输入的分数，先用连分数寻找能**精确回读为同一个 JS 数值**的有理数。分母上界按规格内 1000 日、最多 128 人及每人每天 20 kg 的累计需求换算成半千克单位。没有这种分数时使用输入的往返十进制表示。相邻的两个可表示数不会被归并到同一个回收率。

日账仍用 IEEE 754 双精度计算和保存。只有当库存符号或欠供判定和整数账不一致时，才从同一笔整数收支重新投影实产、实供、回收、期末和欠供。规格误差上限只用于核对投影后的收支守恒。回归测试在每个已到达的正门槛上检查恰好满供，并检查其上下相邻的双精度值，确保微小的真实缺口仍然可见。
