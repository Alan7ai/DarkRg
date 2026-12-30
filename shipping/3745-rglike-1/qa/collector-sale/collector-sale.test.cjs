'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const project = path.resolve(__dirname, '../..');
const src = path.join(project, 'runtime/lower-floor-3744/backend/src');
const {Application} = require(path.join(src, 'app/application.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {Store} = require(path.join(src, 'store/store.cjs'));
const {storageKey} = require(path.join(src, 'store/inventory-rules.cjs'));
const {goldBalance, goldItemId} = require(path.join(src, 'store/local-gold.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {fixture, enter} = require('../pages/lobby-fixture.cjs');
const schema = loadSchema(path.join(project, 'research/evidence/descriptors'));
const merchantId = 'DesignDataMerchant:Id_Merchant_TheCollector';
const tradeId = 'DesignDataStockSellBack:Id_StockSellBack_TheCollector';
const tailor = 'DesignDataStockSellBack:Id_StockSellBack_Tailor';
const weaponsmith = 'DesignDataStockSellBack:Id_StockSellBack_Weaponsmith';
const alchemist = 'DesignDataStockSellBack:Id_StockSellBack_Alchemist';
const necklace = 'DesignDataItem:Id_Item_GemNecklace_4001';
const platter = 'ItemData:Id_Item_GoldCandlePlatter_7001';
const candelabra = 'ItemData:Id_Item_GoldCandelabra_6001';
const sale = 'C2S_MERCHANT_STOCK_SELL_BACK_REQ';
const invalid = 'FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST';
const classId = 'DesignDataPlayerCharacter:Id_PlayerCharacter_Fighter';

function setup(t, legacy = false) {
  const tmp = fs.mkdtempDisposableSync(path.resolve(src, '../../Test3745Collector-'));
  let app, store, channel, id, accountId, sequence = 3000000000000000000n;
  t.after(() => { store?.close(); tmp.remove(); });
  function dispatch(name, value) {
    const input = app.codec.encode('DC.Packet.S' + name, value);
    const reply = app.dispatch(channel, app.commands[name], input);
    return {...reply, value:app.codec.decode(reply.message, reply.body)};
  }
  function login() {
    store?.close();
    store = new Store(path.join(tmp.path, 'fixture.sqlite'));
    app = new Application(schema, store, {merchantAssets:['Id_Merchant_TheCollector']});
    channel = app.open();
    dispatch('C2S_ACCOUNT_LOGIN_REQ', {});
    accountId = app.localAccount;
    if (!id) id = legacy ? store.character(accountId, {nickname:'Old', classId}).id :
      store.createInitializedCharacter(accountId, {nickname:'New', gender:1}, initializationPlan(classId)).id;
    return dispatch('C2S_LOBBY_ENTER_REQ', {characterId:id});
  }
  login();
  function add(itemId, inventoryId, slotId, override = {}, characterId = id) {
    const itemUniqueId = String(++sequence);
    const payload = {itemId, itemUniqueId, inventoryId, slotId, itemCount:1, ...override};
    store.db.prepare('INSERT INTO items VALUES(?,?,?,?)')
      .run(itemUniqueId, characterId, storageKey(inventoryId, slotId), JSON.stringify(payload));
    return {itemUniqueId};
  }
  function state() {
    const current = store.characterLoadout(accountId, id);
    const character = current.character;
    character.items.push(...store.storageItems(accountId, id));
    character.stashPageIds = store.stashPageIds(accountId, id);
    return {current, balance:goldBalance(character)};
  }
  function refuse(request, reason = invalid) {
    const before = state();
    const reply = dispatch(sale, {merchantId, ...request});
    assert.equal(reply.commandId, 1360);
    assert.equal(reply.value.result, app.generic[reason], JSON.stringify(reply.operation));
    assert.equal(reply.operation.accepted, false);
    assert.equal(reply.value.merchantResult, undefined);
    assert.deepEqual(reply.postNotifications, []);
    assert.deepEqual(state(), before);
    return reply.operation.detail;
  }
  return {add, dispatch, state, login, refuse, id, accountId, store, app};
}

test('1359 sells across bag, primary and purchased page. 1360 and 44 agree with restart', t => {
  const {store, id, add, dispatch, state, login, refuse, app} = setup(t);
  store.db.prepare('INSERT INTO character_stash_pages VALUES(?,2)').run(id);
  const first = add(necklace, 2, 0);
  const second = add(platter, 4, 0);
  const third = add(candelabra, 5, 0);
  add('ItemData:Id_Item_GoldCoinBag', 5, 2, {itemContentsCount:2490});
  add(goldItemId, 4, 1, {itemCount:22});
  const before = state();
  const request = {merchantId, sellBackInfos:[{...first, tradeId, stockUniqueId:'67'}, second, third],
    receivedInfos:[{inventoryId:5, slotId:0, itemId:goldItemId, itemCount:999999}]};
  const reply = dispatch(sale, request);
  assert.equal(reply.commandId, 1360);
  assert.equal(reply.value.result, app.generic.SUCCESS, JSON.stringify(reply.operation));
  assert.deepEqual(reply.value.givenItemIds, [goldItemId]);
  const result = reply.value.merchantResult;
  assert.deepEqual(result.deleteUniqueIds, [first, second, third].map(x => BigInt(x.itemUniqueId)));
  assert.equal(result.updateItems.length, 2);
  assert.equal(result.insertItems.length, 24);
  assert.equal(result.insertItems.reduce((n,p) => n + p.itemCount, 0), 587);
  assert.ok(result.insertItems.every(p => p.itemId === (p.inventoryId === 2 ? goldItemId : 'ItemData:Id_Item_GoldCoins') &&
    p.itemCount <= 25));
  assert.equal(reply.operation.amount, 600);
  const after = state();
  assert.equal(after.balance - before.balance, 600);
  assert.equal(after.current.character.revision, before.current.character.revision + 1);
  assert.equal(after.current.equipmentRevision, before.current.equipmentRevision + 1);
  assert.deepEqual(after.current.state.items, after.current.character.items
    .filter(row => row.payload.inventoryId < 4).map(row => row.payload));
  assert.deepEqual(reply.postNotifications.map(n => n.commandId), [44]);
  const refresh = reply.postNotifications[0].body;
  assert.deepEqual(dispatch('C2S_LOBBY_CHARACTER_INFO_REQ', {}).body, refresh);
  refuse(request);
  const enter = login();
  assert.deepEqual(enter.notifications.find(n => n.commandId === 44).body, refresh);
  assert.deepEqual(state(), after);
  refuse(request);
});

test('no equipment row required. Gold may occupy the cell freed by the sale', t => {
  const {add, dispatch, state, app} = setup(t, true);
  const target = add(necklace, 4, 0);
  const reply = dispatch(sale, {merchantId, sellBackInfos:[target],
    receivedInfos:[{inventoryId:4, slotId:0, itemId:goldItemId, itemCount:25}]});
  assert.equal(reply.value.result, app.generic.SUCCESS);
  const row = reply.value.merchantResult.insertItems[0];
  assert.equal(row.inventoryId, 4);
  assert.equal(row.slotId ?? 0, 0);
  assert.equal(state().balance, 25);
  assert.equal(state().current.source, 'missing_record');
});

test('3745 mixed Collector basket binds each native stock row and credits the wallet once', t => {
  const {app, add, dispatch, state, login, refuse} = setup(t);
  const gloves = {...add('ItemData:Id_Item_MysticGloves_7001', 2, 0), tradeId:tailor, stockUniqueId:'1759'};
  const sword = {...add('ItemData:Id_Item_Zweihander_5001', 2, 3), tradeId:weaponsmith, stockUniqueId:'1268'};
  const armor = {...add('ItemData:Id_Item_TemplarArmor_7001', 4, 0), tradeId:tailor, stockUniqueId:'4684'};
  const trophy = {...add(candelabra, 2, 20), tradeId, stockUniqueId:'167'};
  const wallet = add('ItemData:Id_Item_GoldCoinBag', 4, 10, {itemContentsCount:300});
  const before = state();
  const request = {merchantId, sellBackInfos:[gloves, trophy, sword, armor], receivedInfos:[{
    ...wallet, itemId:goldItemId, inventoryId:4, slotId:10, itemCount:0x7fffffff
  }]};
  for (const bad of [{...sword, tradeId:tailor}, {...sword, stockUniqueId:'1759'},
    {...sword, stockUniqueId:'0'}, {...sword, tradeId}, {...sword, tradeId:''}]) {
    refuse({...request, sellBackInfos:[gloves, trophy, bad, armor]});
  }

  const reply = dispatch(sale, request);
  assert.equal(reply.commandId, 1360);
  assert.equal(reply.value.result, app.generic.SUCCESS, JSON.stringify(reply.operation));
  assert.deepEqual(reply.value.merchantResult.deleteUniqueIds,
    request.sellBackInfos.map(row => BigInt(row.itemUniqueId)));
  assert.deepEqual(reply.operation.lines.map(row => row.price), [120, 400, 40, 180]);
  assert.equal(reply.operation.amount, 740);
  assert.equal(reply.value.merchantResult.updateItems.length, 1);
  assert.equal(reply.value.merchantResult.updateItems[0].itemContentsCount, 1040);
  assert.deepEqual(reply.value.merchantResult.insertItems ?? [], []);
  assert.deepEqual(reply.postNotifications.map(row => row.commandId), [44]);
  const refresh = reply.postNotifications[0].body;
  const after = state();
  assert.equal(after.balance, before.balance + 740);
  assert.equal(after.current.character.revision, before.current.character.revision + 1);
  assert.equal(after.current.equipmentRevision, before.current.equipmentRevision + 1);
  assert.equal(refuse(request), 'absent');
  assert.deepEqual(login().notifications.find(row => row.commandId === 44).body, refresh);
  assert.deepEqual(state(), after);
  assert.equal(refuse(request), 'absent');
});

test('3745 three equipment rows observed in the repeatedly rejected basket pay 340 gold', t => {
  const {app, add, dispatch, state, refuse} = setup(t, true);
  const request = {merchantId, sellBackInfos:[
    {...add('ItemData:Id_Item_MysticGloves_7001', 2, 0), tradeId:tailor, stockUniqueId:'1759'},
    {...add('ItemData:Id_Item_Zweihander_5001', 2, 3), tradeId:weaponsmith, stockUniqueId:'1268'},
    {...add('ItemData:Id_Item_TemplarArmor_7001', 2, 20), tradeId:tailor, stockUniqueId:'4684'}
  ], receivedInfos:[{inventoryId:4, itemId:goldItemId}]};
  const reply = dispatch(sale, request);
  assert.equal(reply.value.result, app.generic.SUCCESS, JSON.stringify(reply.operation));
  assert.equal(reply.operation.amount, 340);
  assert.equal(reply.value.merchantResult.deleteUniqueIds.length, 3);
  assert.equal(state().balance, 340);
  assert.equal(refuse(request), 'absent');
});

test('ownership, stock, count, eligibility, duplicate and mixed-basket checks precede writes', t => {
  const {add, refuse, store, accountId, id} = setup(t, true);
  const valid = add(necklace, 2, 0);
  const foreign = store.character(accountId, {nickname:'Other', classId});
  const bad = [
    valid, {...valid, stockUniqueId:'68'}, {...valid, tradeId:'DesignDataStockSellBack:Id_StockSellBack_Surgeon'},
    add(necklace, 4, 0, {}, foreign.id), add(necklace, 3, 1), add(necklace, 5, 0), add(goldItemId, 2, 1),
    add(necklace, 2, 2, {itemCount:2}), add(necklace, 2, 3, {itemContentsCount:8}),
    add('ItemData:Id_Item_TemplarArmor_7001', 4, 0), {itemUniqueId:'1'}, {}
  ];
  refuse({sellBackInfos:[]});
  refuse({sellBackInfos:[valid], merchantId:'DesignDataMerchant:Id_Merchant_Armourer'},
    'FAIL_MERCHANT_SELL_BACK_INVALID_MERCHANT');
  refuse({sellBackInfos:[bad[1]]});
  refuse({sellBackInfos:[bad[2]]});
  for (const row of bad) refuse({sellBackInfos:[valid, row]});
  refuse({sellBackInfos:Array(291).fill(valid)}, 'FAIL_MERCHANT_SELL_BACK_SIZE_OVER_FAILED');
  const match = store.prepareMatch(accountId, id);
  store.enterMatch(accountId, match.id);
  refuse({sellBackInfos:[valid]}, 'FAIL_MERCHANT_IS_MATCHING');
});

test('insufficient capacity preserves the whole basket and all funds', t => {
  const {add, refuse} = setup(t, true);
  const target = add(platter, 4, 0);
  for (let n=1; n<240; n++) add(goldItemId, 4, n, {itemCount:25});
  for (let n=0; n<50; n++) add(goldItemId, 2, n, {itemCount:25});
  refuse({sellBackInfos:[target]}, 'FAIL_MERCHANT_SELL_BACK_DISTRIBUTION_FAILED');
});

test('stack counts multiply the native price. Filled containers stay intact', t => {
  const {add, dispatch, refuse, state, app} = setup(t, true);
  const metal = add('ItemData:Id_Item_RubysilverIngots_5001', 2, 0, {itemCount:5});
  const bag = add('ItemData:Id_Item_GoldCoinBag', 4, 0);
  const full = add('ItemData:Id_Item_GoldCoinBag', 4, 2, {itemContentsCount:2500});
  refuse({sellBackInfos:[metal, full]});
  const reply = dispatch(sale, {merchantId, sellBackInfos:[{...metal, stockUniqueId:'1'}, bag]});
  assert.equal(reply.value.result, app.generic.SUCCESS, JSON.stringify(reply.operation));
  assert.equal(reply.operation.amount, 628);
  assert.equal(state().balance, 3128);
});

test('SQLite insert and 44 encoding faults both roll back sold items, wallet and revisions', t => {
  const {add, store, refuse, app} = setup(t);
  const target = add(platter, 2, 0);
  const other = {...add('ItemData:Id_Item_MysticGloves_7001', 4, 4), tradeId:tailor, stockUniqueId:'1759'};
  const request = {sellBackInfos:[target, other]};
  add(goldItemId, 4, 0, {itemCount:15});
  store.db.exec("CREATE TEMP TRIGGER fail_insert BEFORE INSERT ON items BEGIN SELECT RAISE(ABORT,'test'); END;");
  assert.match(refuse(request, 'FAIL_GENERAL'), /SQLITE/);
  store.db.exec('DROP TRIGGER fail_insert');
  const encode = app.codec.encode.bind(app.codec);
  app.codec.encode = (name, ...rest) => {
    if (name === 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES') throw Error('test');
    return encode(name, ...rest);
  };
  assert.equal(refuse(request, 'FAIL_GENERAL'), 'test');
  app.codec.encode = (name, ...rest) => name === 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES' ?
    Buffer.alloc(1024 * 1024) : encode(name, ...rest);
  assert.match(refuse(request, 'FAIL_GENERAL'), /frame limit/);
});

test('related stock rejects zero or incomplete offers without consuming the owned stack', t => {
  const {add, dispatch, refuse, state, app} = setup(t, true);
  const saltvine = 'ItemData:Id_Item_Saltvine_1001';
  const one = {...add(saltvine, 2, 0), tradeId:alchemist, stockUniqueId:'306'};
  const four = {...add(saltvine, 2, 1, {itemCount:4}), tradeId:alchemist, stockUniqueId:'306'};
  const zero = {...add('ItemData:Id_Item_AdventurerTunic_1001', 4, 0), tradeId:tailor, stockUniqueId:'1383'};
  assert.equal(refuse({sellBackInfos:[four, one]}), 'quantity');
  assert.equal(refuse({sellBackInfos:[four, zero]}), 'unpriced_or_filled');
  const reply = dispatch(sale, {merchantId, sellBackInfos:[four]});
  assert.equal(reply.value.result, app.generic.SUCCESS, JSON.stringify(reply.operation));
  assert.equal(reply.operation.amount, 12);
  assert.equal(state().balance, 12);
});

test('loopback sale after 1509 and 1400 sends 1360 before 44, then rejects a replay', async t => {
  const {app, db, audit, connect} = await fixture(t);
  const {socket, exchange} = await connect();
  try {
    const {role} = await enter(app, exchange);
    const {characterId} = role.characterDataBase;
    const itemUniqueId = '3000000000000000011';
    const payload = {inventoryId:2, slotId:0, itemUniqueId, itemId:platter, itemCount:1};
    db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(itemUniqueId, characterId, -1, JSON.stringify(payload));
    const request = {merchantId, sellBackInfos:[{tradeId, itemUniqueId}]};
    const [, , response, refresh, replay] = await exchange(
      [[1509], [1400,{merchantId}], [1359, request], [1359, request], [1]], [1510,1401,1360,44,1360,2]);
    assert.equal(response.result, app.generic.SUCCESS);
    assert.equal(replay.result, app.generic[invalid]);
    const items = refresh.characterDataBase.CharacterStorageItemList;
    assert.equal(items.reduce((sum, p) => sum + p.itemCount, 0), 175);
    const events = audit().filter(row => row.event === 'collector_sale_result');
    assert.deepEqual(events.map(row => row.accepted), [true, false]);
    assert.equal(events[0].amount, 175);
    assert.equal(events[1].detail, 'absent');
  } finally {
    socket.destroy();
  }
});
