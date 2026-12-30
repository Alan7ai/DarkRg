'use strict';
const assert=require('node:assert/strict');
const {buildClientGrades}=require('../../framework/generation/client-grades.cjs');
const {normalBands:floorBands,normalRequests}=require('../../framework/generation/grades.cjs');

// The native grade tables already cover all three floors. Only the requested
// tier differs from 3745. Preserve every authored fixed variant and row index,
// including spawners with several possible drop sources.
function roguelikeGrades(){
    const requests=normalRequests;
    const rgl=buildClientGrades(requests);
    const ordinary=buildClientGrades();
    for(const [floor,band] of Object.entries(floorBands)){
        const items=rgl.resources[floor];
        assert.equal(items.length,ordinary.resources[floor].length);
        for(const [i,row] of items.entries()){
            const original=ordinary.resources[floor][i];
            assert.deepEqual(row,{...original,grade:original.grade===0?0:band});
        }
        assert.equal(Object.keys(rgl.settings[floor]).length,8);
        assert(Object.values(rgl.settings[floor]).every(value=>value===band));
    }
    return {...rgl,requests};
}
if(require.main===module)process.stdout.write(JSON.stringify(roguelikeGrades())+'\n');
module.exports={roguelikeGrades,floorBands};
