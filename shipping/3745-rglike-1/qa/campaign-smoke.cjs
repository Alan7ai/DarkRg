'use strict';
// Protocol and state machine, without UE or the player profile.
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path');
const {createHash}=require('node:crypto');
const {quiet,input}=require('../../../tools/dungeon-lab/fixtures.cjs');
const regressions=require('../../../research/evidence/dungeon-lab-20261219/sweep.json').replayed.rows;
const {createPlan,DungeonSession}=require('../framework/core/session.cjs');
const {three}=require('../framework/layout/campaign.cjs');
const {normalRequests,SOURCE_NAMES}=require('../framework/generation/grades.cjs');
const {eventsFor}=require('../framework/core/bridge.cjs');
const {encodeSlot,decodeSlot}=require('../framework/layout/slot.cjs');
const {buildLayout,NATIVE_LAYOUT_3745}=require('../framework/layout/publish.cjs');
quiet();
const count=Number(process.argv[2]||512);
assert(Number.isSafeInteger(count)&&count>0&&count<=16384);
assert(process.argv.length<=4 && (!process.argv[3] || process.argv[3]==='--normal'));
const normal=process.argv[3]==='--normal';
const layout=normal ? {...NATIVE_LAYOUT_3745,dungeonDifficulty:'normal'} : NATIVE_LAYOUT_3745;
const expected=normal ? {ruins:2021,crypt:2022,inferno:2023} : {ruins:3021,crypt:3022,inferno:3023};
const stats={scope:'isolated-plans-and-simulated-actors',legacyFailures:[],requested:count,
    expected,verifiedGradeSources:0,
    done:0,stairs:0,red:0,blue:0,death:0,arrivals:0,slots:0,doors:0,slowestMs:0,searchAttempts:{},started:new Date()};
