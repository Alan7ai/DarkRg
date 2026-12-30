'use strict';

// Synthetic packets and planner inputs only. No Store or SQLite instance.
const path = require('node:path');
const assert = require('node:assert/strict');
const test = require('node:test');
const src = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend/src');
const {planGoldContainerMerge} = require(path.join(src, 'store/gold-container.cjs'));
const {goldBalance, goldContainers, goldItemId, goldCapacity} = require(path.join(src, 'store/local-gold.cjs'));
const stash = require(path.join(src, 'store/stash-pages.cjs'));
const {characterStorage} = require(path.join(src, 'app/stash-pages.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {Codec} = require(path.join(src, 'protocol/codec.cjs'));
const schema = loadSchema(path.resolve(__dirname, '../../research/evidence/descriptors'));
const codec = new Codec(schema);
function roundtrip(name, body) {
  const type = 'DC.Packet.' + name;
  return codec.decode(type, codec.encode(type, body));
}
function item(id, itemId, amount, slotId) {
  return {id, slot:stash.storageKey(4, slotId), payload:{
    itemUniqueId:id, inventoryId:4, slotId, itemId, itemCount:itemId === goldItemId ? amount : 1,
    itemContentsCount:itemId === goldItemId ? 0 : amount
  }};
}

test('509 and 515 conserve gold when a request is repeated with the same item identities', t => {
  const outcomes = {total:0, sourceConsumed:0, rejectedByPlanner:0, repeatableSplits:0};
  for (const [dst, cap] of goldContainers) for (const source of [goldItemId, ...goldContainers.keys()])
  for (const amount of [1, 2, goldCapacity(source)]) for (const balance of [0, cap - 1])
  for (const count of [1, undefined]) {
    let items = [item('9007199254740993', source, amount, 0), item('9007199254740995', dst, balance, 60)];
    const expected = goldBalance({items});
    const [srcInfo, dstInfo] = items.map(({id, payload:{inventoryId, slotId}}) =>
      ({uniqueId:id, inventoryId, ...(slotId ? {slotId} : {})}));
    const msg = roundtrip(count ? 'SC2S_INVENTORY_SPLIT_MERGE_REQ' : 'SC2S_INVENTORY_MERGE_REQ',
      {srcInfo, dstInfo, ...(count ? {count} : {})});
    assert.equal(msg.srcInfo.uniqueId, 9007199254740993n);
    assert.equal(msg.dstInfo.uniqueId, 9007199254740995n);
    const run = () => planGoldContainerMerge(items[0], items[1], msg.count).updates.filter(x => x.payload);
    items = run();
    assert.equal(goldBalance({items}), expected);
    outcomes.total++;
    if (items.length !== 2) {
      outcomes.sourceConsumed++;
      continue;
    }
    // 515 contains no nonce. A second valid partial transfer from remaining
    // funds is indistinguishable from another legitimate split of that amount.
    if (count && amount > count && balance + count < cap) {
      items = run();
      assert.equal(goldBalance({items}), expected);
      assert.equal(items.at(-1).payload.itemContentsCount, balance + 2 * count);
      outcomes.repeatableSplits++;
    } else {
      assert.throws(run, {code:'INVENTORY_MOVE_REJECTED'});
      outcomes.rejectedByPlanner++;
    }
  }
  assert.ok(outcomes.repeatableSplits && outcomes.sourceConsumed && outcomes.rejectedByPlanner);
  t.diagnostic(JSON.stringify(outcomes));
});

test('521 asks for an absolute page, repeated purchases do not charge again, 44 retains the empty page', () => {
  // Minimal in-memory stand-in for the ownership read and the successful write.
  // Tests planner semantics only, not SQL locking, persistence or rollback.
  let pages = 1, debits = 0;
  const fake = {isTransaction:true, prepare:() => ({
    get:() => ({page_count:pages}),
    run:(_id, next) => { assert.equal(next, pages + 1); pages = next; return {changes:1}; }
  })};
  const character = {id:'offline', items:[item('9007199254740995', 'ItemData:Id_Item_GoldCoinChest', 25000, 0)]};
  const initial = goldBalance(character);
  const buy = buyInventoryId => stash.purchase(fake, character,
    roundtrip('SC2S_INVENTORY_EXPAND_STORAGE_REQ', {buyInventoryId}), updates => {
      debits++;
      character.items = updates.filter(row => row.payload);
    });
  assert.throws(() => buy(stash.pageIds[2]), {code:'INVENTORY_MOVE_REJECTED'});
  assert.equal(buy(stash.pageIds[1]).paid, stash.prices[1]);
  for (let i = 0; i < 7; ++i) assert.equal(buy(stash.pageIds[1]).paid, 0);
  assert.equal(debits, 1);
  assert.equal(goldBalance(character), initial - stash.prices[1]);
  const storage = characterStorage(stash.owned(fake, character.id), character.items.map(row => row.payload));
  const {characterDataBase:info} = roundtrip('SS2C_LOBBY_CHARACTER_INFO_RES', {result:1, characterDataBase:storage});
  assert.equal(info.CharacterStorageItemList.length, 1);
  const extra = info.CharacterStorageInfos.find(row => row.inventoryId === stash.pageIds[1]);
  assert.equal(extra.storageStatus, 1);
  assert.equal(extra.CharacterStorageItemList?.length ?? 0, 0);
});

test('two 2008-byte 1359 bodies can encode different sales, so size cannot identify a replay', () => {
  const {planCollectorSale} = require(path.join(src, 'store/collector-sale.cjs'));
  // Illustrative wire shapes only. Neither payload was captured from the client.
  const type = 'DC.Packet.SC2S_MERCHANT_STOCK_SELL_BACK_REQ';
  const encode = firstId => codec.encode(type, {
    merchantId:'DesignDataMerchant:Id_Merchant_TheCollector',
    sellBackInfos:Array.from({length:9}, (_, i) => ({
      tradeId:'DesignDataStockSellBack:Id_StockSellBack_TheCollector',
      stockUniqueId:67n, itemUniqueId:firstId + BigInt(i)
    })),
    receivedInfos:Array.from({length:32}, (_, i) => ({
      inventoryId:4, ...(i ? {slotId:i} : {}), itemId:goldItemId, itemCount:25
    }))
  });
  const a = encode(3300000000000000001n), b = encode(3300000000000000101n);
  assert.equal(a.length, 2008);
  assert.equal(b.length, 2008);
  assert.notDeepEqual(a, b);
  assert.notEqual(codec.decode(type, a).sellBackInfos[0].itemUniqueId,
    codec.decode(type, b).sellBackInfos[0].itemUniqueId);
  const request = codec.decode(type, a);
  const items = request.sellBackInfos.map(({itemUniqueId}, slotId) =>
    item(String(itemUniqueId), 'ItemData:Id_Item_GemNecklace_4001', 0, slotId));
  let sequence = 4300000000000000000n;
  const allocate = () => String(++sequence);
  const plan = planCollectorSale({items}, request, allocate);
  const response = roundtrip('SS2C_MERCHANT_STOCK_SELL_BACK_RES', {result:1, ...plan.response});
  assert.deepEqual(response.merchantResult.deleteUniqueIds, items.map(row => BigInt(row.id)));
  // Sale receipts suggest 32 stacks. Nine 25-gold items pay only 225 gold.
  const after = {items:plan.inserts};
  assert.equal(goldBalance(after), 225);
  assert.equal(response.merchantResult.insertItems.reduce((sum, row) => sum + row.itemCount, 0), 225);
  assert.throws(() => planCollectorSale(after, request, allocate), {jewelerResult:'FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST'});
  const duplicate = {...request, sellBackInfos:[request.sellBackInfos[0], request.sellBackInfos[0]]};
  assert.throws(() => planCollectorSale({items}, duplicate, allocate), {jewelerResult:'FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST'});
});

test('every local collector stock row either credits its listed price or safely rejects a zero quote', () => {
  const {planCollectorSale, merchantId} = require(path.join(src, 'store/collector-sale.cjs'));
  const {collectorTradeId, collectorUnitPrice} = require(path.join(src, 'store/collector-prices.cjs'));
  const catalog = require(path.join(src, '../config/native-inventory-shapes.v5.json'));
  const keys = Object.keys(catalog.items).filter(collectorTradeId);
  assert.equal(keys.length, 636);
  let paid = 0, zero = 0;
  for (const key of keys) {
    const price = collectorUnitPrice(key);
    const offered = item('3300000000000000001', key, 0, 0);
    const boxes = [180, 186].map((slot, i) => item('430000000000000000' + i, 'ItemData:Id_Item_GoldCoinChest', 0, slot));
    const character = {items:[offered, ...boxes]};
    const request = roundtrip('SC2S_MERCHANT_STOCK_SELL_BACK_REQ', {merchantId,
      sellBackInfos:[{stockUniqueId:collectorTradeId(key), itemUniqueId:offered.id}]});
    const plan = () => planCollectorSale(character, request, () => assert.fail('unexpected coin insertion'));
    if (!price) {
      assert.throws(plan, {jewelerResult:'FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST'});
      zero++;
      continue;
    }
    const {updates, response} = plan();
    assert.equal(goldBalance({items:updates.filter(row => row.payload)}), price, key);
    assert.deepEqual(response.merchantResult.deleteUniqueIds, [BigInt(offered.id)]);
    paid++;
  }
  assert.deepEqual([paid, zero], [617, 19]);
});
