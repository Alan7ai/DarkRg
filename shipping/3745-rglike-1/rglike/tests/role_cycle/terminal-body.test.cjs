'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {fixture} = require('../journey/lobby.cjs');
const {prepare, drive} = require('./terminal-body.cjs');
const {encodeSlot, decodeSlot} = require('../../../framework/layout/slot.cjs');
const {envelope} = require('../../../tools/Build-TutorialInventoryEnvelope3744.cjs');
const {resultSlotName} = require('../../ue_exit/read-result.cjs');
const options = {skip: process.platform !== 'win32', timeout: 45000};
const deathName = 'DNDDeath3744.sav';

function writeJson(directory, name, data) {
    fs.writeFileSync(path.join(directory, name), JSON.stringify(data), {flag: 'wx'});
}

async function start(t, arena = true) {
    const f = await fixture(t, 'Barbarian', {source: 'staged'});
    prepare(f.folder);
    // Use the runtime's real archiver without altering its path/identity checks.
    // The existing journey fixture uses a label that its CLI does not accept.
    const binding = {...f.binding, runId: 'InventoryRoundtrip-' + Date.now()};
    const directory = path.join(f.folder, 'runtime/runs', binding.runId);
    const logs = path.join(f.folder, 'synthetic-log');
    fs.mkdirSync(directory);
    fs.mkdirSync(logs);
    const {TutorialInventoryControl} = f.fromBackend('app/tutorial-inventory-control.cjs');
    const source = new TutorialInventoryControl({enabled: true, token: 'b'.repeat(64), binding,
        nativeNonce: '987654321012', sourceDirectory: directory, liveInputEnabled: true,
        layoutInputEnabled: true, repeatRounds: true, followSelection: true, startOnClick: true});
    // The start rendezvous is already covered by the journey fixture. This
    // fixture begins at the authenticated handler and never opens another pipe.
    source.lobby = {accountId: f.owner.accountId, server: {listening: true}, note() {}};
    source.routeDigest = 'c'.repeat(64);
    const config = {version: 3032, binding, followSelection: true, repeatRounds: true};
    writeJson(directory, 'controller-configuration.json', config);
    assert.equal((arena ? f.selectArena() : f.selectRuins()).result, f.app.generic.SUCCESS);
    const prepared = await source.startSelected(f.owner, f.app);
    const {matchId, sourceGeneration, rglikePlan} = prepared;
    const round = path.join(directory, `round-${matchId}`);
    fs.mkdirSync(round);
    const prepFile = path.join(directory, `prepared-source-${sourceGeneration}.json`);
    const handle = (operation, body) => source.handle(operation, body, f.app, () => true);
    const bagCount = prepared.items.filter(item => item.payload.inventoryId === 2).length;
    const snapshot = {phase: 'entry', complete: true, nativeStatus: 100, nativeSequence: 2, sequence: 1,
        pawn: '0x90', playerKey: 'FixturePawn', worldKey: 'FixtureWorld', capturedAt: new Date().toISOString(),
        bagCount, equipCount: prepared.items.length - bagCount, items: prepared.items};
    const entry = envelope(config, prepared, snapshot);
    const consumption = {Binding: binding, SourceGeneration: sourceGeneration, Source: {
        generation: sourceGeneration, status: 100, characterRevision: prepared.characterRevision,
        equipmentRevision: prepared.equipmentRevision}};
    writeJson(directory, 'source-consumed.json', consumption);
    const receipt = handle('entry', entry);
    assert.equal(receipt.state, 'entered');
    writeJson(round, 'entry-request.json', entry);
    writeJson(round, 'entry-receipt.json', receipt);
    const check = JSON.parse(fs.readFileSync(path.join(directory, `plan-check-${sourceGeneration}.json`), 'utf8'));
    const scope = [check.matchKey, String(sourceGeneration), check.planHash];
    let nonce, selectedRoom, history, historyBytes;
    if (arena) {
        const deck = f.readDeck();
        assert.equal(deck.magic, 'DNDRGL3745.3');
        assert.deepEqual(rglikePlan, {matchKey: deck.matchKey, generation: deck.generation, planDigest: deck.planDigest,
            deckMagic: deck.magic, deckDigest: deck.deckDigest});
        const [firstStage] = deck.stages;
        nonce = firstStage.nonce;
        [selectedRoom] = firstStage.rooms;
        history = `DNDRglHistory3745_${deck.matchKey}.sav`;
        historyBytes = encodeSlot([`1|1|boot||0/0|${nonce}|1`]);
        fs.writeFileSync(path.join(f.saveDirectory, history), historyBytes, {flag: 'wx'});
    }
    return {f, source, matchId, round, directory, logs, handle, prepared, prepFile, snapshot, history, historyBytes,
        scope, nonce, selectedRoom, consumption, state: () => f.matches().find(row => row.id === matchId).state,
        packages: () => f.store.expressList(f.owner.accountId, f.owner.characterId)};
}

