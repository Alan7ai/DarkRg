'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const {generate} = require('../layout/index.cjs');
const {resolveGrades, GenerationLedger} = require('./index.cjs');

const ground = 'ID_LootDropGroup_Ground';
const chest = 'Id_LootDropGroup_WoodChestSmall';
const mummy = 'Id_Spawner_New_Monster_Mummy';
const spectre = 'Id_Spawner_New_Monster_SpectralKnight';

function fixture(floor, overrides) {
    const plan = generate(floor, '0');
    const instanceId = plan.modules.find(module => !module.boss).instanceId;
    const ledger = new GenerationLedger({plan, overrides});
    assert.equal(ledger.openLoad(instanceId, 1), true);
    return {plan, ledger, instanceId};
}

test('profiles derive grades from independently decoded sources', () => {
    for (const [floor, grade] of [['ruins', 3021], ['crypt', 3022], ['inferno', 3023]]) {
        const policy = resolveGrades(floor);
        for (const source of ['monster', 'boss', 'drop', 'chest', 'ground', 'treasure', 'corpse', 'destructible']) {
            const decision = policy.sources[source];
            assert.equal(decision.requested, 'highest');
            assert.equal(decision.resolved, grade, floor + '/' + source);
            assert.equal(decision.observed, null);
            assert.ok(decision.evidence.resources.length > 0);
        }
        assert.deepEqual(JSON.parse(JSON.stringify(policy)), policy);
    }
    assert.ok(resolveGrades('crypt').sources.boss.evidence.resources.includes('Id_Spawner_New_Monster_Lich'));
    assert.ok(resolveGrades('ruins').sources.boss.evidence.resources.includes(spectre));
    assert.ok(resolveGrades('crypt').sources.monster.evidence.nativeFixed.length > 0);
    assert.ok(resolveGrades('inferno').sources.boss.evidence.resources.includes('Id_Spawner_Monster_DemonOverseer'));
    assert.throws(() => resolveGrades('unregistered'), RangeError);
    assert.throws(() => resolveGrades('ruins', {typo: 2021}), RangeError);
    assert.equal(resolveGrades('crypt', Object.create({loot: 2022})).sources.ground.resolved, 3022);
});

test('overrides are independent and require support from the exact resource', () => {
    const overrides = {loot: 2022, ground: 3022, boss: 2022, monster: 3021};
    const rules = resolveGrades('crypt', overrides).sources;
    assert.equal(rules.ground.resolved, 3022);
    assert.equal(rules.chest.resolved, 2022);
    assert.equal(rules.boss.resolved, 2022);
    assert.equal(rules.monster.status, 'unsupported');
    assert.equal(rules.monster.resolved, null);
    const {ledger, instanceId} = fixture('crypt', overrides);
    const owner = {instanceId, generation: 1};
    const groundRequest = ledger.request({...owner, source: 'ground', pointId: 'D:14', resource: ground});
    assert.equal(groundRequest.action, 'generate');
    assert.equal(groundRequest.point.rule.resolved, 3022);
    const chestRequest = ledger.request({...owner, source: 'chest', pointId: 'D:15', resource: 'Id_Spawner_New_Props_ChestSmall'});
    assert.equal(chestRequest.point.rule.resolved, 2022);
    assert.equal(ledger.request({...owner, source: 'monster', pointId: 'D:16', resource: mummy}).status, 'unsupported-grade');
    assert.equal(ledger.request({...owner, source: 'chest', pointId: 'D:17', resource: ground}).status, 'unsupported-grade');
    const knownFixed = rules.monster.evidence.nativeFixed[0];
    const fixed = ledger.request({...owner, source: 'monster', pointId: 'D:18', resource: knownFixed});
    assert.equal(fixed.point.rule.status, 'native-fixed');
    assert.equal(fixed.point.rule.resolved, null);
    assert.equal(ledger.request({...owner, source: 'boss', pointId: 'D:20', resource: spectre}).status, 'boss-outside-planned-room');
});

