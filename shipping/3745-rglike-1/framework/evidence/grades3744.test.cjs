'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {buildClientGrades}=require('../generation/client-grades.cjs');
const {gradeReport}=require('./grades3744.cjs');
const plan={matchKey:'ab'.repeat(16),generation:2};
const requests={ruins:{chest:2021},crypt:{boss:2022}};
const catalog={...buildClientGrades(requests),requests};
const slot=(floor,source)=>catalog.resources[floor].findIndex(r=>r.source===source && r.grade);
function sample(updates) {
    const raw=Buffer.alloc(1552);
    for(const [floor,i,count,grade] of updates)
        raw.writeUInt32LE(count*65536+grade,4*(i+(floor==='ruins'?0:194)));
    return {grades:{...plan,catalog:catalog.catalogHash.slice(0,8),observations:raw.toString('base64')}};
}
test('3744 selector summaries use the latest scoped sample, separate fixed entries, and keep missing evidence unknown',()=>{
    const fixed=catalog.resources.crypt.findIndex(r=>r.grade===0);
    assert(fixed>=0);
    const first=sample([['ruins',slot('ruins','chest'),1,2021]]);
    const next=sample([['ruins',slot('ruins','chest'),4,2021],['crypt',slot('crypt','boss'),1,2022],
        ['crypt',fixed,2,0],['ruins',193,3,3021]]);
    const other={grades:{...next.grades,generation:3}};
    const r=gradeReport(plan,[first,next,other],catalog,true);
    assert.equal(r.status,'partial');
    assert.equal(r.samples,2);
    assert.deepEqual(r.floors.ruins.sources.chest.actual,{2021:4});
    assert.deepEqual(r.floors.crypt.sources.boss.actual,{2022:1});
    assert.equal(r.floors.crypt.sources.monster.fixedCalls,2);
    assert.equal(r.floors.crypt.sources.monster.actual,null);
    assert.equal(r.floors.ruins.unclassified.loot.calls,3);
    assert.equal(r.floors.crypt.sources.chest.selectorCalls,0);
    assert.equal(gradeReport(plan,[other],catalog).floors,null);
    assert.equal(gradeReport(plan,[next],null).status,'not-recorded');
    assert.equal(gradeReport(plan,[next],{...catalog,resources:{}}).status,'invalid-catalog');
});
test('mismatches, incomplete samples, other plans and catalog changes cannot produce a pass',()=>{
    for(const grade of [0,3021,65535]){
        const wrong=sample([['ruins',slot('ruins','chest'),3,grade]]);
        assert.equal(gradeReport(plan,[wrong],catalog).status,'grade-mismatch');
        for(const patch of [{observations:'bad'},{matchKey:'01'.repeat(16)},{catalog:'unknown'}]){
            assert.equal(gradeReport(plan,[{grades:{...wrong.grades,...patch}}],catalog).floors,null);
        }
    }
});
