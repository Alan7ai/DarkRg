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
const {encodeFrame} = require(path.join(src, 'protocol/frame.cjs'));
const {pageIds, prices, storageKey} = require(path.join(src, 'store/stash-pages.cjs'));
const {goldBalance} = require(path.join(src, 'store/local-gold.cjs'));
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const first = pageIds[0], second = pageIds[1], last = pageIds.at(-1);

function fixture(t) {
  const tmp = fs.mkdtempDisposableSync(path.join(instance, 'Test3745Pages-'));
  const file = path.join(tmp.path, 'test.sqlite');
  let store, app, channel, id;
  t.after(() => { try { store?.close(); } finally { tmp.remove(); } });
  const decode = packet => app.codec.decode(packet.message, packet.body);
  function send(commandId, body = {}) {
    const request = 'DC.Packet.S' + app.names.get(commandId);
    return app.dispatch(channel, commandId, app.codec.encode(request,body));
  }
  function open() {
    store?.close();
    store = new Store(file);
    app = new Application(schema,store,{classAssets:['Id_PlayerCharacter_Fighter']});
    channel = app.open();
    assert.equal(send(11).commandId,12);
    id ??= store.createInitializedCharacter(app.localAccount, {nickname:'StorageBuyer'},
      initializationPlan('Id_PlayerCharacter_Fighter')).id;
    const lobby = send(21, {characterId:id});
    return decode(lobby.notifications.find(p => p.commandId === 44)).characterDataBase;
  }
  const initial = open();
  const args = [app.localAccount,id];
  function add(uid, inventoryId, slotId, count) {
    const item = {itemId:'DesignDataItem:Id_Item_GoldCoinChest', itemUniqueId:uid,
      inventoryId, slotId, itemCount:1, itemContentsCount:count};
    store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(uid,id,storageKey(inventoryId,slotId),JSON.stringify(item));
  }
  function state() {
    const role = store.getCharacter(...args), stashPageIds = store.stashPageIds(...args);
    return {pages:stashPageIds, revision:role.revision,
      balance:goldBalance({items:[...role.items,...store.storageItems(...args)],stashPageIds})};
  }
  function buy(buyInventoryId, okay = true) {
    const packet = send(521,{buyInventoryId});
    assert.equal(packet.commandId,522);
    assert.equal(decode(packet).result === app.generic.SUCCESS,okay);
    assert.equal(packet.operation.accepted,okay);
    assert.deepEqual(packet.postNotifications.map(p => p.commandId),[44]);
    return {...packet.operation, wire:decode(packet.postNotifications[0]).characterDataBase};
  }
  return {open, send, decode, initial, args, add, state, buy,
    get store(){return store;}, get app(){return app;}};
}

test('521 buys nine consecutive empty pages, survives login, retries and cap without extra charges', t => {
  const f = fixture(t);
  assert.deepEqual(pageIds,[4,5,6,7,8,9,10,11,12,13]);
  const expected = [0,5000,10000,15000,20000,20000,20000,20000,20000,20000];
  assert.deepEqual(prices,expected);
  const quote = require('../stash-price/original.json').pages;
  assert.deepEqual(quote.map(row=>row.inventoryId),pageIds);
  assert.deepEqual(quote.map(row=>row.expectedQuote),prices);
  assert.deepEqual(f.initial.CharacterStorageInfos ?? [],[]);
  for (let i = 0; i < 6; i++) f.add(String(5000000100+i),first,Math.floor(i/4)*24+(i%4)*3,25000);
  const before = f.state();
  assert.equal(before.balance,150000);
  for (const id of [-1,0,first,6,13,14,20,30,40,200]) f.buy(id,false);
  assert.deepEqual(f.state(),before);
  let paid = 0;
  for (let n = 1; n < pageIds.length; n++) {
    const id = pageIds[n], price = expected[n];
    const result = f.buy(id);
    assert.equal(result.paid,price);
    assert.equal(result.pageCount,n+1);
    assert.equal(result.changed,true);
    paid += price;
    assert.deepEqual(result.wire.CharacterStorageInfos.map(row => row.inventoryId),pageIds.slice(1,n+1));
    assert.ok(result.wire.CharacterStorageInfos.every(row => row.storageStatus===1));
    assert.equal(result.wire.CharacterStorageInfos.at(-1).CharacterStorageItemList?.length ?? 0,0);
    const after = f.state();
    assert.equal(after.balance,before.balance-paid);
    assert.equal(after.revision,before.revision+n);
    assert.deepEqual(after.pages,pageIds.slice(0,n+1));
    assert.equal(f.buy(id).paid,0);
    assert.deepEqual(f.state(),after);
  }
  const full = f.state();
  assert.equal(paid,150000);
  assert.equal(full.balance,0);
  assert.equal(f.open().CharacterStorageInfos.length,9);
  assert.equal(f.buy(second).changed,false);
  assert.equal(f.buy(last).changed,false);
  f.buy(14,false);
  assert.deepEqual(f.state(),full);
  const other = f.store.character(f.args[0],{nickname:'Independent',classId:'Id_PlayerCharacter_Fighter'});
  assert.deepEqual(f.store.stashPageIds(f.args[0],other.id),[first]);
  assert.throws(() => f.store.expandStorage('foreign-account',f.args[1],{buyInventoryId:second}));
});

