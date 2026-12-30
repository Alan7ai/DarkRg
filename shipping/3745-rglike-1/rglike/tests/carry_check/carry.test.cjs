'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {after, before, test} = require('node:test');
const {copyRuntime, createFixture} = require('./fixture.cjs');
const {starterIds} = require('../journey/starter.cjs');

const temp = fs.mkdtempDisposableSync(path.join(__dirname, '.carry-'));
before(() => copyRuntime(temp.path));
after(() => temp.remove());
const fixture = t => createFixture(t, temp.path);
const suffix = id => id.split(':').at(-1);
const asset = (row, id) => Boolean(row.itemId &&
  [suffix(id), `Id_Item_${id}`].includes(suffix(row.itemId)));
const byAsset = (items, id) => items.find(item => asset(item, id));
const payloads = rows => rows.map(row => row.payload);
const bag = character => character.CharacterItemList?.filter(row => row.inventoryId === 2) ?? [];
const equipped = character => character.CharacterItemList?.filter(row => row.inventoryId === 3) ?? [];
const stash = character => [
  ...character.CharacterStorageItemList ?? [],
  ...character.CharacterStorageInfos?.flatMap(page => page.CharacterStorageItemList ?? []) ?? [],
];
const charge = offers => offers.reduce((total, offer) => total + offer.salePriceList[0].amount, 0);

function unchangedProperties(record, original) {
  for (const [name, value] of Object.entries(original)) {
    if (['inventoryId', 'slotId', 'itemUniqueId', 'itemId'].includes(name)) continue;
    assert.deepEqual(record[name], value, name);
  }
  assert.equal(suffix(record.itemId), suffix(original.itemId));
}

test('withdrawal uses the real entry, terminal and courier protocol with mixed world loot and temporary worn gear', async t => {
  const f = fixture(t);
  f.fundCourier();
  const before = f.read();
  const round = await f.start('rglike');
  starterIds(round.prepared);
  const [starter, ...supplies] = round.prepared.items;
  assert.ok(asset(starter.payload, 'BattleAxe_1001'));
  const wornBardiche = f.item(81, 'Bardiche_3001', 3, 10, {secondaryPropertyArray: [
    {propertyTypeId: 'PhysicalPower', propertyValue: 2},
  ], lootState: 2});
  const wornBoots = f.item(82, 'RuggedBoots_1001', 3, 5, {lootState: 2});
  const movedStarter = f.item(starter.id, 'BattleAxe_1001', 2, 0);
  const droppedAxe = f.item(83, 'BattleAxe_1001', 2, 2, {lootState: 2});
  const chest = f.item(84, 'GoldCoinChest', 2, 4, {itemContentsCount: 24644, lootState: 2});
  const gold = f.item(85, 'GoldCoins', 2, 7, {itemCount: 21, lootState: 2});
  const capture = [wornBardiche, wornBoots, movedStarter, ...supplies, droppedAxe, chest, gold];
  const receipt = round.finish(5, capture);
  assert.equal(receipt.outcome, 'extracted');
  assert.equal(receipt.itemCount, 5);
  assert.equal(round.state(), 'extracted');
  assert.deepEqual(f.read(), before);
  const offers = f.list();
  assert.equal(offers.length, 5);
  assert.equal(new Set(offers.map(row => String(row.expressUniqueId))).size, 5);
  for (const offer of offers) {
    assert.ok(offer.salePriceList[0].amount > 0);
    assert.deepEqual(offer.originPriceList, offer.salePriceList);
    assert.ok(offer.remainExpiredTimeMS > 0);
    assert.equal(offer.itemInfo.inventoryId, 41);
    assert.equal(offer.itemInfo.itemUniqueId, offer.expressUniqueId);
  }
  assert.deepEqual(round.finish(5, capture), receipt);
  assert.deepEqual(f.list(), offers);
  round.release();

  f.reopen();
  const sameAccountOther = f.store.createInitializedCharacter(f.accountId, {nickname: 'CarryOther'}, f.initializationPlan(f.BARBARIAN));
  f.select(sameAccountOther.id);
  assert.deepEqual(f.list(), []);
  assert.equal(f.claim(offers).body.result, f.app.generic.FAIL_EXPRESS_NOT_FOUND_ITEM);
  f.select();
  assert.deepEqual(f.list(), offers);
  const claim = f.claim(offers);
  assert.equal(claim.body.result, f.app.generic.SUCCESS);
  assert.equal(claim.body.givenItemId, offers[0].itemInfo.itemId);
  assert.ok(claim.data);
  assert.equal(equipped(claim.data).length, payloads(before.loadout.character.items).filter(row => row.inventoryId === 3).length);
  const returnRows = [...bag(claim.data), ...stash(claim.data)];
  const all = [...payloads(f.read().loadout.character.items), ...payloads(f.read().stash)];
  for (const row of [wornBardiche, wornBoots, droppedAxe, chest, gold]) {
    const stock = byAsset(offers.map(offer => offer.itemInfo), row.payload.itemId);
    const persisted = all.find(candidate => candidate.itemId === row.payload.itemId && candidate.lootState === row.payload.lootState);
    assert.ok(persisted && !capture.some(original => original.id === persisted.itemUniqueId));
    assert.notEqual(String(stock.itemUniqueId), persisted.itemUniqueId);
    const wire = returnRows.find(candidate => String(candidate.itemUniqueId) === persisted.itemUniqueId);
    assert.ok(wire);
    unchangedProperties(persisted, row.payload);
    unchangedProperties(wire, row.payload);
    unchangedProperties(stock, row.payload);
  }
  assert.equal(f.goldBalance({items: [...f.read().loadout.character.items, ...f.read().stash]}), 10000 + 24665 - charge(offers));
  assert.deepEqual(f.list(), []);
  const afterClaim = f.read();
  assert.equal(f.claim(offers).body.result, f.app.generic.SUCCESS);
  assert.deepEqual(f.read(), afterClaim);
  assert.deepEqual(f.list(), []);
});