function writeDeath(run, name = deathName) {
    const bytes = encodeSlot(['DND3744.Death.1', ...run.scope, '27', '0']);
    fs.writeFileSync(path.join(run.f.saveDirectory, name), bytes, {flag: 'wx'});
    return bytes;
}

function writeResult(run) {
    const result = resultSlotName(run.scope[0]);
    const {id, boon} = run.selectedRoom;
    const step = (phase, name, counts, seconds) => [1, phase, name, id, counts, run.nonce, seconds].join('|');
    run.historyBytes = encodeSlot([...decodeSlot(run.historyBytes),
        step(2, 'map-trait:' + boon, '0/0', 8), step(3, 'room-request', '0/0', 9), step(4, 'landed', '0/10', 15),
        step(5, 'earned', '7/10', 23), step(8, 'withdrawn', '7/10', 26)]);
    fs.writeFileSync(path.join(run.f.saveDirectory, run.history), run.historyBytes);
    fs.writeFileSync(path.join(run.f.saveDirectory, result),
        encodeSlot(['DND3745.RglResult.1', ...run.scope, '1', run.nonce, 'withdrawn', 'kills']), {flag: 'wx'});
    return result;
}

function writeAbandon(run) {
    const lobby = '/Game/DungeonCrawler/Maps/Lobby_P';
    const oldWorld = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P';
    const start = Math.ceil(Date.parse(run.snapshot.capturedAt) / 1000) * 1000 + 2000;
    const lines = [`LogLoad: LoadMap: ${lobby}`, `LogWorld: BeginTearingDown for ${oldWorld}`,
        `LogWorld: Bringing World ${lobby}.Lobby_P up for play (max tick rate 0)`,
        `LogLoad: Took 0.900 seconds to LoadMap(${lobby})`];
    fs.writeFileSync(path.join(run.logs, 'game.log'), lines.map((line, i) => {
        const utc = new Date(start + 300 * i).toISOString();
        const stamp = utc.slice(0, 10).replaceAll('-', '.') + '-' + utc.slice(11, 19).replaceAll(':', '.') + ':' + utc.slice(20, 23);
        return `[${stamp}][  9]${line}`;
    }).join('\n') + '\n');
    const {clientPid: ProcessId, clientStartUtc: StartUtc} = run.prepared.binding;
    writeJson(run.logs, 'owned-client-process.json', {ProcessId, StartUtc});
    const file = path.join(run.f.saveDirectory, 'DNDAbandon3745.sav');
    fs.writeFileSync(file, encodeSlot(['DND3745.Abandon.1', ...run.scope, 'level-transition']), {flag: 'wx'});
    fs.utimesSync(file, (start + 500) / 1000, (start + 500) / 1000);
}

function acceptedSnapshot(run) {
    const {storageKey} = run.f.fromBackend('store/inventory-rules.cjs');
    const item = {id: '61193423', slot: storageKey(2, 0), payload: {inventoryId: 2, slotId: 0,
        itemId: 'DesignDataItem:Id_Item_GoldCoins', itemUniqueId: '61193423', itemCount: 3}};
    const {pawn, items} = run.snapshot;
    return {...run.snapshot, phase: 'final', sequence: 2, bagCount: 1, items: [...items, item],
        capturedAt: new Date().toISOString(),
        escapeObservation: {status: 'native_edge_returned', calls: 1, completed: 1, accepted: 1, accountMatches: 1,
            finalStatus: 100, pawn}};
}

function replay(run, snapshot, {beforePost, deathDuringFinal} = {}) {
    return drive({project: run.f.folder, session: run.directory, round: run.round, saveDirectory: run.f.saveDirectory,
        logDirectory: run.logs, preparedPath: run.prepFile, nativeNonce: run.source.liveInput.nonce,
        snapshot, handle: run.handle, beforePost, deathDuringFinal});
}