test('an existing five-page stash needs exactly 20000 for page six and never pays twice', t => {
  const f = fixture(t);
  f.store.db.prepare('INSERT INTO character_stash_pages VALUES(?,?)').run(f.args[1],5);
  f.add('5000000001',first,0,19999);
  f.open();
  const short = f.state();
  assert.deepEqual(short.pages,pageIds.slice(0,5));
  assert.equal(short.balance,19999);
  f.buy(pageIds[5],false);
  assert.deepEqual(f.state(),short);
  f.add('5000000002',first,3,1);
  assert.equal(f.buy(pageIds[5]).paid,20000);
  const purchased = f.state();
  assert.equal(purchased.balance,0);
  assert.deepEqual(purchased.pages,pageIds.slice(0,6));
  f.open();
  assert.equal(f.buy(pageIds[5]).paid,0);
  assert.deepEqual(f.state(),purchased);
});

test('cross-page split, swap and merge preserve inventory IDs and reject locked destinations', t => {
  const f = fixture(t);
  f.add('5000000001',first,0,5000);
  const who = f.args, id = '5000000003', srcInfo = {inventoryId:first,slotId:239,uniqueId:id};
  f.store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(id,who[1],storageKey(first,239),JSON.stringify({
    itemId:'DesignDataItem:Id_Item_Bandage_1001',itemUniqueId:id,inventoryId:first,slotId:239,itemCount:3
  }));
  const split = {srcInfo,dstInventoryId:second,dstSlotId:239,count:1};
  assert.throws(()=>f.store.splitInventoryItem(...who,split),/not been purchased/);
  f.buy(second);
  const {newUniqueId} = f.store.splitInventoryItem(...who,split);
  const dstInfo = {inventoryId:second,slotId:239,uniqueId:newUniqueId};
  f.store.swapInventoryItems(...who,{srcInfo,dstInfo});
  assert.throws(()=>f.store.mergeInventoryItems(...who,{srcInfo,dstInfo}),/Stale inventory pair/);
  f.store.mergeInventoryItems(...who,{
    srcInfo:{...srcInfo,uniqueId:newUniqueId},dstInfo:{...dstInfo,uniqueId:id}
  });
  const onPage = f.open().CharacterStorageInfos[0].CharacterStorageItemList;
  assert.equal(onPage.length,1);
  assert.deepEqual([String(onPage[0].itemUniqueId),onPage[0].itemCount,onPage[0].inventoryId,onPage[0].slotId],
    [id,3,second,239]);
  assert.equal(f.store.storageItems(...who).length,2);
});

test('failed payment, interrupted database update and failed wire refresh leave both balances unchanged', t => {
  const f = fixture(t);
  f.add('5000000001',first,0,4999);
  const short = f.state();
  f.buy(second,false);
  assert.deepEqual(f.state(),short);
  f.add('5000000002',first,3,1);
  const before = f.state();
  const db = f.store.db;
  db.exec(`CREATE TEMP TRIGGER failExpansion BEFORE INSERT ON character_stash_pages
    BEGIN SELECT RAISE(ABORT,'forced purchase failure'); END;`);
  assert.throws(() => f.buy(second),/forced purchase failure/);
  db.exec('DROP TRIGGER failExpansion');
  assert.deepEqual(f.state(),before);
  const encode = f.app.codec.encode.bind(f.app.codec);
  f.app.codec.encode = (name,...args) => {
    if (name.endsWith('SS2C_LOBBY_CHARACTER_INFO_RES')) throw new Error('forced refresh failure');
    return encode(name,...args);
  };
  assert.throws(() => f.buy(second),/forced refresh failure/);
  f.app.codec.encode = encode;
  assert.deepEqual(f.state(),before);
  assert.equal(f.buy(second).paid,5000);
  assert.equal(f.state().balance,0);
  assert.equal(f.store.storageItems(...f.args).length,2);
});