test('clear keeps all parcels pending when bag and eligible storage are full and routes retries to distinct inventories', async t => {
  const f = fixture(t);
  f.fundCourier();
  const bagFill = f.fill(2);
  const firstPage = f.fill(4);
  const before = f.read();
  const round = await f.start('rglike');
  const chest = f.item(91, 'GoldCoinChest', 2, 0, {itemContentsCount: 1000});
  const gold = f.item(92, 'GoldCoins', 2, 3, {itemCount: 25});
  assert.equal(round.finish(15, [...round.prepared.items, chest, gold]).outcome, 'cleared');
  assert.deepEqual(f.read(), before);
  const offers = f.list();
  assert.equal(offers.length, 2);
  // One small item could fit, but the larger parcel cannot. A multi-item
  // checkout must preserve both until the user retries or selects one.
  const freedBagItem = bagFill.at(-1);
  f.remove(freedBagItem);
  const [loose, box] = ['GoldCoins', 'GoldCoinChest'].map(id => offers.find(row => asset(row.itemInfo, id)));
  const freeBag = f.read();
  const rejected = f.claim([loose, box]);
  assert.equal(rejected.body.result, f.app.generic.FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED);
  assert.equal(rejected.data, undefined);
  assert.deepEqual(f.read(), freeBag);
  assert.deepEqual(f.list(), offers);
  assert.equal(f.claim([box], {merchantSlotInfo: [{itemUniqueId: box.expressUniqueId, inventoryId: 5, slotId: 0}]}).body.result,
    f.app.generic.FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED);
  round.release();

  f.reopen();
  const goldClaim = f.claim([loose]);
  const goldWire = byAsset(bag(goldClaim.data), 'GoldCoins');
  assert.equal(goldClaim.body.result, f.app.generic.SUCCESS);
  assert.equal(goldWire.slotId, freedBagItem.payload.slotId);
  assert.equal(goldWire.itemCount, 25);
  assert.equal(byAsset(stash(goldClaim.data), 'GoldCoins'), undefined);
  for (const slot of [0, 1, 2, 12, 13, 14]) f.remove(firstPage.find(row => row.payload.slotId === slot));
  const chestClaim = f.claim([box]);
  assert.equal(chestClaim.body.result, f.app.generic.SUCCESS);
  assert.equal(byAsset(bag(chestClaim.data), 'GoldCoinChest'), undefined);
  const chestWire = stash(chestClaim.data).find(item => asset(item, 'GoldCoinChest') && item.itemContentsCount === 1000);
  assert.equal(chestWire.inventoryId, 4);
  assert.equal(chestWire.slotId, 0);
  assert.equal(chestWire.itemId, 'ItemData:Id_Item_GoldCoinChest');
  assert.equal(chestWire.itemCount, 1);
  assert.equal(chestWire.itemContentsCount, 1000);
  assert.deepEqual(f.send('C2S_STORAGE_INFO_REQ').body.storageItems.find(item => item.itemUniqueId === chestWire.itemUniqueId), chestWire);
  assert.equal(f.read().stash.find(row => row.id === String(chestWire.itemUniqueId)).payload.itemId, chest.payload.itemId);
  assert.equal(f.goldBalance({items: [...f.read().loadout.character.items, ...f.read().stash]}), 10000 + 1025 - charge(offers));
  assert.deepEqual(f.list(), []);
});

