'use strict';

const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const {encodeSlot}=require('../layout/slot.cjs');
const {downStairContact,sceneEvidence,layerEvidence,streamEvents}=require('./round3744.cjs');
const {archivedRun,readArchiveReport}=require('../../qa/historical-fixtures.cjs');
const {archivedTransit,report}=readArchiveReport();

test('only a registered down stair counts and a complete nav path does not prove pursuit',()=>{
    const placed='CryptDownStairPlaced=/Game/Fixture_A:PersistentLevel.BP_FixedStairDown_C_3';
    const touched=placed.replace('Placed','Touched');
    assert(!downStairContact([touched,placed]));
    assert(!downStairContact([placed,touched+'9']));
    const r=sceneEvidence([placed,touched,'CryptHallwayProbe= result=agent-complete-path pathLength=986',
        'CryptHallwayProbe= result=missing-foot-projection','CryptHallwayProbe= monster=no-grounded-pawn-within-1200']);
    assert(r.downStairContact);
    assert.equal(r.redContact,null);
    assert.equal(r.hallway.samples,3);
    assert.equal(r.hallway.results['agent-complete-path'],1);
    assert.equal(r.hallway.results['no-nearby-ground-agent'],1);
    assert.equal(r.hallway.pursuitConfirmed,null);
    assert.equal(sceneEvidence([]).firstRoomSeconds,null);
});

test('an extracted round uses its own transit envelope and rejects stale slots and foreign rounds',()=>{
    const dir=fs.mkdtempSync(path.join(os.tmpdir(),'3744-transit-test-'));
    const time=Date.now()-120000;
    const round={matchId:'a',start:time-20000};
    const stamp=new Date(time);
    const write=(name,offset)=>fs.writeFileSync(path.join(dir,name+'-request.json'),JSON.stringify({
        characterId:'fixture',matchId:round.matchId,capture:{capturedAt:new Date(time+offset).toISOString()}}));
    const file=path.join(dir,'crypt-transit-3744.sav');
    try{
        write('entry',-10000);
        write('final',10000);
        const rows=['@room-arrive 6.00','@room-leave 36.02','@crypt-arrive 36.08','CryptStairTouched=97.0'];
        fs.writeFileSync(file,encodeSlot(rows));
        fs.utimesSync(file,stamp,stamp);
        const notes=[];
        assert.deepEqual(archivedTransit(dir,round,notes),rows);
        assert.equal(sceneEvidence(rows).firstRoomSeconds,30.02);
        assert.equal(sceneEvidence(rows).escapeStairContact,true);
        assert.deepEqual(notes,[]);
        assert.deepEqual(archivedTransit(dir,{...round,matchId:'b'},notes),[]);
        write('final',-3000);
        assert.deepEqual(archivedTransit(dir,round,notes),[]);
        assert.deepEqual(notes,Array(2).fill('unbound-archived-transit'));
    }finally{
        for (const f of [file,path.join(dir,'entry-request.json'),path.join(dir,'final-request.json')]) {
            if(fs.existsSync(f))fs.unlinkSync(f);
        }
        fs.rmdirSync(dir);
    }
});

test('level timing slices are grouped by round, exact layer and UE instance',()=>{
    const plan={ruins:{modules:[]},crypt:{modules:[{instanceId:'a',layers:{D:'/Game/A_D'}}]}};
    const row=(sec,id)=>'[2026.12.17-17.59.'+sec+':012][  1]LogStreaming: Display: UWorld::AddToWorld: routing Initialize on actors for /Game/A_D_LevelInstance_'+id+' took 5 ms';
    const events=streamEvents([row('01',1),row('02',1),row('03',2),row('04',3)].join('\n'));
    const start=Date.parse('2026-12-17T17:59:01Z');
    const first=layerEvidence(plan,events,start,start+2000).crypt;
    assert.equal(first.observedLayers,1);
    assert.deepEqual(first.repeatLoads,[]);
    assert.deepEqual(layerEvidence(plan,events,start,start+3000).crypt.repeatLoads,[{owner:'a',layer:'D',instances:2}]);
    assert.equal(first.interactionStateRestored,null);
});

test('successful second visit alone is not double shipment acceptance',()=>{
    const run=report(archivedRun());
    assert(run.exit.clientRestored);
    const r=run.rounds[0];
    assert.equal(r.visitIsolation.status,'not-observed');
    assert.equal(r.settlement,null);
    assert.equal(r.scenes.redContact,true);
    assert.equal(r.scenes.secondRoomLanding,true);
    assert.equal(r.scenes.secondRoomSeal,true);
    assert.equal(r.layers.crypt.observedLayers,18);
    assert.equal(r.layers.crypt.repeatLoads.length,0);
    assert.equal(r.grades.status,'not-recorded');
});