test('507 moves between owned pages, enforces grid boundaries and 552 returns each item once', t => {
  const f = fixture(t);
  const uid = '5000000001';
  f.add(uid,first,0,25000);
  f.add('5000000002',first,3,5000);
  function move(src,dst,slot,accepted) {
    const packet = f.send(507,{srcInfo:{uniqueId:uid,inventoryId:src},dstInventoryId:dst,dstSlotId:slot});
    assert.equal(packet.commandId,508);
    assert.equal(packet.operation.accepted,accepted);
    return f.decode(packet.postNotifications[0]).characterDataBase;
  }
  move(first,second,0,false);
  f.buy(second);
  move(first,second,10,false); // three columns cross the right edge
  move(first,second,228,false); // two rows cross the lower edge
  const wire = move(first,second,0,true);
  assert.equal(wire.CharacterStorageItemList.length,1);
  assert.equal(String(wire.CharacterStorageInfos[0].CharacterStorageItemList[0].itemUniqueId),uid);
  assert.equal(f.buy(pageIds[2]).paid,10000); // all remaining gold is now on page 2
  const stored = f.decode(f.send(551,{isRefresh:1})).storageItems;
  assert.equal(stored.length,2);
  assert.equal(stored.find(i=>String(i.itemUniqueId)===uid).itemContentsCount,15000);
  assert.equal(f.open().CharacterStorageInfos[0].CharacterStorageItemList[0].inventoryId,second);
  move(second,pageIds[2],0,true);
  move(pageIds[2],2,0,true);
  move(2,first,0,true);
  assert.equal(f.state().balance,15000);
});

test('entered match blocks buying and use, including a displaced swap into a locked page', t => {
  const f = fixture(t);
  f.add('5000000001',first,0,25000);
  f.add('5000000002',first,3,5000);
  const before = f.state();
  const srcInfo = {inventoryId:first,uniqueId:'5000000001'};
  const dstInfo = {inventoryId:first,slotId:3,uniqueId:'5000000002'};
  assert.throws(() => f.store.swapInventoryItems(...f.args,{srcInfo,dstInfo,
    swapInfos:[{dstInfo,newInventoryId:second,newSlotId:0}]}),/not been purchased/);
  const match = f.store.prepareMatch(...f.args);
  f.store.enterMatch(f.args[0],match.id);
  f.buy(second,false);
  const move = f.send(507,{srcInfo,dstInventoryId:2});
  assert.equal(move.operation.accepted,false);
  assert.deepEqual(f.state(),before);
});

test('emptying 200 coin stacks on the first page buys exactly one new page', t => {
  const f = fixture(t);
  const add = f.store.db.prepare('INSERT INTO items VALUES(?,?,?,?)');
  f.store.tx(() => {
    for (let slotId = 0; slotId < 200; slotId++) {
      const id = String(8000000000+slotId);
      add.run(id,f.args[1],storageKey(first,slotId),JSON.stringify({
        itemId:'DesignDataItem:Id_Item_GoldCoins',itemUniqueId:id,inventoryId:first,slotId,itemCount:25
      }));
    }
  });
  assert.equal(f.state().balance,5000);
  assert.equal(f.buy(second).paid,5000);
  assert.equal(f.store.storageItems(...f.args).length,0);
  assert.equal(f.buy(second).paid,0);
  assert.equal(f.state().balance,0);
});

test('ten full 12x20 grids retain distinct item identities in 44 and 552', t => {
  const f = fixture(t);
  const add = f.store.db.prepare('INSERT INTO items VALUES(?,?,?,?)');
  const ids = [];
  f.store.tx(() => {
    f.store.db.prepare('INSERT INTO character_stash_pages VALUES(?,?)').run(f.args[1],10);
    for (const inventoryId of pageIds) for (let slotId = 0; slotId < 240; slotId++) {
      const id = String(7000000000+ids.length);
      ids.push(id);
      add.run(id,f.args[1],storageKey(inventoryId,slotId),JSON.stringify({
        itemId:'DesignDataItem:Id_Item_Bandage_1001',itemUniqueId:id,inventoryId,slotId,itemCount:1
      }));
    }
  });
  const check = items => assert.deepEqual(items.map(i=>String(i.itemUniqueId)).sort(),ids);
  const login = f.send(21,{characterId:f.args[1]});
  const lobby = login.notifications.find(p=>p.commandId===44);
  const storage = f.send(551,{isRefresh:1});
  for (const packet of [lobby,storage]) encodeFrame(packet.commandId,packet.body);
  const role = f.decode(lobby).characterDataBase;
  check([...role.CharacterStorageItemList,...role.CharacterStorageInfos.flatMap(row=>row.CharacterStorageItemList)]);
  check(f.decode(storage).storageItems);
  assert.ok(role.CharacterItemList.every(item=>item.inventoryId===3));
});
