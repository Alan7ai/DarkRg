'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {BARBARIAN, STARTER_ITEM_ID, bindEntryStarter, starterItemsFromSnapshot, buildEntryLoadout} = require('./barbarian-entry.cjs');

const candidate = path.resolve(__dirname, '../..');
const baseline = path.resolve(candidate, '../3745');
const instance = path.join(candidate, 'runtime/lower-floor-3744');
const backend = path.join(instance, 'backend/src');
const evidence = path.join(baseline, 'research/evidence');
const {Store} = require(path.join(backend, 'store/store.cjs'));
const {capture, itemFingerprint} = require(path.join(backend, 'store/match-inventory-capture.cjs'));
const {Application} = require(path.join(backend, 'app/application.cjs'));
const {initializationPlan} = require(path.join(backend, 'app/character-defaults.cjs'));
const {loadSchema} = require(path.join(backend, 'protocol/schema.cjs'));
const {record} = require(path.join(backend, 'app/tutorial-live-input.cjs'));
const {placement, shape} = require(path.join(backend, 'store/inventory-rules.cjs'));
const torch = 'DesignDataItem:Id_Item_Torch_1001';
const potion = 'DesignDataItem:Id_Item_HealingPotion_1001';

const lobbyMessage = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const fighter = 'DesignDataPlayerCharacter:Id_PlayerCharacter_Fighter';
const binding = {
  version: 1,
  runId: 'RoguelikeEntryTest',
  clientPid: 123,
  clientStartUtc: '2026-12-26T12:00:00.000Z',
  nonce: 'a'.repeat(64)
};

function setup(t) {
  const scratch = fs.mkdtempDisposableSync(path.join(instance, 'RoguelikeEntryTest-'));
  const store = new Store(path.join(scratch.path, 'test.sqlite'));
  t.after(() => { try { store.close(); } finally { scratch.remove(); } });
  const app = new Application(loadSchema(path.join(evidence, 'descriptors')), store);
  const accountId = app.localAccount;
  const barbarian = store.createInitializedCharacter(accountId, {nickname: 'EntryBarbarian', gender: 2}, initializationPlan(BARBARIAN));
  const wrongClass = store.createInitializedCharacter(accountId, {nickname: 'EntryFighter', gender: 1}, initializationPlan(fighter));
  const snapshot = id => JSON.parse(store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(id).snapshot);
  return {app, store, accountId, barbarian, wrongClass, snapshot};
}

