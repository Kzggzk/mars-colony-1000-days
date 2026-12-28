// These tests deliberately never simulate beyond the exported checkpoint.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {simulate} from '../engine/index.js';
import {artifacts, RESOURCES, TERMS} from '../engine/format.js';

const read = name => readFileSync(new URL('../data/' + name, import.meta.url), 'utf8');
const state = JSON.parse(read('state.json'));
const end = state.days.length;
const sol = n => state.days[n - 1];
const closeTo = (actual, expected, msg = '') => assert.ok(
  Number.isFinite(actual) && Number.isFinite(expected) && Math.abs(actual - expected) <= 1e-7,
  msg + ' ' + actual + ' ≠ ' + expected);
const DAY = 88775.244 / 86400;
const HOUR = 88775.244 / 3600;
const locks = [
  [1,4,1], [100,12,8], [200,24,14], [250,24,18], [300,36,20],
  [400,48,26], [500,60,32], [600,72,38], [700,84,44], [750,84,48],
  [800,96,50], [900,112,56], [1000,128,62],
];

test('input bounds and a complete exported day index', () => {
  assert.ok(end >= 1 && end <= 1000);
  assert.equal(state.seed, 240919);
  assert.equal(state.recovery, .93);
  for (const bad of [0, -1, 1.01, NaN, Infinity, true, null, '1', 1001])
    assert.throws(() => simulate(bad), RangeError);
  for (const bad of [-.00001, 1.00001, '0.93', NaN, Infinity, true, null])
    assert.throws(() => simulate(1, bad), RangeError);
  for (let i = 1; i <= end; i++) assert.equal(sol(i).sol, i);
  for (const [i, n, m] of locks) if (i <= end)
    assert.deepEqual([sol(i).population, sol(i).moduleCount], [n, m], 'Sol ' + i);
});

test('JSON and all CSV bytes regenerate from the same checkpoint', () => {
  const run = simulate(end);
  assert.deepEqual(run, state);
  for (const [file, content] of Object.entries(artifacts(run))) {
    assert.equal(read(file), content, file + ' drift');
    if (file.endsWith('.csv')) assert.ok(content.endsWith('\r\n'));
  }
});

test('no future state leaks into prefixes and no run or day aliases another', () => {
  const boundaries = new Set([1, end, Math.max(1, end - 10)]);
  for (const [n] of locks) if (n <= end) boundaries.add(n);
  for (const event of state.events) {
    for (const n of [event.start - 1, event.peak, event.end + 1])
      if (n >= 1 && n <= end) boundaries.add(n);
  }
  for (const n of boundaries) {
    const run = simulate(n);
    for (const field of ['crew', 'modules', 'events', 'days'])
      assert.deepEqual(run[field], state[field].filter(r => (r.sol ?? r.start) <= n), field + ' ' + n);
  }
  const dirty = simulate(end);
  dirty.days[0].active.splice(0);
  dirty.days[0].ledger.water.close = 0;
  dirty.days[0].cumulativeShortfall.food = 22;
  dirty.crew[0].home = 'bogus';
  dirty.modules[0].id = 'bogus';
  if (dirty.events.length) dirty.events[0].targets.push('bogus');
  if (end > 1) assert.deepEqual(dirty.days[1], sol(2));
  assert.deepEqual(simulate(end), state);
});

test('crew identity, unique housing allocation, commissioned and operational sets', () => {
  for (const rows of [state.modules, state.events, state.crew])
    assert.equal(new Set(rows.map(r => r.id)).size, rows.length);
  const occupancy = new Map();
  for (const [i, c] of state.crew.entries()) {
    assert.equal(c.id, 'C' + String(i + 1).padStart(3, '0'));
    assert.ok(sol(c.sol).active.includes(c.home));
    assert.match(c.home, /^[TH]\d{2}$/);
    occupancy.set(c.home, (occupancy.get(c.home) || 0) + 1);
    assert.ok(occupancy.get(c.home) <= (c.home === 'T01' ? 4 : 12));
    if (i < 4) assert.deepEqual([c.sol, c.home, c.event], [1, 'T01', 'INITIAL']);
    else assert.ok(state.events.some(e => e.kind === 'supply' && c.event === e.id && e.start === c.sol));
  }
  for (const d of state.days) {
    const id = x => x.id, arrived = x => x.sol === d.sol;
    const events = state.events.filter(e => e.start <= d.sol && d.sol <= e.end);
    assert.deepEqual(d.active, state.modules.filter(m => m.sol <= d.sol).map(id));
    assert.deepEqual(d.commissioned, state.modules.filter(arrived).map(id));
    assert.equal(d.moduleCount, d.active.length);
    assert.deepEqual(d.arrivals, state.crew.filter(arrived).map(id));
    assert.equal(d.population, state.crew.filter(c => c.sol <= d.sol).length);
    assert.equal(d.beds, 4 + 12 * d.active.filter(x => x.startsWith('H')).length);
    assert.ok(d.beds >= d.population);
    assert.deepEqual(d.eventIds, events.map(id));
    assert.deepEqual(d.offline, events.filter(e => e.kind === 'fault').flatMap(e => e.targets));
    assert.ok(d.offline.every(x => d.active.includes(x)));
  }
});

test('ledger continuity, no fictitious deliveries, no hidden debit, no shortfall', () => {
  const opens = {oxygen: 180, water: 450, food: 650, energy: 1200};
  for (const d of state.days) {
    assert.equal(d.feasible, true);
    const deliveries = state.events.filter(e => e.kind === 'supply' && e.start === d.sol);
    for (const key of RESOURCES) {
      const a = d.ledger[key];
      assert.deepEqual(Object.keys(a).sort(), [...TERMS].sort());
      for (const term of TERMS) {
        if (term === 'cap' && key === 'food') assert.equal(a.cap, null);
        else assert.ok(Number.isFinite(a[term]) && a[term] >= 0, d.sol + ' ' + key + ' ' + term);
      }
      assert.equal(a.open, opens[key], key + ' discontinuity at ' + d.sol);
      assert.equal(a.delivered, key === 'food' ? deliveries.reduce((t,e) => t + e.food, 0) : 0);
      assert.equal(a.shortfall, 0);
      assert.equal(d.cumulativeShortfall[key], 0);
      assert.equal(a.demand, a.used);
      assert.equal(a.loss, 0);
      if (key !== 'water') assert.equal(a.recycled, 0);
      const balance = a.open + a.delivered + a.produced + a.recycled - a.used - a.loss;
      closeTo(a.spill, a.cap === null ? 0 : Math.max(0, balance - a.cap));
      closeTo(a.close + a.spill, balance);
      if (a.cap !== null) assert.ok(a.close <= a.cap + 1e-7);
      opens[key] = a.close;
    }
  }
});

test('independent rate, maturation, weather, storage and energy calculations', () => {
  for (const d of state.days) {
    const N = d.population, M = d.active.length;
    const installed = type => d.active.filter(id => id[0] === type).length;
    const working = type => installed(type) - d.offline.filter(id => id[0] === type).length;
    const G = working('G');
    const mature = state.modules.filter(m => m.type === 'G' && m.sol + 35 <= d.sol).length;
    const {oxygen:o, water:w, food:f, energy:p} = d.ledger;
    let dust = 0;
    for (const [start, peak, endSol, strength] of [[348,355,365,.9], [928,936,945,.96]]) {
      if (d.sol < start || d.sol > endSol) continue;
      dust = strength * (d.sol <= peak ? (d.sol + 1 - start) / (peak + 1 - start)
                                        : (endSol + 1 - d.sol) / (endSol + 1 - peak));
    }
    closeTo(d.dust, dust);
    closeTo(d.ls, (42 + 360 * (d.sol - 1) / 668.5921) % 360);
    closeTo(d.temp, -55 + 17 * Math.sin(Math.PI * d.ls / 180) - 6 * dust);
    assert.equal(o.cap, 260 + 180 * installed('O'));
    assert.equal(w.cap, 800 + 400 * installed('I'));
    assert.equal(p.cap, 1200 + 1200 * installed('P'));
    closeTo(d.oxygenCapacity, working('O') * HOUR);
    closeTo(d.waterCapacity, working('I') * 32);
    closeTo(o.demand, N * DAY * .83);
    closeTo(o.produced, Math.min(d.oxygenCapacity, o.cap - o.open + o.demand));
    closeTo(w.demand, 20 * N + 1.5 * G);
    closeTo(w.recycled, 18.6 * N);
    closeTo(w.produced, Math.min(d.waterCapacity, w.cap - w.open + 1.4 * N + 1.5 * G));
    closeTo(f.demand, N * DAY * .62);
    assert.equal(d.mature, mature);
    closeTo(f.produced, 2 * mature * DAY * .62 * (1 - .45 * dust));
    closeTo(d.solar, 114.4 * working('P') * (1 - dust));
    closeTo(d.basePower, 34.4 * HOUR * working('P'));
    closeTo(p.produced, d.solar + d.basePower);
    closeTo(p.demand, (33 + 13 * dust) * N + 6 * M + 120 * G + 12 * o.produced + 2.2 * w.produced);
    closeTo(Object.values(d.powerLoads).reduce((s, x) => s + x, 0), p.demand);
    closeTo(d.margins.oxygen, d.oxygenCapacity - o.demand);
    closeTo(d.margins.water, d.waterCapacity - (w.demand - w.recycled));
    closeTo(d.margins.food, f.produced - f.demand);
    closeTo(d.margins.energy, p.produced - p.demand);
  }
});