test('confirmed loot and scene interactions survive unload and reload without a second roll', () => {
    const {ledger, instanceId} = fixture('crypt');
    const box = {instanceId, generation: 1, source: 'chest', pointId: 'D:15'};
    const loose = {...box, source: 'ground', pointId: 'D:16'};
    const monster = {...box, source: 'monster', pointId: 'D:17'};
    const door = {...box, source: 'door', pointId: 'A:10'};
    const unknown = {...box, source: 'ground', pointId: 'D:99'};
    const limbo = {...box, source: 'ground', pointId: 'D:98'};
    const discarded = {...box, source: 'discarded', pointId: 'discard:1'};

    const boxSpawn = ledger.request({...box, resource: chest});
    const boxReceipt = {...box, ticket: boxSpawn.point.ticket};
    assert.equal(boxSpawn.action, 'generate');
    assert.equal(ledger.request({...box, resource: chest}).action, 'hold');
    assert.equal(ledger.observe({...boxReceipt, grade: 3021, resource: chest, items: ['cup', 'gem']}).status, 'recorded');
    assert.equal(ledger.observe({...boxReceipt, grade: 3021, resource: chest, items: ['gem', 'cup']}).status, 'duplicate');
    assert.equal(ledger.observe({...boxReceipt, grade: 3022, resource: chest, items: ['cup', 'gem']}).status, 'conflicting-observation');
    assert.equal(ledger.interact({...box, eventId: 'evt:open', action: 'opened'}).status, 'recorded');
    assert.equal(ledger.interact({...box, eventId: 'evt:take', action: 'pickedUp', itemId: 'absent'}).status, 'unmatched-item');
    assert.equal(ledger.interact({...box, eventId: 'evt:take', action: 'pickedUp', itemId: 'cup'}).status, 'recorded');
    assert.equal(ledger.interact({...box, eventId: 'evt:take', action: 'pickedUp', itemId: 'cup'}).status, 'duplicate');
    assert.equal(ledger.interact({...box, eventId: 'evt:take', action: 'pickedUp', itemId: 'gem'}).status, 'conflicting-interaction');

    for (const [point, resource, actual, action] of [
        [loose, ground, {grade: 3022, items: ['coin']}, {action: 'pickedUp', itemId: 'coin'}],
        [monster, mummy, {grade: 3022, objectId: 'Mummy:1'}, {action: 'killed'}],
        [door, null, {objectId: 'Door:1'}, {action: 'opened'}],
        [discarded, null, {items: ['gloves']}, {action: 'pickedUp', itemId: 'gloves'}]
    ]) {
        const reservation = ledger.request({...point, resource});
        assert.equal(reservation.action, 'generate');
        assert.equal(ledger.observe({...point, ...actual, ticket: reservation.point.ticket}).status, 'recorded');
        assert.equal(ledger.interact({...point, ...action, eventId: 'evt:native'}).status, 'recorded');
    }
    const unknownSpawn = ledger.request(unknown);
    assert.equal(unknownSpawn.point.rule.status, 'unknown');
    assert.equal(ledger.observe({...unknown, ticket: unknownSpawn.point.ticket, outcome: 'empty'}).status, 'recorded');
    assert.equal(ledger.request({...limbo, resource: ground}).action, 'generate');
    assert.equal(ledger.closeLoad(instanceId, 1), true);
    assert.equal(ledger.openLoad(instanceId, 1), false);
    assert.equal(ledger.openLoad(instanceId, 2), true);
    assert.equal(ledger.observe({...limbo, grade: 3022}).status, 'stale-load');
    assert.equal(ledger.interact({...box, eventId: 'late', action: 'pickedUp', itemId: 'gem'}).status, 'stale-load');
    assert.equal(ledger.observe({...box, generation: 2, grade: 3022}).status, 'unmatched-generation');

    const reloadedBox = {...box, generation: 2};
    const restore = ledger.request(reloadedBox);
    assert.equal(restore.action, 'restore');
    assert.deepEqual(restore.point.remainingItems, ['gem']);
    assert.equal(restore.point.effects.open, true);
    assert.deepEqual(ledger.request(reloadedBox), {action: 'hold', status: 'restore-pending'});
    assert.equal(ledger.interact({...reloadedBox, eventId: 'pre-restore', action: 'pickedUp', itemId: 'gem'}).status, 'unmatched-object');
    assert.equal(ledger.completeRestore({...reloadedBox, restoreTicket: restore.restoreTicket, success: false}).status, 'retryable');
    const restoreRetry = ledger.request(reloadedBox);
    assert.equal(restoreRetry.action, 'restore');
    assert.deepEqual(restoreRetry.point.remainingItems, ['gem']);
    assert.equal(ledger.completeRestore({...reloadedBox, restoreTicket: restore.restoreTicket, success: true}).status, 'unmatched-restore');
    assert.equal(ledger.completeRestore({...reloadedBox, restoreTicket: restoreRetry.restoreTicket, success: true}).status, 'restored');
    assert.equal(ledger.request(reloadedBox).action, 'reuse');
    assert.equal(ledger.request({...loose, generation: 2}).action, 'skip');
    assert.equal(ledger.request({...monster, generation: 2}).action, 'skip');
    assert.equal(ledger.request({...unknown, generation: 2}).action, 'skip');
    assert.equal(ledger.request({...discarded, generation: 2}).action, 'skip');
    assert.deepEqual(ledger.request({...limbo, generation: 2}), {action: 'hold', status: 'uncertain'});
    const doorRestore = ledger.request({...door, generation: 2});
    assert.equal(doorRestore.point.effects.open, true);
    assert.deepEqual(ledger.interact({...reloadedBox, eventId: 'evt:last', action: 'pickedUp', itemId: 'gem'}).point.remainingItems, []);
    assert.equal(ledger.interact({...reloadedBox, eventId: 'evt:reopen', action: 'opened'}).status, 'recorded');
    assert.equal(ledger.closeLoad(instanceId, 2), true);
    assert.equal(ledger.openLoad(instanceId, 3), true);
    const currentDoor = {...door, generation: 3};
    const doorRetry = ledger.request(currentDoor);
    assert.equal(doorRetry.action, 'restore');
    assert.equal(ledger.completeRestore({...door, generation: 2, restoreTicket: doorRestore.restoreTicket, success: true}).status, 'stale-load');
    assert.equal(ledger.completeRestore({...currentDoor, restoreTicket: doorRetry.restoreTicket, success: true}).status, 'restored');

    const snapshot = ledger.snapshot();
    assert.deepEqual(snapshot.sources.chest.observed, {3021: 1});
    assert.equal(snapshot.sources.chest.mismatches, 1);
    assert.equal(snapshot.sources.ground.gradeUnknown, 2);
    assert.equal(snapshot.sources.boss.observed, null);
    assert.deepEqual(JSON.parse(JSON.stringify(snapshot)), snapshot);
});

