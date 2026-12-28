// Only this module describes the scenario. Sol numbers are inclusive.
// Return fresh identities and arrays on every call, including every affected target.
const byType = {
  T: ['居住帐篷', 1],
  H: ['居住舱', 24, 106, 207, 307, 406, 504, 581, 606, 706, 805, 904, 988],
  P: ['混合能源站', 4, 118, 218, 316, 416, 518, 617, 718, 818, 916],
  I: ['水冰矿', 8, 163, 341, 483, 642, 765, 941],
  O: ['制氧站', 13, 171, 279, 440, 653, 846, 955],
  G: ['温室', 40, 132, 236, 332, 392, 432, 526, 625, 728, 788, 832, 924],
  D: ['发射及着陆坪', 59, 535],
  L: ['实验室', 72, 248, 373, 552, 742, 889],
  B: ['熔岩管庇护所', 151, 255, 458, 684, 868],
};

const expansion = (start, target, title, description) => ({
  kind: 'expansion', start, targets: [target], title, description,
});
const supply = (start, target, people, food) => ({
  kind: 'supply', start, targets: [target], people, food,
  title: `${target} · ${people} 人抵达`,
  description: `近火轨道接驳船在 ${target} 降落。${people} 人当天入住，${food} kg 预置干粮一次入库。`,
});
const fault = (start, end, targets, title, description) => ({
  kind: 'fault', start, end, targets, title, description,
});
const storm = (start, peak, end, target, peakDust, title) => ({
  kind: 'storm', start, peak, end, targets: [target], peakDust, title,
  description: `以 ${target} 为观测点，Sol ${peak} 全场遮光强度达 ${peakDust * 100}%。光伏与收成下降，热控耗电增加。`,
});
const calendar = [
  expansion(40, 'G01', '温室接通', '首批作物开始生长。当天开始补水与供电，满 35 个火星日后首次收获。'),
  supply(88, 'D01', 8, 850),
  expansion(151, 'B01', '首个洞内避难站', '假设已勘验的熔岩管接入应急走廊。避难席位不计入常住床位。'),
  supply(177, 'D01', 12, 1450),
  fault(228, 235, ['I02'], '取冰驱动停机', 'I02 隔离，余站继续工作，净补水不足时消耗水仓。Sol 236 恢复。'),
  supply(264, 'D01', 12, 2500),
  storm(348, 355, 365, 'P04', .90, '尘锋遮光'),
  supply(377, 'D01', 12, 2700),
  fault(446, 454, ['O02'], '压缩机离线', 'O02 切出制氧母线，其他制氧站接管。Sol 455 恢复。'),
  supply(466, 'D01', 12, 3850),
  expansion(535, 'D02', '第二发射坪联通', '新发射坪接入，D01 保留。下一批居民将在 D02 降落。'),
  supply(573, 'D02', 12, 4300),
  fault(631, 636, ['P04', 'P05', 'P06'], '三路汇流排隔离', 'P04、P05、P06 停发，独立储电仍可用。Sol 637 恢复。'),
  supply(670, 'D02', 12, 5450),
  supply(780, 'D02', 12, 5600),
  supply(872, 'D02', 16, 6100),
  storm(928, 936, 945, 'P10', .96, '第二次尘暴'),
  supply(967, 'D02', 16, 3000),
];

export function manifest(endSol) {
  const modules = [];
  for (const [type, [name, ...dates]] of Object.entries(byType)) {
    for (let i = 0; i < dates.length && dates[i] <= endSol; i++) {
      modules.push({id: type + String(i + 1).padStart(2, '0'), type, sol: dates[i], name});
    }
  }
  modules.sort((a, b) => a.sol - b.sol);
  const events = calendar.filter(event => event.start <= endSol).map((event, i) => ({
    id: 'E' + String(i + 1).padStart(2, '0'),
    peak: event.start, end: event.start, people: 0, food: 0,
    ...event, targets: event.targets.slice(),
  }));
  return {modules, events};
}
