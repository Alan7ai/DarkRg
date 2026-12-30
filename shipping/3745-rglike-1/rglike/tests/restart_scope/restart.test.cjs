'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const {DatabaseSync} = require('node:sqlite');
const {fixture, options} = require('./harness.cjs');
const {starterIds} = require('../journey/starter.cjs');

const staleMatch = {refusal: 'A different or stale match is active'};
const carry = state => state.inventory.barbarian.carry.character.items;


function assertNoDelivery(state) {
    assert.deepEqual(state.settlements, []);
    assert.deepEqual(state.parcels, []);
}

async function assertOrdinaryStart(worker, before, role = 'barbarian') {
    const {generation, prepared} = await worker.run('start', 'ordinary', role);
    assert.equal(generation, 1);
    assert.equal(prepared.characterId, before.roles[role]);
    assert.equal(prepared.roundMode, undefined);
    assert.equal(prepared.rglike, undefined);
    assert.deepEqual(prepared.items, before.inventory[role].carry.character.items);
}

async function startArena(worker) {
    const result = await worker.run('start', 'rglike');
    assert.equal(result.generation, 1, result.refusal);
    assert.equal(result.prepared.roundMode, 'rglike');
    return result;
}

for (const checkpoint of ['created before publication', 'published before entry', 'entered', 'death evidence before commit']) {
    test(`${checkpoint} safely releases the original role after both owners have stopped`, options, async t => {
        const f = fixture(t);
        const first = await f.start('run-1');
        const before = await first.run('state');
        let matchId;
        if (checkpoint === 'created before publication') {
            matchId = (await first.run('parkBeforePublication')).id;
        } else {
            const {generation, prepared} = await startArena(first);
            matchId = prepared.matchId;
            if (checkpoint === 'entered' || checkpoint === 'death evidence before commit')
                await first.run('enter', generation);
            if (checkpoint === 'death evidence before commit') {
                assert.equal((await first.run('fail', generation, false)).reason, 'player-health-zero');
            }
        }
        await first.stop();

        const second = await f.start('run-2');
        const recovered = await second.run('state');
        assert.equal(recovered.matches[0].id, matchId);
        assert.equal(recovered.matches[0].state, ['entered', 'death evidence before commit'].includes(checkpoint)
            ? 'entered' : 'prepared');
        assert.equal(recovered.matches[0].death, undefined);
        assert.deepEqual(recovered.inventory, before.inventory);
        assertNoDelivery(recovered);
        assert.deepEqual(await second.run('start', 'ordinary'), staleMatch);
        assert.deepEqual(await second.run('start', 'rglike'), staleMatch);
        if (recovered.matches[0].state === 'entered') {
            await assert.rejects(second.run('moveStashCoin', 'barbarian'), /lobby inventory is unavailable/i);
        }
        assert.deepEqual(await second.run('list', 'fighter'), []);
        await assertOrdinaryStart(second, before, 'fighter');
        await second.stop();

        const report = await f.recover();
        assert.equal(report.closed, 1, JSON.stringify(report));
        assert.equal(report.held, 0);
        assert.equal(report.matches[0].matchId, matchId);
        assert.deepEqual((await f.recover()).matches, []);
        const third = await f.start('run-3');
        const current = await third.run('state');
        const old = current.matches.find(item => item.id === matchId);
        assert.equal(old.state, 'aborted');
        assert.equal(old.death?.reason, checkpoint === 'death evidence before commit' ? 'player-health-zero' : undefined);
        assertNoDelivery(current);
        assert.deepEqual(current.inventory, before.inventory);
        assert.equal(current.matches.find(item => item.id !== matchId).state, 'prepared');
        await assertOrdinaryStart(third, before);
    });
}

test('committed death survives an abrupt exit without releasing items or blocking the next start', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    const {generation} = await startArena(first);
    await first.run('enter', generation);
    const receipt = await first.run('fail', generation, true);
    assert.equal(receipt.applied, true);
    await first.stop();

    const next = await f.start('run-2');
    const reopened = await next.run('state');
    assert.equal(reopened.matches[0].state, 'aborted');
    assert.equal(reopened.matches[0].death.reason, 'player-health-zero');
    assert.deepEqual(reopened.inventory, before.inventory);
    assertNoDelivery(reopened);
    await assertOrdinaryStart(next, before);
});

