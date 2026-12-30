'use strict';

const assert = require('node:assert/strict');
const {readFileSync,existsSync} = require('node:fs');
const {resolve} = require('node:path');
const test = require('node:test');
const {DungeonSession} = require('../core/session.cjs');

const archivedRun = 'runtime/runs/InventoryRoundtrip-20261217-175513940';
const localRun = resolve(__dirname, '../..', archivedRun);
const run = existsSync(resolve(localRun,'scene-plan-1.json')) ? localRun :
    resolve(__dirname,'../../../..',archivedRun);
const read = name => readFileSync(resolve(run, name), 'utf8').replace(/^\uFEFF/, '');
const plan = JSON.parse(read('scene-plan-1.json'));
const player = {characterId: 'test-character', pawn: 'test-pawn', controller: 'test-controller', playerState: 'test-state'};

function session(round = 1) {
    return new DungeonSession({plan, round, matchId: `test-match-${round}`, player});
}

function land(dungeon) {
    const ticket = dungeon.pending;
    assert(dungeon.land(ticket, player, {grounded: true, operable: true, owner: ticket.name}));
}

function load(dungeon, module) {
    const handles = Object.fromEntries(Object.keys(module.layers).map(layer => [layer, `${module.instanceId}/${layer}`]));
    const scope = dungeon.loadModule(dungeon.active.ticket, module.instanceId, handles);
    assert(scope);
    return scope;
}

function confirmObject(dungeon, scope, point, actual = {}) {
    const reserved = dungeon.generation(scope, 'request', point);
    assert.equal(reserved.action, 'generate');
    const token = {...point, ticket: reserved.point.ticket};
    assert.equal(dungeon.generation(scope, 'observe', {...token, ...actual}).status, 'recorded');
    return token;
}

test('reload and late callbacks remain isolated by load, visit, floor and round', () => {
    const dungeon = session();
    land(dungeon);
    const ruins = plan.floors.ruins.modules.find(module => module.portal?.color === 'red');
    const initial = load(dungeon, ruins);
    const ground = {source: 'ground', pointId: 'fixture-A:17'};
    const monster = {source: 'monster', pointId: 'fixture-A:18'};
    const trap = {source: 'trap', pointId: 'fixture-A:19'};
    const chest = {source: 'chest', pointId: 'fixture-A:20'};
    const pending = {source: 'altar', pointId: 'fixture-A:21'};
    const pickup = {...ground, action: 'pickedUp', eventId: 'fixture-1', itemId: 'fixture-loot'};
    const kill = {...monster, action: 'killed', eventId: 'fixture-2'};
    const trigger = {...trap, action: 'activated', eventId: 'fixture-3'};
    confirmObject(dungeon, initial, ground, {items: [pickup.itemId]});
    confirmObject(dungeon, initial, monster);
    confirmObject(dungeon, initial, trap);
    confirmObject(dungeon, initial, chest, {items: ['fixture-token', 'fixture-gem']});
    for (const event of [pickup, kill, trigger, {...chest, action: 'pickedUp', eventId: 'fixture-4', itemId: 'fixture-token'}]) {
        assert.equal(dungeon.generation(initial, 'interact', event).status, 'recorded');
    }
    const interrupted = dungeon.generation(initial, 'request', pending).point.ticket;

    assert(dungeon.moduleEnded(initial));
    const reloaded = load(dungeon, ruins);
    assert.equal(dungeon.generation(initial, 'interact', pickup).status, 'stale-load');
    assert.equal(dungeon.generation(reloaded, 'request', ground).action, 'skip');
    assert.equal(dungeon.generation(reloaded, 'request', monster).action, 'skip');
    const trapState = dungeon.generation(reloaded, 'request', trap);
    assert.equal(trapState.action, 'restore');
    assert.equal(trapState.point.effects.activated, true);
    assert.equal(dungeon.generation(reloaded, 'completeRestore', {...trap, restoreTicket: trapState.restoreTicket, success: true}).status, 'restored');
    assert.equal(dungeon.generation(reloaded, 'interact', trigger).status, 'duplicate');

    const chestState = dungeon.generation(reloaded, 'request', chest);
    assert.equal(chestState.action, 'restore');
    assert.deepEqual(chestState.point.remainingItems, ['fixture-gem']);
    assert.equal(dungeon.generation(reloaded, 'request', pending).status, 'uncertain');
    assert.equal(dungeon.generation(initial, 'abort', {...pending, ticket: interrupted}), false);
    assert.equal(dungeon.generation(reloaded, 'reconcile', {...pending, ticket: interrupted, outcome: 'not-produced', objectId: 'fixture-object'}).status, 'conflicting-observation');
    assert.equal(dungeon.generation(reloaded, 'reconcile', {...pending, ticket: interrupted, outcome: 'not-produced'}).status, 'retryable');
    confirmObject(dungeon, reloaded, pending);

    assert(dungeon.activate(reloaded, ruins.portal.id));
    land(dungeon);
    const room = dungeon.active;
    dungeon.tick(room.deadline);
    assert(dungeon.sealed(room.ticket, {...dungeon.roomKey(), sealed: true}));
    while (dungeon.retiring.length) {
        const {ticket, handle} = dungeon.retiring[0];
        const released = {registered: false, liveObjects: 0};
        assert.equal(dungeon.confirmUnload(ticket, handle, released), false);
        assert(dungeon.confirmUnload(ticket, handle, released));
    }
    assert.equal(dungeon.pending.name, 'crypt');
    land(dungeon);
    const crypt = load(dungeon, plan.floors.crypt.modules[0]);
    assert.equal(dungeon.generation(reloaded, 'completeRestore', {...chest, restoreTicket: chestState.restoreTicket, success: true}).status, 'stale-load');
    confirmObject(dungeon, crypt, {...trap, instanceId: ruins.instanceId, generation: initial.load});
    assert.equal(dungeon.generation(crypt, 'interact', trigger).status, 'recorded');
    assert.equal(dungeon.generation(crypt, 'interact', {...trigger, eventId: 'fixture-5'}).status, 'recorded');

    const report = dungeon.generationReport();
    assert.equal(report.planHash, plan.sha256);
    assert.equal(report.floors.ruins.interactions.trap.actions.activated, 1);
    assert.equal(report.floors.ruins.interactions.trap.restoredPoints, 1);
    assert.equal(report.floors.ruins.interactions.chest.restoredPoints, 0);
    assert.equal(report.floors.crypt.interactions.trap.actions.activated, 2);
    assert.equal(report.floors.crypt.interactions.trap.interactedPoints, 1);
    assert.equal(report.floors.crypt.points[0].instanceId, crypt.instanceId);
    assert.equal(report.floors.crypt.interactions.monster.actions.killed, null);
    assert(dungeon.abort('fixture-end'));
    assert.equal(dungeon.generation(crypt, 'interact', trigger).status, 'stale-load');

    const next = session(2);
    land(next);
    assert.equal(next.generation(initial, 'request', ground).status, 'stale-load');
    assert.equal(next.generation(load(next, ruins), 'request', ground).action, 'generate');
    assert.equal(next.generationReport().floors.crypt, null);
});