test('supply booked once, named fault windows restore, first harvest starts after 35 sols', () => {
  for (const e of state.events) {
    assert.ok(e.start <= end && e.start <= e.peak && e.peak <= e.end);
    assert.ok(e.targets.every(id => sol(e.start).active.includes(id)));
    const d = sol(e.start);
    if (e.kind === 'supply') {
      assert.equal(d.arrivals.length, e.people);
      assert.equal(d.ledger.food.delivered, e.food);
      if (e.start < end) assert.equal(sol(e.start + 1).ledger.food.delivered, 0);
    }
    if (e.kind === 'expansion') assert.deepEqual(d.commissioned, e.targets);
  }
  for (const [start, stop, ids] of [[228,235,['I02']], [446,454,['O02']], [631,636,['P04','P05','P06']]]) {
    if (start > end) continue;
    assert.deepEqual(sol(start - 1).offline, []);
    for (let n = start; n <= Math.min(end, stop); n++) assert.deepEqual(sol(n).offline, ids);
    if (stop < end) assert.deepEqual(sol(stop + 1).offline, []);
  }
  if (end >= 75) {
    assert.equal(sol(74).ledger.food.produced, 0);
    closeTo(sol(75).ledger.food.produced, 2 * DAY * .62);
  }
  if (end >= 100) closeTo(sol(100).ledger.food.close, 1500 - (87 * 4 + 13 * 12 - 26 * 2) * .62 * DAY);
});

test('single-knob experiments keep the schedule, ration and oxygen fixed and expose deficits', () => {
  for (const r of [0, .17, .333, .57, .75, .84, .89, .9, .92, .94, .98, 1]) {
    const alternate = simulate(end, r);
    assert.equal(alternate.recovery, r);
    for (const k of ['modules','crew','events','seed']) assert.deepEqual(alternate[k], state[k]);
    let missing = 0;
    for (const d of alternate.days) {
      const base = sol(d.sol);
      for (const k of ['sol','active','offline','eventIds','population','dust','solar','mature'])
        assert.deepEqual(d[k], base[k]);
      for (const k of ['food','oxygen']) assert.deepEqual(d.ledger[k], base.ledger[k]);
      const w = d.ledger.water, G = d.active.filter(x => x[0] === 'G').length;
      closeTo(w.produced, Math.min(d.waterCapacity, w.cap - w.open + 20*d.population*(1-r) + 1.5*G));
      const net = w.open + w.produced;
      closeTo(d.waterGreenhouseUsed, Math.min(1.5*G, net));
      closeTo(d.waterResidentUsed, r === 1 ? 20*d.population :
        Math.min(20*d.population, (net - d.waterGreenhouseUsed)/(1-r)));
      closeTo(w.used, d.waterResidentUsed + d.waterGreenhouseUsed);
      closeTo(w.recycled, r * d.waterResidentUsed);
      closeTo(w.shortfall, w.demand - w.used);
      closeTo(w.close + w.spill, w.open + w.produced + w.recycled - w.used);
      closeTo(d.ledger.energy.demand - base.ledger.energy.demand, 2.2 * (w.produced - base.ledger.water.produced));
      missing += w.shortfall;
      closeTo(d.cumulativeShortfall.water, missing);
      assert.equal(d.feasible, Object.values(d.cumulativeShortfall).every(x => x === 0));
    }
    if (end >= 100 && r === 0) assert.ok(missing > 0 && !alternate.days.at(-1).feasible);
  }
});

if (end >= 200) test('02 | B01 refuge adds no beds; D01 intake occupies permanent homes exactly once', () => {
  assert.deepEqual(sol(151).commissioned, ['B01']);
  assert.deepEqual(sol(151).eventIds, ['E03']);
  assert.equal(sol(151).moduleCount, sol(150).moduleCount + 1);
  assert.equal(sol(151).beds, 28);
  assert.equal(sol(151).beds, sol(150).beds);
  assert.equal(sol(151).population, sol(150).population);
  assert.ok(!state.crew.some(c => c.home.startsWith('B')));
  const functions = new Set(sol(200).active.map(id => id[0] === 'T' ? 'H' : id[0]));
  assert.deepEqual([...functions].sort(), ['B','D','G','H','I','L','O','P']);
  const transfer = state.events.find(e => e.id === 'E04');
  assert.deepEqual([transfer.start,transfer.end,transfer.targets,transfer.people,transfer.food],
                   [177,177,['D01'],12,1450]);
  assert.equal(sol(176).population,12);
  assert.equal(sol(177).population,24);
  assert.equal(sol(178).population,24);
  assert.equal(sol(177).beds-sol(177).population,4);
  assert.deepEqual([176,177,178].map(i => sol(i).ledger.food.delivered),[0,1450,0]);
  const arrivals = state.crew.filter(c => c.event === 'E04');
  assert.deepEqual(arrivals.map(c => c.id), Array.from({length:12},(_,i) => 'C0' + (13+i)));
  assert.deepEqual(arrivals.map(c => c.home),[...Array(4).fill('H01'), ...Array(8).fill('H02')]);
  assert.equal(sol(166).mature,1);
  assert.equal(sol(167).mature,2);
  closeTo(sol(200).ledger.food.close,
          sol(100).ledger.food.close + 1450 - (76*12 + 24*24 - 100*2 - 34*2) * .62 * DAY);
});

if (end >= 250) test('03a | eight days without I02, then recovery with a newly connected G03', () => {
  const alternate = simulate(250,.90);
  const bySol = (calendar,n) => calendar.days[n-1];
  for (const [calendar,delta,full] of [[state,4.6,237],[alternate,19,249]]) {
    const before = bySol(calendar,227);
    closeTo(before.ledger.water.close,1600);
    assert.equal(before.waterCapacity,64);
    for (let i=228; i<=235; i++) {
      const d = bySol(calendar,i);
      assert.deepEqual(d.eventIds,['E05']);
      assert.deepEqual(d.offline,['I02']);
      assert.ok(d.active.includes('I02') && d.active.includes('I01'));
      assert.equal(d.waterCapacity,32);
      assert.equal(d.ledger.water.cap,1600);
      assert.equal(d.ledger.water.produced,32);
      assert.equal(d.ledger.water.shortfall,0);
      closeTo(d.ledger.water.close,1600-delta*(i-227));
      closeTo(d.powerLoads.water,70.4);
    }
    const restored=bySol(calendar,236);
    assert.deepEqual(restored.offline,[]);
    assert.deepEqual(restored.commissioned,['G03']);
    assert.equal(restored.mature,2);
    assert.equal(restored.waterGreenhouseUsed,4.5);
    assert.equal(restored.waterCapacity,64);
    closeTo(restored.ledger.water.produced,64);
    closeTo(restored.powerLoads.water,140.8);
    assert.equal(calendar.days.find(d => d.sol>235 && d.ledger.water.close>=1600-1e-7).sol,full);
  }
  closeTo(sol(235).ledger.water.close,1563.2);
  closeTo(sol(236).ledger.water.close,1589.1);
  closeTo(sol(237).ledger.water.produced,49);
  closeTo(sol(238).ledger.water.produced,38.1);
  closeTo(bySol(alternate,235).ledger.water.close,1448);
  closeTo(bySol(alternate,236).ledger.water.close,1459.5);
  assert.deepEqual(simulate(250,.93).days,state.days.slice(0,250));
});

