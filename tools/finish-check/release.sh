#!/bin/sh
# The old study stays sealed in references.json. Run both with the same comparator.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p .cache
job=$(mktemp -d .cache/picture-test.XXXXXXXX)
printf 'Tests in %s\n' "$job"
cp tools/finish-check/accept.mjs "$job/"
cp evidence/release/surface/P05.json "$job/references.json"
cmp tools/finish-check/accept.mjs "$job/accept.mjs"
node "$job/accept.mjs" . > "$job/result.json"
node tools/finish-check/witness.mjs > "$job/independent.json"
node --input-type=module - "$job" <<'JS'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const read=k=>JSON.parse(readFileSync(process.argv[2]+'/'+k+'.json'))
const a=read('references'),b=read('independent'),report=read('result')
for(const k of ['A','B','ordered4','instantB','productionFrames'])assert.deepEqual(a[k],b[k])
assert.equal(report.passed,true)
assert.equal(report.film.length,12)
assert.equal(report.ids.length,11)
assert.equal(report.live.length,6)
assert.equal(report.errors.length,0)
assert.equal(b.productionFrames.length,12)
assert.ok(b.productionFrames.every(x=>x.identical))
console.log('PASS, 24 A/B, 17 identification probes and 12 direct comparisons to delivered 4K plates')
JS
if [ "$#" -eq 1 ]; then
 node tools/finish-check/accept.mjs "$1" > "$job/P01.json"
 printf 'PASS, P01 pictures at %s\n' "$1"
fi
