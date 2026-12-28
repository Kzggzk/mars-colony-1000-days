/**
 * Closed-prefix Mars colony experiment. No random draws, wall clock, DOM, disk,
 * network or mutable state are shared by successive runs. See SPEC.md.
 */
import {manifest} from './calendar.js';
import {waterBoundary} from './water-boundary.js';

export const SOL_SECONDS = 88775.244;
export const YEAR_SOLS = 668.5921;
export const SEED = 240919;
export const RECOVERY = .93;
const HOURS = SOL_SECONDS / 3600;
const EARTH_DAYS = SOL_SECONDS / 86400;
const RATION = .62 * EARTH_DAYS;
const INITIAL = {oxygen: 180, water: 450, food: 650, energy: 1200};
const EPS = 1e-5;

function assert(condition, sol, reason) {
  if (!condition) throw new Error(`Sol ${sol}: ${reason}`);
}

function conditions(sol, liveEvents) {
  const ls = (42 + 360 * (sol - 1) / YEAR_SOLS) % 360;
  let dust = 0;
  const offline = [];
  for (const ev of liveEvents) {
    if (ev.kind === 'fault') offline.push(...ev.targets);
    if (ev.kind === 'storm') {
      dust = ev.peakDust * Math.min((sol - ev.start + 1) / (ev.peak - ev.start + 1),
                                    (ev.end - sol + 1) / (ev.end - ev.peak + 1));
    }
  }
  return {ls, temp: -55 + 17 * Math.sin(ls * Math.PI / 180) - 6 * dust, dust, offline};
}

function onboard(crew, berths, count, sol, event) {
  assert(crew.length + count <= berths.length, sol, 'incoming residents exceed commissioned beds');
  for (let i = 0; i < count; i++) {
    const home = berths[crew.length];
    crew.push({id: 'C' + String(crew.length + 1).padStart(3, '0'), sol, home, event});
  }
}

// Plants can reduce throughput before production. This is not storage spillage.
function dispatch(rate, demand, cap, open) {
  const target = demand + (cap - open);
  if (!Number.isFinite(target) || target < -EPS) throw Error('invalid plant setpoint');
  return Math.min(rate, Math.max(0, target));
}

// All ten accounting terms are explicit. A negative stock is a hard error.
// A spill is posted only for actual material or energy already produced.
function account(sol, resource, open, produced, demand, cap,
                 {delivered = 0, recycled = 0, used, projection} = {}) {
  const available = open + delivered + produced + recycled;
  if (used === undefined) used = Math.min(demand, available);
  const loss = 0;
  const balance = projection ? projection.balance : available - used - loss;
  const spill = cap === null ? 0 : Math.max(0, balance - cap);
  const close = balance - spill;
  const shortfall = projection ? projection.shortfall : demand - used;
  if (projection) {
    // EPS is only a conservation check on the rounded public fields.
    // The allocation witness has already decided both signs exactly.
    assert(resource === 'water' && Math.abs(available-used-loss-balance) <= EPS &&
      Math.abs(demand-used-shortfall) <= EPS, sol, 'water projection failed to reconcile');
  }
  const entry = {open, delivered, produced, recycled, demand, used, loss, spill, close, shortfall, cap};
  for (const [key, quantity] of Object.entries(entry))
    assert(quantity === null || (Number.isFinite(quantity) && quantity >= 0),
           sol, `${resource}.${key} invalid (${quantity})`);
  assert(cap === null || close <= cap + EPS, sol, resource + ' overflow');
  return entry;
}

// Internal resident circulation can only recycle the fraction actually delivered.
// The greenhouse receives its net top-up first, including before first harvest.
function distributeWater(open, produced, residents, crops, r) {
  const available = open + produced;
  const waterGreenhouseUsed = Math.min(crops, available);
  const net = available - waterGreenhouseUsed;
  let waterResidentUsed = r === 1 ? residents : Math.min(residents, net / (1 - r));
  // If binary division rounded UP by an ulp, tighten the actual delivery.
  // Never round a negative closing balance up to zero.
  if (available + r * waterResidentUsed < waterGreenhouseUsed + waterResidentUsed) {
    const adjustment = 4 * Number.EPSILON * (available + waterResidentUsed) / (1 - r);
    waterResidentUsed -= Math.min(waterResidentUsed, adjustment);
  }
  return {waterResidentUsed, waterGreenhouseUsed};
}

