'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {review} = require('./review.cjs');

const dir = path.join(__dirname, '../../runtime/runs/InventoryRoundtrip-20261219-193306227');
const plan = JSON.parse(fs.readFileSync(path.join(dir, 'dungeon-plan-1.json')));
const slot = name => decodeSlot(fs.readFileSync(path.join(dir, name)));
const identity = slot(`actor-identity-1-${plan.matchKey}.sav`);
const transit = slot('crypt-transit-3744.sav');

test('d58fa2cc first observed position and all scene instances agree with the archived rotation', () => {
    const report = review(plan, identity, transit);
    assert.match(report.first.room, /:3:0:Id_DungeonModule_Ruins_WollfColony$/);
    assert.match(report.plannedSpawn, /:3:1:Id_DungeonModule_Ruins_Square_01$/);
    assert.ok(report.inward.includes('ruins:2:0:Id_DungeonModule_Ruins_BanditCamp'));
    assert.deepEqual(report.streams, {count: 73, duplicates: 0, missing: [], extra: []});
    assert.deepEqual(report.contacts, []);
});

test('synthetic probe separates an adjacent room from the occupied cell and rejects foreign rounds', () => {
    const prefix = `RuinsContact3745 | match=${plan.matchKey} | generation=1 | phase=0 | worldSeconds=9`;
    const cell = ' | pawn=X=7020.000 Y=4411.000 Z=95.400';
    const camp = transit.find(l => l.startsWith('Floor1Instance=') && l.includes('BanditCamp_A_')).split('=')[1];
    const hit = prefix + cell + ' | state=candidate | actor=' + camp + '.Ruins_BanditCamp_A:PersistentLevel.BlockingVolume';
    const clear = prefix + cell + ' | state=clear';
    const result = review(plan, [hit, clear], []);
    assert.equal(result.streams, null);
    assert.equal(result.contacts[0].otherRoom, true);
    assert.match(result.contacts[0].source, /BanditCamp$/);
    assert.match(result.contacts[0].pawnRoom, /WollfColony$/);
    assert.equal(result.contacts[1].otherRoom, null);
    assert.throws(() => review(plan, [hit.replace(plan.matchKey, '0'.repeat(32))], []));
});