const digest=createHash('sha256');
const player={characterId:'Local',pawn:'Body',controller:'Controller',playerState:'State'};
function runPlan(plan,matchId,round,variant){
    const sim=new DungeonSession({plan,matchId,round,player});
    const arrive=name=>{
        const token=sim.pending;
        assert.equal(token.name,name);
        const landing={owner:name,grounded:true,operable:true,streams:[name]};
        assert(!sim.land(token,{...player,pawn:'Other'},landing));
        assert(sim.land(token,player,landing));
        stats.arrivals++;
        while(sim.retiring.length){
            const {ticket,handle}=sim.retiring[0];
            const clear={registered:false,liveObjects:0};
            assert(!sim.confirmUnload(ticket,handle,clear));
            assert(sim.confirmUnload(ticket,handle,clear));
        }
        for(const m of sim.active.floor?.modules||[])assert(sim.loadModule(token,m.instanceId,m.layers));
        return token;
    };
    for(const [i,name] of ['ruins','crypt'].entries()){
        const token=arrive(name), floor=sim.active.floor;
        assert.equal(sim.active.doors.size,floor.boundaries.reduce((n,b)=>n+b.doors.length,0));
        const descent=floor.exits.find(g=>g.kind==='down');
        const stairs=Boolean((variant&(1<<i))&&descent);
        const point=stairs?descent:floor.modules.find(m=>m.portal?.color==='red').portal;
        const scope=sim.active.gates.get(point.id).scope;
        if(stairs){
            sim.tick(sim.now+59.99);
            assert(!sim.activate(scope,point.id));
            sim.tick(sim.now+0.02);
            stats.stairs++;
        }else stats.red++;
        assert(sim.activate(scope,point.id));
        assert(!sim.activate(scope,point.id));
        const room='transit'+(i+1), visit=arrive(room);
        assert(!sim.loadModule(token,scope.instanceId,scope.handles));
        const request={owner:room,key:'F',actor:'NPC-'+room,box:'Box-'+room,width:6,height:5};
        if(i===1)assert(!sim.interact(visit,{...request,box:'Box-transit1'}));
        assert(sim.interact(visit,request));
        assert(sim.closePanel(visit));
        assert(sim.interact(visit,request));
        sim.tick(sim.active.deadline-0.05);
        const seal={...sim.roomKey(),sealed:true,pendingInventory:false};
        assert(!sim.sealed(visit,seal));
        sim.tick(sim.active.deadline);
        assert(!sim.interact(visit,request));
        assert(!sim.sealed(visit,{...seal,roomVisit:i}));
        assert(!sim.sealed(visit,{...seal,pendingInventory:true}));
        assert(!sim.sealed(visit,{...seal,matchId:'old'}));
        assert(sim.sealed(visit,seal));
        assert(!sim.sealed(visit,seal));
    }
    const token=arrive('inferno');
    const gate=[...sim.active.gates.values()].find(g=>g.point.color==='blue');
    assert(gate);
    if(variant%5===0){
        assert(sim.playerHealth(token,player,5,0));
        assert(!sim.activate(gate.scope,gate.point.id));
        assert.equal(sim.events.filter(e=>e.kind==='death').length,1);
        assert.equal(sim.events.filter(e=>e.kind==='extract').length,0);
        stats.death++;
    }else{
        assert(sim.activate(gate.scope,gate.point.id));
        assert(!sim.activate(gate.scope,gate.point.id));
        const receipt={...sim.extraction,accepted:true};
        assert(!sim.receipt({...receipt,visit:3}));
        assert(sim.receipt(receipt));
        assert(!sim.receipt(receipt));
        assert.equal(sim.events.filter(e=>e.kind==='settled').length,1);
        stats.blue++;
    }
}
function attempt(k,regression){
    const started=performance.now();
    const built=regression?.pool==='full'?null:buildLayout(input(k),undefined,layout);
    const plan=built?createPlan({published:built.plan}):createPlan({seed:regression.seed,campaign:three,
        grades:normal ? normalRequests : {}});
    if(built)assert.equal(plan.dungeonDifficulty,normal?'normal':undefined);
    const attempts=plan.floors.ruins.diagnostics.failedAttempts.length+1;
    stats.searchAttempts[attempts]=(stats.searchAttempts[attempts]||0)+1;
    if(regression){
        assert.equal(plan.seed,regression.seed);
        // The 2026-12-19 sweep used a two-floor pool. Check the same seeds
        // against the current 3745 three-floor rooms, independent of tier.
        const baseSession=require('../../3745/framework/core/session.cjs');
        const baseLayout=require('../../3745/framework/layout/publish.cjs');
        const baseCampaign=require('../../3745/framework/layout/campaign.cjs');
        const reference=baseSession.createPlan(regression.pool==='full'
            ? {seed:regression.seed,campaign:baseCampaign.three}
            : {published:baseLayout.buildLayout(input(k),undefined,baseLayout.NATIVE_LAYOUT_3745).plan});
        assert(attempts<=regression.attempt);
        assert.deepEqual(plan.transits,reference.transits);
        for(const id of three.order) {
            const {levels:referenceBands,...original}=reference.floors[id];
            const {levels:actualBands,...actual}=plan.floors[id];
            assert.deepEqual(actual,original);
            if(!normal)assert.deepEqual(actualBands,referenceBands);
        }
        stats.legacyFailures.push({i:k,pool:regression.pool,seed:plan.seed,attempts});
    }
    digest.update(plan.sha256);
    const match=built?.plan.matchKey||plan.sha256.slice(0,32);
    for(const [name,floor] of Object.entries(plan.floors)){
        const rooms=floor.modules;
        for(const source of SOURCE_NAMES){
            assert.equal(floor.levels.sources[source].resolved,expected[name],name+'/'+source);
            stats.verifiedGradeSources++;
        }
        assert.equal(floor.seed,plan.seed);
        assert.equal(rooms.filter(m=>m.boss).length,1);
        assert.equal(new Set(rooms.map(m=>m.moduleId)).size,rooms.length);
        assert.equal(new Set(rooms.flatMap(m=>m.cells.map(x=>JSON.stringify(x)))).size,25);
        assert(floor.diagnostics.connectedByPairedDoorSlots);
        const {red,blue,roomsWithoutPortal}=floor.diagnostics.generalPortalCounts;
        assert.equal(red+blue+roomsWithoutPortal,rooms.length);
        if(name==='inferno'){
            assert.equal(blue,24);
            assert.equal(red,0);
            assert.equal(floor.exits.length,0);
            assert.equal(floor.route.down,null);
        }else assert(Math.abs(red-blue)<=1);
        if(name==='ruins')continue;
        const rows=eventsFor(plan,match,k+1,name);
        assert.deepEqual(decodeSlot(encodeSlot(rows)),rows);
        const doors=floor.boundaries.reduce((n,b)=>n+b.doors.length,0);
        assert.equal(+rows[54],doors);
        // A multi-cell room is referenced from every occupied grid cell.
        const starts=rows.slice(29,54).map(x=>x.split('|')).filter(x=>x[15]!=='-');
        assert.equal(starts.length,rooms.find(m=>m.instanceId===floor.spawn.instanceId).cells.length);
        assert(starts.every(row=>row[0]===floor.spawn.instanceId&&row[15]===floor.spawn.actorName));
        stats.slots++;stats.doors+=doors;
    }
    stats.slowestMs=Math.max(stats.slowestMs,Math.round(performance.now()-started));
    runPlan(plan,match,k+1,k);
    stats.done++;
}
for (const row of regressions)attempt(row.i,row);
for(let i=0;i<count;i++)attempt(i*983+2745);
stats.finished=new Date();
stats.sha256=digest.digest('hex');
const name=path.join(__dirname,'evidence',(normal?'campaign-normal-':'campaign-')+count+'.json');
fs.writeFileSync(name,JSON.stringify(stats,null,2)+'\n');
console.log({...stats,legacyFailures:stats.legacyFailures.length});