export function simulate(endSol = 1000, recovery = RECOVERY) {
  if (!Number.isSafeInteger(endSol) || endSol < 1 || endSol > 1000)
    throw RangeError('endSol must be an integer from 1 to 1000');
  if (!Number.isFinite(recovery) || recovery < 0 || recovery > 1)
    throw RangeError('recovery must be a number from 0 to 1');

  const {modules, events} = manifest(endSol);
  const days = [], crew = [], berths = [], installed = [];
  const counts = {T: 0, H: 0, G: 0, I: 0, O: 0, P: 0, L: 0, D: 0, B: 0};
  let stock = {...INITIAL};
  const checkWater = waterBoundary(recovery, INITIAL.water);
  let feasible = true;
  const cumulativeShortfall = {oxygen: 0, water: 0, food: 0, energy: 0};
  for (let sol = 1; sol <= endSol; sol++) {
    const firstNew = installed.length;
    while (installed.length < modules.length && modules[installed.length].sol === sol) {
      const m = modules[installed.length];
      installed.push(m);
      counts[m.type]++;
      const beds = m.type === 'T' ? 4 : m.type === 'H' ? 12 : 0;
      for (let i = 0; i < beds; i++) berths.push(m.id);
    }
    const active = installed.map(m => m.id);
    const liveEvents = events.filter(e => e.start <= sol && sol <= e.end);
    const firstArrival = crew.length;
    let deliveredFood = 0;
    if (sol === 1) onboard(crew, berths, 4, sol, 'INITIAL');
    for (const e of liveEvents) {
      assert(e.targets.every(id => active.includes(id)), sol, 'uncommissioned target ' + e.id);
      if (e.kind === 'supply' && e.start === sol) {
        onboard(crew, berths, e.people, sol, e.id);
        deliveredFood += e.food;
      }
    }
    const population = crew.length, moduleCount = active.length;
    const {ls, temp, dust, offline} = conditions(sol, liveEvents);
    const online = {...counts};
    for (const id of offline) online[id[0]]--;
    const mature = installed.filter(m => m.type === 'G' && sol - m.sol >= 35 &&
                                             !offline.includes(m.id)).length;
    const oxygenCapacity = online.O * HOURS;
    const waterCapacity = online.I * 32;
    const oxygenCap = 260 + 180 * counts.O;
    const waterCap = 800 + 400 * counts.I;
    const energyCap = 1200 + 1200 * counts.P;
    const oxygenDemand = population * .83 * EARTH_DAYS;
    const waterResidents = 20 * population;
    const waterCrops = 1.5 * online.G;
    const waterNet = waterResidents * (1 - recovery) + waterCrops;
    const oxygenOutput = dispatch(oxygenCapacity, oxygenDemand, oxygenCap, stock.oxygen);
    const plannedWater = dispatch(waterCapacity, waterNet, waterCap, stock.water);
    const allocation = distributeWater(stock.water, plannedWater, waterResidents, waterCrops, recovery);
    const projection = checkWater(stock.water, plannedWater, waterResidents, waterCrops,
                                  waterCapacity, waterCap, allocation);
    const waterOutput = projection?.produced ?? plannedWater;
    const {waterResidentUsed, waterGreenhouseUsed} = projection ?? allocation;

    const basePower = online.P * 40 * HOURS * .86;
    const solar = online.P * 200 * .22 * 2.6 * (1 - dust);
    const powerLoads = {
      residents: (33 + 13 * dust) * population, standby: 6 * moduleCount,
      greenhouse: 120 * online.G, oxygen: 12 * oxygenOutput, water: 2.2 * waterOutput,
    };
    const powerDemand = Object.values(powerLoads).reduce((sum, x) => sum + x, 0);
    const harvest = mature * 2 * RATION * (1 - .45 * dust);
    const ledger = {
      oxygen: account(sol, 'oxygen', stock.oxygen, oxygenOutput, oxygenDemand, oxygenCap),
      water: account(sol, 'water', stock.water, waterOutput, waterResidents + waterCrops, waterCap,
                     {used: waterResidentUsed + waterGreenhouseUsed,
                      recycled: projection?.recycled ?? waterResidentUsed * recovery, projection}),
      food: account(sol, 'food', stock.food, harvest, population * RATION, null,
                    {delivered: deliveredFood}),
      energy: account(sol, 'energy', stock.energy, basePower + solar, powerDemand, energyCap),
    };
    for (const [key, row] of Object.entries(ledger)) {
      cumulativeShortfall[key] += row.shortfall;
      if (row.shortfall > 0) feasible = false;
      stock[key] = row.close;
    }
    if (recovery === RECOVERY)
      assert(feasible, sol, 'baseline unmet demand ' + JSON.stringify(cumulativeShortfall));
    const margins = {
      beds: berths.length - population, oxygen: oxygenCapacity - oxygenDemand,
      water: waterCapacity - waterNet, food: harvest - ledger.food.demand,
      energy: ledger.energy.produced - powerDemand,
    };
    days.push({
      sol, population, beds: berths.length, moduleCount, active, offline,
      eventIds: liveEvents.map(e => e.id), ls, temp, dust, solar, basePower, mature,
      oxygenCapacity, waterCapacity, ledger,
      commissioned: active.slice(firstNew), arrivals: crew.slice(firstArrival).map(c => c.id),
      waterResidentUsed, waterGreenhouseUsed, powerLoads, margins, feasible,
      cumulativeShortfall: {...cumulativeShortfall},
    });
  }
  return {days, modules, events, crew, seed: SEED, recovery};
}
