'use strict';

const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {fixture} = require('../journey/lobby.cjs');
const {starterIds} = require('../journey/starter.cjs');
const {encodeSlot, decodeSlot} = require('../../../framework/layout/slot.cjs');
const {read: readDeath} = require('../../../framework/server/Read-Death3744.cjs');
const {observe: readAbandon, publish: publishAbandon} = require('../../../framework/server/candidate-controller-3744/Read-Abandon3745.cjs');
const {readSettlement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const {readLiveTerminalHistory} = require('../../controller/archive-evidence.cjs');
const {readRglResult} = require('../../ue_exit/read-result.cjs');

const options = {skip: process.platform !== 'win32', timeout: 60000};
const write = (directory, name, value) => {
    fs.writeFileSync(path.join(directory, name), JSON.stringify(value), {flag: 'wx'});
};
const items = (f, id) => ({character: f.store.getCharacter(f.owner.accountId, id),
    storage: f.store.storageItems(f.owner.accountId, id)});

function selectRole(f, characterId) {
    assert.equal(f.dispatch('C2S_LOBBY_ENTER_REQ', {characterId}).result, f.app.generic.SUCCESS);
    f.owner.characterId = characterId;
}

function controllerSource(f, round, minimum) {
    const prepared = path.join(f.directory, `prepared-source-${round.generation}.json`);
    return JSON.parse(execFileSync('pwsh', ['-NoLogo', '-NoProfile', '-NonInteractive', '-File',
        path.join(__dirname, 'read-source.ps1'), f.directory, round.plan.nonce, String(minimum), prepared],
    {encoding: 'utf8', windowsHide: true, timeout: 12000}));
}

async function enter(f, arena, expectedGeneration) {
    assert.equal((arena ? f.selectArena() : f.selectRuins()).result, f.app.generic.SUCCESS);
    const generation = await f.click();
    assert.equal(generation, expectedGeneration, f.trace());
    const prepared = f.read(`prepared-source-${generation}.json`);
    const planCheck = f.read(`plan-check-${generation}.json`);
    const plan = f.read(`dungeon-plan-${generation}.json`);
    const {matchId} = prepared;
    const planRows = f.readSlot('DNDRoundPlan3744.sav');
    const match = () => f.matches().find(row => row.id === matchId);
    const state = () => JSON.parse(match().snapshot);
    assert.equal(prepared.characterId, f.owner.characterId);
    assert.equal(prepared.sourceGeneration, generation);
    assert.equal(plan.generation, generation);
    assert.equal(planCheck.matchKey, plan.matchKey);
    assert.deepEqual(planRows.slice(0, 4), [arena ? 'DND3744.RGL1' : 'DND3744.3',
        plan.matchKey, String(generation), planCheck.planHash]);
    assert.equal(fs.readFileSync(path.join(f.directory, `layout-source-${generation}.bin`)).toString('ascii', 0, 8),
        arena ? 'DLRGL001' : 'DLAYOUT2');
    assert.equal(prepared.roundMode, arena ? 'rglike' : undefined);
    assert.equal(state().roundMode, prepared.roundMode);
    const deck = arena ? f.readDeck() : null;
    if (arena) {
        starterIds(prepared);
        assert.equal(deck.magic, 'DNDRGL3745.3');
        assert.deepEqual(prepared.rglikePlan, {matchKey: plan.matchKey, generation, planDigest: planCheck.planHash,
            deckMagic: deck.magic, deckDigest: deck.deckDigest});
        assert.equal(deck.matchKey, plan.matchKey);
        assert.equal(deck.generation, generation);
        assert.equal(f.readSlot('DNDRglGear3745.sav')[1], plan.matchKey);
    } else {
        assert.equal(prepared.rglikePlan, undefined);
        assert.equal(state().rglike, undefined);
        assert.deepEqual(prepared.items, f.store.getCharacter(f.owner.accountId, f.owner.characterId).items);
    }

    const {characterRevision, equipmentRevision} = prepared;
    const consumption = {Binding: f.binding, SourceGeneration: generation,
        Source: {generation, status: 100, characterRevision, equipmentRevision}};
    write(f.directory, 'source-consumed.json', consumption);
    const directory = expectedGeneration === 1 ? f.directory : path.join(f.directory, `round-${matchId}`);
    fs.mkdirSync(directory, {recursive: true});
    const entry = {...f.owner, matchId, capture: f.capture(matchId, prepared.items)};
    const receipt = f.handle('entry', matchId, entry);
    assert.equal(receipt.state, 'entered');
    write(directory, 'entry-request.json', entry);
    write(directory, 'entry-receipt.json', receipt);
    const release = () => {
        const released = f.handle('next-round', matchId, entry);
        assert.deepEqual(released, {releasedMatchId: matchId, sourceGeneration: generation});
        assert.deepEqual(f.handle('next-round', matchId, entry), released);
        assert.deepEqual(f.read(`source-consumed-${matchId}.json`), consumption);
        for (const name of ['source-consumed.json', 'native-current-input.bin']) {
            assert.equal(fs.existsSync(path.join(f.directory, name)), false, name);
        }
        return released;
    };
    return {match, state, matchId, generation, plan, planCheck, deck, prepared, directory, entry, release};
}

function dead(f, round) {
    const deathFile = path.join(f.saveDirectory, 'DNDDeath3744.sav');
    fs.writeFileSync(deathFile, encodeSlot(['DND3744.Death.1', round.plan.matchKey, String(round.generation),
        round.planCheck.planHash, '12', '0']));
    const request = readDeath(deathFile, f.directory, String(round.generation));
    assert.equal(request.matchId, round.matchId);
    assert.equal(f.handle('death', round.matchId, request).applied, true);
    assert.equal(f.handle('death', round.matchId, request).applied, false);
    assert.equal(round.match().state, 'aborted');
    const permit = fs.readFileSync(path.join(f.directory, 'death-ready.bin'));
    assert.equal(permit.toString('ascii', 0, 8), 'DNDDEAD1');
    assert.equal(permit.readBigUInt64LE(8), BigInt(round.plan.nonce));
    assert.equal(permit.readBigUInt64LE(16), BigInt(round.generation));
    assert.equal(permit.subarray(24).toString('hex'), round.plan.matchKey);
    return {request, deathFile};
}

function withdrawalRequest(f, round, itemId) {
    f.publishResult(round.prepared.rglikePlan, 1);
    const escapeObservation = {status: 'native_edge_returned', accepted: 1, completed: 1, calls: 1,
        finalStatus: 100, accountMatches: 1, pawn: 'Player'};
    const snapshot = {phase: 'final', complete: true, nativeStatus: 100, nativeSequence: 2,
        capturedAt: new Date().toISOString(), pawn: 'Player', escapeObservation};
    const result = readSettlement(round.prepared, round.entry, snapshot,
        expected => readRglResult(f.saveDirectory, expected, decodeSlot),
        (expected, terminal) => readLiveTerminalHistory(f.saveDirectory, expected, terminal, decodeSlot));
    const {storageKey} = f.fromBackend('store/inventory-rules.cjs');
    const coins = {id: itemId, slot: storageKey(2, 49), payload: {itemId: 'DesignDataItem:Id_Item_GoldCoins',
        inventoryId: 2, slotId: 49, itemUniqueId: itemId, itemCount: 3}};
    return {operation: result.operation, body: {rglikeTerminal: result.terminal,
        capture: f.capture(round.matchId, [...round.prepared.items, coins], 'final', 2)}};
}

function withdrawal(f, round, itemId) {
    const {operation, body} = withdrawalRequest(f, round, itemId);
    assert.throws(() => f.handle('extract', round.matchId, body), /Roguelike uses its own settlement/);
    assert.throws(() => f.handle('room-arrive', round.matchId), /Roguelike uses its own settlement/);
    const receipt = f.handle(operation, round.matchId, body);
    assert.equal(receipt.itemCount, 1);
    assert.deepEqual(f.handle(operation, round.matchId, body), receipt);
    assert.equal(round.match().state, 'extracted');
    return body;
}

function escapeByMenu(f, round) {
    const {matchId, generation: value, plan, planCheck, directory, entry} = round;
    const generation = String(value);
    const logDirectory = path.join(f.folder, 'synthetic-log');
    fs.mkdirSync(logDirectory);
    write(logDirectory, 'owned-client-process.json', {ProcessId: f.binding.clientPid, StartUtc: f.binding.clientStartUtc});
    const start = Math.ceil(Date.parse(entry.capture.capturedAt) / 1000) * 1000 + 2000;
    const slot = path.join(f.saveDirectory, 'DNDAbandon3745.sav');
    const publishSlot = key => {
        fs.writeFileSync(slot, encodeSlot(['DND3745.Abandon.1', key, generation, planCheck.planHash, 'level-transition']));
        fs.utimesSync(slot, (start + 500) / 1000, (start + 500) / 1000);
    };
    const lobby = '/Game/DungeonCrawler/Maps/Lobby_P';
    const transition = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P';
    const lines = [`LogLoad: LoadMap: ${lobby}`, `LogWorld: BeginTearingDown for ${transition}`,
        `LogWorld: Bringing World ${lobby}.Lobby_P up for play (max tick rate 0)`,
        `LogLoad: Took 0.900 seconds to LoadMap(${lobby})`];
    fs.writeFileSync(path.join(logDirectory, 'game.log'), lines.map((line, i) => {
        const utc = new Date(start + i * 300).toISOString();
        const stamp = utc.slice(0, 10).replaceAll('-', '.') + '-' + utc.slice(11, 23).replaceAll(':', '.').replace(/\.(\d{3})$/, ':$1');
        return `[${stamp}][  9]${line}`;
    }).join('\n') + '\n');
    const read = () => readAbandon(f.directory, directory, generation, f.saveDirectory, logDirectory);
    publishSlot('0'.repeat(32));
    assert.equal(read(), null);
    publishSlot(plan.matchKey);
    const request = read();
    assert.equal(request.matchId, matchId);
    assert.deepEqual(read(), request);
    const receipt = f.handle('abandon', matchId, request);
    assert.equal(receipt.applied, true);
    assert.equal(f.handle('abandon', matchId, request).applied, false);
    assert.equal(round.match().state, 'aborted');
    assert.equal(round.state().inventoryDeath, undefined);
    write(directory, 'abandon-receipt.json', receipt);
    write(directory, 'abandon-release.json', round.release());
    publishAbandon(f.directory, directory, generation, plan.nonce);
    const permit = fs.readFileSync(path.join(f.directory, 'abandon-ready.bin'));
    assert.equal(permit.toString('ascii', 0, 8), 'DNDQUIT1');
    assert.equal(permit.readBigUInt64LE(8), BigInt(plan.nonce));
    assert.equal(permit.readBigUInt64LE(16), BigInt(generation));
    assert.equal(permit.subarray(24).toString('hex'), plan.matchKey);
    return request;
}

test('staged process cycles arena death, withdrawal and ESC, then changes roles and modes', options, async t => {
    const f = await fixture(t, 'Barbarian', {source: 'staged'});
    const barbarian = f.owner.characterId;
    const {initializationPlan} = f.fromBackend('app/character-defaults.cjs');
    const fighter = f.store.createInitializedCharacter(f.owner.accountId, {nickname: 'CycleFighter'},
        initializationPlan('Id_PlayerCharacter_Fighter')).id;
    const barbBefore = items(f, barbarian);
    const fighterBefore = items(f, fighter);

    const first = await enter(f, true, 1);
    assert.throws(() => first.release(), /must be extracted/);
    const {request, deathFile} = dead(f, first);
    const tooLate = withdrawalRequest(f, first, '6119950');
    assert.throws(() => f.handle(tooLate.operation, first.matchId, tooLate.body), /cannot return items/);
    first.release();
    assert.equal(controllerSource(f, first, 2), null);
    assert.deepEqual(f.store.expressList(f.owner.accountId, barbarian), []);

    const second = await enter(f, true, 2);
    assert.equal(new Set([first, second].flatMap(round => starterIds(round.prepared))).size, 8);
    assert.equal(readDeath(deathFile, f.directory, '2'), null);
    assert.throws(() => f.handle('death', first.matchId, request), /current published round/);
    const final = withdrawal(f, second, '6119951');
    assert.throws(() => f.handle('death', second.matchId, {...request, matchKey: second.plan.matchKey,
        generation: 2, matchId: second.matchId, planHash: second.planCheck.planHash}), /Only an entered round/);
    second.release();
    assert.equal(f.store.expressList(f.owner.accountId, barbarian).length, 1);

    const third = await enter(f, true, 3);
    assert.throws(() => f.handle('rglike-extract', third.matchId, final), /terminal|identity|round/i);
    selectRole(f, fighter);
    const abandoned = escapeByMenu(f, third);
    assert.equal(f.store.expressList(f.owner.accountId, barbarian).length, 1);
    assert.deepEqual(items(f, barbarian), barbBefore);

    assert.equal(f.selectArena().result, f.app.generic.SUCCESS);
    assert.equal(await f.click(), 0);
    assert.equal(f.matches().length, 3);
    const ordinary = await enter(f, false, 4);
    assert.equal(controllerSource(f, ordinary, 4).matchId, ordinary.matchId);
    assert.equal(controllerSource(f, ordinary, 5), null);
    assert.equal(readDeath(deathFile, f.directory, '4'), null);
    assert.equal(f.readDeck().matchKey, third.deck.matchKey);
    assert.throws(() => f.handle('rglike-extract', ordinary.matchId, final), /Roguelike match required/);
    assert.throws(() => f.handle('abandon', ordinary.matchId, {...abandoned, ...f.owner, matchId: ordinary.matchId}),
        /abandonment evidence/i);
    dead(f, ordinary);
    ordinary.release();
    assert.deepEqual(items(f, fighter), fighterBefore);
    assert.deepEqual(f.store.expressList(f.owner.accountId, fighter), []);

    selectRole(f, barbarian);
    const fifth = await enter(f, true, 5);
    assert.equal(controllerSource(f, fifth, 5).characterId, barbarian);
    assert.equal(readDeath(deathFile, f.directory, '5'), null);
    assert.equal(new Set([first, second, third, ordinary, fifth].map(round => round.matchId)).size, 5);
    assert.equal(new Set([first, second, third, fifth].flatMap(round => starterIds(round.prepared))).size, 16);
    assert.equal(f.matches().filter(row => row.state === 'entered').length, 1);
    assert.deepEqual(items(f, barbarian), barbBefore);
});

test('diagnostic: a published but unconsumed start blocks the new role', options, async t => {
    const f = await fixture(t, 'Barbarian', {source: 'staged'});
    const firstRole = f.owner.characterId;
    const {initializationPlan} = f.fromBackend('app/character-defaults.cjs');
    const secondRole = f.store.createInitializedCharacter(f.owner.accountId, {nickname: 'CycleSecond'},
        initializationPlan('Id_PlayerCharacter_Fighter')).id;
    assert.equal(f.selectArena().result, f.app.generic.SUCCESS);
    assert.equal(await f.click(), 1, f.trace());
    const published = f.read('prepared-source-1.json');
    assert.equal(fs.existsSync(path.join(f.directory, 'source-consumed.json')), false);

    selectRole(f, secondRole);
    assert.equal(f.selectRuins().result, f.app.generic.SUCCESS);
    assert.equal(await f.click(), 0);
    assert.match(f.trace(), /Published start belongs to another selection/);
    assert.equal(f.matches().length, 1);
    assert.equal(f.matches()[0].id, published.matchId);
    assert.equal(f.matches()[0].state, 'prepared');

    selectRole(f, firstRole);
    const normal = await enter(f, false, 2);
    assert.equal(normal.prepared.characterId, firstRole);
    assert.equal(f.matches().find(row => row.id === published.matchId).state, 'aborted');
});