test('only an owned purchased page is used when both character and the primary stash are full', async t => {
  const f = fixture(t);
  f.fundCourier();
  f.fill(2);
  f.fill(4);
  f.store.db.prepare('INSERT INTO character_stash_pages VALUES(?,2)').run(f.characterId);
  f.fill(5);
  const [firstSlot] = f.read().stash.filter(row => row.payload.inventoryId === 5 && row.payload.slotId === 0);
  const round = await f.start('rglike');
  round.finish(1, [f.item(101, 'Bandage_1001', 2, 0, {itemCount: 2})]);
  const offers = f.list();
  assert.equal(offers.length, 1);
  assert.equal(f.claim(offers).body.result, f.app.generic.FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED);
  f.remove(firstSlot);
  const claim = f.claim(offers);
  assert.equal(claim.body.result, f.app.generic.SUCCESS);
  const page = claim.data.CharacterStorageInfos.find(row => row.inventoryId === 5);
  assert.ok(page.CharacterStorageItemList.some(row => row.slotId === 0 && row.itemCount === 2));
  assert.deepEqual(f.list(), []);
  round.release();
});

test('death and Escape abandonment discard contents before ordinary and Roguelike starts in the same process', async t => {
  const f = fixture(t);
  f.fundCourier();
  const prior = await f.start('rglike');
  assert.equal(prior.finish(1, [f.item(110, 'GoldCoins', 2, 0, {itemCount: 3})]).itemCount, 1);
  prior.release();
  const pending = f.list();
  const before = f.read();
  const dead = await f.start('rglike');
  const deadLoot = [f.item(111, 'GoldCoinChest', 2, 0, {itemContentsCount: 40})];
  assert.equal(dead.die().applied, true);
  assert.equal(dead.die().applied, false);
  assert.equal(dead.failure('dead').itemCount, 0);
  assert.throws(() => dead.finish(15, deadLoot), /cannot return items/);
  assert.deepEqual(f.read(), before);
  assert.deepEqual(f.list(), pending);
  dead.release();
  const abandoned = await f.start('rglike');
  const escapedLoot = [f.item(112, 'Bardiche_3001', 3, 10)];
  assert.equal(abandoned.abandon().applied, true);
  assert.equal(abandoned.abandon().applied, false);
  assert.equal(abandoned.failure('abandoned').itemCount, 0);
  assert.throws(() => abandoned.finish(5, escapedLoot), /cannot return items/);
  assert.deepEqual(f.read(), before);
  assert.deepEqual(f.list(), pending);
  abandoned.release();

  const ordinary = await f.start('ordinary');
  assert.equal(ordinary.prepared.roundMode, undefined);
  assert.deepEqual(ordinary.prepared.items, before.loadout.character.items);
  assert.equal(ordinary.finish(1, ordinary.prepared.items).itemCount, ordinary.prepared.items.length);
  ordinary.release();
  const fresh = await f.start('rglike');
  assert.equal(new Set([prior, dead, abandoned, fresh].flatMap(run => starterIds(run.prepared))).size, 16);
  assert.equal(fresh.finish(15, fresh.prepared.items).itemCount, 0);
  fresh.release();
  assert.deepEqual([prior, dead, abandoned, ordinary, fresh].map(round => round.sourceGeneration), [1, 2, 3, 4, 5]);
  assert.deepEqual(f.list(), pending);
  assert.equal(f.claim(pending).body.result, f.app.generic.SUCCESS);
  assert.deepEqual(f.list(), []);
});

