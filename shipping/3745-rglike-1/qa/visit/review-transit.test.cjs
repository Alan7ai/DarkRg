'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {review, panelEvents, panels, inferno, transit} = require('./review-transit.cjs');
const key = 'a'.repeat(32), foreign = 'b'.repeat(32);
const line = (ms, frame, message) =>
    '[2026.12.19-14.06.' + (30+Math.floor(ms/1000)) + ':' + String(ms%1000).padStart(3,'0') + ']['+frame+']'+message;
const ui = (ms,frame) => line(ms,frame,'LogUIActionRouter: Display: Applying input config for leaf-most node [InventoryPage]');
const panel = (ms, frame, stage, k = key) => line(ms,frame,
    'LogBlueprintUserMessages: [BP_DNDTransit3723_C_123] DND_VISIT_PANEL3744 visit=2 match='+k+
    ' stage='+stage+' permit=true verified='+(stage === 'mounted')+' target=PRIVATE class=PRIVATE');
const summarize = (log, trace = null) => panels(panelEvents(log.join('\r\n')), key, trace).rooms[1];
const ability = (stage, visit=2, match=key) => line(4,3,
    'LogBlueprintUserMessages: [BP_DNDTransit3723_C_123] DND_COURIER_ABILITY3745 stage='+stage+
    ' match='+match+' visit='+visit);

test('only same-frame pre-activation, no double counting between two F presses', () => {
    const room = summarize([ui(0,1),ui(1,2),panel(2,2,'interaction'),ui(3,3),ui(5,4),
        panel(6,4,'interaction'),panel(8,5,'mounted'),ui(9,6)],
        [{visit:2,stage:'Bound',activeName:'PRIVATE'}]);
    assert.deepEqual(room.presses.map(p => [p.activations,p.repeats,p.stage,p.nativeStageByOrder]),
        [[2,1,null,null],[1,0,'mounted',null]]);
    assert.equal(room.mountedVerified,1);
    assert.equal(room.missingTerminal,1);
    assert.deepEqual(room.nativeStages,['Bound']);
    assert.doesNotMatch(JSON.stringify(room), /PRIVATE|a{32}/);
});

test('deadline, terminal and foreign visit close the counting window', () => {
    const room = summarize([panel(0,1,'interaction'),ui(999,2),ui(1000,3),
        panel(1043,4,'prior-visit-inventory'),panel(2000,5,'interaction'),ui(2001,6),
        panel(2003,7,'interaction',foreign),ui(2004,8),panel(2005,9,'mounted',foreign),
        panel(3000,10,'interaction'),ui(4010,11)]);
    assert.deepEqual(room.presses.map(p => p.activations),[1,1,0]);
    assert.equal(room.staleTimeouts,1);
    assert.equal(room.presses[0].elapsedMs,1043);
    assert.equal(room.missingTerminal,2);
    assert.equal(room.nativeStages,null);
});

test('unrecognized stage and unrelated log content cannot leak into the report', () => {
    const room = summarize([panel(0,1,'interaction'),ui(1,2).replace('LogUIActionRouter','OtherLog'),
        panel(2,3,'private-account'),ui(3,4)]);
    assert.equal(room.activations,0);
    assert.equal(room.presses[0].stage,'other');
    assert.doesNotMatch(JSON.stringify(room),/private-account|PRIVATE/);
});

test('ability lifecycle stays scoped to its visit and separate from F and InventoryPage', () => {
    const message = panel(1,1,'interaction').replace('target=PRIVATE class=PRIVATE',
        'target=/Game/PRIVATE:PersistentLevel.BP_Expressman_C_2147385431 class=BP Expressman');
    const log = [message,ui(3,2),ability('unavailable',1),ability('no-match',2,foreign),
        ability('definition-only'),panel(6,4,'mounted'),ability('ending-local'),ability('ended-local'),
        ability('PRIVATE'),panel(9,5,'interaction')];
    const {rooms:[first,second],orphanStages} = panels(panelEvents(log.join('\n')), key, null);
    assert.equal(orphanStages,0);
    assert.deepEqual(first.abilityStages,['unavailable']);
    assert.deepEqual(second.abilityStages,['definition-only','ending-local','ended-local','other']);
    assert.deepEqual(second.presses.map(p => [p.targetType,p.classType,p.activations,p.stage]),
        [['expressman','expressman',1,'mounted'],['other','other',0,null]]);
    assert.doesNotMatch(JSON.stringify(second), /PRIVATE|2147385431|a{32}|b{32}/);
});

