'use strict';

const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {DatabaseSync} = require('node:sqlite');
const {test} = require('node:test');
const {BARBARIAN, starterItemsFromSnapshot} = require('../../entry/barbarian-entry.cjs');
const {decideRestart} = require('../../server/restart/decide.cjs');
const {encodeRglLayout} = require('../../ruins/layout.cjs');
const {envelope} = require('../../../tools/Build-TutorialInventoryEnvelope3744.cjs');
const {record} = require('../../../backend/src/app/tutorial-live-input.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {Store} = require('../../../runtime/lower-floor-3744/backend/src/store/store.cjs');
const {settleRun} = require('../../../runtime/lower-floor-3744/backend/src/store/rglike-settle-run.cjs');

const binding = {
    version: 1, runId: 'first-capture-fixture', clientPid: 12345,
    clientStartUtc: '2026-12-26T12:00:00.0000000Z', nonce: '1'.repeat(64),
};
const owner = {
    accountId: 'fixture-account', characterId: 'fixture-character',
    matchId: 'c999af41-82b5-42b7-9c17-a84ca26248e0',
};
const marker = {version: 1, runId: binding.runId, starterItemUniqueId: '9007199254741001'};
const currentMarker = {...marker, version: 2,
    starterConsumableUniqueIds: ['9007199254741010', '9007199254741011', '9007199254741012']};
const config = {
    version: 3032, enabled: true, followSelection: true, repeatRounds: true,
    startOnClick: true, layoutInputEnabled: true, liveInputEnabled: true,
    nativeNonce: BigInt('0x' + binding.nonce.slice(0, 16)).toString(), binding,
};
const nativeAxe = JSON.parse(execFileSync('pwsh', [
    '-NoProfile', '-File', path.join(__dirname, 'decode.ps1'),
], {encoding: 'utf8', windowsHide: true}));

function captureFixture(phase, items) {
    const bagCount = items.filter(item => item.payload.inventoryId === 2).length;
    return {
        phase, items, sequence: phase === 'entry' ? 1 : 2,
        capturedAt: phase === 'entry' ? '2026-12-26T12:00:01.0000000Z' : '2026-12-26T12:00:02.0000000Z',
        status: 'complete_owned_native_snapshot', complete: true, nativeStatus: 100, nativeSequence: 2,
        pawn: '0x10001', world: '0x20001', gameMode: '0x30001', accountSession: '0x40001',
        worldKey: '20001:30001', playerKey: '1:1:10001', characterBindingVerified: true,
        controlledPawnVerified: true, bagCount, equipCount: items.length - bagCount,
    };
}

function databaseSnapshot(rglike = marker) {
    return {
        id: owner.characterId, account_id: owner.accountId, class_id: BARBARIAN, revision: 1,
        items: [], inventoryCaptureBinding: binding, roundMode: 'rglike', rglike,
    };
}

function checkEntryAndSettlement(t, bindingMarker) {
    const db = new DatabaseSync(':memory:');
    t.after(() => db.close());
    db.exec(`
        CREATE TABLE characters(id TEXT PRIMARY KEY, account_id TEXT);
        CREATE TABLE character_equipment_state(character_id TEXT PRIMARY KEY, state TEXT, revision INTEGER);
        CREATE TABLE matches(id TEXT PRIMARY KEY, character_id TEXT, state TEXT, entry_revision INTEGER, snapshot TEXT);
        CREATE TABLE items(id TEXT PRIMARY KEY, character_id TEXT, payload TEXT);
        CREATE TABLE settlements(match_id TEXT PRIMARY KEY, fingerprint TEXT, receipt TEXT);
        CREATE TABLE express_shipments(match_id TEXT PRIMARY KEY, manifest TEXT);
        CREATE TABLE express_items(ticket TEXT PRIMARY KEY, match_id TEXT, native_id TEXT, payload TEXT);
        CREATE TABLE match_item_identities(match_id TEXT, native_item_id TEXT, persistent_item_id TEXT);
    `);
    const snapshot = databaseSnapshot(bindingMarker);
    const [starter, ...supplies] = starterItemsFromSnapshot(bindingMarker);
    db.prepare('INSERT INTO characters VALUES (?,?)').run(owner.characterId, owner.accountId);
    db.prepare('INSERT INTO matches VALUES (?,?,?,?,?)')
        .run(owner.matchId, owner.characterId, 'prepared', 1, JSON.stringify(snapshot));
    const store = {
        db, tx: Store.prototype.tx, enterMatch: Store.prototype.enterMatch,
        characterLoadout: Store.prototype.characterLoadout,
        getCharacter(accountId, characterId) {
            assert.deepEqual([accountId, characterId], [owner.accountId, owner.characterId]);
            return snapshot;
        },
    };
    const prepared = {...owner, binding};
    assert.equal(nativeAxe.id, starter.id);
    assert.equal(nativeAxe.payload.itemUniqueId, starter.id);
    assert.deepEqual([nativeAxe.slot, nativeAxe.payload.inventoryId, nativeAxe.payload.slotId], [10, 3, 10]);
    for (const key of ['secondaryPropertyArray', 'secondaryEnchantArray', 'permittedAreaArray']) {
        assert.deepEqual(nativeAxe.payload[key], []);
    }
    for (const key of ['itemAmmoCount', 'itemContentsCount', 'lootState', 'originType', 'tradable']) {
        assert.equal(nativeAxe.payload[key], 0);
    }
    assert.equal(nativeAxe.payload.originNickName, '');
    assert.equal(nativeAxe.payload.originSteamingModeNickName, '');
    for (const key of ['attrs', 'durability', 'itemDurability']) assert(!Object.hasOwn(nativeAxe.payload, key));

    const falseDamage = structuredClone(nativeAxe);
    falseDamage.payload.primaryPropertyArray[0].propertyValue = 38;
    const wrongUid = {...nativeAxe, id: '9007199254741003',
        payload: {...nativeAxe.payload, itemUniqueId: '9007199254741003'}};
    const changedLootState = {...nativeAxe, payload: {...nativeAxe.payload, lootState: 1}};
    const incorrect = [falseDamage, wrongUid, changedLootState].map(wrong => [wrong, ...supplies]);
    if (supplies.length) {
        const [torch, otherTorch, potion] = supplies;
        const incomplete = envelope(config, prepared, captureFixture('entry', [nativeAxe, torch, potion]));
        assert.throws(() => store.enterMatch(owner.accountId, owner.matchId, incomplete.capture), /incomplete bag\/equipment read/);
        incorrect.push([nativeAxe, torch, otherTorch,
            {...potion, payload: {...potion.payload, itemCount: 2}}]);
    }
    for (const wrong of incorrect) {
        const request = envelope(config, prepared, captureFixture('entry', wrong));
        assert.throws(() => store.enterMatch(owner.accountId, owner.matchId, request.capture), /native entry differs/);
    }
    const entry = envelope(config, prepared, captureFixture('entry', [nativeAxe, ...supplies]));
    assert.equal(store.enterMatch(owner.accountId, owner.matchId, entry.capture).state, 'entered');

    // The starter moves to the backpack. A separate drop of the same gray axe is equipped.
    const movedStarter = {...nativeAxe, slot: -1, payload: {...nativeAxe.payload, inventoryId: 2, slotId: 0}};
    const dropped = {...nativeAxe, id: '9007199254741002',
        payload: {...nativeAxe.payload, itemUniqueId: '9007199254741002'}};
    const newLoot = [dropped];
    const held = [movedStarter, ...supplies];
    if (supplies.length) {
        const potion = held.pop();
        const itemUniqueId = '9007199254741004';
        held.push({...potion, payload: {...potion.payload, itemCount: 2}});
        newLoot.push({id: itemUniqueId, slot: -10,
            payload: {...potion.payload, itemUniqueId, inventoryId: 2, slotId: 9, itemCount: 2}});
    }
    const {capture, items} = envelope(config, prepared, captureFixture('final', [...held, ...newLoot]));
    const codec = new Codec(loadSchema(path.resolve(__dirname, '../../../research/evidence/descriptors')));
    for (const item of items) {
        const wire = codec.encode('DC.Packet.SItem', item.payload);
        const decoded = codec.decode('DC.Packet.SItem', wire);
        assert.equal(decoded.itemUniqueId, BigInt(item.id));
        assert.deepEqual(decoded.primaryPropertyArray, item.payload.primaryPropertyArray);
    }
    const terminal = {...owner, runId: binding.runId, outcome: 'extracted', capture: {...capture, items}};
    const receipt = settleRun(store, terminal);
    assert.equal(receipt.itemCount, newLoot.length);
    assert.deepEqual(settleRun(store, terminal), receipt);
    const mappings = db.prepare('SELECT native_item_id,persistent_item_id FROM match_item_identities').all();
    assert.deepEqual(mappings.map(item => item.native_item_id).sort(), newLoot.map(item => item.id).sort());
    const parcels = db.prepare('SELECT native_id,payload FROM express_items').all();
    assert.equal(parcels.length, newLoot.length);
    for (const item of newLoot) {
        const itemUniqueId = mappings.find(mapping => mapping.native_item_id === item.id).persistent_item_id;
        const parcel = parcels.find(row => row.native_id === itemUniqueId);
        assert.deepEqual(JSON.parse(parcel.payload), {...item.payload, itemUniqueId});
    }
}

test('the C# export can enter and settle a legacy run while excluding only the bound starter UID',
    t => checkEntryAndSettlement(t, marker));
test('the C# axe export and all current supplies enter together and only acquired loot settles',
    t => checkEntryAndSettlement(t, currentMarker));

test('restart closes a consumed preparation interrupted after a complete C# export', t => {
    const scratch = fs.mkdtempDisposableSync(path.join(__dirname, '.first-capture-'));
    t.after(() => scratch.remove());
    const runsDirectory = path.join(scratch.path, 'runs');
    const saveDirectory = path.join(scratch.path, 'saves');
    const session = path.join(runsDirectory, binding.runId);
    const firewallRun = path.join(runsDirectory, 'FirewallStartup-20261226-120000');
    for (const location of [session, saveDirectory, firewallRun]) fs.mkdirSync(location, {recursive: true});
    const write = (location, file, value) => fs.writeFileSync(path.join(location, file), JSON.stringify(value));
    const digest = 'b'.repeat(64);
    const matchKey = createHash('sha256').update(owner.matchId).digest('hex').slice(0, 32);
    const rglikePlan = {matchKey, generation: 1, planDigest: digest};
    const gear = {version: 2, ...rglikePlan};
    const starterItems = starterItemsFromSnapshot(currentMarker);
    const prepared = {
        ...owner, version: 1, binding, rglike: currentMarker, roundMode: 'rglike', sourceGeneration: 1,
        rglikePlan, classId: BARBARIAN, nickname: 'FixtureRole', level: 1, gender: 1,
        characterRevision: 1, equipmentRevision: 0, items: starterItems, wire44Hex: '08',
        equips: Array.from({length: 6}, (_, i) => ({index: i + 1, type: i < 4 ? 1 : 2})),
    };
    const plan = {generation: 1, matchKey, nonce: config.nativeNonce, seed: '8'};
    write(firewallRun, 'owned-client-process.json', {ProcessId: binding.clientPid,
        StartUtc: binding.clientStartUtc, SHA256: 'a'.repeat(64)});
    write(session, 'controller-configuration.json', {...config, firewallRun});
    write(session, 'prepared-source-1.json', prepared);
    write(session, 'prepared.json', prepared);
    write(session, 'dungeon-plan-1.json', plan);
    write(session, 'plan-check-1.json', {matchKey, planHash: digest, seed: plan.seed});
    write(session, 'scene-plan-1.json', {sha256: digest, seed: plan.seed});
    fs.writeFileSync(path.join(session, 'layout-source-1.bin'),
        encodeRglLayout(record(prepared, config.nativeNonce, 1), {...plan, roundMode: 'rglike'}));
    write(session, 'source-consumed.json', {Binding: binding, SourceGeneration: 1,
        Source: {generation: 1, status: 100, characterRevision: 1, equipmentRevision: 0}});
    const input = {
        match: {id: owner.matchId, character_id: owner.characterId, entry_revision: 1, state: 'prepared',
            snapshot: JSON.stringify(databaseSnapshot({...currentMarker, gear}))},
        accountId: owner.accountId, settlementPresent: false, runsDirectory, saveDirectory, stoppedBinding: binding,
    };
    const expected = {action: 'close', reason: 'interrupted-before-entry-commit'};
    assert.deepEqual(decideRestart(input), expected, 'Fixture published and consumed the correct prepared source');
    const capture = captureFixture('entry', [nativeAxe, ...starterItems.slice(1)]);
    write(session, 'entry-native.json', capture);
    write(session, 'entry-possession-proof.json', {Mode: 'observe_only', ProcessId: binding.clientPid,
        ProcessStartUtc: binding.clientStartUtc, ClientSHA256: 'a'.repeat(64), Pawn: capture.pawn});
    write(session, 'entry-request.json', envelope(config, prepared, capture));
    const recovered = decideRestart(input);
    assert.deepEqual(recovered, expected, JSON.stringify(recovered));

    const admittedSnapshot = JSON.parse(input.match.snapshot);
    admittedSnapshot.inventoryEntryCapture = envelope(config, prepared, capture).capture;
    assert.deepEqual(decideRestart({...input,
        match: {...input.match, state: 'entered', snapshot: JSON.stringify(admittedSnapshot)},
    }), {action: 'close', reason: 'interrupted-without-terminal'});

    const moved = structuredClone(capture);
    moved.items[0].slot = moved.items[0].payload.slotId = 12;
    write(session, 'entry-native.json', moved);
    const badSlot = decideRestart(input);
    assert.equal(badSlot.action, 'quarantine');
    assert.match(badSlot.detail, /native entry differs/);

    write(session, 'entry-native.json', capture);
    const archived = envelope(config, prepared, capture);
    archived.capture.itemsSHA256 = 'c'.repeat(64);
    write(session, 'entry-request.json', archived);
    const badArchive = decideRestart(input);
    assert.equal(badArchive.action, 'quarantine');
    assert.match(badArchive.detail, /uncommitted request conflicts/i);
});
