'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot} = require('../../framework/layout/slot.cjs');
const {readLobbyTier, bindEntryStarter} = require('../entry/barbarian-entry.cjs');
const {fixture} = require('../tests/journey/lobby.cjs');

const file = directory => path.join(directory, 'DNDRglTier3745.sav');
const choose = (directory, tier) => fs.writeFileSync(file(directory), encodeSlot(['RGLTIER1', String(tier)]));

test('only a complete current-session selection can override T1', t => {
    const temp = fs.mkdtempDisposableSync(path.join(os.tmpdir(), 'tier-slot-'));
    t.after(() => temp.remove());
    const start = new Date(Date.now() - 1000).toISOString();
    const read = () => readLobbyTier(start, temp.path);
    assert.equal(read(), 1);
    for (const tier of [1, 2, 3, 4, 0, '2.0', '02']) {
        choose(temp.path, tier);
        assert.equal(read(), [1, 2, 3].includes(tier) ? tier : 1);
    }
    for (const bytes of [Buffer.from('3'), encodeSlot(['wrong', '3']), encodeSlot(['RGLTIER1', '3', '2'])]) {
        fs.writeFileSync(file(temp.path), bytes);
        assert.equal(read(), 1);
    }
    choose(temp.path, 3);
    fs.utimesSync(file(temp.path), 1, 1);
    assert.equal(read(), 1);
});

test('new arena matches sample once, prepared retries keep their tier and Ruins remain independent',
    {skip: process.platform !== 'win32'}, async t => {
    const f = await fixture(t, 'Barbarian', {source:'staged'});
    const start = () => f.control.startSelected(f.owner, f.app);
    const captured = [];
    f.control.liveInput.buildNextRoundLayout = async prepared => {
        const snapshot = JSON.parse(f.matches().find(m => m.id === prepared.matchId).snapshot);
        assert.deepEqual(snapshot.rglike, prepared.rglike);
        if (prepared.roundMode === 'rglike') {
            choose(f.saveDirectory, 3);
            const retry = bindEntryStarter(f.store, {...f.owner, runId:f.binding.runId, matchId:prepared.matchId});
            assert.equal(retry.rglike.tier, prepared.rglike.tier);
        }
        captured.push([prepared.rglike?.tier, prepared.dungeonDifficulty]);
        throw Error('end before layout');
    };
    f.selectArena();
    await assert.rejects(start(), /end before layout/);
    choose(f.saveDirectory, 2);
    await assert.rejects(start(), /end before layout/);
    await assert.rejects(start(), /end before layout/);
    f.selectRuins();
    await assert.rejects(start(), /end before layout/);
    f.dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',{gameTypeIndex:1,dungeonIdTag:'Id.Dungeon.Ruins.Normal'});
    await assert.rejects(start(), /end before layout/);
    assert.deepEqual(captured, [[1,undefined],[2,undefined],[3,undefined],[undefined,undefined],[undefined,'normal']]);
    assert.deepEqual(f.current(), f.original);
});

test('published Arena deck retains the selected tier through all fifteen stages and repeat clicks',
    {skip: process.platform !== 'win32'}, async t => {
    const f = await fixture(t, 'Barbarian', {source:'staged'});
    f.selectArena();
    choose(f.saveDirectory, 2);
    assert.equal(await f.click(), 1, f.trace());
    choose(f.saveDirectory, 3);
    assert.equal(await f.click(), 1, f.trace());
    const deck = f.readDeck();
    assert.equal(deck.tier, 2);
    assert.equal(deck.stages.length, 15);
    assert(deck.stages.every(s => s.tier === 2));
    assert.equal(f.read('prepared-source-1.json').rglike.tier, 2);
    assert.equal(JSON.parse(f.matches()[0].snapshot).rglike.tier, 2);
    f.selectRuins();
    assert.equal(await f.click(), 2, f.trace());
    assert.equal(f.read('prepared-source-2.json').rglike, undefined);
    f.selectArena();
    assert.equal(await f.click(), 3, f.trace());
    assert.equal(f.read('prepared-source-3.json').rglike.tier, 3);
    assert(f.readDeck().stages.every(s => s.tier === 3));
    assert.deepEqual(f.current(), f.original);
});
