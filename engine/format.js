/** Stable projections, shared by export and the read-only rebuild checks. */
export const RESOURCES = ['oxygen', 'water', 'food', 'energy'];
export const TERMS = ['open', 'delivered', 'produced', 'recycled', 'demand', 'used',
                      'loss', 'spill', 'close', 'shortfall', 'cap'];
const DAY_FIELDS = ['sol', 'population', 'beds', 'moduleCount', 'active', 'offline', 'eventIds',
                    'ls', 'temp', 'dust', 'solar', 'basePower', 'mature', 'oxygenCapacity', 'waterCapacity'];
const PROCESS_FIELDS = ['commissioned', 'arrivals', 'waterResidentUsed', 'waterGreenhouseUsed', 'feasible'];

function cell(value) {
  if (value == null) return '';
  const raw = Array.isArray(value) ? value.join('|') : String(value);
  return /[,"\r\n]/.test(raw) ? '"' + raw.replaceAll('"', '""') + '"' : raw;
}

function csv(rows, columns) {
  const lines = [columns.join(',')];
  for (const row of rows) lines.push(columns.map(key => cell(row[key])).join(','));
  return lines.join('\r\n') + '\r\n';
}

function flatten(day) {
  const row = Object.fromEntries(DAY_FIELDS.map(key => [key, day[key]]));
  for (const key of RESOURCES)
    for (const term of TERMS) row[key + '_' + term] = day.ledger[key][term];
  for (const key of PROCESS_FIELDS) row[key] = day[key];
  for (const group of ['powerLoads', 'margins', 'cumulativeShortfall'])
    for (const [key, value] of Object.entries(day[group])) row[group + '_' + key] = value;
  return row;
}

function stateJson(state) {
  // One row per entity, so that prefix changes are visible in ordinary git diffs.
  const entries = Object.entries(state).map(([key, value]) => {
    const body = Array.isArray(value)
      ? '[\n' + value.map(row => '    ' + JSON.stringify(row)).join(',\n') + '\n  ]'
      : JSON.stringify(value);
    return '  ' + JSON.stringify(key) + ': ' + body;
  });
  return '{\n' + entries.join(',\n') + '\n}\n';
}

export function artifacts(state) {
  const rows = state.days.map(flatten);
  return {
    'ledger.csv': csv(rows, Object.keys(rows[0])),
    'crew.csv': csv(state.crew, ['id', 'sol', 'home', 'event']),
    'modules.csv': csv(state.modules, ['id', 'type', 'sol', 'name']),
    'events.csv': csv(state.events, ['id', 'kind', 'start', 'peak', 'end', 'targets',
                                     'title', 'description', 'people', 'food', 'peakDust']),
    'state.json': stateJson(state),
  };
}

export function summary(state) {
  const end = state.days.at(-1);
  return {
    through: end.sol, days: state.days.length, population: end.population,
    beds: end.beds, modules: end.moduleCount, events: state.events.map(e => e.id),
    close: Object.fromEntries(RESOURCES.map(key => [key, end.ledger[key].close])),
    minimumClose: Object.fromEntries(RESOURCES.map(key => [key,
      Math.min(...state.days.map(d => d.ledger[key].close))])),
    outages: state.days.filter(d => d.offline.length).map(d => [d.sol, d.offline]),
    margins: end.margins, cumulativeShortfall: end.cumulativeShortfall, feasible: end.feasible,
  };
}