test('exit cleanup defers verified acceptance, recovery delivers once to the original role', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    const {generation, prepared} = await startArena(first);
    await first.run('enter', generation);
    const final = await first.run('confirm', generation);
    assert.equal(final.capture.extraction.accepted, true);
    assertNoDelivery(await first.run('state'));
    await first.stop();

    // Even a backend using the original config cannot reconstruct the
    // controller's in-memory publication from the archived files.
    const sameBinding = await f.start('run-1', true);
    await assert.rejects(sameBinding.run('replayFrom', 'run-1'), /requires the current published run/);
    await sameBinding.stop();

    const next = await f.start('run-2');
    await assert.rejects(next.run('replayFrom', 'run-1'), /run does not own this match/);
    await assert.rejects(next.run('replayFrom', 'run-1', 'fighter'), /one authenticated current selection/i);
    await assert.rejects(next.run('reassign', final, 'fighter'), /current match not found/i);
    assert.deepEqual(await next.run('start', 'ordinary'), staleMatch);
    assert.deepEqual(await next.run('cleanup', 'run-1'), [
        {matchId: prepared.matchId, state: 'entered', characterUnchanged: true, deferredRoguelike: true},
    ]);
    const afterCleanup = await next.run('state');
    assertNoDelivery(afterCleanup);
    assert.deepEqual(afterCleanup.inventory, before.inventory);
    assert.deepEqual(await next.run('list', 'barbarian'), []);
    assert.deepEqual(await next.run('list', 'fighter'), []);
    await next.stop();
    const result = await f.recover();
    assert.equal(result.settled, 1, JSON.stringify(result));
    assert.equal(result.matches[0].outcome, 'extracted');
    assert.equal(result.matches[0].itemCount, 1);
    assert.deepEqual((await f.recover()).matches, []);
    const last = await f.start('run-3');
    const recovered = await last.run('state');
    assert.equal(recovered.matches[0].state, 'extracted');
    assert.equal(recovered.parcels.length, 1);
    assert.equal(recovered.settlements.length, 1);
    assert.deepEqual(recovered.inventory, before.inventory);
    const [offer] = await last.run('list', 'barbarian');
    assert.equal((await last.run('claim', 'fighter', offer.expressUniqueId)).success, false);
    assert.equal((await last.run('claim', 'barbarian', offer.expressUniqueId)).success, true);
    const claimed = await last.run('state');
    assert.equal(carry(claimed).length, carry(before).length + 1);
    await assertOrdinaryStart(last, claimed);
});

test('a crash inside the SQLite transaction leaves neither a partial settlement nor a parcel', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    const {generation, prepared} = await startArena(first);
    await first.run('enter', generation);
    const final = await first.run('confirm', generation);
    await first.crash('crashBeforeSettlementCommit', final);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(f.root, 'runtime/runs/run-1/before-sqlite-commit.json'))),
        {matchId: prepared.matchId});

    const next = await f.start('run-2');
    const reopened = await next.run('state');
    assert.equal(reopened.matches[0].state, 'entered');
    assertNoDelivery(reopened);
    assert.deepEqual(reopened.inventory, before.inventory);
    assert.deepEqual(await next.run('list', 'barbarian'), []);
    assert.deepEqual(await next.run('start', 'ordinary'), staleMatch);
    await next.stop();
    const result = await f.recover();
    assert.equal(result.settled, 1, JSON.stringify(result));
    const after = await f.start('run-3');
    const current = await after.run('state');
    assert.equal(current.settlements.length, 1);
    assert.equal(current.parcels.length, 1);
    assert.deepEqual(current.inventory, before.inventory);
    await assertOrdinaryStart(after, before);
});

test('a committed final-boss clear survives loss of its watcher receipt and claim cannot be duplicated or moved across roles', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    const {generation, prepared} = await startArena(first);
    await first.run('enter', generation);
    const final = await first.run('confirm', generation, 15);
    const receipt = await first.run('settle', final);
    assert.equal(receipt.outcome, 'cleared');
    assert.equal(receipt.itemCount, 1);
    assert.deepEqual(await first.run('settle', final), receipt);
    const committed = await first.run('state');
    assert.equal(committed.settlements.length, 1);
    assert.equal(committed.parcels.length, 1);
    assert.deepEqual(committed.inventory, before.inventory);
    assert.equal(fs.existsSync(path.join(f.root, 'runtime/runs/run-1/final-receipt.json')), false);
    await first.stop();
    assert.deepEqual((await f.recover()).matches, []);

    const next = await f.start('run-2');
    assert.deepEqual(await next.run('state'), committed);
    await assert.rejects(next.run('replayFrom', 'run-1'), /run does not own this match/);
    assert.deepEqual(await next.run('cleanup', 'run-1'), [
        {matchId: prepared.matchId, state: 'extracted', characterUnchanged: true},
    ]);
    const [offer] = await next.run('list', 'barbarian');
    const ticket = offer.expressUniqueId;
    assert.equal(String(ticket), committed.parcels[0].ticket);
    assert.deepEqual(await next.run('list', 'fighter'), []);
    assert.equal((await next.run('claim', 'fighter', ticket)).success, false);
    assert.equal((await next.run('claim', 'barbarian', ticket)).success, true);
    const claimed = await next.run('state');
    assert.equal(claimed.parcels[0].claimedId, committed.parcels[0].itemId);
    assert.equal(carry(claimed).length, carry(before).length + 1);
    assert.deepEqual(carry(claimed).filter(row => row.id !== claimed.parcels[0].claimedId), carry(before));
    const expectedStash = before.inventory.barbarian.stash.map(row =>
        row.payload.itemId.endsWith(':Id_Item_GoldCoinChest') ? {...row, payload: {...row.payload,
            itemContentsCount: row.payload.itemContentsCount - offer.salePriceList[0].amount}} : row);
    assert.deepEqual(claimed.inventory.barbarian.stash, expectedStash);
    assert.deepEqual(claimed.inventory.fighter, before.inventory.fighter);
    await next.stop();

    const third = await f.start('run-3');
    assert.deepEqual(await third.run('list', 'barbarian'), []);
    assert.equal((await third.run('claim', 'barbarian', ticket)).success, true);
    assert.equal((await third.run('claim', 'fighter', ticket)).success, false);
    assert.deepEqual(await third.run('state'), claimed);
    await assertOrdinaryStart(third, claimed);
});

