'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const candidate = path.resolve(__dirname, '../..');
const instance = path.join(candidate, 'runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const evidence = path.join(candidate, 'research/evidence');
const { Store } = require(path.join(src, 'store/store.cjs'));
const { Application } = require(path.join(src, 'app/application.cjs'));
const { classAssets } = require(path.join(src, 'server.cjs'));
const { TutorialInventoryControl } = require(path.join(src, 'app/tutorial-inventory-control.cjs'));
const { record } = require(path.join(src, 'app/tutorial-live-input.cjs'));
const { initializationPlan } = require(path.join(src, 'app/character-defaults.cjs'));
const { loadSchema } = require(path.join(src, 'protocol/schema.cjs'));
const { envelope } = require('../../tools/Build-TutorialInventoryEnvelope3744.cjs');

const schema = loadSchema(path.join(evidence, 'descriptors'));
const assets = classAssets(path.join(evidence, 'asset-index.tsv'));
const classes = ['Ranger', 'Fighter', 'Rogue', 'Bard', 'Cleric', 'Wizard', 'Druid', 'Barbarian', 'Warlock', 'Sorcerer'];
const lobby44 = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const arrow = 'DesignDataItem:Id_Item_Arrow_2001';
const classId = name => `DesignDataPlayerCharacter:Id_PlayerCharacter_${name}`;
const start = Date.parse('2026-12-26T06:00:00Z');
const iso = seconds => new Date(start + seconds * 1000).toISOString();
const binding = { version: 1, runId: 'class-roundtrip', clientPid: 123, clientStartUtc: iso(0), nonce: 'b'.repeat(64) };

function capture(prepared, phase, items) {
  const config = { version: 3032, followSelection: true, repeatRounds: true, binding };
  const entry = phase === 'entry';
  return envelope(config, prepared, {
    phase, items, complete: true, nativeStatus: 100, nativeSequence: 2,
    playerKey: 'Pawn-' + prepared.characterId, worldKey: 'World-' + prepared.matchId,
    characterBindingVerified: true, controlledPawnVerified: !entry,
    sequence: entry ? 1 : 2, capturedAt: iso(entry ? 1 : 2),
    bagCount: items.filter(({ payload }) => payload.inventoryId === 2).length,
    equipCount: items.filter(({ payload }) => payload.inventoryId === 3).length
  });
}

function fixture(t) {
  // The Store accepts only database paths within this instance. The disposable
  // directory contains the new test database and both SQLite journal files.
  const scratch = fs.mkdtempDisposableSync(path.join(instance, 'Test3745ClassRounds-'));
  const database = path.join(scratch.path, 'class-test.sqlite');
  let store;
  t.after(() => { try { store?.close(); } finally { scratch.remove(); } });
  function reopen() {
    store?.close();
    store = new Store(database, () => start + 10000);
    const app = new Application(schema, store, { classAssets: assets });
    const channel = app.open();
    const send = (command, value = {}) => {
      const result = app.dispatch(channel, app.commands['C2S_' + command + '_REQ'], app.codec.encode('DC.Packet.SC2S_' + command + '_REQ', value));
      return { ...result, packet: app.codec.decode(result.message, result.body) };
    };
    const login = send('ACCOUNT_LOGIN').packet;
    assert.equal(login.Result, app.loginResults.SUCCESS);
    const accountId = login.accountId;
    const control = new TutorialInventoryControl({ enabled: true, binding, token: 'a'.repeat(64) });
    return { store, app, accountId, send, control };
  }
  return reopen;
}

const wireItems = items => items.map(({ payload }) => ({ ...payload, itemUniqueId: BigInt(payload.itemUniqueId) }));

function checkWire(wire, role, items) {
  assert.deepEqual([wire.characterId, wire.characterClass, wire.gender, wire.level], [role.characterId, role.characterClass, role.gender, 1]);
  assert.deepEqual(wire.CharacterItemList, wireItems(items));
}

// Carry each real prepared selection all the way to the input consumed by
// the local account adapter. Compare with the independent starter catalog.
function checkPreparations(prepared, state) {
  const kit = initializationPlan(prepared.classId);
  const input = record(prepared, 17n, 1);
  const start = 64 + 608 + 0x390 + 32768;
  assert.equal(input.length, 64 + 608 + 0x9000);
  const groups = [['spells', 'spellId'], ['musics', 'musicId'], ['shapeShifts', 'shapeShiftId']];
  const mask = groups.reduce((sum, [key], i) => sum | (kit[key]?.length ? (1 << i) : 0), 0);
  if (!mask) {
    assert.equal(prepared.classPreparations, undefined);
    assert(input.subarray(start).every(byte => byte === 0));
    return;
  }
  assert.equal(input.toString('ascii', start, start + 4), 'CLS5');
  assert.equal(input.readUInt32LE(start + 8), mask);
  let cursor = start + 24;
  for (const [i, [key, field]] of groups.entries()) {
    const rows = kit[key] ?? [];
    assert.deepEqual(state[key] ?? [], rows);
    assert.deepEqual(prepared.classPreparations[key], rows);
    assert.equal(input.readUInt32LE(start + 12 + i * 4), rows.length);
    for (const row of rows) {
      assert.equal(input.readUInt32LE(cursor), row.slotIndex);
      assert.equal(input.readUInt32LE(cursor + 4), row.sequenceIndex);
      const n = input.readUInt32LE(cursor + 8);
      assert.equal(input.toString('utf16le', cursor + 12, cursor + 12 + n * 2), row[field] + '\0');
      cursor += 144;
    }
  }
  assert(input.subarray(cursor).every(byte => byte === 0));
}

test('ten new classes enter, settle once and retain distinct inventories across selection and reopen', t => {
  const reopen = fixture(t);
  const { store, app, accountId, send, control } = reopen();
  for (const name of classes) {
    const reply = send('ACCOUNT_CHARACTER_CREATE', { nickName: 'QARound' + name, characterClass: classId(name), gender: name === 'Rogue' ? 2 : 1 });
    assert.equal(reply.packet.result, app.generic.SUCCESS, name);
  }
  const list = send('ACCOUNT_CHARACTER_LIST');
  assert.equal(list.packet.totalCharacterCount, 10);
  const classNotice = list.notifications.find(row => row.commandId === app.commands.S2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT);
  const advertised = app.codec.decode(classNotice.message, classNotice.body).characterClassList;
  assert.deepEqual(advertised.map(row => row.characterClassId).sort(), classes.map(classId).sort());
  assert(advertised.every(row => row.isOwned === 1));
  const roles = new Map(list.packet.characterList.map(role => [role.characterClass, role]));
  assert.equal(roles.size, 10);
  assert.equal(roles.get(classId('Rogue')).gender, 2);
  const owned = id => store.getCharacter(accountId, id).items;
  const saved = new Map([...roles.values()].map(role => [role.characterId, owned(role.characterId)]));
  const matches = new Map();
  const inputs = new Map();

  for (const name of classes) {
    const role = roles.get(classId(name));
    const { characterId } = role;
    const lobby = send('LOBBY_ENTER', { characterId });
    assert.equal(lobby.packet.result, app.generic.SUCCESS);
    const notice = lobby.notifications.find(row => row.message === lobby44);
    const before = saved.get(characterId);
    checkWire(app.codec.decode(notice.message, notice.body).characterDataBase, role, before);
    const prepared = control.handle('prepare', { accountId, characterId }, app);
    checkPreparations(prepared, store.characterLoadout(accountId, characterId).state);
    if (process.argv[2] === '--fixture') inputs.set(name, record(prepared, 17n, inputs.size + 1));
    assert.equal(prepared.classId, role.characterClass);
    assert.equal(prepared.gender, role.gender);
    assert.deepEqual(prepared.items, before);
    checkWire(app.codec.decode(lobby44, Buffer.from(prepared.wire44Hex, 'hex')).characterDataBase, role, before);
    matches.set(name, prepared.matchId);
    if (name === 'Fighter') {
      const ranger = roles.get(classId('Ranger'));
      assert.throws(() => control.handle('prepare', { accountId, characterId: ranger.characterId }, app), /current selection/);
    }

    const entry = capture(prepared, 'entry', before);
    assert.equal(control.handle('entry', entry, app).state, 'entered');
    let after = before;
    if (name === 'Ranger') {
      const ammo = before.filter(item => item.payload.itemId === arrow);
      assert.deepEqual(ammo.toSorted((a, b) => a.payload.slotId - b.payload.slotId)
        .map(({ payload }) => [payload.inventoryId, payload.slotId, payload.itemCount]), [[2, 0, 30], [2, 1, 30]]);
      const shot = ammo.find(item => item.payload.slotId === 0);
      after = before.map(item => item.id === shot.id ? { ...item, payload: { ...item.payload, itemCount: 29 } } : item);
      const foreign = saved.get(roles.get(classId('Fighter')).characterId)[0];
      const forged = [{ ...before[0], id: foreign.id, payload: { ...before[0].payload, itemUniqueId: foreign.id } }, ...before.slice(1)];
      assert.throws(() => control.handle('extract', capture(prepared, 'final', forged), app), /different inventory/);
      assert.deepEqual(owned(characterId), before);
    }

    const final = capture(prepared, 'final', after);
    const refresh = (owner, selected) => {
      assert.deepEqual([owner, selected], [accountId, characterId]);
      checkWire(send('LOBBY_CHARACTER_INFO').packet.characterDataBase, role, after);
      return true;
    };
    const receipt = control.handle('extract', final, app, refresh);
    assert.equal(receipt.itemCount, after.length);
    assert.deepEqual(control.handle('extract', final, app, refresh), receipt);
    assert.deepEqual(owned(characterId), after);
    saved.set(characterId, after);
  }

  const reopened = reopen();
  assert.equal(reopened.accountId, accountId);
  for (const name of classes.toReversed()) {
    const role = roles.get(classId(name));
    const { characterId } = role;
    const lobby = reopened.send('LOBBY_ENTER', { characterId });
    const notice = lobby.notifications.find(row => row.message === lobby44);
    checkWire(reopened.app.codec.decode(notice.message, notice.body).characterDataBase, role, saved.get(characterId));
    const match = reopened.store.db.prepare('SELECT character_id,state FROM matches WHERE id=?').get(matches.get(name));
    assert.deepEqual({ ...match }, { character_id: characterId, state: 'extracted' });
  }
  assert.equal(reopened.store.db.prepare('SELECT count(*) AS n FROM settlements').get().n, classes.length);
  const items = [...saved.values()].flat();
  assert.equal(new Set(items.map(item => item.id)).size, items.length);
  assert.equal(reopened.store.db.prepare('SELECT count(*) AS n FROM items').get().n, items.length);

  const ranger = roles.get(classId('Ranger'));
  const next = reopened.control.handle('prepare', { accountId, characterId: ranger.characterId }, reopened.app);
  assert.notEqual(next.matchId, matches.get('Ranger'));
  assert.deepEqual(next.items, saved.get(ranger.characterId));
  assert.equal(reopened.control.handle('entry', capture(next, 'entry', next.items), reopened.app).state, 'entered');
  const nextFinal = capture(next, 'final', next.items);
  const nextReceipt = reopened.control.handle('extract', nextFinal, reopened.app, () => true);
  assert.equal(nextReceipt.itemCount, next.items.length);
  assert.equal(reopened.store.db.prepare('SELECT count(*) AS n FROM settlements').get().n, classes.length + 1);
  if (process.argv[2] === '--fixture') {
    const order = ['Bard', 'Fighter', 'Sorcerer', 'Ranger', 'Druid', 'Cleric', 'Warlock', 'Rogue', 'Wizard', 'Barbarian'];
    fs.writeFileSync(path.resolve(process.argv[3]), Buffer.concat(order.map(name => inputs.get(name))), {flag:'wx'});
  }
});
