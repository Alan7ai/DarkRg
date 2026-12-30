'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {fixture, enter} = require('../pages/lobby-fixture.cjs');
const {storageKey} = require('../../runtime/lower-floor-3744/backend/src/store/stash-pages.cjs');

function byId(items) {
  return [...items].sort((a, b) => String(a.itemUniqueId).localeCompare(String(b.itemUniqueId)));
}

test('525 rejects invalid pages, sorts only stash 4 and leaves 551 and 507 usable on the same TCP connection', async t => {
  const {app, db, connect, audit} = await fixture(t);
  const {socket, exchange} = await connect();
  try {
    // Login and character creation do synchronous SQLite writes on the same event loop.
    socket.setTimeout(30_000);
    const {role} = await enter(app, exchange);
    const {characterId, CharacterItemList} = role.characterDataBase;
    const insert = db.prepare('INSERT INTO items VALUES(?,?,?,?)');
    function add(itemUniqueId, inventoryId, slotId, item, extra) {
      const data = {itemUniqueId, inventoryId, slotId, itemId: 'DesignDataItem:Id_Item_' + item,
        itemCount: 1, ...extra};
      insert.run(itemUniqueId, characterId, storageKey(inventoryId, slotId), JSON.stringify(data));
    }
    const bandage = '9007199254740993';
    app.store.tx(() => {
      db.prepare('INSERT INTO character_stash_pages(character_id,page_count) VALUES(?,2)').run(characterId);
      add(bandage, 4, 239, 'Bandage_1001', {itemCount: 3, lootState: 1});
      add('9007199254740994', 4, 216, 'GoldCoinChest', {itemContentsCount: 12345});
      add('9007199254740995', 4, 198, 'GoldCoins', {itemCount: 17});
      add('9007199254740996', 5, 239, 'Bandage_1001', {itemCount: 2});
    });

    const refresh = [551, {isRefresh: 1}];
    const [before] = await exchange([refresh]);
    assert.equal(before.result, 1);
    assert.equal(before.storageItems.length, 4);
    const page = before.storageItems.filter(i => i.inventoryId === 4);
    const other = before.storageItems.filter(i => i.inventoryId === 5);
    assert.equal(page.length, 3);
    assert.equal(other.length, 1);

    // A queued 551 also catches a stray 44 even if TCP splits the two frames.
    for (const inventoryId of [14, 6]) {
      const [failure, unchanged] = await exchange([[525, {inventoryId}], refresh], [526, 552]);
      assert.equal(failure.result, 3);
      assert.deepEqual(failure.sortedItems ?? [], []);
      assert.deepEqual(unchanged, before);
    }

    const [sorted, update, after] = await exchange([[525, {inventoryId: 4}], refresh], [526, 44, 552]);
    assert.deepEqual(update.characterDataBase.CharacterStorageItemList, sorted.sortedItems);
    assert.deepEqual(update.characterDataBase.CharacterStorageInfos[0].CharacterStorageItemList, other);
    assert.equal(sorted.result, 1);
    assert.equal(sorted.inventoryId, 4);
    const contents = items => byId(items).map(({slotId, ...item}) => item);
    assert.deepEqual(contents(sorted.sortedItems), contents(page));
    assert.equal(new Set(sorted.sortedItems.map(i => i.slotId)).size, page.length);
    assert.equal(after.result, 1);
    assert.deepEqual(byId(after.storageItems), byId([...sorted.sortedItems, ...other]));

    const moved = sorted.sortedItems.find(i => i.itemUniqueId === BigInt(bandage));
    assert.ok(Number.isInteger(moved.slotId) && moved.slotId >= 0 && moved.slotId < 239);
    const srcInfo = {inventoryId: 4, uniqueId: moved.itemUniqueId, slotId: moved.slotId};
    const [ack, info, final] = await exchange([
      [507, {srcInfo, dstInventoryId: 4, dstSlotId: 239}], refresh,
    ], [508, 44, 552]);
    assert.deepEqual(ack, {});
    const expected = sorted.sortedItems.map(i => i === moved ? {...i, slotId: 239} : i);
    assert.deepEqual(byId(info.characterDataBase.CharacterStorageItemList), byId(expected));
    assert.deepEqual(info.characterDataBase.CharacterItemList, CharacterItemList);
    assert.equal(final.result, 1);
    assert.deepEqual(byId(final.storageItems), byId([...expected, ...other]));
    const [purchased, storage] = await exchange([[525, {inventoryId: 5}], refresh], [526, 552]);
    assert.equal(purchased.result, 1);
    assert.equal(purchased.sortedItems[0].slotId, 0);
    assert.deepEqual(purchased.sortedItems, storage.storageItems.filter(i => i.inventoryId === 5));
    assert.ok(!audit().some(e => ['tcp_protocol_error', 'tcp_closed'].includes(e.event)));
  } finally {
    socket.destroy();
  }
});