test('historical registry and courier records alone cannot establish scene interaction coverage', () => {
    const [sample] = read('registry-timeline.jsonl').trim().split(/\r?\n/).map(line => JSON.parse(line));
    const receipt = JSON.parse(read('courier-visit-2-receipt.json'));
    assert(sample.count > 0 && receipt.sealed && receipt.courier.length > 0);
    assert.equal(sample.matchId, receipt.matchId);
    const dungeon = new DungeonSession({plan, round: sample.round, matchId: sample.matchId, player});
    land(dungeon);
    const scope = load(dungeon, plan.floors.ruins.modules[0]);
    for (const row of [sample, receipt]) {
        assert.throws(() => dungeon.generation(scope, 'request', row), /Invalid source, point or resource/);
    }
    const coverage = dungeon.generationReport().floors.ruins.interactions;
    for (const {registeredPoints, observedPoints, interactedPoints, restoredPoints, actions} of Object.values(coverage)) {
        assert.deepEqual([registeredPoints, observedPoints, interactedPoints, restoredPoints], [0, 0, 0, 0]);
        assert(Object.values(actions).every(value => value === null));
    }
});

test('category coverage records only confirmed actions and distinguishes consumed loot from persistent scenery', () => {
    const dungeon = session();
    land(dungeon);
    const bossRoom = plan.floors.ruins.modules.find(module => module.boss);
    const scope = load(dungeon, bossRoom);
    const cases = [
        {source: 'boss', action: 'killed', expected: 'skip'},
        {source: 'drop', action: 'pickedUp', expected: 'skip'},
        {source: 'discarded', action: 'pickedUp', expected: 'skip'},
        {source: 'key', action: 'pickedUp', expected: 'skip'},
        {source: 'corpse', action: 'pickedUp', expected: 'restore'},
        {source: 'treasure', action: 'opened', expected: 'restore'},
        {source: 'destructible', action: 'broken', expected: 'restore'},
        {source: 'door', action: 'unlocked', expected: 'restore'},
        {source: 'altar', action: 'activated', expected: 'restore'},
        {source: 'npc', action: 'interacted', expected: 'restore'}
    ];
    for (const {source, action} of cases) {
        const point = {source, pointId: 'fixture-B:10'};
        const itemId = action === 'pickedUp' ? `fixture-${source}-item` : null;
        confirmObject(dungeon, scope, point, itemId ? {items: [itemId]} : {});
        const event = {...point, action, eventId: 'native-action-fixture', itemId};
        assert.equal(dungeon.generation(scope, 'interact', event).status, 'recorded', source);
        assert.equal(dungeon.generation(scope, 'interact', event).status, 'duplicate', source);
    }
    assert(dungeon.moduleEnded(scope));
    const reloaded = load(dungeon, bossRoom);
    for (const {source, action, expected} of cases) {
        const result = dungeon.generation(reloaded, 'request', {source, pointId: 'fixture-B:10'});
        assert.equal(result.action, expected, source);
        if (source === 'corpse') assert.deepEqual(result.point.remainingItems, []);
        if (['destructible', 'door', 'altar'].includes(source)) assert.equal(result.point.effects[action], true);
    }
    const {interactions} = dungeon.generationReport().floors.ruins;
    for (const {source, action} of cases) {
        assert.equal(interactions[source].observedPoints, 1, source);
        assert.equal(interactions[source].interactedPoints, 1, source);
        assert.equal(interactions[source].actions[action], 1, source);
    }
    assert.equal(interactions.corpse.actions.opened, null);
});
