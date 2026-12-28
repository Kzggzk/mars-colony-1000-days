// No simulation: assess the routes of installed sites and the EVA stand-off
// of all housing cells in the fixed site plan, regardless of occupation.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {resolve} from 'node:path';
const root=resolve('.'),state=JSON.parse(fs.readFileSync(root+'/data/state.json'));
assert.ok(state.days.length>=400);
const {layout}=await import(root+'/scene/layout.js');
const {service}=await import(root+'/scene/service.js');
// Same router as at the end of 03, applied to 04's 26 known sites.
const {legacy}=JSON.parse(fs.readFileSync('tests/fixtures/routes-0300.json'));
function build(fn){
 const rows={};
 const app=fn({batch(group){return {pipe(a,b,r){if(r===.135)group.push([a[0],a[2],b[0],b[2]])},cube(){},flush(){}}}});
 for(const {id} of state.modules){rows[id]=[];app.connect(rows[id],id)}
 return rows;
}
const current=build(service);
for(const rec of state.modules.filter(r=>r.sol<=300))assert.deepEqual(current[rec.id],legacy[rec.id],rec.id);
const homes=Object.entries(layout).filter(([id])=>id.startsWith('H'));
let closest=Infinity,checked=0;
for(const [id,legs] of Object.entries(current))for(const [a,b,c,d] of legs){
  assert.ok(a===c||b===d);
  const x1=Math.min(a,c)-(a===c?1.23:.115),x2=Math.max(a,c)+(a===c?1.23:.115);
  const z1=Math.min(b,d)-(b===d?1.23:.115),z2=Math.max(b,d)+(b===d?1.23:.115);
  for(const [home,{x,z}] of homes){
    const gap=Math.hypot(Math.max(0,x-6.8-x2,x1-x-6.8),Math.max(0,z+4.2-z2,z1-z-8.78));
    assert.ok(gap>0,id+' crosses '+home+' reserve');checked++;
    closest=Math.min(closest,gap);
  }
}
console.log(JSON.stringify({checked,closest,homes:homes.length,old:legacy.H04,now:current.H04,changed:Object.keys(legacy).filter(id=>JSON.stringify(current[id])!==JSON.stringify(legacy[id]))}));
