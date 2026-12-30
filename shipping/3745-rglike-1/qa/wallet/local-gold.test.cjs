'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const src = path.join(root, 'runtime/lower-floor-3744/backend/src');
const {goldCapacity, goldBalance, planGoldPayment, planGoldCredit, goldMerchantResult} =
  require(path.join(src, 'store/local-gold.cjs'));
const {planPurchase, stockOffer} = require(path.join(src, 'store/jeweler-affixes.cjs'));
const {planExpressClaim} = require(path.join(src, 'store/merchant-courier-checkout.cjs'));
const {shape, storageKey, placement, BAG_WIDTH, BAG_HEIGHT} = require(path.join(src, 'store/inventory-rules.cjs'));
const {pageIds, prices} = require(path.join(src, 'store/stash-pages.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {Codec} = require(path.join(src, 'protocol/codec.cjs'));

const capacities = {GoldCoinBag: 2500, GoldCoinChest: 25000, GoldCoinPouch: 500, GoldCoinPurse: 100,
  SpectralCoinbag: 5000, GoldCoins: 25};
let seq = 4000000000;
function item(name, count, slotId, inventoryId = 4, prefix = 'DesignDataItem') {
  const id = String(++seq);
  return {id, slot: storageKey(inventoryId, slotId), payload: {
    itemId: prefix + ':Id_Item_' + name, itemUniqueId: id, inventoryId, slotId, lootState: 2,
    ...(name === 'GoldCoins' ? {itemCount: count} : {itemCount: 1, itemContentsCount: count}),
  }};
}
function allocateItemId(reserved) {
  assert.ok(reserved instanceof Set);
  const id = String(++seq);
  assert.ok(!reserved.has(id));
  return id;
}
function apply(character, {updates, inserts = []}) {
  const items = new Map(character.items.map(i => [i.id, i]));
  for (const {id, payload} of updates) {
    assert.ok(items.has(id));
    if (payload) items.set(id, {...items.get(id), payload});
    else items.delete(id);
  }
  for (const row of inserts) {
    assert.ok(!items.has(row.id));
    assert.equal(row.slot, storageKey(row.payload.inventoryId, row.payload.slotId));
    placement({items: Array.from(items.values())}, row, row.payload.inventoryId, row.payload.slotId);
    items.set(row.id, row);
  }
  return {...character, items: Array.from(items.values())};
}

test('both asset prefixes, real capacities, and empty containers retained when spent', () => {
  for (const [name, max] of Object.entries(capacities)) {
    for (const prefix of ['ItemData','DesignDataItem']) {
      const row = item(name, max, 0, 4, prefix);
      assert.equal(goldCapacity(row.payload.itemId), max);
      const role = {items: [row]};
      const updates = planGoldPayment(role, max);
      assert.equal(goldBalance(role), max);
      assert.equal(goldBalance(apply(role, {updates})), 0);
      if (name === 'GoldCoins') assert.equal(updates[0].payload, null);
      else assert.deepEqual(updates[0].payload, {...row.payload, itemContentsCount: 0});
      assert.throws(() => planGoldCredit({items: [item(name, max + 1, 0)]}, 1, {allocateItemId}), /FAIL_GENERAL/);
    }
  }
  assert.equal(goldCapacity('DesignDataItem:Id_Item_Bandage_1001'), 0);
});

test('explicit payment uses exactly the requested owned rows and rejects partial, repeated, or stale lists', () => {
  const box = item('GoldCoinChest', 100, 0);
  const coins = item('GoldCoins', 10, 8, 2, 'ItemData');
  const role = {items: [box, coins]};
  const a = {itemUniqueId: BigInt(box.id), itemContentsCount: 9, itemCount: 1};
  const b = {itemUniqueId: coins.id, itemCount: 10};
  const updates = planGoldPayment(role, 19, {requested: [a,b]});
  assert.deepEqual(updates, [{id: box.id, payload: {...box.payload, itemContentsCount: 91}},
    {id: coins.id, payload: null}]);
  assert.equal(goldBalance(apply(role, {updates})), 91);
  for (const requested of [[], [a], [b,a,b], [a,a,{...b,itemCount:1}], [{...b,itemCount:19}],
    [{...a,itemUniqueId:42n},b], [{...a,itemCount:2},b], [{...a,itemContentsCount:10},b]]) {
    assert.throws(() => planGoldPayment(role, 19, {requested, failure: 'DENIED'}), {jewelerResult: 'DENIED'});
  }
  assert.throws(() => planGoldPayment(role, 19, {requested: [a,b], inventoryIds:[2]}), /FAIL_GENERAL/);
  assert.throws(() => planGoldPayment(role, 111), /FAIL_GENERAL/);
  assert.equal(goldBalance(role), 110);
});

test('credit fills containers and partial loose stacks, then reserves 1x1 cells outside all large footprints', () => {
  const box = item('GoldCoinChest', 24998, 0);
  delete box.payload.slotId;
  const coins = item('GoldCoins', 24, 3, 4, 'ItemData');
  const role = {items:[box,coins]};
  const plan = planGoldCredit(role, 54, {allocateItemId, hints:[
    {inventoryId:4, slotId:13, itemCount:50000}, {inventoryId:4, slotId:18},
    {inventoryId:4, slotId:18}, {inventoryId:3, slotId:21}]});
  assert.deepEqual(plan.updates.map(row => row.payload.itemContentsCount ?? row.payload.itemCount), [25000,25]);
  assert.deepEqual(plan.inserts.map(row => [row.payload.slotId,row.payload.itemCount]), [[18,25],[4,25],[5,1]]);
  const after = apply(role, plan);
  assert.equal(goldBalance(after) - goldBalance(role), 54);
  assert.equal(goldBalance(apply(after, {updates:planGoldPayment(after,54)})), goldBalance(role));
});

test('sell-back result encodes native uint64 identities and signed deletes without converting through Number', () => {
  const codec = new Codec(loadSchema(path.join(root, 'research/evidence/descriptors')));
  const role = {items:[item('GoldCoinPurse', 90, 2)]};
  const next = '9223372036854775806';
  const {updates,inserts} = planGoldCredit(role, 12, {allocateItemId: () => next});
  const merchantResult = goldMerchantResult([...updates, {id:'18446744073709551614',payload:null}], inserts);
  const message = 'DC.Packet.SS2C_MERCHANT_STOCK_SELL_BACK_RES';
  const response = codec.decode(message, codec.encode(message, {result:1,merchantResult})).merchantResult;
  assert.equal(response.insertItems[0].itemUniqueId, BigInt(next));
  assert.equal(response.insertItems[0].itemCount, 2);
  assert.equal(response.updateItems[0].itemContentsCount, 100);
  assert.deepEqual(response.deleteUniqueIds, [-2n]);
});

test('insufficient cells or invalid identity abort the entire plan, including any possible partial top-up', () => {
  const role = {items: Array.from({length:BAG_WIDTH*BAG_HEIGHT}, (_, i) => item('GoldCoins', i ? 25 : 24, i, 2))};
  const before = structuredClone(role);
  let allocated = 0;
  assert.throws(() => planGoldCredit(role, 2, {inventoryIds:[2], failure:'FULL', allocateItemId:() => ++allocated}),
    {jewelerResult:'FULL'});
  assert.equal(allocated, 0);
  assert.deepEqual(role, before);
  for (const id of [role.items[0].id, '1234', '9223372036854775808', '5000000000']) {
    assert.throws(() => planGoldCredit(role, 27, {allocateItemId:() => id}), /FAIL_GENERAL/);
  }
  for (const invalid of [-1,0,0.1,NaN,Number.MAX_SAFE_INTEGER+1]) {
    assert.throws(() => planGoldCredit(role, invalid, {allocateItemId}), /FAIL_GENERAL/);
    assert.throws(() => planGoldPayment(role, invalid), /FAIL_GENERAL/);
  }
  assert.deepEqual(role, before);
});

test('courier requires a real payment list and jeweler uses the same container contents', () => {
  const box = item('GoldCoinPurse', 16, 0, 4, 'ItemData');
  const role = {items:[box]};
  const parcel = {ticket:'1234',native_id:'3333333333',
    payload:JSON.stringify({itemId:'DesignDataItem:Id_Item_Bandage_1001',itemCount:1})};
  assert.throws(() => planExpressClaim(role,[parcel],{},allocateItemId), /FAIL_EXPRESS_SHORTAGE_AMOUNT/);
  const {payment,claims} = planExpressClaim(role,[parcel],{
    dealItemList:[{itemUniqueId:box.id,itemContentsCount:5}]},allocateItemId);
  const after = apply(role,{updates:payment,inserts:claims});
  assert.equal(goldBalance(after), 11);
  const {stockBuyId:tradeId,stockUniqueId} = stockOffer();
  const {materials} = planPurchase(after,{tradeId,stockUniqueId,merchantSlotInfo:[{inventoryId:4,slotId:1}],
    dealItemList:[{itemUniqueId:box.id,itemContentsCount:10}]},shape);
  assert.equal(goldBalance(apply(after,{updates:materials})), 1);
});

test('only unlocked pages may contribute gold or receive stacks, including the last cell of page 2', () => {
  const purse = item('GoldCoinPurse', 99, 0, 5);
  const first = item('GoldCoins', 25, 0);
  const locked = {items:[purse,first]};
  const role = {...locked,stashPageIds:[4,5]};
  const requested = [{itemUniqueId:purse.id,itemContentsCount:30}];
  assert.equal(goldBalance(locked), 25);
  assert.equal(goldBalance(role), 124);
  assert.throws(() => planGoldPayment(locked, 30, {requested}), /FAIL_GENERAL/);
  assert.throws(() => planGoldCredit(locked, 1, {inventoryIds:[5],allocateItemId}), /FAIL_GENERAL/);
  assert.equal(goldBalance(apply(role,{updates:planGoldPayment(role,30,{requested})})), 94);
  const credit = planGoldCredit(role, 26, {allocateItemId, hints:[{inventoryId:5,slotId:239}]});
  assert.equal(credit.inserts[0].slot, storageKey(5,239));
  assert.notEqual(credit.inserts[0].slot, storageKey(4,239));
  assert.equal(goldBalance(apply(role,credit)), 150);
});

test('final page price can be paid entirely from loose stacks across previously opened pages', () => {
  const role = {items:[], stashPageIds:pageIds.slice(0,-1)};
  const price = prices.at(-1);
  for (const page of role.stashPageIds) {
    for (let slot = 0; slot < 240; ++slot) role.items.push(item('GoldCoins', 25, slot, page));
  }
  const before = goldBalance(role);
  const updates = planGoldPayment(role, price);
  const remaining = apply(role,{updates});
  assert.equal(goldBalance(remaining), before - price);
  assert.equal(goldBalance(role), before);
  assert.ok(updates.length > 290);
  assert.equal(new Set(updates.map(row => row.id)).size, updates.length);
  assert.ok(updates.every(row => row.payload === null));
});

test('courier overflow uses a purchased page only, preserving untouched stacks and reserving the new identity', () => {
  const role = {items:[], stashPageIds:[4,5]};
  for (const [page,size] of [[2,50],[4,240]]) {
    for (let slot = 0; slot < size; ++slot) role.items.push(item('GoldCoins', 25, slot, page));
  }
  const parcel = {ticket:'1234',native_id:'333',
    payload:JSON.stringify({itemId:'DesignDataItem:Id_Item_Bandage_1001',itemCount:1})};
  const request = {dealItemList:[{itemUniqueId:role.items[0].id,itemCount:5}],
    merchantSlotInfo:[{inventoryId:5,slotId:72}]};
  assert.throws(() => planExpressClaim({...role,stashPageIds:[4]},[parcel],request,allocateItemId),
    /FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED/);
  const {payment,claims} = planExpressClaim(role,[parcel],request,allocateItemId);
  assert.equal(claims[0].slot,storageKey(5,72));
  assert.notEqual(claims[0].id,parcel.native_id);
  assert.equal(goldBalance(apply(role,{updates:payment,inserts:claims})),goldBalance(role)-5);
});