if (end >= 300) test('03b | D01 books C025–036 and 2500 kg once, G03 starts harvest on 271', () => {
  const section = state.days.slice(250,300);
  assert.equal(section.length,50);
  assert.deepEqual(section.flatMap(d => d.commissioned),['B02','O03']);
  assert.deepEqual(sol(255).commissioned,['B02']);
  assert.equal(sol(255).beds,sol(254).beds);
  assert.deepEqual(sol(279).commissioned,['O03']);
  assert.equal(sol(278).ledger.oxygen.cap,620);
  assert.equal(sol(279).ledger.oxygen.cap,800);
  closeTo(sol(279).ledger.oxygen.produced,3*HOUR);
  const intake = state.events.find(e => e.id === 'E06');
  assert.deepEqual([intake.kind,intake.start,intake.peak,intake.end,intake.targets,intake.people,intake.food],
                   ['supply',264,264,264,['D01'],12,2500]);
  assert.deepEqual(section.flatMap(d => d.eventIds),['E06']);
  assert.deepEqual([263,264,265].map(n => sol(n).ledger.food.delivered),[0,2500,0]);
  assert.equal(section.reduce((total,d) => total+d.ledger.food.delivered,0),2500);
  const ids = Array.from({length:12},(_,i) => 'C0'+(25+i));
  assert.deepEqual(sol(264).arrivals,ids);
  assert.deepEqual(section.flatMap(d => d.arrivals),ids);
  assert.deepEqual(state.crew.filter(c => c.event === 'E06'),
                   ids.map((id,i) => ({id,sol:264,home:i<4 ? 'H02' : 'H03',event:'E06'})));
  const alternate = simulate(300,.90);
  for (const d of section) {
    const before = d.sol<264;
    assert.equal(d.population,before ? 24 : 36);
    assert.equal(d.beds,40);
    assert.equal(d.mature,d.sol<271 ? 2 : 3);
    closeTo(d.ledger.food.produced,(d.sol<271 ? 4 : 6)*DAY*.62);
    closeTo(d.ledger.water.produced,before ? 38.1 : 54.9);
    closeTo(d.ledger.water.close,1600);
    const alt = alternate.days[d.sol-1];
    closeTo(alt.ledger.water.close,1600-12.5*Math.max(0,d.sol-263));
    closeTo(alt.ledger.water.shortfall,0);
    assert.equal(alt.feasible,true);
  }
  closeTo(sol(264).ledger.food.close,sol(263).ledger.food.close+2500-32*DAY*.62);
  closeTo(sol(300).ledger.food.close,
          sol(250).ledger.food.close+2500-(13*24+37*36-20*4-30*6)*DAY*.62);
  assert.deepEqual(simulate(300,.93).days,state.days.slice(0,300));
});

if (end >= 400) test('04 | E07 dims every array, reduces the three mature harvests and raises heat demand', () => {
  const e = state.events.find(ev => ev.id === 'E07');
  assert.deepEqual([e.kind,e.start,e.peak,e.end,e.targets,e.peakDust],['storm',348,355,365,['P04'],.9]);
  const storm = state.days.slice(347,365);
  assert.equal(storm.length,18);
  assert.deepEqual(state.days.filter(d => d.eventIds.includes('E07')),storm);
  const harvest = 6 * .62 * DAY;
  for (let n=347; n<=366; n++) {
    const d=sol(n);
    const strength = n<=355 ? .9*(n-347)/8 : .9*(366-n)/11;
    closeTo(d.dust,strength);
    assert.equal(d.population,36);
    assert.equal(d.mature,3);
    assert.equal(d.moduleCount,24);
    assert.deepEqual(d.active.filter(id=>id.startsWith('P')),['P01','P02','P03','P04']);
    assert.deepEqual(d.offline,[]);
    closeTo(d.solar,457.6*(1-strength));
    closeTo(d.basePower,3393.187104);
    closeTo(d.ledger.food.produced,harvest*(1-.45*strength));
    closeTo(d.powerLoads.residents,1188+468*strength);
    closeTo(d.ledger.energy.produced,d.basePower+d.solar);
    closeTo(d.ledger.energy.close,6000);
    assert.ok(d.ledger.energy.spill>0);
  }
  const peak=sol(355);
  closeTo(peak.solar,45.76);
  closeTo(peak.ledger.food.produced,2.27424913275);
  closeTo(peak.powerLoads.residents,1609.2);
  closeTo(peak.ledger.energy.demand,2725.6972626);
  closeTo(peak.ledger.energy.spill,713.2498414);
  const sum = term => storm.reduce((s,d) => s+term(d),0);
  closeTo(sum(d=>d.dust),8.55);
  closeTo(sum(d=>457.6-d.solar),3912.48);
  closeTo(sum(d=>harvest-d.ledger.food.produced),14.706174013875);
  closeTo(sum(d=>d.powerLoads.residents-1188),4001.4);
  closeTo(sol(347).ledger.food.produced,sol(366).ledger.food.produced);
  assert.deepEqual(sol(332).commissioned,['G04']);
  assert.equal(sol(367).mature,4);
  closeTo(sol(367).ledger.food.produced,8*.62*DAY);
  // The water tank filled mid-storm. A raw load difference also contains
  // the fall in extraction energy, so separate it from crew heating.
  closeTo(sol(350).ledger.water.close,1996);
  closeTo(sol(351).ledger.water.close,2000);
  closeTo(sol(351).ledger.water.produced,60.4);
  closeTo(sol(352).ledger.water.produced,56.4);
  closeTo(sol(347).ledger.energy.demand-sol(366).ledger.energy.demand,2.2*(96-56.4));
  closeTo(peak.ledger.energy.demand-sol(366).ledger.energy.demand,421.2);
});

if (end >= 400) test('04 | E08 puts C037–048 on the D01 manifest once and preserves the pre-storm balance', () => {
  const section=state.days.slice(300,400);
  const transfer=state.events.find(e=>e.id==='E08');
  assert.deepEqual([transfer.kind,transfer.start,transfer.end,transfer.targets,transfer.people,transfer.food],
                   ['supply',377,377,['D01'],12,2700]);
  assert.deepEqual(section.flatMap(d=>d.commissioned),['H04','P04','G04','I03','L03','G05']);
  assert.deepEqual([376,377,378].map(n=>sol(n).ledger.food.delivered),[0,2700,0]);
  assert.equal(section.reduce((sum,d)=>sum+d.ledger.food.delivered,0),2700);
  assert.deepEqual([376,377,378].map(n=>sol(n).population),[36,48,48]);
  assert.equal(sol(377).beds,52);
  const ids=Array.from({length:12},(_,i)=>'C0'+(37+i));
  assert.deepEqual(sol(377).arrivals,ids);
  assert.deepEqual(section.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E08'),
    ids.map((id,i)=>({id,sol:377,home:i<4?'H03':'H04',event:'E08'})));
  closeTo(sol(377).ledger.food.close,sol(376).ledger.food.close+2700-40*.62*DAY);
  closeTo(sol(400).ledger.food.close,sol(300).ledger.food.close+2700-
    (76*36+24*48-66*6-34*8)*.62*DAY-14.706174013875);
  const trial=simulate(400,.90);
  for (let n=341;n<=400;n++) {
    const d=trial.days[n-1];
    const after340=Math.min(n,376)-340;
    const after376=Math.min(15,Math.max(0,n-376));
    const after391=Math.max(0,n-391);
    closeTo(d.ledger.water.close,624+18*after340-6*after376-7.5*after391);
    closeTo(d.ledger.water.produced,96);
    assert.equal(d.feasible,true);
  }
  assert.deepEqual(simulate(400,.93).days,state.days.slice(0,400));
});

if (end >= 500) test('05 | E09 cuts O02 capacity for nine sols, not dispatched group production or storage', () => {
  const event=state.events.find(e=>e.id==='E09');
  assert.deepEqual([event.kind,event.start,event.end,event.targets],['fault',446,454,['O02']]);
  assert.deepEqual(sol(440).commissioned,['O04']);
  closeTo(sol(439).ledger.oxygen.close,800);
  closeTo(sol(440).ledger.oxygen.cap,980);
  for (let n=440;n<=442;n++) closeTo(sol(n).ledger.oxygen.produced,4*HOUR);
  closeTo(sol(443).ledger.oxygen.produced,47.8235256);
  closeTo(sol(443).ledger.oxygen.close,980);
  const outage=state.days.filter(d=>d.eventIds.includes('E09'));
  assert.deepEqual(outage.map(d=>d.sol),Array.from({length:9},(_,i)=>446+i));
  for (let n=445;n<=466;n++) {
    const d=sol(n), o=d.ledger.oxygen, unavailable=n>=446 && n<=454;
    const use=(n<466?48:60)*.83*DAY;
    assert.deepEqual(d.active.filter(id=>id.startsWith('O')),['O01','O02','O03','O04']);
    assert.deepEqual(d.offline,unavailable ? ['O02'] : []);
    closeTo(d.oxygenCapacity,(unavailable ? 3 : 4)*HOUR);
    closeTo(d.margins.oxygen,d.oxygenCapacity-use);
    closeTo(o.demand,use);
    closeTo(o.produced,use);
    closeTo(d.powerLoads.oxygen,12*use);
    assert.deepEqual([o.open,o.cap,o.close,o.spill,o.shortfall],[980,980,980,0,0]);
  }
  const total=fn=>outage.reduce((acc,d)=>acc+fn(d),0);
  closeTo(total(d=>4*HOUR-d.oxygenCapacity),221.93811);
  closeTo(total(d=>d.ledger.oxygen.produced),368.4172626);
  closeTo(total(d=>d.powerLoads.oxygen),4421.0071512);
  closeTo(sol(446).margins.oxygen,33.0441186);
  closeTo(sol(455).margins.oxygen,57.7039086);
  closeTo(sol(466).ledger.oxygen.produced-sol(465).ledger.oxygen.produced,10.23381285);
});

