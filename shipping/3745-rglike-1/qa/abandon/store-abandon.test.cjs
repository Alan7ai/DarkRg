'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot} = require('../../framework/layout/slot.cjs');
const root = path.resolve(__dirname, '../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const backend = path.join(instance, 'backend/src');
const {TutorialInventoryControl} = require(path.join(backend, 'app/tutorial-inventory-control.cjs'));
const {Store} = require(path.join(backend, 'store/store.cjs'));
const {itemFingerprint} = require(path.join(backend, 'store/match-inventory-capture.cjs'));

const map = '/Game/DungeonCrawler/Maps/Lobby_P';
const entryTime = '2026-12-26T06:58:00.000Z';
const loadAt = '2026-12-26T06:59:24.022Z';
const completedAt = '2026-12-26T06:59:27.801Z';

function scratch(t, parent) {
  const folder = fs.mkdtempSync(path.join(parent, 'Test3745Abandon-'));
  t.after(() => {
    assert.equal(path.dirname(fs.realpathSync.native(folder)), fs.realpathSync.native(parent));
    assert(path.basename(folder).startsWith('Test3745Abandon-'));
    fs.rmSync(folder, {recursive: true, force: true});
  });
  return folder;
}

function fixture(t, {entered = true, atSessionRoot = false} = {}) {
  const journal = scratch(t, path.join(root, 'runtime/runs'));
  const store = new Store(path.join(instance, 'backend', path.basename(journal), 'qa.sqlite'));
  const dbDirectory = path.join(instance, 'backend', path.basename(journal));
  t.after(() => {
    store.close();
    assert.equal(path.dirname(fs.realpathSync.native(dbDirectory)), fs.realpathSync.native(path.join(instance, 'backend')));
    assert(path.basename(dbDirectory).startsWith('Test3745Abandon-'));
    fs.rmSync(dbDirectory, {recursive: true, force: true});
  });
  const clientStartUtc = '2026-12-26T06:57:00.000Z';
  const binding = {version: 1, runId: path.basename(journal), clientPid: 123, clientStartUtc, nonce: 'a'.repeat(64)};
  const controller = new TutorialInventoryControl({enabled: true, token: 'b'.repeat(64), binding, nativeNonce: '7',
    sourceDirectory: journal, liveInputEnabled: true, layoutInputEnabled: true, repeatRounds: true,
    followSelection: true, startOnClick: true});
  const accountId = store.account('isolated', 'password').id;
  const otherAccountId = store.account('other', 'password').id;
  const classId = 'Id_PlayerCharacter_Rogue';
  const role = (owner, nickname) => store.character(owner, {nickname, classId});
  const characterId = role(accountId, 'TestRogue').id;
  const nextRole = role(accountId, 'OtherRogue').id;
  const foreignRole = role(otherAccountId, 'ForeignRogue').id;
  const items = [{id: '3000000001', slot: 0, payload: {itemUniqueId: '3000000001',
    itemId: 'DesignDataItem:Id_Item_Bandage_1001', itemCount: 1, inventoryId: 2, slotId: 0}}];
  const insertItem = store.db.prepare('INSERT INTO items VALUES(?,?,?,?)');
  insertItem.run(items[0].id, characterId, items[0].slot, JSON.stringify(items[0].payload));
  insertItem.run('3000000002', characterId, -1000, JSON.stringify({...items[0].payload,
    itemUniqueId: '3000000002', inventoryId: 4}));
  const matchId = store.prepareMatch(accountId, characterId, binding).id;
  const owner = {accountId, characterId, matchId};
  const context = {state: 'authenticated', accountId, selectedCharacter: characterId, token: store.login('isolated', 'password').token};
  const app = {contexts: new Map([['game', context]]), store, codec: {encode() {}}};
  const call = (op, details = {}) => controller.handle(op, {...owner, ...details}, app, () => 0);
  const capture = (phase, extra) => ({version: 1, phase, ...owner, binding, playerKey: 'Rogue', worldKey: 'Tutorial',
    capturedAt: entryTime, sequence: 1, errors: [], itemsSHA256: itemFingerprint(items),
    inventories: [{inventoryId: 2, complete: true, readCount: 1, expectedCount: 1},
      {inventoryId: 3, complete: true, readCount: 0, expectedCount: 0}], ...extra});
  if (entered) call('entry', {capture: capture('entry', {items})});
  const final = {items, capture: capture('final', {sequence: 2, extraction: {
    kind: 'native-extraction-accepted', accepted: true, sequence: 1}})};
  controller.liveInput.lastPrepared = {...owner, sourceGeneration: 1, characterRevision: 0, equipmentRevision: 0, binding};
  const consumed = {Binding: binding, SourceGeneration: 1, Source: {generation: 1, status: 100, characterRevision: 0, equipmentRevision: 0}};
  const write = (file, data) => fs.writeFileSync(path.join(journal, file), JSON.stringify(data));
  write('source-consumed.json', consumed);
  const matchKey = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
  const planHash = 'c'.repeat(64);
  write('dungeon-plan-1.json', {generation: 1, nonce: '7', matchKey, seed: '13'});
  write('plan-check-1.json', {matchKey, planHash, seed: '13'});
  const round = atSessionRoot ? '.' : 'round-' + matchId;
  if (!atSessionRoot) fs.mkdirSync(path.join(journal, round));
  if (entered) write(round + '/entry-receipt.json', {id: matchId, state: 'entered'});
  const request = {...owner, matchKey, planHash, generation: 1, reason: 'native-level-transition-to-lobby',
    transition: 'LevelTransition', lobbyLoaded: true, managerDead: false, managerExtracted: false, firstLocalRole: true};
  const lines = [
    '[2026.12.26-06.59.24:022][584]LogLoad: LoadMap: ' + map,
    '[2026.12.26-06.59.24:022][584]LogWorld: BeginTearingDown for /Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P',
    '[2026.12.26-06.59.26:944][584]LogWorld: Bringing World ' + map + '.Lobby_P up for play (max tick rate 400) at 2026.12.26-14.59.26',
    '[2026.12.26-06.59.27:801][584]LogLoad: Took 3.779231 seconds to LoadMap(' + map + ')',
  ];
  const evidence = {request, slotMtimeUtc: '2026-12-26T06:59:24.250Z', lobby: {loadAt, completedAt, frame: '584', lines}};
  const emitEvidence = (value = evidence) => write(round + '/abandon-evidence.json', value);
  const emitSlot = (key = matchKey) => fs.writeFileSync(path.join(journal, round, 'abandon-transition.sav'),
    encodeSlot(['DND3745.Abandon.1', key, '1', planHash, 'level-transition']));
  const match = () => {
    const row = store.db.prepare('SELECT state,snapshot FROM matches WHERE id=?').get(matchId);
    return {...row, snapshot: JSON.parse(row.snapshot)};
  };
  const count = table => store.db.prepare('SELECT count(*) AS n FROM ' + table).get().n;
  function sealCourierVisit() {
    const receiverKey = 'CourierActor', item = items[0];
    const receiver = {key: receiverKey, inventoryKey: 'NativeInventory', inventoryId: 40,
      grid: {width: 6, height: 5}, complete: true, expectedCount: 1, slots: [{slot: 0, item}]};
    const identity = {pawn: 'RoguePawn', controller: 'RogueController', playerState: 'RoguePlayerState'};
    const arrived = Date.parse(entryTime) + 2000;
    const events = ['room-arrival', 'room-inventory', 'room-expired'].map((kind, i) => {
      const seconds = [0, 2, 30][i];
      return {kind, seconds, identity, capture: {...capture(kind), sequence: i + 2,
        capturedAt: new Date(arrived + seconds * 1000).toISOString(), carriedIds: i ? [] : [item.id]},
        ...(i ? {receiver} : {})};
    });
    store.clock = () => arrived + 2000;
    call('room-open', {roomVisit: 1, receiverKey, interaction: {playerKey: 'Rogue', worldKey: 'Tutorial',
      receiverKey, roomAgeSeconds: 1, observedAt: new Date(arrived + 1000).toISOString()}});
    call('room-journal', {roomVisit: 1, events: events.slice(0, 2)});
    store.clock = () => arrived + 30000;
    const receipt = call('room-journal', {roomVisit: 1, events});
    assert.equal(receipt.sealed, true);
    assert.equal(receipt.courier[0].item.id, item.id);
  }
  return {journal, store, owner, nextRole, foreignRole, otherAccountId, context, final, consumed,
    emitEvidence, emitSlot, call, request, evidence, match, write, round, count, sealCourierVisit};
}

test('verified native exit after same-account role change preserves inventory and releases once', t => {
  const f = fixture(t);
  const {accountId, characterId, matchId} = f.owner;
  f.write('entry-receipt.json', {id: 'opening-round', state: 'entered'});
  f.write('final-native.json', {});
  const before = f.store.getCharacter(accountId, characterId);
  const stashBefore = f.store.storageItems(accountId, characterId);
  const nextBefore = f.store.getCharacter(accountId, f.nextRole);
  f.sealCourierVisit();
  const sealedVisit = () => f.store.db.prepare('SELECT * FROM courier_room_visits WHERE match_id=?').get(matchId);
  const visitBefore = sealedVisit();
  f.emitEvidence();
  f.emitSlot();
  f.context.selectedCharacter = f.nextRole;
  assert.throws(() => f.call('next-round'), /confirmed abandonment/);
  const {matchKey, generation, planHash} = f.request;
  const expected = {matchId, state: 'aborted', outcome: 'abandon', characterUnchanged: true, matchKey, generation, planHash};
  assert.deepEqual(f.call('abandon', f.request), {...expected, applied: true});
  assert.deepEqual(f.call('abandon', f.request), {...expected, applied: false});
  const {state, snapshot} = f.match();
  assert.equal(state, 'aborted');
  assert.equal(snapshot.inventoryAbandon.reason, f.request.reason);
  assert.equal(snapshot.inventoryAbandon.lobbyLoadedAt, completedAt);
  assert.equal(snapshot.inventoryDeath, undefined);
  assert.equal(f.count('settlements'), 0);
  assert.equal(f.count('express_items'), 0);
  assert(!fs.existsSync(path.join(f.journal, 'death-ready.bin')));
  assert.deepEqual(f.store.getCharacter(accountId, characterId), before);
  assert.deepEqual(f.store.storageItems(accountId, characterId), stashBefore);
  assert.deepEqual(f.store.getCharacter(accountId, f.nextRole), nextBefore);
  assert.deepEqual(sealedVisit(), visitBefore);
  assert.deepEqual(f.store.expressList(accountId, characterId), []);
  const released = {releasedMatchId: matchId, sourceGeneration: generation};
  assert.deepEqual(f.call('next-round'), released);
  assert.deepEqual(f.call('next-round'), released);
  assert(fs.existsSync(path.join(f.journal, 'source-consumed-' + matchId + '.json')));
  assert(!fs.existsSync(path.join(f.journal, 'source-consumed.json')));
  assert.throws(() => f.call('abandon', f.request), /current published round/);
});

test('opening round uses its matching session-root receipt and native evidence', t => {
  const f = fixture(t, {atSessionRoot: true});
  f.emitEvidence();
  f.emitSlot();
  f.write('entry-receipt.json', {id: 'different-round', state: 'entered'});
  assert.throws(() => f.call('abandon', f.request), /Controller entry receipt/);
  f.write('entry-receipt.json', {id: f.owner.matchId, state: 'entered'});
  assert.equal(f.call('abandon', f.request).applied, true);
});

test('missing and foreign evidence cannot decide the current round', t => {
  const f = fixture(t);
  const abandon = (change = {}) => f.call('abandon', {...f.request, ...change});
  assert.throws(abandon, /LevelTransition save is missing/);
  f.emitSlot();
  assert.throws(abandon, /evidence is missing/);
  f.emitEvidence();
  for (const change of [{lobbyLoaded: false}, {managerDead: true}, {managerExtracted: true}, {firstLocalRole: false},
    {transition: 'LevelChanged'}, {generation: 2}, {planHash: '1'.repeat(64)}, {characterId: f.nextRole}]) {
    assert.throws(() => abandon(change));
  }
  f.emitSlot('0'.repeat(32));
  assert.throws(abandon, /LevelTransition belongs to another round/);
  f.emitSlot();
  f.emitEvidence({...f.evidence, lobby: {...f.evidence.lobby, lines: f.evidence.lobby.lines.slice(0, 3)}});
  assert.throws(abandon, /local lobby evidence/);
  f.emitEvidence({...f.evidence, slotMtimeUtc: entryTime});
  assert.throws(abandon, /chronology/);
  f.emitEvidence({...f.evidence, lobby: {...f.evidence.lobby, frame: '999'}});
  assert.throws(abandon, /Lobby did not finish/);
  f.emitEvidence();
  f.write('source-consumed.json', {...f.consumed, Binding: {...f.consumed.Binding, clientPid: 456}});
  assert.throws(abandon, /consumed native source/);
  f.write('source-consumed.json', f.consumed);
  f.context.selectedCharacter = null;
  assert.throws(abandon, /authenticated current selection/);
  Object.assign(f.context, {accountId: f.otherAccountId, selectedCharacter: f.foreignRole, token: f.store.login('other', 'password').token});
  assert.throws(abandon, /current authenticated account/);
  assert.equal(f.match().state, 'entered');
});

test('prepared and generic-aborted rounds cannot acquire an abandonment marker', t => {
  const f = fixture(t, {entered: false});
  // An archive cannot take the place of the store's committed entry.
  f.write(f.round + '/entry-receipt.json', {id: f.owner.matchId, state: 'entered'});
  f.emitEvidence();
  f.emitSlot();
  assert.throws(() => f.call('abandon', f.request), /verified entry/);
  assert.equal(f.match().state, 'prepared');
  f.call('abort');
  assert.throws(() => f.call('abandon', f.request), /verified entry/);
  assert.throws(() => f.call('next-round'), /confirmed abandonment/);
  assert.equal(f.match().snapshot.inventoryAbandon, undefined);
});

test('native terminal evidence, death and extraction take precedence', async t => {
  for (const terminal of ['pending death', 'pending final', 'death', 'extract', 'abandon']) {
    await t.test(terminal, st => {
      const f = fixture(st);
      f.emitEvidence();
      f.emitSlot();
      const {matchKey, generation, planHash} = f.request;
      const death = {matchKey, generation, planHash, oldHealth: 10, newHealth: 0, reason: 'player-health-zero'};
      if (terminal === 'pending death' || terminal === 'pending final') {
        f.write(f.round + (terminal === 'pending death' ? '/death-request.json' : '/final-native.json'), {});
        assert.throws(() => f.call('abandon', f.request), /death or final inventory evidence/);
        assert.equal(f.match().state, 'entered');
      } else if (terminal === 'death') {
        f.call('death', death);
        assert.throws(() => f.call('abandon', f.request), /unsettled, verified entry/);
        assert.deepEqual(f.match().snapshot.inventoryDeath, death);
      } else if (terminal === 'extract') {
        f.call('extract', f.final);
        assert.throws(() => f.call('abandon', f.request), /unsettled, verified entry/);
        assert.equal(f.match().state, 'extracted');
        assert.equal(f.count('settlements'), 1);
      } else {
        f.call('abandon', f.request);
        assert.throws(() => f.call('death', death), /conflicts with the aborted match/);
        assert.throws(() => f.call('extract', f.final), /Match has not entered the world/);
        assert.equal(f.count('settlements'), 0);
      }
      assert.equal(Boolean(f.match().snapshot.inventoryAbandon), terminal === 'abandon');
    });
  }
});