const has = (run, name) => fs.existsSync(path.join(run.round, name));
const read = (run, name) => JSON.parse(fs.readFileSync(path.join(run.round, name), 'utf8'));
const empty = {status: 'not_captured', complete: false, nativeSequence: 0, nativeStatus: 0,
    escapeObservation: {status: 'edge_not_observed'}};

function assertReleased(run) {
    assert(!fs.existsSync(path.join(run.directory, 'source-consumed.json')));
    assert(!fs.existsSync(path.join(run.directory, 'native-current-input.bin')));
    const consumed = path.join(run.directory, `source-consumed-${run.matchId}.json`);
    assert.deepEqual(JSON.parse(fs.readFileSync(consumed, 'utf8')), run.consumption);
    if (run.history) assert.deepEqual(fs.readFileSync(path.join(run.round, run.history)), run.historyBytes);
}

test('the terminal module rejects the candidate root before mirroring or starting a child', async () => {
    const project = path.resolve(__dirname, '../../..');
    assert.throws(() => prepare(project), /generated journey fixture directory/);
    await assert.rejects(drive({project, handle() { throw new Error('Should have rejected fixture root'); }}),
        /generated journey fixture directory/);
});

test('actual staged 3724 body verifies terminal, uses the native envelope and archives before release', options, async t => {
    const run = await start(t);
    const resultName = writeResult(run);
    writeAbandon(run);
    const snapshot = acceptedSnapshot(run);
    const watched = await replay(run, snapshot);
    assert.equal(watched.failure, null);
    assert.deepEqual(watched.ops, ['rglike-extract', 'next-round']);
    assert.equal(watched.snapshotReads, 1);
    assert.equal(run.state(), 'extracted');
    assert.equal(run.packages().length, 1);
    assert.equal(read(run, 'final-receipt.json').itemCount, 1);
    assert.deepEqual(read(run, 'final-request.json').capture.items, snapshot.items);
    assert.equal(read(run, 'rglike-terminal.json').outcome, 'withdrawn');
    assert(!has(run, 'abandon-receipt.json'));
    assert.deepEqual(decodeSlot(fs.readFileSync(path.join(run.round, 'DNDRglExitAck3745.sav'))).slice(1),
        decodeSlot(fs.readFileSync(path.join(run.round, resultName))).slice(1));
    assertReleased(run);
});

test('actual staged 3724 body prioritizes same-round death over confirmed success or menu departure', options, async t => {
    const run = await start(t);
    const death = writeDeath(run);
    writeResult(run);
    writeAbandon(run);
    const watched = await replay(run, acceptedSnapshot(run));
    assert.equal(watched.failure, null);
    assert.deepEqual(watched.ops, ['death', 'next-round']);
    assert.equal(watched.snapshotReads, 0);
    assert.equal(run.state(), 'aborted');
    assert.equal(run.packages().length, 0);
    assert.deepEqual(Buffer.from(read(run, 'death-native.json').content, 'base64'), death);
    assert.equal(read(run, 'death-receipt.json').outcome, 'death');
    assert(!has(run, 'final-receipt.json') && !has(run, 'abandon-receipt.json'));
    assertReleased(run);
});

function reconnectSelection(run) {
    const {f} = run;
    const {initializationPlan} = f.fromBackend('app/character-defaults.cjs');
    const classPlan = initializationPlan('Id_PlayerCharacter_Barbarian');
    const original = {accountId: f.owner.accountId, token: f.context.token, characterId: f.owner.characterId};
    const otherRole = f.store.createInitializedCharacter(original.accountId, {nickname: 'OtherRole'}, classPlan);
    const otherAccount = f.store.account('WrongAccount', 'fixture-password');
    const wrongRole = f.store.createInitializedCharacter(otherAccount.id, {nickname: 'Elsewhere'}, classPlan);
    const other = {accountId: otherAccount.id, token: f.store.login('WrongAccount', 'fixture-password').token,
        characterId: wrongRole.id};
    const selections = [other, {...original, characterId: otherRole.id}, original];
    let index = 0;
    return operation => {
        if (operation !== 'selection') return;
        const selected = selections[index++];
        assert(selected, 'Candidate should accept the original owner when available');
        Object.assign(f.context, {token: selected.token, accountId: selected.accountId});
        assert.equal(f.dispatch('C2S_LOBBY_ENTER_REQ', {characterId: selected.characterId}).result, f.app.generic.SUCCESS);
        assert.equal(run.state(), 'entered');
        const stateFile = path.join(run.directory, 'inventory-controller-status.json');
        const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
        assert.equal(state.Phase, 'rglike_waiting_for_original_lobby_role');
        assert.equal(state.Detail.Operation, 'death');
        assert(has(run, 'death-native.json') && has(run, 'death-request.json') && !has(run, 'death-receipt.json'));
    };
}