test('live client and conflicting process proof block recovery, then the original role can re-enter', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    const {generation, prepared} = await startArena(first);
    await first.run('enter', generation, true);
    const active = await f.recover();
    assert.equal(active.held, 1, JSON.stringify(active));
    assert.match(active.matches[0].detail, /previous client PID/i);
    assert.equal(active.backup, undefined);
    await first.stop();
    const file = path.join(f.root, 'runtime/runs/FirewallStartup-20261226-1/owned-client-process.json');
    const original = JSON.parse(fs.readFileSync(file));
    fs.writeFileSync(file, JSON.stringify({...original, StartUtc: original.StartUtc.replace('1234Z', '1235Z')}));
    assert.equal((await f.recover()).held, 1, 'a mismatch of 100 ns must be detected');
    fs.writeFileSync(file, JSON.stringify({...original, SHA256: 'B'.repeat(64)}));
    assert.equal((await f.recover()).held, 1, 'owned build and possession proof must match');
    fs.writeFileSync(file, JSON.stringify(original));
    const report = await f.recover();
    assert.equal(report.closed, 1, JSON.stringify(report));
    assert.equal(report.matches[0].reason, 'interrupted-before-entry-commit');
    const backup = new DatabaseSync(path.join(f.root, 'runtime/lower-floor-3744', report.backup, 'local.sqlite'), {readOnly: true});
    try {
        assert.equal(backup.prepare('SELECT state FROM matches WHERE id=?').get(prepared.matchId).state, 'prepared');
    } finally { backup.close(); }
    const next = await f.start('run-2');
    assertNoDelivery(await next.run('state'));
    assert.deepEqual((await next.run('state')).inventory, before.inventory);
    const fresh = await startArena(next);
    assert.notEqual(fresh.prepared.matchId, prepared.matchId);
    assert.equal(new Set([...starterIds(prepared), ...starterIds(fresh.prepared)]).size, 8);
});

test('intent without acceptance can close and an accepted exit with damaged evidence cannot pay or close', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    await startArena(first);
    await first.run('enter', 1);
    const final = await first.run('confirm', 1);
    await first.stop();
    const session = path.join(f.root, 'runtime/runs/run-1');
    for (const name of ['final-request.json', 'rglike-terminal.json', 'final-native.json']) {
        fs.renameSync(path.join(session, name), path.join(session, name + '.missing'));
    }
    const edge = path.join(session, 'escape-call-observation.json');
    const native = JSON.parse(fs.readFileSync(path.join(session, 'final-native.json.missing')));
    assert.equal(final.capture.extraction.accepted, true);
    fs.writeFileSync(edge, JSON.stringify(native.escapeObservation));
    const held = await f.recover();
    assert.equal(held.held, 1, JSON.stringify(held));
    assert.equal(held.settled, 0);
    assert.equal(held.closed, 0);
    assert.equal(held.backup, undefined);
    fs.writeFileSync(edge, JSON.stringify({...native.escapeObservation, accepted: 0, finalStatus: 0}));
    const report = await f.recover();
    assert.equal(report.closed, 1, JSON.stringify(report));
    assert.equal(report.matches[0].reason, 'interrupted-before-native-acceptance');
    const next = await f.start('run-2');
    const recovered = await next.run('state');
    assertNoDelivery(recovered);
    assert.deepEqual(recovered.inventory, before.inventory);
    await assertOrdinaryStart(next, before);
});

test('stage 15 is recoverable even before the redundant request and receipts, then remains exactly once', options, async t => {
    const f = fixture(t);
    const first = await f.start('run-1');
    const before = await first.run('state');
    await startArena(first);
    await first.run('enter', 1);
    await first.run('confirm', 1, 15);
    await first.stop();
    const session = path.join(f.root, 'runtime/runs/run-1');
    for (const name of ['final-request.json', 'rglike-terminal.json']) {
        fs.renameSync(path.join(session, name), path.join(session, name + '.missing'));
    }
    const report = await f.recover();
    assert.equal(report.settled, 1, JSON.stringify(report));
    assert.equal(report.matches[0].outcome, 'cleared');
    assert.equal(report.matches[0].itemCount, 1);
    assert.equal((await f.recover()).matches.length, 0);
    const next = await f.start('run-2');
    const recovered = await next.run('state');
    assert.equal(recovered.settlements.length, 1);
    assert.equal(recovered.parcels.length, 1);
    assert.deepEqual(recovered.inventory, before.inventory);
    await assertOrdinaryStart(next, before);
});