if (end >= 500) test('05 | E10 D01 receives C049–060 and 3850 kg once before the 500-sol checkpoint', () => {
  const section=state.days.slice(400,500);
  const e=state.events.find(ev=>ev.id==='E10');
  assert.deepEqual([e.kind,e.start,e.end,e.targets,e.food,e.people],['supply',466,466,['D01'],3850,12]);
  assert.deepEqual(section.flatMap(d=>d.commissioned),['H05','P05','G06','O04','B03','I04']);
  assert.deepEqual([465,466,467].map(n=>sol(n).population),[48,60,60]);
  assert.deepEqual([465,466,467].map(n=>sol(n).ledger.food.delivered),[0,3850,0]);
  assert.equal(section.reduce((v,d)=>v+d.ledger.food.delivered,0),3850);
  const ids=Array.from({length:12},(_,i)=>'C0'+(49+i));
  assert.deepEqual(sol(466).arrivals,ids);
  assert.deepEqual(section.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E10'),
                   ids.map((id,i)=>({id,sol:466,home:i<4?'H04':'H05',event:'E10'})));
  assert.equal(sol(457).beds,64);
  assert.deepEqual(sol(458).commissioned,['B03']);
  assert.equal(sol(458).beds,64);
  assert.equal(sol(500).beds-sol(500).population,4);
  assert.deepEqual([426,427,466,467].map(n=>sol(n).mature),[4,5,5,6]);
  closeTo(sol(466).ledger.food.close,sol(465).ledger.food.close+3850-50*.62*DAY);
  closeTo(sol(500).ledger.food.close,sol(400).ledger.food.close+3850-
          (65*48+35*60-26*8-40*10-34*12)*.62*DAY);
  assert.deepEqual(sol(483).commissioned,['I04']);
  closeTo(sol(482).ledger.water.close,2000);
  closeTo(sol(483).ledger.water.close,2035);
  closeTo(sol(494).ledger.water.close,2400);
  assert.deepEqual([sol(500).population,sol(500).moduleCount,sol(500).ledger.energy.close],[60,32,7200]);
});

if (end >= 500) test('05 | 90% draws the last kg on 497, then misses 10 kg gross and 1 kg net on each sol', () => {
  const alt=simulate(500,.90);
  const row=n=>alt.days[n-1];
  for (let n=466;n<=500;n++) {
    const d=row(n), w=d.ledger.water;
    const reserve=n<=482 ? 576-33*(n-465) : Math.max(0,15-(n-482));
    closeTo(w.close,reserve);
    closeTo(w.produced,n<=482 ? 96 : 128);
    closeTo(d.waterGreenhouseUsed,9);
    closeTo(d.waterResidentUsed,n<498 ? 1200 : 1190);
    closeTo(w.shortfall,n<498 ? 0 : 10);
    closeTo(w.used-w.recycled,n<498 ? 129 : 128);
    closeTo(d.cumulativeShortfall.water,Math.max(0,n-497)*10);
    assert.equal(d.feasible,n<498);
    assert.equal(d.ledger.energy.shortfall,0);
  }
  assert.equal(alt.days.find(d=>!d.feasible).sol,498);
  closeTo(row(497).ledger.water.close,0);
  closeTo(row(497).ledger.water.shortfall,0);
  closeTo(row(500).ledger.water.recycled,1071);
  closeTo(row(500).ledger.water.used,1199);
  const critical=62641/69600;
  const low=simulate(500,critical-1e-6), high=simulate(500,critical+1e-6);
  closeTo(high.days.at(-1).ledger.water.close,.2088);
  closeTo(high.days.at(-1).cumulativeShortfall.water,0);
  closeTo(low.days.at(-1).cumulativeShortfall.water*(1-critical+1e-6),.2088);
  assert.deepEqual(simulate(500,.93).days,state.days.slice(0,500));
});

test('water | exact equality supplies all users even when the tank reaches zero', () => {
  for (const [t,rate] of [[204,331/400],[335,71/80],[500,62641/69600]]) {
    if (t>end) continue;
    const d=simulate(t,rate).days.at(-1), w=d.ledger.water;
    assert.equal(w.close,0);
    assert.equal(w.shortfall,0);
    assert.equal(d.waterResidentUsed,20*d.population);
    assert.equal(w.used,w.demand);
    assert.equal(d.cumulativeShortfall.water,0);
    assert.equal(d.feasible,true);
    closeTo(w.open+w.produced+w.recycled-w.used,w.close);
  }
});

test('water | every observed prefix distinguishes its exact bound from each adjacent binary64 input', () => {
  // Independent interval proof in whole units of 0.5 kg. At a positive
  // threshold, one binary64 step down must reveal a real unserved quantity.
  const numeric=new Float64Array(1), encoded=new BigUint64Array(numeric.buffer);
  const adjacent=(value,step)=>{
    numeric[0]=value;
    encoded[0]+=step;
    return numeric[0];
  };
  let numerator=0, denominator=1, firstTight=0;
  for (let t=1;t<=end;t++) {
    let demand=0, supply=0;
    for (let s=t;s>=1;s--) {
      const d=sol(s);
      demand+=40*d.population;
      supply+=2*d.waterCapacity-3*d.active.filter(id=>id[0]==='G' && !d.offline.includes(id)).length;
      const opening=s===1 ? 900 : 2*sol(s-1).ledger.water.cap;
      const deficit=demand-opening-supply;
      assert.ok(Number.isSafeInteger(deficit*denominator) && Number.isSafeInteger(demand*numerator));
      if (deficit*denominator>numerator*demand) {
        numerator=deficit;
        denominator=demand;
        firstTight=t;
      }
    }
    if (numerator===0) {
      assert.equal(simulate(t,0).days.at(-1).cumulativeShortfall.water,0);
      continue;
    }
    const r=numerator/denominator;
    const lower=simulate(t,adjacent(r,-1n)).days;
    const exact=simulate(t,r).days;
    const upper=simulate(t,adjacent(r,1n)).days;
    assert.equal(lower.find(d=>d.ledger.water.shortfall>0)?.sol,firstTight,'first shortfall, cutoff '+t);
    assert.ok(lower.at(-1).cumulativeShortfall.water>0);
    assert.equal(lower.at(-1).feasible,false);
    assert.equal(exact[firstTight-1].ledger.water.close,0);
    assert.equal(exact.at(-1).cumulativeShortfall.water,0);
    assert.equal(upper.at(-1).cumulativeShortfall.water,0);
    assert.ok(upper[firstTight-1].ledger.water.close>0);
  }
});

if (end >= 600) test('06 | D02 commissioning keeps D01 intact and books no people or cargo', () => {
  const section=state.days.slice(500,600);
  assert.deepEqual(section.flatMap(d=>d.commissioned),['H06','P06','G07','D02','L04','H07']);
  assert.deepEqual(section.flatMap(d=>d.eventIds),['E11','E12']);
  const expansion=state.events.find(e=>e.id==='E11');
  assert.deepEqual([expansion.start,expansion.end,expansion.kind,expansion.targets,expansion.people,expansion.food],
                   [535,535,'expansion',['D02'],0,0]);
  assert.deepEqual(state.modules.filter(m=>m.type==='D').map(m=>[m.id,m.sol]),[['D01',59],['D02',535]]);
  for (const d of section) {
    assert.deepEqual(d.active.filter(id=>id.startsWith('D')),d.sol<535?['D01']:['D01','D02']);
    assert.equal(d.beds,d.sol<504 ? 64 : d.sol<581 ? 76 : 88);
    assert.equal(d.population,d.sol<573 ? 60 : 72);
    assert.equal(d.ledger.energy.cap,d.sol<518 ? 7200 : 8400);
    assert.equal(d.ledger.energy.close,d.ledger.energy.cap);
    assert.equal(d.mature,d.sol<561 ? 6 : 7);
    closeTo(d.ledger.water.produced,d.sol<526 ? 93 : d.sol<573 ? 94.5 : 111.3);
    assert.equal(d.ledger.water.close,2400);
  }
  assert.deepEqual(sol(535).commissioned,['D02']);
  assert.deepEqual(sol(535).arrivals,[]);
  assert.equal(sol(535).ledger.food.delivered,0);
  assert.equal(sol(535).moduleCount,sol(534).moduleCount+1);
  closeTo(sol(535).ledger.energy.demand-sol(534).ledger.energy.demand,6);
  closeTo(sol(535).ledger.energy.spill-sol(534).ledger.energy.spill,-6);
  assert.deepEqual([560,561].map(n=>sol(n).mature),[6,7]);
  closeTo(sol(561).ledger.food.produced-sol(560).ledger.food.produced,2*.62*DAY);
});

