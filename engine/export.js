import {readFileSync, existsSync, mkdirSync, renameSync, writeFileSync, rmSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {deepStrictEqual, ok} from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {simulate} from './index.js';
import {artifacts, summary} from './format.js';

const argv = process.argv.slice(2);
if (argv.length !== 1 || !/^[1-9][0-9]{0,3}$/.test(argv[0]) || Number(argv[0]) > 1000)
  throw RangeError('Usage: node engine/export.js <1..1000>');
const through = Number(argv[0]);
const folder = fileURLToPath(new URL('../data/', import.meta.url));
const statePath = join(folder, 'state.json');
const previous = existsSync(statePath) ? JSON.parse(readFileSync(statePath, 'utf8')) : null;
const oldEnd = previous?.days?.length ?? 0;
ok(oldEnd <= through, 'Refusing to truncate an existing run. Rebuild a shorter prefix in an empty data directory.');
const state = simulate(through);
if (previous) {
  ok(oldEnd > 0 && previous.days.at(-1).sol === oldEnd, 'Incomplete prior checkpoint');
  for (const key of ['seed', 'recovery']) deepStrictEqual(previous[key], state[key], key);
  for (const key of ['days', 'modules', 'crew', 'events']) {
    const fullPrefix = state[key].filter(item => (item.sol ?? item.start) <= oldEnd);
    deepStrictEqual(previous[key].length, fullPrefix.length, 'Prior prefix length changed: ' + key);
    fullPrefix.forEach((item, i) => deepStrictEqual(previous[key][i], item, `${key}[${i}] drift`));
  }
}
const files = artifacts(state);
mkdirSync(folder, {recursive: true});
const written = {}, pending = [];
try {
  // Prepare every file first. Rename the JSON checkpoint last. A retry may safely
  // rebuild projections after interruption without touching an older valid prefix.
  for (const [name, contents] of Object.entries(files)) {
    const path = join(folder, name), temp = path + '.' + process.pid + '.tmp';
    const sha256 = createHash('sha256').update(contents).digest('hex');
    if (existsSync(path) && readFileSync(path, 'utf8') === contents) {
      written[name] = {sha256, changed: false};
      continue;
    }
    pending.push({name, path, temp});
    writeFileSync(temp, contents, {encoding: 'utf8', flush: true});
    deepStrictEqual(readFileSync(temp, 'utf8'), contents, name + ' write failure');
    written[name] = {sha256, changed: true};
  }
  for (const {path, temp} of pending) renameSync(temp, path);
} finally {
  for (const {temp} of pending) rmSync(temp, {force: true});
}
for (const [name, contents] of Object.entries(files))
  deepStrictEqual(readFileSync(join(folder, name), 'utf8'), contents, name + ' readback failure');
console.log(JSON.stringify({prefixVerified: oldEnd, ...summary(state), files: written}, null, 2));
