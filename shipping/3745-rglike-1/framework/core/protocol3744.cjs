'use strict';
// The current UE reader and the first-floor data consumer have a fixed
// geometry and route. Approve a new default only with a matching reader.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {standard,three}=require('../layout/campaign.cjs');
const grid=require('./grid.json');
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
// Both route contracts now include the second Ruins boss (Banshee) in
// their grade sources. Grid, travel, slot schema and timers are unchanged.
const releasedContract='976df08c4220e2b6d3a9be7db759ccf2537abee19b75637ddef4b706559b6df5';
const contract=hash([standard,grid]);
function checkAdapter(plan) {
    if(plan.schema===2)return checkThree(plan);
    assert.equal(contract,releasedContract,'Reader and standard campaign need a compatibility review');
    const {sha256,...body}=plan;
    assert.equal(sha256,hash(body),'Scene payload has changed after planning');
    assert.deepEqual(Object.keys(plan.floors),standard.order,'Unsupported floor order');
    assert.deepEqual(Object.keys(plan.transits),standard.order.map(k=>standard.floors[k].route.down),'Unexpected transit order');
    for(const [i,name] of standard.order.entries()){
        const floor=plan.floors[name],spec=standard.floors[name],route=spec.route;
        assert(floor.floor===name && floor.seed===plan.seed && floor.cellPitch===spec.pitch && !floor.geometry,
            'Unsupported geometry or mixed seed');
        assert.deepEqual(floor.grid,spec.grid,'Unexpected grid');
        assert.deepEqual(floor.route,route,'Unexpected transit route');
        assert(floor.exits.length>0 && floor.exits.every(e=>e.opensAfterSeconds===spec.stairSeconds),
            'Different stair timer');
        assert.deepEqual(plan.transits[route.down],{name:route.down,asset:route.transitPackage,duration:spec.transitSeconds,
            roomVisit:i+1,from:name,target:route.targetFloor,inventory:[6,5]},'Different room protocol');
    }
}
function checkThree(plan){
    assert.equal(hash([three,grid]),'d789b1f960c67212b91b0bd986d192c3bb490d8027f9635ff08235c2ebae6fee',
        'Review the three-floor client geometry and room bindings before publishing');
    const {sha256,...body}=plan;
    assert.equal(sha256,hash(body),'Scene payload has changed after planning');
    assert.equal(plan.entry,three.entry);
    assert.deepEqual(Object.keys(plan.floors),three.order);
    assert.deepEqual(Object.keys(plan.transits),['transit1','transit2']);
    for(const [i,key] of three.order.entries()){
        const p=plan.floors[key], spec=three.floors[key],route=spec.route;
        assert(p.floor===key && p.seed===plan.seed && p.cellPitch===spec.pitch);
        assert.deepEqual(p.grid,spec.grid);
        assert.deepEqual(p.route,route);
        if(p.geometry)assert.deepEqual(p.geometry,{gridYaw:spec.gridYaw,navigation:spec.navigation,source:key});
        else assert.equal(key,'ruins');
        assert.equal(p.modules.filter(m=>m.boss).length,1);
        assert(p.exits.every(e=>e.opensAfterSeconds===spec.stairSeconds));
        if(route.down===null){
            assert.equal(key,'inferno');
            assert(p.modules.some(m=>m.portal) && p.modules.every(m=>!m.portal||m.portal.color==='blue'));
            assert(p.exits.every(e=>e.kind==='escape'));
        }else{
            assert(p.exits.length>0);
            assert.deepEqual(plan.transits[route.down],{name:route.down,asset:route.transitPackage,
                duration:spec.transitSeconds,roomVisit:i+1,from:key,target:route.targetFloor,inventory:[6,5]});
        }
    }
}
module.exports={checkAdapter,contract,releasedContract};