if (end >= 600) test('06 | E12 uses the new pad once and 90% recovery cannot serve all residents', () => {
  const section=state.days.slice(500,600);
  const e=state.events.find(e=>e.id==='E12');
  assert.deepEqual([e.kind,e.start,e.end,e.targets,e.food,e.people],['supply',573,573,['D02'],4300,12]);
  assert.equal(state.events.filter(x=>x.kind==='supply' && x.targets.includes('D02') && x.start<=600).length,1);
  assert.deepEqual([572,573,574].map(n=>sol(n).ledger.food.delivered),[0,4300,0]);
  assert.equal(section.reduce((s,d)=>s+d.ledger.food.delivered,0),4300);
  const ids=Array.from({length:12},(_,i)=>'C0'+(61+i));
  assert.deepEqual(section.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(sol(573).arrivals,ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E12'),
                   ids.map((id,i)=>({id,sol:573,home:i<4?'H05':'H06',event:'E12'})));
  assert.equal(sol(573).beds-sol(573).population,4);
  assert.equal(sol(581).beds-sol(581).population,16);
  closeTo(sol(573).ledger.food.close,sol(572).ledger.food.close+4300-58*.62*DAY);
  closeTo(sol(600).ledger.food.close,sol(500).ledger.food.close+4300-
          (72*60+28*72-60*12-40*14)*.62*DAY);
  closeTo(sol(573).ledger.energy.demand-sol(572).ledger.energy.demand,
          12*33+12*12*.83*DAY+2.2*16.8);
  closeTo(sol(573).margins.water,16.7);
  const alt=simulate(600,.90);
  let gross=30;
  for(const d of alt.days.slice(500)) {
    const gap=d.sol<526 ? 10 : d.sol<573 ? 25 : 265;
    gross+=gap;
    const w=d.ledger.water;
    closeTo(w.close,0);
    closeTo(w.produced,128);
    closeTo(w.shortfall,gap);
    closeTo(d.waterGreenhouseUsed,d.sol<526?9:10.5);
    closeTo(d.waterResidentUsed,d.sol<526?1190:1175);
    closeTo(d.cumulativeShortfall.water,gross);
    closeTo(20*d.population*.1+d.waterGreenhouseUsed-(w.used-w.recycled),gap*.1);
    closeTo(d.ledger.energy.demand-sol(d.sol).ledger.energy.demand,2.2*(128-sol(d.sol).ledger.water.produced));
    assert.equal(d.ledger.energy.shortfall,0);
    assert.equal(d.feasible,false);
  }
  assert.equal(gross,8875);
  const low=simulate(600,.90264), high=simulate(600,.90265);
  assert.equal(low.days.find(d=>!d.feasible).sol,600);
  assert.equal(high.days.at(-1).feasible,true);
  // The binding window is 264–600. Keep both the rate grid and
  // half-kilogram totals integral until the last division.
  const netAt = ticks => (671040*ticks-605711*100000)/200000;
  closeTo(low.days.at(-1).ledger.water.shortfall*(1-.90264),-netAt(90264));
  closeTo(high.days.at(-1).ledger.water.close,netAt(90265));
  assert.deepEqual(simulate(600,.93).days,state.days.slice(0,600));
});

if (end >= 700) test('07 | E13 removes three generators only, batteries remain online, recovery takes time', () => {
  const e=state.events.find(x=>x.id==='E13');
  const three=['P04','P05','P06'];
  assert.deepEqual([e.kind,e.start,e.end,e.targets],['fault',631,636,three]);
  assert.deepEqual(state.days.filter(d=>d.eventIds.includes('E13')).map(d=>d.sol),[631,632,633,634,635,636]);
  const alt=simulate(700,.90);
  const unit=40*HOUR*.86+200*.22*2.6;
  for(const [calendar,load,draw,back] of [[state,4566.9945252,716.2074212,638],[alt,4600.4345252,749.6474212,639]]) {
    const d=n=>calendar.days[n-1];
    closeTo(d(630).ledger.energy.close,9600);
    for(let t=630;t<=639;t++){
      const row=d(t), w=row.ledger.energy;
      const fault=t>=631 && t<=636;
      assert.deepEqual(row.offline,fault?three:[]);
      assert.deepEqual(row.active.filter(k=>k[0]==='P'),['P01','P02','P03','P04','P05','P06','P07']);
      assert.equal(w.cap,9600);
      closeTo(w.produced,unit*(fault?4:7));
      closeTo(w.demand,load);
      assert.equal(w.shortfall,0);
      if(fault){
        assert.deepEqual(row.active.filter(k=>k[0]==='P'&&!row.offline.includes(k)),['P01','P02','P03','P07']);
        closeTo(w.open-w.close,draw);
        closeTo(w.close,9600-draw*(t-630));
        closeTo(w.spill,0);
      }
    }
    const recovered=d(637).ledger.energy;
    closeTo(recovered.close,9600-6*draw+7*unit-load);
    assert.ok(recovered.close<9600);
    assert.equal(calendar.days.find(row=>row.sol>636&&row.ledger.energy.close===9600).sol,back);
    assert.equal(calendar.days.slice(629,639).reduce((a,b)=>a.ledger.energy.close<b.ledger.energy.close?a:b).sol,636);
  }
  closeTo(sol(636).ledger.energy.close,5302.7554728);
  closeTo(sol(638).ledger.energy.spill,46.5212864);
  closeTo(sol(636).ledger.energy.close-alt.days[635].ledger.energy.close,6*2.2*(128-112.8));
  assert.equal(alt.days[636].feasible,false);
});

if (end >= 700) test('07 | E14 D02 intake, simultaneous crew and food receipt, second water shortage', () => {
  const section=state.days.slice(600,700);
  assert.deepEqual(section.flatMap(d=>d.commissioned),['H08','P07','G08','I05','O05','B04']);
  const transfer=state.events.find(e=>e.id==='E14');
  assert.deepEqual([transfer.kind,transfer.start,transfer.end,transfer.targets,transfer.people,transfer.food],
                   ['supply',670,670,['D02'],12,5450]);
  const ids=Array.from({length:12},(_,i)=>'C0'+(73+i));
  assert.deepEqual(sol(670).arrivals,ids);
  assert.deepEqual(section.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E14'),
    ids.map((id,i)=>({id,sol:670,home:i<4?'H06':'H07',event:'E14'})));
  assert.deepEqual([669,670,671].map(n=>sol(n).population),[72,84,84]);
  assert.deepEqual([669,670,671].map(n=>sol(n).ledger.food.delivered),[0,5450,0]);
  assert.equal(section.reduce((v,d)=>v+d.ledger.food.delivered,0),5450);
  assert.equal(sol(670).beds,100);
  assert.equal(sol(684).beds,sol(683).beds);
  assert.deepEqual([659,660].map(n=>sol(n).mature),[7,8]);
  closeTo(sol(670).ledger.food.close,sol(669).ledger.food.close+5450-68*.62*DAY);
  closeTo(sol(700).ledger.food.close,sol(600).ledger.food.close+5450-
          (69*72+31*84-59*14-41*16)*.62*DAY);
  closeTo(sol(642).ledger.water.close,2447.2);
  closeTo(sol(650).ledger.water.close,2800);
  closeTo(sol(653).ledger.oxygen.close,1041.8960729);
  closeTo(sol(700).ledger.oxygen.close,1160);
  const alt=simulate(700,.90);
  for(const d of alt.days.slice(600)){
    const n=d.sol;
    const gross=n<625?265:n<642?280:n<675?0:n===675?80:200;
    closeTo(d.ledger.water.shortfall,gross);
    assert.equal(d.ledger.energy.shortfall,0);
    assert.equal(d.feasible,false);
    if(n>=642&&n<670) closeTo(d.ledger.water.close,4*(n-641));
    if(n>=670&&n<=674) closeTo(d.ledger.water.close,112-20*(n-669));
  }
  closeTo(alt.days[699].cumulativeShortfall.water,25075);
  const difference=ticks=>(973920*ticks-881543*100000)/200000;
  const low=simulate(700,.90514),high=simulate(700,.90515);
  assert.equal(low.days.find(d=>!d.feasible).sol,700);
  assert.equal(high.days.at(-1).feasible,true);
  closeTo(low.days.at(-1).ledger.water.shortfall*(1-.90514),-difference(90514));
  closeTo(high.days.at(-1).ledger.water.close,difference(90515));
  assert.deepEqual(simulate(700,.93).days,state.days.slice(0,700));
});

if (end >= 750) test('08A | H09 beds, P08 storage fill and G09 pre-harvest loads, no repeat cargo', () => {
  const section=state.days.slice(700,750);
  assert.deepEqual(section.flatMap(d=>d.commissioned.map(id=>[d.sol,id])),
                   [[706,'H09'],[718,'P08'],[728,'G09'],[742,'L05']]);
  for(const d of section){
    const t=d.sol, count=44+[706,718,728,742].filter(day=>day<=t).length;
    const farms=t<728?8:9, batteries=t<718?7:8, cap=1200*(1+batteries);
    const {water,food,oxygen,energy}=d.ledger;
    assert.deepEqual([d.arrivals,d.offline,d.eventIds],[[],[],[]]);
    assert.deepEqual([d.population,d.beds,d.moduleCount,d.mature],[84,t<706?100:112,count,8]);
    assert.deepEqual(d.active.filter(id=>id.startsWith('D')),['D01','D02']);
    assert.equal(d.feasible,true);
    assert.equal(food.delivered,0);
    closeTo(food.produced,16*.62*DAY);
    closeTo(food.close,sol(700).ledger.food.close-(t-700)*68*.62*DAY);
    closeTo(oxygen.close,1160);
    closeTo(water.close,2800);
    closeTo(water.recycled,84*20*.93);
    closeTo(water.produced,84*20*.07+1.5*farms);
    closeTo(d.powerLoads.greenhouse,120*farms);
    closeTo(d.powerLoads.standby,count*6);
    closeTo(energy.produced,batteries*(34.4*HOUR+114.4));
    closeTo(energy.close,cap);
    closeTo(energy.spill,energy.produced-energy.demand-(t===718?1200:0));
  }
  closeTo(sol(718).ledger.energy.spill,1348.8139286);
  closeTo(sol(728).ledger.energy.demand-sol(727).ledger.energy.demand,6+120+1.5*2.2);
  closeTo(sol(742).ledger.energy.demand-sol(741).ledger.energy.demand,6);
  const withoutE14=t=>sol(669).ledger.food.close-(t-669)*68*.62*DAY;
  assert.ok(withoutE14(743)>0 && withoutE14(744)<0);
  closeTo(withoutE14(750),sol(750).ledger.food.close-5450);
  assert.deepEqual(simulate(750,.93).days,state.days.slice(0,750));
});

if (end >= 750) test('08A | greenhouse priority changes water gaps and the binding interval ends at 750', () => {
  const alt=simulate(750,.90);
  for(const d of alt.days.slice(700,750)){
    const farm=d.sol<728?12:13.5;
    closeTo(d.ledger.water.produced,160);
    closeTo(d.ledger.water.close,0);
    closeTo(d.waterGreenhouseUsed,farm);
    closeTo(d.waterResidentUsed,(160-farm)*10);
    closeTo(d.ledger.water.shortfall,d.sol<728?200:215);
    closeTo(d.cumulativeShortfall.water,25075+200*(d.sol-700)+15*Math.max(0,d.sol-727));
    assert.equal(d.ledger.energy.shortfall,0);
  }
  const interval=state.days.slice(263,750);
  const gross=interval.reduce((sum,d)=>sum+20*d.population,0);
  const available=1600+interval.reduce((sum,d)=>sum+d.waterCapacity-d.waterGreenhouseUsed,0);
  assert.deepEqual([gross,available],[570960,53554]);
  const slack=ticks=>(available*100000-gross*(100000-ticks))/100000;
  const low=simulate(750,.90620),high=simulate(750,.90621);
  assert.equal(low.days.find(d=>!d.feasible).sol,750);
  assert.equal(high.days.at(-1).feasible,true);
  closeTo(low.days.at(-1).ledger.water.shortfall*(1-.90620),-slack(90620));
  closeTo(high.days.at(-1).ledger.water.close,slack(90621));
});

if (end >= 800) test('08B | E15 lands at D02 once, 12 residents add gross and net load on the same sol', () => {
  const delivery=state.events.find(e=>e.id==='E15'), days=state.days.slice(750,800);
  assert.deepEqual([delivery.kind,delivery.start,delivery.end,delivery.targets,delivery.people,delivery.food],
                   ['supply',780,780,['D02'],12,5600]);
  const ids=Array.from({length:12},(_,i)=>'C0'+(85+i));
  assert.deepEqual(days.flatMap(d=>d.eventIds),['E15']);
  assert.deepEqual(days.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(sol(780).arrivals,ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E15'),
    ids.map((id,i)=>({id,sol:780,event:'E15',home:i<4?'H07':'H08'})));
  assert.deepEqual([779,780,781].map(t=>sol(t).population),[84,96,96]);
  assert.deepEqual([779,780,781].map(t=>sol(t).ledger.food.delivered),[0,5600,0]);
  assert.equal(days.reduce((n,d)=>n+d.ledger.food.delivered,0),5600);
  const a=sol(779),b=sol(780),c=sol(781);
  const deltaO2=12*.83*DAY, deltaMining=12*20*(1-.93);
  closeTo(b.ledger.food.close,a.ledger.food.close+5600-(96-18)*.62*DAY);
  closeTo(c.ledger.food.close,b.ledger.food.close-(96-18)*.62*DAY);
  closeTo(b.ledger.water.demand-a.ledger.water.demand,240);
  closeTo(b.ledger.water.recycled-a.ledger.water.recycled,240*.93);
  closeTo(b.ledger.water.produced-a.ledger.water.produced,deltaMining);
  closeTo(b.ledger.oxygen.produced-a.ledger.oxygen.produced,deltaO2);
  const delta={residents:12*33,standby:0,greenhouse:0,oxygen:12*deltaO2,water:2.2*deltaMining};
  for(const k of Object.keys(delta)){
    closeTo(b.powerLoads[k]-a.powerLoads[k],delta[k]);
    closeTo(c.powerLoads[k],b.powerLoads[k]);
  }
  const total=Object.values(delta).reduce((s,v)=>s+v,0);
  closeTo(total,555.7657542);
  closeTo(b.ledger.energy.demand-a.ledger.energy.demand,total);
  closeTo(a.ledger.energy.spill-b.ledger.energy.spill,total);
  closeTo(c.ledger.energy.spill,b.ledger.energy.spill);
  for(const d of [a,b,c]){
    assert.equal(d.moduleCount,49);
    assert.equal(d.mature,9);
    closeTo(d.ledger.energy.produced,8*(34.4*HOUR+114.4));
    closeTo(d.ledger.energy.close,10800);
    closeTo(d.ledger.water.close,3200);
    closeTo(d.ledger.oxygen.close,1160);
  }
  closeTo(sol(800).ledger.food.close-5600,2877.500316836125);
  assert.deepEqual(simulate(800,.93).days,state.days.slice(0,800));
});

if (end >= 800) test('08B | legacy capacity, G09 first harvest, I06 staged tank fill and G10 preheat', () => {
  const days=state.days.slice(750,800);
  assert.deepEqual(days.flatMap(d=>d.commissioned.map(id=>[d.sol,id])),[[765,'I06'],[788,'G10']]);
  assert.deepEqual(sol(800).active.slice(0,48),sol(750).active);
  assert.deepEqual(sol(800).active.slice(0,8),['T01','P01','I01','O01','H01','G01','D01','L01']);
  assert.equal(sol(763).sol-state.modules.find(m=>m.id==='G09').sol,35);
  assert.equal(sol(800).sol-state.modules.find(m=>m.id==='G10').sol,12);
  for(const d of days){
    const t=d.sol, n=t<780?84:96, g=t<788?9:10, ripe=t<763?8:9;
    assert.deepEqual([d.population,d.beds,d.mature,d.moduleCount,d.feasible,d.offline],
                     [n,112,ripe,48+(t>=765)+(t>=788),true,[]]);
    closeTo(d.ledger.food.produced,2*ripe*.62*DAY);
    closeTo(d.ledger.water.demand,n*20+g*1.5);
    closeTo(d.waterCapacity,32*(t<765?5:6));
    closeTo(d.oxygenCapacity,5*HOUR);
    closeTo(d.ledger.oxygen.produced,n*.83*DAY);
    closeTo(d.powerLoads.greenhouse,120*g);
    const mining=t<765?131.1:t<771?192:t===771?165.7:t<780?131.1:t<788?147.9:149.4;
    closeTo(d.ledger.water.produced,mining);
    closeTo(d.ledger.water.close,t<765?2800:t<771?2800+(t-764)*60.9:3200);
    closeTo(d.ledger.energy.demand,33*n+6*d.moduleCount+120*g+12*n*.83*DAY+2.2*mining);
  }
  closeTo(sol(763).ledger.food.produced-sol(762).ledger.food.produced,2*.62*DAY);
  closeTo(sol(763).ledger.energy.demand,sol(762).ledger.energy.demand);
  closeTo(sol(765).ledger.energy.demand-sol(764).ledger.energy.demand,6+60.9*2.2);
  closeTo(sol(788).ledger.energy.demand-sol(787).ledger.energy.demand,6+120+1.5*2.2);
  closeTo(sol(788).ledger.food.produced,sol(787).ledger.food.produced);
  closeTo(sol(800).ledger.food.close,sol(750).ledger.food.close+5600-
    (29*84+21*96-12*16-38*18)*.62*DAY);
});

if (end >= 800) test('08B | positive final water stock cannot erase Sol 764 shortage before I06', () => {
  const alt=simulate(800,.90), day=t=>alt.days[t-1];
  for(const d of alt.days.slice(750,800)){
    const t=d.sol;
    const gross=t<765?215:t<791?0:t===791?105:150;
    closeTo(d.ledger.water.shortfall,gross);
    closeTo(d.ledger.water.produced,t<765?160:192);
    if(t>=765&&t<=779)closeTo(d.ledger.water.close,10.5*(t-764));
    if(t>=780&&t<=787)closeTo(d.ledger.water.close,157.5-13.5*(t-779));
    if(t>=788&&t<=790)closeTo(d.ledger.water.close,49.5-15*(t-787));
    assert.equal(d.feasible,false);
    assert.equal(d.ledger.energy.shortfall,0);
  }
  closeTo(day(780).ledger.energy.demand-day(779).ledger.energy.demand,12*33+12*12*.83*DAY);
  closeTo(day(800).cumulativeShortfall.water,39885);
  const interval=state.days.slice(263,764);
  const gross=interval.reduce((sum,d)=>sum+20*d.population,0);
  const available=1600+interval.reduce((sum,d)=>sum+d.waterCapacity-d.waterGreenhouseUsed,0);
  assert.deepEqual([gross,available],[594480,55605]);
  const slack=ticks=>(available*100000-gross*(100000-ticks))/100000;
  const lower=simulate(800,.90646),exact=simulate(800,35925/39632),upper=simulate(800,.90647);
  assert.equal(lower.days.find(d=>!d.feasible).sol,764);
  assert.equal(lower.days[763].ledger.water.close,0);
  closeTo(lower.days[763].ledger.water.shortfall*(1-.90646),-slack(90646));
  closeTo(lower.days.at(-1).ledger.water.close,277.7592);
  assert.equal(lower.days.at(-1).feasible,false);
  assert.equal(exact.days[763].ledger.water.close,0);
  assert.equal(exact.days.at(-1).feasible,true);
  assert.equal(upper.days.at(-1).feasible,true);
  closeTo(upper.days[763].ledger.water.close,slack(90647));
  closeTo(upper.days.at(-1).ledger.water.close,281.7);
});

if (end >= 900) test('09 | H10, P09, G11, O06, B05 and L06 each commission once, old services persist', () => {
  const calendar=[[805,'H10'],[818,'P09'],[832,'G11'],[846,'O06'],[868,'B05'],[889,'L06']];
  const period=state.days.slice(800,900),start=sol(800);
  assert.deepEqual(period.flatMap(d=>d.commissioned.map(id=>[d.sol,id])),calendar);
  for(const d of period){
    const t=d.sol,n=t<872?96:112, p=t<818?8:9, g=t<832?10:11;
    const additions=calendar.filter(([date])=>date<=t).map(([,id])=>id);
    assert.deepEqual(d.active,[...start.active,...additions]);
    assert.deepEqual([d.population,d.beds,d.moduleCount,d.feasible,d.offline,d.dust],
                     [n,t<805?112:124,50+additions.length,true,[],0]);
    const {oxygen,water,food,energy}=d.ledger;
    const oxygenNeed=n*.83*DAY, cap=t<846?1160:1340;
    const full=6*HOUR, standard=96*.83*DAY;
    const increase=full-standard;
    const production=t===846||t===847?full:t===848?standard+180-2*increase:oxygenNeed;
    closeTo(oxygen.cap,cap);
    closeTo(d.oxygenCapacity,(t<846?5:6)*HOUR);
    closeTo(oxygen.close,t<846?1160:t<848?1160+(t-845)*increase:1340);
    closeTo(oxygen.produced,production);
    closeTo(oxygen.demand,oxygenNeed);
    closeTo(water.close,3200);
    closeTo(water.cap,3200);
    closeTo(d.waterCapacity,192);
    const mine=n*20*.07+g*1.5;
    closeTo(water.produced,mine);
    closeTo(water.recycled,n*20*.93);
    assert.equal(food.cap,null);
    closeTo(energy.produced,p*(34.4*HOUR+114.4));
    closeTo(energy.cap,(1+p)*1200);
    closeTo(energy.close,energy.cap);
    closeTo(energy.demand,n*33+6*d.moduleCount+120*g+12*production+2.2*mine);
    closeTo(energy.spill,energy.produced-energy.demand-(t===818?1200:0));
  }
  closeTo(sol(818).ledger.energy.spill,1473.1449504);
  closeTo(sol(846).ledger.oxygen.close,1226.0882372);
  closeTo(sol(847).ledger.oxygen.close,1292.1764744);
  closeTo(sol(848).ledger.oxygen.produced,129.6940284);
  assert.equal(sol(868).beds,sol(867).beds);
  closeTo(sol(868).ledger.energy.demand-sol(867).ledger.energy.demand,6);
  closeTo(sol(889).ledger.energy.demand-sol(888).ledger.energy.demand,6);
});

if (end >= 900) test('09 | E16 lands 16 people and 6100 kg once, C112 takes H09 last bunk', () => {
  const event=state.events.find(e=>e.id==='E16'), period=state.days.slice(800,900);
  assert.deepEqual([event.kind,event.start,event.end,event.targets,event.people,event.food],
                   ['supply',872,872,['D02'],16,6100]);
  const ids=Array.from({length:16},(_,i)=>'C'+String(97+i).padStart(3,'0'));
  assert.deepEqual(period.flatMap(d=>d.eventIds),['E16']);
  assert.deepEqual(period.flatMap(d=>d.arrivals),ids);
  assert.deepEqual(sol(872).arrivals,ids);
  assert.deepEqual(state.crew.filter(c=>c.event==='E16'),ids.map((id,i)=>({
    id,sol:872,event:'E16',home:i<4?'H08':'H09'})));
  const occupants=home=>state.crew.filter(c=>c.sol<=900&&c.home===home).map(c=>c.id);
  assert.deepEqual([occupants('H08').length,occupants('H09').length,occupants('H10').length],[12,12,0]);
  assert.equal(occupants('H09').at(-1),'C112');
  assert.equal(period.reduce((n,d)=>n+d.ledger.food.delivered,0),6100);
  const [prev,now,next]=[871,872,873].map(sol);
  assert.deepEqual([prev,now,next].map(d=>[d.population,d.margins.beds,d.ledger.food.delivered]),
                   [[96,28,0],[112,12,6100],[112,12,0]]);
  const delta=(key,field)=>now.ledger[key][field]-prev.ledger[key][field];
  closeTo(delta('water','demand'),320);
  closeTo(delta('water','recycled'),297.6);
  closeTo(delta('water','produced'),22.4);
  closeTo(delta('oxygen','produced'),16*.83*DAY);
  const extra=16*33+12*16*.83*DAY+2.2*22.4;
  closeTo(delta('energy','demand'),extra);
  closeTo(delta('energy','spill'),-extra);
  closeTo(next.ledger.energy.demand,now.ledger.energy.demand);
  closeTo(now.ledger.food.close,prev.ledger.food.close+6100-90*.62*DAY);
  closeTo(next.ledger.food.close,now.ledger.food.close-90*.62*DAY);
  assert.deepEqual(simulate(900,.93).days,state.days.slice(0,900));
});

if (end >= 900) test('09 | G10 and G11 first harvest, observed E16 window disproves food independence', () => {
  const ration=.62*DAY;
  for(const [id,first] of [['G10',823],['G11',867]]){
    assert.equal(first-state.modules.find(m=>m.id===id).sol,35);
    closeTo(sol(first).ledger.food.produced-sol(first-1).ledger.food.produced,2*ration);
    closeTo(sol(first).powerLoads.greenhouse,sol(first-1).powerLoads.greenhouse);
  }
  for(const d of state.days.slice(800,900)){
    const ripe=d.sol<823?9:d.sol<867?10:11;
    assert.equal(d.mature,ripe);
    closeTo(d.ledger.food.produced,ripe*2*ration);
  }
  const occupied=state.days.slice(871,900);
  assert.equal(occupied.length,29);
  let gain=0,used=0,incrementalCrop=0,incrementalUse=0;
  for(const d of occupied){
    gain+=d.ledger.food.produced;
    used+=d.ledger.food.used;
    incrementalCrop+=d.ledger.food.produced-18*ration;
    incrementalUse+=d.ledger.food.used-96*ration;
    assert.ok(d.ledger.food.used>d.ledger.food.produced);
  }
  closeTo(gain,406.43443885);
  closeTo(used,2069.1207796);
  closeTo(used-gain,1662.68634075);
  closeTo(incrementalCrop,73.8971707);
  closeTo(incrementalUse,295.5886828);
  closeTo(incrementalCrop/incrementalUse,.25);
  closeTo(sol(900).ledger.food.close,sol(871).ledger.food.close+6100-(used-gain));
  // Same people and harvest. Remove one cargo quantity only, not the crew.
  assert.ok(occupied.every(d=>d.ledger.food.close>6100));
  closeTo(sol(900).ledger.food.close-6100,3355.661933836125);
  assert.equal(state.days.slice(779,871).find(d=>d.ledger.food.close<5600).sol,859);
  closeTo(sol(900).ledger.food.close,sol(800).ledger.food.close+6100-
    (71*96+29*112-22*18-44*20-34*22)*ration);
});

if (end >= 900) test('09 | 90% water is capacity limited and terminal fraction binds again on 900', () => {
  const alt=simulate(900,.9);
  for(const d of alt.days.slice(800)){
    const t=d.sol,gross=t<832?150:t<872?165:485;
    closeTo(d.ledger.water.produced,192);
    closeTo(d.ledger.water.close,0);
    closeTo(d.ledger.water.shortfall,gross);
    closeTo(d.waterResidentUsed,t<832?1770:1755);
    closeTo(d.ledger.water.recycled,t<832?1593:1579.5);
    assert.equal(d.ledger.energy.shortfall,0);
    assert.equal(d.feasible,false);
  }
  closeTo(alt.days[899].cumulativeShortfall.water,65200);
  closeTo(alt.days[871].ledger.energy.demand-alt.days[870].ledger.energy.demand,16*33+12*16*.83*DAY);
  const window=state.days.slice(263,900);
  const gross=window.reduce((sum,d)=>sum+20*d.population,0);
  const primary=1600+window.reduce((sum,d)=>sum+d.waterCapacity-d.waterGreenhouseUsed,0);
  assert.deepEqual([gross,primary],[861280,79608]);
  const slack=ticks=>(primary*100000-gross*(100000-ticks))/100000;
  const low=simulate(900,.90757),exact=simulate(900,97709/107660),high=simulate(900,.90758);
  assert.equal(low.days.find(d=>!d.feasible).sol,900);
  closeTo(low.days.at(-1).ledger.water.shortfall*(1-.90757),-slack(90757));
  assert.equal(exact.days.at(-1).ledger.water.close,0);
  assert.equal(exact.days.at(-1).feasible,true);
  closeTo(high.days.at(-1).ledger.water.close,slack(90758));
  assert.equal(high.days.at(-1).feasible,true);
});

if (end >= 1000) test('10 | expand after 900 and count new stores, loads and first harvest on distinct days', () => {
  assert.deepEqual(simulate(900,.93).days,state.days.slice(0,900));
  assert.deepEqual(state.days.slice(900).flatMap(d=>d.commissioned.map(id=>[d.sol,id])),
    [[904,'H11'],[916,'P10'],[924,'G12'],[941,'I07'],[955,'O07'],[988,'H12']]);
  for(const d of state.days.slice(900)){
    const t=d.sol;
    assert.equal(d.beds,t<904?124:t<988?136:148);
    assert.equal(d.population,t<967?112:128);
    assert.equal(d.ledger.energy.cap,t<916?12000:13200);
    assert.equal(d.mature,t<959?11:12);
    assert.equal(d.powerLoads.greenhouse,t<924?1320:1440);
    assert.equal(d.waterGreenhouseUsed,t<924?16.5:18);
    assert.equal(d.waterCapacity,t<941?192:224);
    const extracted=t<924?173.3:t<941?174.8:t<949?224:t===949?181.2:t<967?174.8:197.2;
    closeTo(d.ledger.water.produced,extracted);
    closeTo(d.ledger.water.close,t<941?3200:t<949?3200+49.2*(t-940):3600);
    closeTo(d.oxygenCapacity,(t<955?6:7)*HOUR);
    closeTo(d.ledger.oxygen.close,t<955?1340:Math.min(1520,1340+(t-954)*(7*HOUR-112*.83*DAY)));
    assert.ok(d.feasible);
  }
  closeTo(sol(957).ledger.oxygen.produced,112*.83*DAY+180-2*(7*HOUR-112*.83*DAY));
  closeTo(sol(958).ledger.oxygen.produced,112*.83*DAY);
  closeTo(sol(959).ledger.food.produced-sol(958).ledger.food.produced,2*.62*DAY);
  closeTo(sol(988).ledger.energy.demand-sol(987).ledger.energy.demand,6);
});

if (end >= 1000) test('10 | E17 full-site shading, additional heat and the I07 fill load are separable', () => {
  let solarLoss=0,addedHeat=0,harvestLoss=0,extraBackground=0;
  for(const d of state.days.slice(926,946)){
    const t=d.sol,dust=.96*Math.min((t-927)/9,(946-t)/10);
    assert.deepEqual(d.eventIds,dust>0?['E17']:[]);
    assert.deepEqual(d.offline,[]);
    closeTo(d.dust,dust);
    closeTo(d.basePower,10*34.4*HOUR);
    closeTo(d.solar,1144*(1-dust));
    closeTo(d.ledger.food.produced,22*.62*DAY*(1-.45*dust));
    closeTo(d.powerLoads.residents,112*(33+13*dust));
    const background=d.ledger.energy.demand-112*13*dust-sol(927).ledger.energy.demand;
    closeTo(background,t<941?0:6+2.2*(224-174.8));
    closeTo(d.ledger.energy.close,13200);
    assert.ok(d.ledger.energy.spill>0);
    if(dust>0){
      solarLoss+=1144-d.solar;
      addedHeat+=d.powerLoads.residents-112*33;
      harvestLoss+=22*.62*DAY-d.ledger.food.produced;
      extraBackground+=background;
    }
  }
  closeTo(solarLoss,10433.28);
  closeTo(addedHeat,13278.72);
  closeTo(harvestLoss,57.5174805876);
  closeTo(extraBackground,571.2);
  closeTo(sol(936).ledger.energy.spill,110.2207208);
  closeTo(sol(936).solar,sol(355).solar);
});

if (end >= 1000) test('10 | E18 manifest, occupied beds, same-sol use and chronological cargo dependence', () => {
  const d=sol(967),before=sol(966);
  assert.deepEqual(d.eventIds,['E18']);
  assert.deepEqual(d.arrivals,Array.from({length:16},(_,j)=>'C'+(113+j)));
  assert.deepEqual(state.crew.filter(c=>c.event==='E18'),d.arrivals.map((id,j)=>({
    id,sol:967,home:j<12?'H10':'H11',event:'E18'})));
  assert.deepEqual(state.days.slice(900).filter(t=>t.ledger.food.delivered).map(t=>[t.sol,t.ledger.food.delivered]),[[967,3000]]);
  assert.deepEqual(d.commissioned,[]);
  for(const f of ['oxygen','food','water','energy'])closeTo(d.ledger[f].demand,sol(968).ledger[f].demand);
  closeTo(d.ledger.water.recycled-before.ledger.water.recycled,297.6);
  closeTo(d.ledger.water.produced-before.ledger.water.produced,22.4);
  closeTo(d.ledger.energy.demand-before.ledger.energy.demand,16*33+12*16*.83*DAY+2.2*22.4);
  closeTo(sol(1000).ledger.food.close,before.ledger.food.close+3000-34*104*.62*DAY);
  const without=(t,kg)=>state.days.slice(t-1).find(day=>day.ledger.food.close<kg)?.sol;
  assert.equal(without(967,3000),undefined);
  assert.equal(without(872,6100),958);
  closeTo(sol(1000).ledger.food.close-3000,3371.702773748525);
  closeTo(6100-before.ledger.food.close,475.707609051475);
  assert.ok(sol(1000).ledger.food.close>6100);
  let priorExternal=650,totalUsed=0,forcedLocal=0,binding=null;
  for(const day of state.days){
    priorExternal+=day.ledger.food.delivered;
    totalUsed+=day.ledger.food.used;
    if(totalUsed-priorExternal>forcedLocal){forcedLocal=totalUsed-priorExternal;binding=day.sol;}
  }
  assert.equal(binding,966);
  closeTo(forcedLocal,924.925267);
  closeTo(1-forcedLocal/totalUsed,.9751011731689385);
});

if (end >= 1000) test('10 | exact binding window, adjacent 0.001 percentage points and gross versus net gaps', () => {
  const window=state.days.slice(572);
  const gross=window.reduce((a,d)=>a+d.population*20,0);
  const primary=2400+window.reduce((a,d)=>a+d.waterCapacity-d.waterGreenhouseUsed,0);
  assert.deepEqual([gross,primary],[800960,71988]);
  assert.equal((gross-primary)*200240,gross*182243);
  const exact=simulate(1000,182243/200240),low=simulate(1000,.91012),high=simulate(1000,.91013);
  assert.equal(exact.days.at(-1).ledger.water.close,0);
  assert.equal(exact.days.at(-1).feasible,true);
  assert.equal(low.days.find(d=>!d.feasible).sol,1000);
  closeTo(low.days.at(-1).ledger.water.shortfall*(1-.91012),2.2848);
  closeTo(high.days.at(-1).ledger.water.close,5.7248);
  assert.equal(high.days.at(-1).feasible,true);
  const alt=simulate(1000,.9);
  for(const d of alt.days.slice(900)){
    const t=d.sol;
    closeTo(d.ledger.water.shortfall,t<924?485:t<941?500:t<967?180:500);
    closeTo(d.ledger.water.close,0);
    closeTo(d.ledger.water.produced,d.waterCapacity);
    assert.equal(d.ledger.energy.shortfall,0);
  }
  closeTo(alt.days.at(-1).cumulativeShortfall.water,106535);
});
