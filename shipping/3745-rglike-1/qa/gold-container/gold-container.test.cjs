'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {storageKey} = require(path.join(src, 'store/inventory-rules.cjs'));
const {planGoldContainerMerge} = require(path.join(src, 'store/gold-container.cjs'));
const {goldBalance, goldContainers} = require(path.join(src, 'store/local-gold.cjs'));
const {wireGoldItem} = require(path.join(src, 'app/gold-container.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));

const loose = (overrides = {}) => ({
  itemId: 'ItemData:Id_Item_GoldCoins', itemUniqueId: '9007199254740993',
  itemCount: 25, inventoryId: 4, slotId: 72, lootState: 2, ...overrides,
});
const chest = (overrides = {}) => ({
  itemId: 'DesignDataItem:Id_Item_GoldCoinChest', itemUniqueId: '9007199254740995',
  itemCount: 1, itemContentsCount: 24644, inventoryId: 4, slotId: 61, lootState: 0, ...overrides,
});
const row = payload => ({id: payload.itemUniqueId, payload});
const info = ({itemUniqueId, inventoryId, slotId}) => ({uniqueId: itemUniqueId, inventoryId, slotId});

function fixture(t) {
  const {Store} = require(path.join(src, 'store/store.cjs'));
  const {Application} = require(path.join(src, 'app/application.cjs'));
  const temp = fs.mkdtempDisposableSync(path.join(instance, '.gold-merge-'));
  let store;
  t.after(() => {
    try { store?.close(); } finally { temp.remove(); }
  });
  store = new Store(path.join(temp.path, 'merge.sqlite'));
  const app = new Application(schema, store, {classAssets: ['Id_PlayerCharacter_Fighter'],
    merchantAssets: ['Id_Merchant_TheCollector']});
  const channel = app.open();
  const send = (cmd, data = {}) => app.dispatch(channel, cmd, app.codec.encode('DC.Packet.S' + app.names.get(cmd), data));
  assert.equal(send(11).commandId, 12);
  const owner = app.localAccount;
  const role = store.createInitializedCharacter(owner, {nickname: 'GoldTest'}, initializationPlan('Id_PlayerCharacter_Fighter'));
  assert.equal(send(21, {characterId: role.id}).commandId, 22);
  const add = payload => store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(
    payload.itemUniqueId, role.id, storageKey(payload.inventoryId, payload.slotId), JSON.stringify(payload));
  const snapshot = () => ({
    character: store.getCharacter(owner, role.id), stash: store.storageItems(owner, role.id),
    loadout: store.characterLoadout(owner, role.id),
  });
  const merge = (cmd, from, to, count) => {
    const reply = send(cmd, {srcInfo: info(from), dstInfo: info(to), ...(count === undefined ? {} : {count})});
    assert.equal(reply.commandId, cmd + 1);
    assert.equal(reply.body.length, 0);
    const refresh = reply.postNotifications.find(n => n.commandId === 44);
    assert.ok(refresh, 'return authoritative items after empty merge acknowledgement');
    const data = app.codec.decode(refresh.message, refresh.body).characterDataBase;
    return {...reply.operation, bag: data.CharacterItemList ?? [], stash: data.CharacterStorageItemList ?? []};
  };
  return {store, owner, role, add, snapshot, merge, app, send};
}

test('only personal stash gold uses the V2 alias and the source is unchanged', () => {
  const payload = Object.freeze(chest());
  const wire = wireGoldItem(payload);
  assert.deepEqual(wire, {...payload, itemId: 'ItemData:Id_Item_GoldCoinChest'});
  assert.equal(payload.itemId, 'DesignDataItem:Id_Item_GoldCoinChest');
  assert.equal(wireGoldItem(wire), wire);
  for (const p of [chest({inventoryId: 2}), chest({inventoryId: 20}), chest({inventoryId: 3}),
    loose({itemId: 'DesignDataItem:Id_Item_GoldCandlePlatter_7001'})]) {
    assert.equal(wireGoldItem(p), p);
  }
  for (const id of goldContainers.keys()) {
    const item = chest({itemId: id, inventoryId: 5});
    assert.equal(wireGoldItem(item).itemId, id.replace(/^DesignDataItem:/, 'ItemData:'));
  }
});

test('1360 sale, 44 lobby and 552 storage agree on both the new stack and the updated legacy chest', t => {
  const {app, send, add, snapshot} = fixture(t);
  const necklace = loose({itemId:'DesignDataItem:Id_Item_GemNecklace_4001', itemCount:1});
  add(necklace);
  add(chest({itemContentsCount:24990}));
  const reply = send(1359, {merchantId:'DesignDataMerchant:Id_Merchant_TheCollector',
    sellBackInfos:[{itemUniqueId:necklace.itemUniqueId}]});
  assert.equal(reply.commandId, 1360);
  const result = app.codec.decode(reply.message, reply.body);
  assert.equal(result.result, app.generic.SUCCESS);
  const notification = reply.postNotifications.find(n => n.commandId === 44);
  const list = app.codec.decode(notification.message, notification.body).characterDataBase.CharacterStorageItemList;
  const storage = send(551);
  assert.equal(storage.commandId, 552);
  assert.deepEqual(app.codec.decode(storage.message, storage.body).storageItems, list);
  const {updateItems, insertItems} = result.merchantResult;
  assert.equal(updateItems[0].itemId, 'ItemData:Id_Item_GoldCoinChest');
  assert.equal(updateItems[0].itemContentsCount, 25000);
  assert.equal(insertItems[0].itemId, 'ItemData:Id_Item_GoldCoins');
  assert.equal(insertItems[0].itemCount, 15);
  for (const p of [...updateItems, ...insertItems]) {
    assert.deepEqual(list.find(v => v.itemUniqueId === p.itemUniqueId), p);
  }
  const saved = snapshot().stash;
  assert.equal(saved.find(i => i.id === chest().itemUniqueId).payload.itemId, chest().itemId);
  assert.equal(goldBalance({items:saved}), 25015);
});

test('a sale credited to the backpack preserves the stored item type and UID in 1360, 44 and the entry snapshot', t => {
  const {app, send, add, store, owner, role, snapshot} = fixture(t);
  const necklace = loose({itemId:'DesignDataItem:Id_Item_GemNecklace_4001', itemCount:1});
  add(necklace);
  const reply = send(1359, {merchantId:'DesignDataMerchant:Id_Merchant_TheCollector',
    sellBackInfos:[{itemUniqueId:necklace.itemUniqueId}], receivedInfos:[{inventoryId:2, slotId:0}]});
  const result = app.codec.decode(reply.message, reply.body);
  const item = result.merchantResult.insertItems[0];
  assert.equal(item.inventoryId, 2);
  assert.equal(item.itemId, 'DesignDataItem:Id_Item_GoldCoins');
  assert.equal(item.itemCount, 25);
  const refresh = reply.postNotifications.find(n => n.commandId === 44);
  const character = app.codec.decode(refresh.message, refresh.body).characterDataBase;
  assert.deepEqual(character.CharacterItemList.find(p => p.itemUniqueId === item.itemUniqueId), item);
  const stored = snapshot().character.items.find(i => i.id === String(item.itemUniqueId));
  assert.equal(stored.payload.itemId, item.itemId);
  const match = store.prepareMatch(owner, role.id);
  const entry = JSON.parse(store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(match.id).snapshot);
  assert.deepEqual(entry.items.find(i => i.id === stored.id), structuredClone(stored));
});

test('cross-page deposits require ownership and refresh the correct page', t => {
  const {store, role, add, merge, snapshot, send, app} = fixture(t);
  const box = chest({inventoryId:5});
  add(box); add(loose());
  const before = snapshot();
  assert.equal(merge(509, loose(), box).accepted, false);
  assert.deepEqual(snapshot(), before);
  store.db.prepare('INSERT INTO character_stash_pages VALUES(?,2)').run(role.id);
  assert.equal(merge(509, loose(), box).accepted, true);
  const refresh = send(43);
  const character = app.codec.decode(refresh.message, refresh.body).characterDataBase;
  assert.deepEqual(character.CharacterStorageItemList ?? [], []);
  const secondPage = character.CharacterStorageInfos.find(page => page.inventoryId === 5);
  assert.equal(secondPage.CharacterStorageItemList.length, 1);
  const wire = secondPage.CharacterStorageItemList[0];
  assert.equal(wire.itemContentsCount, 24669);
  assert.equal(wire.itemId, 'ItemData:Id_Item_GoldCoinChest');
  assert.equal(String(wire.itemUniqueId), box.itemUniqueId);
  assert.deepEqual(snapshot().stash[0].payload, {...box, itemContentsCount:24669});
});

test('509 deposits native loot into a differently prefixed chest, keeps its metadata, and rejects a replay', t => {
  const {add, snapshot, merge} = fixture(t);
  const other = loose({itemUniqueId: '9007199254740997', itemCount: 11, slotId: 13});
  add(chest()); add(loose()); add(other);
  const before = snapshot();
  const reply = merge(509, loose(), chest());
  assert.equal(reply.accepted, true);
  assert.equal(reply.goldTransfer.transferred, 25);
  assert.equal(reply.stash.find(p => p.slotId === 61).itemId, 'ItemData:Id_Item_GoldCoinChest');
  assert.equal(reply.stash.find(p => p.slotId === 61).itemContentsCount, 24669);
  assert.ok(!reply.stash.some(p => p.slotId === 72));
  const saved = snapshot();
  assert.equal(saved.character.revision, before.character.revision + 1);
  assert.deepEqual(saved.stash.find(i => i.id === chest().itemUniqueId).payload, chest({itemContentsCount: 24669}));
  assert.deepEqual(saved.stash.find(i => i.id === other.itemUniqueId).payload, other);
  assert.equal(goldBalance({items: saved.stash}), goldBalance({items: before.stash}));
  assert.equal(merge(509, loose(), chest()).accepted, false);
  assert.deepEqual(snapshot(), saved);
});

test('515 honors a split, fills only remaining capacity and syncs the current loadout', t => {
  const {add, snapshot, merge} = fixture(t);
  const bag = loose({inventoryId: 2, slotId: 0, itemId: 'DesignDataItem:Id_Item_GoldCoins'});
  const box = chest({itemId: 'ItemData:Id_Item_GoldCoinChest', itemContentsCount: 24990});
  add(bag); add(box);
  const before = snapshot();
  for (const count of [undefined, 0, 26]) {
    assert.equal(merge(515, bag, box, count).accepted, false);
    assert.deepEqual(snapshot(), before);
  }
  assert.equal(merge(515, bag, box, 4).goldTransfer.transferred, 4);
  const reply = merge(509, bag, box);
  assert.equal(reply.goldTransfer.transferred, 6);
  assert.equal(reply.stash.find(p => p.slotId === 61).itemContentsCount, 25000);
  assert.equal(reply.bag.find(p => p.inventoryId === 2).itemCount, 15);
  const saved = snapshot();
  assert.deepEqual(saved.loadout.state.items.find(p => p.inventoryId === 2), {...bag, itemCount: 15});
  assert.equal(merge(509, bag, box).accepted, false);
  assert.deepEqual(snapshot(), saved);
});

test('stale source or target, wrong owner and an entered match cannot spend coins', t => {
  const {store, owner, role, add, snapshot, merge} = fixture(t);
  add(loose()); add(chest());
  const before = snapshot();
  assert.equal(merge(509, loose({slotId: 13}), chest()).accepted, false);
  assert.equal(merge(509, loose(), chest({slotId: 62})).accepted, false);
  const other = store.createInitializedCharacter(owner, {nickname: 'OtherGold'}, initializationPlan('Id_PlayerCharacter_Fighter'));
  assert.throws(() => store.mergeInventoryItems(owner, other.id, {srcInfo: info(loose()), dstInfo: info(chest())}),
    {code: 'INVENTORY_MOVE_REJECTED'});
  store.enterMatch(owner, store.prepareMatch(owner, role.id).id);
  assert.equal(merge(509, loose(), chest()).accepted, false);
  assert.deepEqual(snapshot(), before);
});

test('a failed destination write rolls back the source deletion and both revisions', t => {
  const {store, add, snapshot, merge} = fixture(t);
  add(loose()); add(chest());
  store.db.exec(`CREATE TEMP TRIGGER fail_box BEFORE UPDATE OF payload ON items
    WHEN OLD.id = '9007199254740995' BEGIN SELECT RAISE(ABORT, 'gold destination failure'); END`);
  const before = snapshot();
  assert.throws(() => merge(509, loose(), chest()), /gold destination failure/);
  assert.deepEqual(snapshot(), before);
});

test('all native gold containers respect capacity and keep the emptied source container', () => {
  for (const [itemId, capacity] of goldContainers) {
    const target = chest({itemId, itemContentsCount: capacity - 1});
    const partial = planGoldContainerMerge(row(loose()), row(target));
    assert.equal(partial.updates[0].payload.itemCount, 24);
    assert.equal(partial.updates[1].payload.itemContentsCount, capacity);
    const purse = loose({itemId: 'ItemData:Id_Item_GoldCoinPurse', itemCount: 1, itemContentsCount: 1});
    const emptied = planGoldContainerMerge(row(purse), row(target));
    assert.deepEqual(emptied.updates[0].payload, {...purse, itemContentsCount: 0});
    assert.equal(emptied.updates[1].payload.itemContentsCount, capacity);
  }
});

test('reject malformed balances and unrelated items, leave ordinary stack merges to the existing handler', () => {
  const invalid = {code: 'INVENTORY_MOVE_REJECTED'};
  for (const bad of [{itemCount: 26}, {itemContentsCount: 1}, {inventoryId: 3}, {itemId: 'ItemData:Id_Item_SilverCoins'}]) {
    assert.throws(() => planGoldContainerMerge(row(loose(bad)), row(chest())), invalid);
  }
  for (const bad of [{itemContentsCount: -1}, {itemContentsCount: 25001}, {itemCount: 2}, {itemContentsCount: 2.5}]) {
    assert.throws(() => planGoldContainerMerge(row(loose()), row(chest(bad))), invalid);
  }
  assert.equal(planGoldContainerMerge(row(loose()), row(loose({itemUniqueId: '99'}))), null);
});