for (const mode of ['initial read', 'inside successful-final window']) {
    test(`staged 3724 retries ${mode} death only after the original account and role return`, options, async t => {
        const run = await start(t);
        const beforePost = reconnectSelection(run);
        if (mode === 'initial read') run.f.context.token = '0'.repeat(64);
        else run.f.context.selectedCharacter = null;
        let snapshot = empty;
        let deathDuringFinal;
        const bytes = mode === 'initial read' ? writeDeath(run) : writeDeath(run, 'pending-death.fixture');
        if (mode !== 'initial read') {
            deathDuringFinal = path.join(run.f.saveDirectory, 'pending-death.fixture');
            writeResult(run);
            snapshot = acceptedSnapshot(run);
        }
        const watched = await replay(run, snapshot, {beforePost, deathDuringFinal});
        assert.equal(watched.failure, null);
        assert.deepEqual(watched.ops, ['death', 'selection', 'selection', 'selection', 'death', 'next-round']);
        assert.equal(watched.snapshotReads, mode === 'initial read' ? 0 : 1);
        assert.equal(run.state(), 'aborted');
        assert.deepEqual(Buffer.from(read(run, 'death-native.json').content, 'base64'), bytes);
        assert.equal(read(run, 'death-receipt.json').outcome, 'death');
        assert(!has(run, 'final-receipt.json') && !has(run, 'abandon-receipt.json'));
        assertReleased(run);
    });
}

test('staged 3724 keeps permanent Roguelike death rejection and ordinary death on their existing stop path', options, async t => {
    for (const arena of [true, false]) {
        const run = await start(t, arena);
        writeDeath(run);
        if (!arena) run.f.context.selectedCharacter = null;
        const beforePost = operation => {
            if (!arena || operation !== 'death') return;
            assert(has(run, 'death-request.json'));
            const marker = path.join(run.directory, 'source-consumed.json');
            fs.writeFileSync(marker, JSON.stringify({...run.consumption, SourceGeneration: 999}));
        };
        const watched = await replay(run, empty, {beforePost});
        assert.match(watched.failure, arena ? /Death does not match the consumed native source/ : /One authenticated current selection/);
        assert.deepEqual(watched.ops, ['death']);
        assert(has(run, 'death-request.json') && !has(run, 'death-receipt.json'));
        assert.equal(run.state(), 'entered');
        assert(fs.existsSync(path.join(run.directory, 'source-consumed.json')));
    }
});

test('ordinary death continues through the existing submission and release behavior', options, async t => {
    const run = await start(t, false);
    writeDeath(run);
    const watched = await replay(run, empty);
    assert.equal(watched.failure, null);
    assert.deepEqual(watched.ops, ['death', 'next-round']);
    assert.equal(run.state(), 'aborted');
    assert.equal(read(run, 'death-receipt.json').outcome, 'death');
    assert(!has(run, 'death-native.json'));
    assertReleased(run);
});

test('actual staged 3724 body confirms Esc with a second empty observation and archives a release permit', options, async t => {
    const run = await start(t);
    writeAbandon(run);
    writeResult(run);
    const watched = await replay(run, empty);
    assert.equal(watched.failure, null);
    assert.deepEqual(watched.ops, ['abandon', 'next-round']);
    assert.equal(watched.snapshotReads, 2);
    assert.equal(run.state(), 'aborted');
    assert.equal(run.packages().length, 0);
    assert.equal(read(run, 'abandon-receipt.json').outcome, 'abandon');
    assert(!has(run, 'final-receipt.json'));
    assert.equal(fs.readFileSync(path.join(run.round, 'abandon-permit.bin'), 'ascii').slice(0, 8), 'DNDQUIT1');
    assertReleased(run);
});