test('a Barbarian with 65 legal ordinary carry records can start with one Roguelike weapon', async t => {
  const f = fixture(t);
  for (const row of f.read().loadout.character.items) f.remove(row);
  f.fill(2);
  const slots = [[1, 'BarbutaHelm'], [2, 'AdventurerTunic'], [3, 'LeatherGloves'], [4, 'ClothPants'],
    [5, 'RuggedBoots'], [8, 'Bandage'], [9, 'HealingPotion'], [10, 'BattleAxe'], [12, 'HorsemansAxe'],
    [13, 'Hatchet'], [14, 'FranciscaAxe'], [15, 'ProtectionPotion'], [16, 'Torch'], [17, 'Ale'],
    [22, 'AdventurerCloak']];
  const worn = slots.map(([slot, name], index) => f.item(9007200000009000n + BigInt(index), `${name}_1001`, 3, slot));
  const proposed = {...f.read().loadout.character, items: [...f.read().loadout.character.items, ...worn]};
  for (const row of worn) {
    f.placement(proposed, row, row.payload.inventoryId, row.payload.slotId);
    f.add(row);
  }
  assert.equal(f.read().loadout.character.items.length, 65);
  assert.equal(f.read().loadout.status, 'ready');
  assert.equal(equipped(f.send('C2S_LOBBY_CHARACTER_INFO_REQ').body.characterDataBase).length, 15);
  const round = await f.start('rglike');
  starterIds(round.prepared);
});

test('valid terminal records retain the same loot when its attribute-gated utility is worn', async t => {
  const f = fixture(t);
  const round = await f.start('rglike');
  const potion = f.item(131, 'InvisibilityPotion_1001', 3, 8);
  const coins = f.item(132, 'GoldCoins', 2, 0, {itemCount: 11});
  assert.equal(f.shape(potion.payload.itemId).numericRequirements.KnowledgeRequirement, 15);
  assert.throws(()=>f.placement({...f.read().loadout.character,items:[]},potion,3,8),
    /Native attribute requirement needs actual attribute verification/);
  const held = round.prepared.items.filter(item => item.payload.slotId !== potion.payload.slotId);
  assert.equal(round.finish(15, [...held, potion, coins]).itemCount, 2);
});

test('a malformed native gold payload cannot leave an unspendable ordinary wallet', async t => {
  const f = fixture(t);
  const round = await f.start('rglike');
  const chestOverCap = f.item(133, 'GoldCoinChest', 2, 0, {itemContentsCount: 25001});
  assert.throws(()=>round.finish(5, [...round.prepared.items, chestOverCap]),/gold|container|balance/i);
  assert.equal(round.state(), 'entered');
  assert.deepEqual(f.list(), []);
  const full = f.item(133, 'GoldCoinChest', 2, 0, {itemContentsCount: 25000});
  assert.equal(round.finish(5, [...round.prepared.items, full]).itemCount, 1);
});