test('Barbarian entry wires axe, independent torches and healing stack into native slots, with an empty bag', t => {
  const {app, store, accountId, barbarian, snapshot} = setup(t);
  const {id: characterId} = barbarian;
  const stashItem = {
    itemId: 'DesignDataItem:Id_Item_Bandage_1001', itemUniqueId: '9300000001',
    inventoryId: 4, slotId: 0, itemCount: 2
  };
  const bagItem = {...stashItem, itemUniqueId: '9300000002', inventoryId: 2};
  const insert = store.db.prepare('INSERT INTO items VALUES(?,?,?,?)');
  insert.run(stashItem.itemUniqueId, characterId, -1000, JSON.stringify(stashItem));
  insert.run(bagItem.itemUniqueId, characterId, -1, JSON.stringify(bagItem));
  const before = store.characterLoadout(accountId, characterId);
  const inventory = before.character.items;
  const stash = store.storageItems(accountId, characterId);
  assert(inventory.length > 1 && inventory.some(item => item.payload.inventoryId === 2));
  assert.equal(stash.length, 1);
  const {id: matchId} = store.prepareMatch(accountId, characterId, binding);
  const input = {
    version: 1, binding, matchId, characterId, accountId,
    classId: BARBARIAN,
    nickname: before.character.nickname,
    gender: before.character.gender,
    level: before.state.level,
    characterRevision: before.character.revision,
    equipmentRevision: before.equipmentRevision,
    items: inventory,
    equips: before.state.equips,
    wire44Hex: app.codec.encode(lobbyMessage, app.lobbyCharacterInfo(accountId, before.character)).toString('hex')
  };
  const owner = {accountId, characterId, matchId, runId: binding.runId};
  const {rglike, starterItem, starterItems} = bindEntryStarter(store, owner);
  const baselineAxe = inventory.find(item => item.payload.itemId === STARTER_ITEM_ID);
  assert(baselineAxe);
  assert.equal(starterItem.payload.slotId, baselineAxe.payload.slotId);
  assert(starterItem.id !== baselineAxe.id);
  assert.deepEqual(bindEntryStarter(store, owner), {rglike, starterItem, starterItems});
  assert.deepEqual(starterItemsFromSnapshot(snapshot(matchId).rglike), starterItems);
  assert.deepEqual(starterItems.map(item => item.id), [rglike.starterItemUniqueId, ...rglike.starterConsumableUniqueIds]);
  assert.equal(new Set(starterItems.map(item => item.id)).size, 4);
  assert.deepEqual(starterItems.map(({payload: p}) => [p.itemId, p.inventoryId, p.slotId, p.itemCount]), [
    [STARTER_ITEM_ID, 3, 10, 1], [torch, 3, 8, 1], [torch, 3, 9, 1], [potion, 3, 15, 3],
  ]);
  for (const item of starterItems) {
    assert.doesNotThrow(() => placement({class_id: BARBARIAN, items: starterItems}, item, 3, item.slot));
    assert.equal(shape(item.payload.itemId).maxCount, item.payload.itemCount);
  }
  assert.equal(snapshot(matchId).roundMode, 'rglike');
  assert.deepEqual(snapshot(matchId).items, inventory);

  const prepared = buildEntryLoadout(input, rglike, app);
  assert.deepEqual(prepared.items, starterItems);
  assert.deepEqual(prepared.equips, before.state.equips);
  const bytes = record(prepared, 17n, 1);
  const loadout = 64 + 608;
  const length = bytes.readUInt32LE(loadout + 0x3c);
  assert.equal(bytes.readUInt32LE(loadout + 0x40), 4);
  const wire = app.codec.decode(lobbyMessage, bytes.subarray(loadout + 0x390, loadout + 0x390 + length));
  assert.deepEqual(wire.characterDataBase.CharacterItemList, starterItems.map(item => ({
    ...item.payload, itemUniqueId: BigInt(item.id)
  })));
  assert.deepEqual([wire.characterDataBase.characterId, wire.characterDataBase.characterClass, wire.characterDataBase.gender],
    [characterId, BARBARIAN, 2]);

  // The regular capture contract must accept native materialization and reject
  // any item leaking into the bag or additional equipment slot at entry.
  const damage = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_PhysicalWeaponDamage';
  const speed = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_MoveSpeed';
  const properties = [[[damage, 35], [speed, -45]], [[damage, 9]], [[damage, 9]], [[speed, -10]]];
  const native = starterItems.map((item, index) => ({...item, payload: {...item.payload,
    itemId: item.payload.itemId.replace('DesignDataItem:', 'ItemData:'),
    primaryPropertyArray: properties[index].map(([propertyTypeId, propertyValue]) => ({propertyTypeId, propertyValue})),
  }}));
  const expected = {binding, accountId, characterId, matchId, phase: 'entry', items: prepared.items};
  const captureEntry = items => ({
    ...expected, version: 1, items, itemsSHA256: itemFingerprint(items),
    worldKey: 'ArenaTest', playerKey: 'ArenaTestPawn', sequence: 1, capturedAt: binding.clientStartUtc,
    errors: [], inventories: [2, 3].map(inventoryId => {
      const count = items.filter(item => item.payload.inventoryId === inventoryId).length;
      return {inventoryId, complete: true, readCount: count, expectedCount: count};
    })
  });
  assert.doesNotThrow(() => capture(captureEntry(native), expected));
  assert.throws(() => capture(captureEntry(native.slice(0, -1)), expected), /incomplete bag\/equipment/);
  assert.throws(() => capture(captureEntry([...native, inventory.find(item => item.payload.inventoryId === 2)]), expected), /incomplete bag/);
  assert.deepEqual(store.characterLoadout(accountId, characterId), before);
  assert.deepEqual(store.storageItems(accountId, characterId), stash);
});

test('wrong class and wrong run are rejected, and the next round gets a fresh item ID', t => {
  const {store, accountId, wrongClass, barbarian, snapshot} = setup(t);
  const nonBarbarian = store.prepareMatch(accountId, wrongClass.id, binding);
  assert.throws(() => bindEntryStarter(store, {
    accountId, characterId: wrongClass.id, matchId: nonBarbarian.id, runId: binding.runId
  }), {code: 'RGLIKE_CLASS_UNAVAILABLE'});
  assert.equal(snapshot(nonBarbarian.id).roundMode, undefined);

  const characterId = barbarian.id;
  const match1 = store.prepareMatch(accountId, characterId, binding);
  const first = {accountId, characterId, matchId: match1.id, runId: binding.runId};
  assert.throws(() => bindEntryStarter(store, {...first, runId: 'WrongRun'}), /does not own/);
  assert.equal(snapshot(match1.id).rglike, undefined);
  const {starterItems: firstItems} = bindEntryStarter(store, first);
  store.abortMatch(accountId, match1.id);
  assert.throws(() => bindEntryStarter(store, first), /current prepared lease/);
  const match2 = store.prepareMatch(accountId, characterId, binding);
  const {starterItems: secondItems} = bindEntryStarter(store, {...first, matchId: match2.id});
  assert.equal(new Set([...firstItems, ...secondItems].map(item => item.id)).size, 8);
  assert.deepEqual(store.getCharacter(accountId, characterId), barbarian);
});