test('only confirmed observations fill unknown grades and interrupted generations reconcile once', () => {
    const {ledger, instanceId} = fixture('crypt');
    const point = {instanceId, generation: 1, source: 'ground', pointId: 'D:1', resource: ground};
    const initial = ledger.request(point);
    const token = {...point, ticket: initial.point.ticket};
    assert.equal(initial.point.rule.resolved, 3022);
    assert.equal(ledger.observe({...token, objectId: 'ground1'}).point.observed, null);
    assert.equal(ledger.snapshot().sources.ground.observed, null);
    assert.equal(ledger.observe({...token, grade: 3021}).status, 'recorded');
    assert.equal(ledger.observe(token).status, 'duplicate');
    assert.equal(ledger.observe({...token, grade: 3022}).status, 'conflicting-observation');
    assert.deepEqual(ledger.snapshot().sources.ground.observed, {3021: 1});

    const interrupted = {...point, pointId: 'D:2'};
    const stopped = {...point, pointId: 'D:3'};
    const interruptedRequest = ledger.request(interrupted);
    const stoppedRequest = ledger.request(stopped);
    assert.equal(ledger.closeLoad(instanceId, 1), true);
    assert.equal(ledger.openLoad(instanceId, 2), true);
    const reload = {...interrupted, generation: 2};
    const reloadClaim = {...reload, ticket: interruptedRequest.point.ticket};
    assert.equal(ledger.request(reload).status, 'uncertain');
    assert.equal(ledger.observe({...interrupted, ticket: interruptedRequest.point.ticket, outcome: 'empty'}).status, 'stale-load');
    assert.equal(ledger.reconcile({...reloadClaim, outcome: 'empty'}).status, 'recorded');
    assert.equal(ledger.reconcile({...reloadClaim, outcome: 'empty'}).status, 'unmatched-generation');
    assert.equal(ledger.request(reload).action, 'skip');
    assert.equal(ledger.abort({...stopped, ticket: stoppedRequest.point.ticket}), true);
    assert.equal(ledger.request({...stopped, generation: 2}).action, 'generate');
    assert.equal(ledger.abort({...stopped, ticket: stoppedRequest.point.ticket}), false);
});

test('a failed factory retries only after confirming there was no result', () => {
    const {ledger, instanceId} = fixture('ruins');
    const point = {instanceId, generation: 1, source: 'ground', pointId: 'D:1', resource: ground};
    assert.equal(ledger.request({...point, instanceId: 'bad room'}).status, 'stale-load');
    const first = ledger.request(point);
    assert.equal(first.action, 'generate');
    assert.equal(ledger.abort({...point, ticket: first.point.ticket}), true);
    const retry = ledger.request(point);
    assert.equal(retry.action, 'generate');
    assert.equal(ledger.observe({...point, ticket: first.point.ticket, grade: 3021}).status, 'unmatched-generation');
    assert.equal(ledger.observe({...point, ticket: retry.point.ticket, outcome: 'empty', grade: 3021}).status, 'recorded');
    assert.equal(ledger.abort(point), false);
    assert.equal(ledger.request(point).action, 'skip');
});
