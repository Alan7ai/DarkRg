'use strict';
// Archive-only check. No client process access, commands or database.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {groups,shrineCount} = require('./catalog.cjs');
const u64 = x=>BigInt.asUintN(64,x);
function pick(seed,index,count) {
  const n=BigInt(count);
  let v=u64(BigInt(seed) ^ (0xd6e8feb86659fd93n*BigInt(index+1)));
  for(;;) {
    v=u64(v+0x9e3779b97f4a7c15n);
    let x=u64((v^(v>>30n))*0xbf58476d1ce4e5b9n);
    x=u64((x^(x>>27n))*0x94d049bb133111ebn);
    x^=x>>31n;
    if (x >= u64(-n)%n) return Number(x%n);
  }
}
function review(plan,log) {
  const samples=log.map(e=>e.grades).filter(g=>g && g.matchKey===plan.matchKey &&
    g.generation===plan.generation && typeof g.shrineGroups3745==='string')
    .map(g=>{
      const original=Buffer.from(g.shrineGroups3745,'base64');
      assert.equal(original.length,shrineCount*4);
      // bb1a05f6 did not sample the extra groups. Keep their evidence missing.
      if(g.chestGroups3745===undefined) return original;
      const extra=Buffer.from(g.chestGroups3745,'base64');
      assert.equal(extra.length,(groups.length-shrineCount)*4);
      return Buffer.concat([original,extra]);
    });
  const result={generation:plan.generation, samples:samples.length, planned:0, complete:0,
    missing:0, partial:0, conflicts:[], observed:[]};
  const last=samples.at(-1);
  for (const [i,g] of groups.entries()) {
    const inPlan=plan[g.floor]?.modules.some(m=>m.layers[g.layer]===g.path);
    if (inPlan) result.planned++;
    const expected=pick(plan.seed,i,g.candidates.length);
    const marker=g.path.split('/').at(-1)+'.'+g.parent.name;
    if(!last || 4*i>=last.length || !last.readUInt32LE(4*i)) {
      if (inPlan) result.missing++;
      continue;
    }
    const [seen,kept,skipped,unexpected]=last.subarray(i*4,i*4+4);
    const all=(1<<g.candidates.length)-1;
    if(!inPlan || unexpected || (seen & ~all) || (kept & skipped) ||
        (kept & ~(1<<expected)) || (skipped & (1<<expected)) || (kept|skipped)!==seen) {
      result.conflicts.push({marker,seen,kept,skipped,unexpected});
    } else if (seen!==all) result.partial++;
    else result.complete++;
    result.observed.push({marker,seen,kept,skipped,
      selection:kept===1<<expected?g.candidates[expected].kind:null});
  }
  return result;
}
function archive(id) {
  const root=path.resolve(__dirname,'../../runtime/runs');
  const pattern=/^InventoryRoundtrip-\d{8}-\d{9}$/;
  if (id==='latest') id=fs.readdirSync(root).filter(s=>pattern.test(s)).sort().at(-1);
  assert(pattern.test(id));
  const dir=path.join(root,id);
  const load=p=>fs.readFileSync(path.join(dir,p),'utf8').replace(/^\uFEFF/,'');
  const log=load('registry-timeline.jsonl').split(/\r?\n/).filter(Boolean).map(s=>JSON.parse(s));
  const plans=fs.readdirSync(dir).filter(p=>/^dungeon-plan-\d+\.json$/.test(p));
  assert(plans.length);
  return {session:id,rounds:plans.map(p=>review(JSON.parse(load(p)),log))};
}
if(require.main===module) {
  const data=archive(process.argv[2]??'latest');
  console.log(JSON.stringify(data,null,2));
  if(data.rounds.some(r=>r.conflicts.length))process.exitCode=1;
}
module.exports={review,pick};