test('Inferno samples stay separate from Crypt, deduplicate points and retain conflicting ray evidence', () => {
    const pair = 'CryptDoorPaired=0 X=1.000 Y=2.000 Z=3.000';
    const wall = 'CryptDoorCrossing=0 | PRIVATE_WallFrameFront';
    const before = ['@crypt-arrive 1',pair,wall,'@inferno-window-ready 2',pair];
    assert.deepEqual(inferno(before,[]),{arrival:false});
    const result = inferno([...before,'@inferno-arrive 3',pair,pair,wall,wall,
        'CryptDoorCrossing=0 | clear','CryptDoorCrossing=0 | BP_Door',
        'CryptDoorCrossing=9 | WallMesh',pair.replace('Y=2','Y=8')],[[1,2,3]]);
    assert.deepEqual(result,{arrival:true,pairedRecords:2,pairedPoints:1,wallHits:2,wallPoints:1,
        keeperTypes:{inferno:0,crypt:0,other:0,unrecorded:2},
        pairedWallPoints:1,clearRays:1,otherHits:1,rejected:2,playerPassable:null,groundMonsterPassable:null});
});

test('new keeper names are categorized only after validating floor and planned coordinates', () => {
    const pair = 'CryptDoorPaired=0 X=1.000 Y=2.000 Z=3.000 | ';
    const result = inferno([pair+'BP_CryptModuleConnector_C_1','@inferno-arrive 1',
        pair+'BP_InfernoModuleConnector_C_2147385431',pair+'BP_CryptModuleConnector_C_123',
        pair+'PRIVATE',pair.replace('Y=2','Y=9')+'BP_InfernoModuleConnector_C_1',
        'CryptDoorCrossing=0 | BP_InfernoModuleConnector_C_2147385431WallFrameFront'],[[1,2,3]]);
    assert.deepEqual(result.keeperTypes,{inferno:1,crypt:1,other:1,unrecorded:0});
    assert.deepEqual([result.pairedRecords,result.pairedWallPoints,result.rejected],[3,1,1]);
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE|2147385431|ModuleConnector/);
});

test('unkeyed transit requires plan, generation, visit and all player identity fields', () => {
    const base = ['@room-arrive 1','Pawn=A','PlayerState=B','Controller=C'];
    const journal = [...base,'PlanMatch='+key,'PlanGeneration=1','PlanDigest=abc','PlanVisit=1'];
    const binding = {key,generation:1,digest:'abc'};
    transit(base,journal,binding);
    for (let i=1;i<journal.length;i++) {
        const other = journal.slice();
        other[i] += '-other';
        assert.throws(() => transit(base,other,binding));
    }
    assert.throws(() => transit([...base,'Pawn=A'],journal,binding));
});

test('CLI rejects paths, extra flags and arbitrary identifiers with a constant error', () => {
    const invoke = args => spawnSync(process.execPath,[require.resolve('./review-transit.cjs'),...args],{encoding:'utf8'});
    for (const args of [['../PRIVATE'],['latest','--db','PRIVATE'],['InventoryRoundtrip-20261219-140231174/../PRIVATE']]) {
        const child = invoke(args);
        assert.equal(child.status,1);
        assert.equal(child.stdout,'');
        assert.match(child.stderr,/^3745 review unavailable/);
        assert.doesNotMatch(child.stderr,/PRIVATE|[\\/]|\.cjs/);
    }
});

const run = 'InventoryRoundtrip-20261219-140231174';
const launch = 'FirewallStartup-20261219-220240';
const runs = path.resolve(__dirname,'../../runtime/runs');
test('archived 3745 review via either session name, and latest when applicable',
    {skip: !fs.existsSync(path.join(runs,run))}, () => {
        const report = review(run);
        assert.deepEqual(review(launch),report);
        if (fs.readdirSync(runs).filter(n => /^InventoryRoundtrip-\d{8}-\d{9}$/.test(n)).sort().at(-1) === run)
            assert.deepEqual(review('latest'),report);
        assert.doesNotMatch(JSON.stringify(report), /[0-9a-f]{12}|[\\/]|InventoryRoundtrip|FirewallStartup|account|nickname|characterId|matchKey|nativeNonce/i);
        assert.equal(report.rounds.length,1);
        const {rooms:[first, second],inferno:floor} = report.rounds[0];
        assert.deepEqual(first.nativeStages,['Bound']);
        assert.equal(first.presses[0].targetType,null);
        assert.equal(first.presses[0].classType,null);
        assert.deepEqual([first.abilityStages,second.abilityStages],[[],[]]);
        assert.deepEqual([first.interactions,first.activations,first.repeats,first.mountedVerified],[1,1,0,1]);
        assert.deepEqual(second.nativeStages,[]);
        assert.deepEqual(second.presses.map(p => p.activations),[112,20,19,20,14]);
        assert.deepEqual([second.activations,second.repeats,second.staleTimeouts,second.missingTerminal],[185,180,4,1]);
        assert.deepEqual([floor.pairedRecords,floor.wallHits,floor.wallPoints,floor.pairedWallPoints,floor.rejected],[12,5,4,4,0]);
        assert.equal(floor.keeperTypes.unrecorded,12);
    });
