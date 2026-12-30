'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {groups,shrineCount}=require('./catalog.cjs');
const {review}=require('./review.cjs');
const proof=fs.readFileSync(process.argv[2],'utf8').match(/^OBS ([0-9a-f]+)\r?$/m);
assert(proof);
const data=Buffer.from(proof[1],'hex');
const plan={seed:'18446744073709551615',matchKey:'match',generation:1};
for(const floor of ['ruins','crypt','inferno'])
  plan[floor]={modules:groups.filter(g=>g.floor===floor).map(g=>({layers:{[g.layer]:g.path}}))};
assert.equal(data.length,groups.length*4);
// Same seed as the release that introduced shrine selection.
const prior=fs.readFileSync(require.resolve('../evidence/sort-20261220/shrine-selector.txt'),'utf8')
  .match(/^OBS ([0-9a-f]+)\r?$/m);
assert.equal(data.subarray(0,shrineCount*4).toString('hex'),prior[1]);
const row=(bytes,generation=1)=>({grades:{matchKey:'match',generation,
  shrineGroups3745:bytes.subarray(0,shrineCount*4).toString('base64'),
  chestGroups3745:bytes.subarray(shrineCount*4).toString('base64')}});
const old=row(data);
delete old.grades.chestGroups3745;
assert.equal(review(plan,[old]).complete,shrineCount);
assert.equal(review(plan,[old]).missing,groups.length-shrineCount);
const full=review(plan,[row(data)]);
assert.equal(full.complete,groups.length);
assert.equal(full.conflicts.length,0);
assert.equal(review(plan,[row(data,2)]).missing,groups.length);
assert.equal(review(plan,[{}]).missing,groups.length);
const partial=Buffer.from(data);
partial[0]=partial[1];partial[2]=0;
assert.equal(review(plan,[row(partial)]).partial,1);
const duplicate=Buffer.from(data);
duplicate[1]|=duplicate[2];
assert.equal(review(plan,[row(duplicate)]).conflicts.length,1);
assert.throws(()=>review(plan,[row(data.subarray(1))]));
const duplicateChest=Buffer.from(data);
duplicateChest[shrineCount*4+1]|=duplicateChest[shrineCount*4+2];
assert.equal(review(plan,[row(duplicateChest)]).conflicts.length,1);
console.log(groups.length+' groups matched the C++ fixture. Legacy, partial, conflicting, wrong-generation, malformed and missing samples distinguished.');
