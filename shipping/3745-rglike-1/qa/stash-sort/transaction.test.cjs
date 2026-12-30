'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {Store} = require(path.join(src, 'store/store.cjs'));
const {Application} = require(path.join(src, 'app/application.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {storageKey} = require(path.join(src, 'store/stash-pages.cjs'));
const {goldBalance} = require(path.join(src, 'store/local-gold.cjs'));
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const response = 'DC.Packet.SS2C_INVENTORY_SORT_RES';
const {OK, FAIL, FAIL_INVALID_INVENTORY} = schema.enums[response+'.RESULT_INVENTORY_SORT'].values;
const pages = [4,5,6,7,8,9,10,11,12,13];

function fixture(t, filled = pages) {
  const tmp = fs.mkdtempDisposableSync(path.join(instance, 'Test3745Sort-'));
  const file = path.join(tmp.path, 'test.sqlite');
  let store, app, channel, id;
  t.after(() => { try { store?.close(); } finally { tmp.remove(); } });
  const decode = packet => app.codec.decode(packet.message, packet.body);
  function send(commandId, body = {}) {
    const message = 'DC.Packet.S' + app.names.get(commandId);
    return app.dispatch(channel, commandId, app.codec.encode(message, body));
  }
  function login() {
    store?.close();
    store = new Store(file);
    app = new Application(schema, store, {classAssets:['Id_PlayerCharacter_Fighter']});
    channel = app.open();
    assert.equal(send(11).commandId, 12);
    id ??= store.createInitializedCharacter(app.localAccount, {nickname:'StashSorter'},
      initializationPlan('Id_PlayerCharacter_Fighter')).id;
    const lobby = send(21, {characterId:id});
    return decode(lobby.notifications.find(p => p.commandId === 44)).characterDataBase;
  }
  const initial = login();
  const args = [app.localAccount, id];
  store.tx(() => {
    store.db.prepare('INSERT INTO character_stash_pages VALUES(?,10)').run(id);
    const insert = store.db.prepare('INSERT INTO items VALUES(?,?,?,?)');
    for (const inventoryId of filled) {
      function add(slotId, item, extra) {
        const itemUniqueId = String(9007199254740993n + BigInt(inventoryId * 1000 + slotId));
        const payload = {itemId:'DesignDataItem:Id_Item_'+item, itemUniqueId, inventoryId,
          slotId, itemCount:1, ...extra};
        insert.run(itemUniqueId, id, storageKey(inventoryId,slotId), JSON.stringify(payload));
      }
      add(239, 'Bandage_1001', {itemCount:3, lootState:1});
      add(216, 'GoldCoinChest', {itemContentsCount:20000 + inventoryId});
      add(198, 'GoldCoins', {itemCount:17});
    }
  });
  function state() {
    const role = store.getCharacter(...args);
    const items = store.storageItems(...args);
    const stashPageIds = store.stashPageIds(...args);
    const equipment = store.db.prepare('SELECT * FROM character_equipment_state WHERE character_id=?').get(id);
    const gold = goldBalance({items:[...role.items,...items], stashPageIds});
    return {role, items, stashPageIds, equipment, gold};
  }
  function sort(inventoryId, result = OK) {
    const packet = send(525, {inventoryId});
    assert.equal(packet.commandId, 526);
    assert.equal(packet.message, response);
    assert.deepEqual(packet.notifications, []);
    assert.deepEqual(packet.postNotifications.map(p => p.commandId), inventoryId === 4 && result === OK ? [44] : []);
    if (packet.postNotifications.length) assert.deepEqual(
      decode(packet.postNotifications[0]).characterDataBase.CharacterStorageItemList ?? [], decode(packet).sortedItems ?? []);
    const wire = decode(packet);
    assert.equal(wire.inventoryId, inventoryId);
    assert.equal(wire.result, result, packet.operation.reason);
    assert.equal(packet.operation.accepted, result === OK);
    if (result !== OK) {
      assert.equal(packet.operation.changed, false);
      assert.deepEqual(wire.sortedItems ?? [], []);
    }
    return {items:wire.sortedItems ?? [], ...packet.operation};
  }
  const writes = () => store.db.prepare('SELECT total_changes() AS n').get().n;
  const refresh = () => decode(send(551,{isRefresh:1})).storageItems ?? [];
  return {initial, args, login, state, sort, writes, refresh,
    get store(){return store;}, get app(){return app;}};
}

function checkReplay(f, inventoryId, expected) {
  const writes = f.writes();
  const replay = f.sort(inventoryId);
  assert.equal(replay.changed, false);
  assert.equal(replay.moved, 0);
  assert.deepEqual(replay.items, expected);
  assert.equal(f.writes(), writes);
}

test('525 on each of ten owned pages only changes its slots, with free, write-free retries across login', t => {
  const f = fixture(t);
  const initial = f.state();
  assert.deepEqual(initial.stashPageIds, pages);
  assert.equal(initial.gold, 200255);
  const expected = [];
  for (const page of pages) {
    const before = f.state();
    const sorted = f.sort(page);
    assert.equal(sorted.changed, true);
    assert.equal(sorted.count, 3);
    assert.equal(sorted.moved, 3);
    const after = f.state();
    assert.deepEqual(after.stashPageIds, pages);
    assert.equal(after.gold, initial.gold);
    assert.deepEqual(after.role, {...before.role, revision:before.role.revision + 1});
    const other = row => row.payload.inventoryId !== page;
    assert.deepEqual(after.items.filter(other), before.items.filter(other));
    const rows = after.items.filter(row => !other(row));
    assert.equal(rows.length, 3);
    for (const {id, slot, payload} of rows) {
      const original = before.items.find(row => row.id === id);
      assert.deepEqual(payload, {...original.payload, slotId:payload.slotId});
      assert.equal(slot, storageKey(page, payload.slotId));
      const wire = sorted.items.find(item => String(item.itemUniqueId) === id);
      assert.equal(wire.inventoryId, page);
      assert.equal(wire.slotId, payload.slotId);
    }
    assert.deepEqual(sorted.items, f.refresh().filter(item => item.inventoryId === page));
    expected.push(...sorted.items);
    checkReplay(f, page, sorted.items);
  }
  const done = f.state();
  const lobby = f.login();
  assert.deepEqual(f.state(), done);
  assert.deepEqual(lobby.CharacterItemList, f.initial.CharacterItemList);
  assert.deepEqual(lobby.CharacterStorageInfos.map(row => row.inventoryId), pages.slice(1));
  assert.deepEqual([ ...lobby.CharacterStorageItemList,
    ...lobby.CharacterStorageInfos.flatMap(row => row.CharacterStorageItemList)], expected);
  assert.deepEqual(f.refresh(), expected);
  for (const page of pages) checkReplay(f, page, expected.filter(i => i.inventoryId === page));
});

test('empty primary and purchased pages return OK without writes and invalid pages remain unavailable', t => {
  const f = fixture(t, []);
  const before = f.state(), writes = f.writes();
  for (const page of pages) checkReplay(f, page, []);
  for (const page of [2,3,14,20,200]) f.sort(page, FAIL_INVALID_INVENTORY);
  assert.equal(f.writes(), writes);
  assert.deepEqual(f.state(), before);
  assert.deepEqual(f.refresh(), []);
});

test('entered match refuses 525 without changing the character or any stash page', t => {
  const f = fixture(t);
  const match = f.store.prepareMatch(...f.args);
  f.store.enterMatch(f.args[0], match.id);
  const before = f.state(), writes = f.writes();
  for (const page of pages) f.sort(page, FAIL);
  assert.equal(f.writes(), writes);
  assert.deepEqual(f.state(), before);
});

for (const fault of ['SQL', '526 encoding', 'primary refresh']) {
  test(fault + ' failure rolls back pending moves, replies FAIL and allows retry', t => {
    const f = fixture(t, [4,13]);
    const db = f.store.db;
    const subject = fault === 'primary refresh' ? 4 : 13;
    const before = f.state(), wire = f.refresh();
    let hits = 0;
    if (fault === 'SQL') {
      // Fail after slot writes, at the final character revision update.
      db.function('recordFailure', () => ++hits);
      db.exec(`CREATE TEMP TRIGGER failSort BEFORE UPDATE OF revision ON characters
        BEGIN SELECT recordFailure(); SELECT RAISE(ABORT,'forced sort failure'); END;`);
      f.sort(13, FAIL);
      db.exec('DROP TRIGGER failSort');
    } else {
      const encode = f.app.codec.encode;
      let pending;
      f.app.codec.encode = function(name, data, ...rest) {
        if (subject === 4 ? name.endsWith('SS2C_LOBBY_CHARACTER_INFO_RES') : (name === response && data.result === OK)) {
          hits++;
          pending = {inTransaction:db.isTransaction, revision:f.state().role.revision};
          throw new Error('forced 526 encoding failure');
        }
        return encode.call(this, name, data, ...rest);
      };
      try { f.sort(subject, FAIL); } finally { f.app.codec.encode = encode; }
      assert.deepEqual(pending, {inTransaction:true, revision:before.role.revision + 1});
    }
    assert.equal(hits, 1);
    assert.equal(db.isTransaction, false);
    assert.deepEqual(f.state(), before);
    assert.deepEqual(f.refresh(), wire);
    assert.equal(f.sort(subject).changed, true);
    assert.equal(f.state().role.revision, before.role.revision + 1);
    assert.equal(f.state().gold, before.gold);
  });
}
