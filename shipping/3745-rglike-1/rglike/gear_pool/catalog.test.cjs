'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const catalog = require('./catalog.json');
const { drawGear, starter } = require('./catalog.cjs');
const inventory = require('../../../3745/runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');

const slots = { Head: 1, Chest: 2, Hands: 3, Legs: 4, Foot: 5, Primary: 10, Secondary: 11, Necklace: 19, Ring: 20, Back: 22 };
const player = { class_id: catalog.classId, items: [] };
function fixture(id, itemId, slotId = 0) {
  return { id, payload: { itemId, inventoryId: slotId ? 3 : 2, slotId } };
}

test('starter is one native gray weapon in the Barbarian primary slot', () => {
  assert.deepEqual(starter, {
    itemId: 'DesignDataItem:Id_Item_BattleAxe_1001',
    nativeItemId: 'ItemData:Id_Item_BattleAxe_1001',
    itemCount: 1,
    inventoryId: 3,
    slotId: 10,
  });
  assert.equal(catalog.items[starter.itemId].rarity, 'Poor');
  assert.equal(catalog.items[starter.itemId].hand, 'TwoHanded');
  assert(inventory.shape(starter.itemId).classRequirements.includes(catalog.classId));
});

test('all catalog IDs and aliases pass the baseline backpack and Barbarian equipment rule', () => {
  for (const item of Object.values(catalog.items)) {
    const expected = [item.width, item.height, item.maxCount];
    for (const itemId of [item.itemId, item.nativeItemId]) {
      const shape = inventory.shape(itemId);
      assert.deepEqual([shape.width, shape.height, shape.maxCount], expected, itemId);
      assert.equal(inventory.cells(0, shape).length, item.width * item.height, itemId);
      inventory.placement(player, fixture('gear', itemId), 2, 0);
      inventory.placement(player, fixture('gear', itemId), 3, slots[item.slot]);
    }
  }
  const shield = fixture('reward', 'DesignDataItem:Id_Item_RoundShield_2001');
  const withStarter = { ...player, items: [fixture('starter', starter.itemId, 10)] };
  assert.throws(() => inventory.placement(withStarter, shield, 3, 11), /conflicts with paired hand/);
  inventory.placement(withStarter, shield, 3, 13);
  const withSword = { ...player, items: [fixture('sword', 'DesignDataItem:Id_Item_VikingSword_2001', 10)] };
  inventory.placement(withSword, shield, 3, 11);
});

test('every rewarded stage offers the complete native equipment family and slot sets', () => {
  const families = new Set(Object.keys(catalog.rewardBuilds));
  const accessorySlots = new Set(['Back', 'Necklace', 'Ring']);
  const savedRewards = new Set(catalog.legacyRewardItems);
  const whiteCloaks = Object.values(catalog.items)
    .filter(item => item.slot === 'Back' && item.rarity === 'Common').map(item => item.itemId);
  assert.equal(whiteCloaks.length, 7);
  assert.deepEqual(savedRewards, new Set(whiteCloaks));
  for (const [index, stage] of Object.entries(catalog.stages)) {
    const rewardItems = stage.rewardItems.map(id => catalog.items[id]);
    if (index === '15') {
      assert.deepEqual(rewardItems, []);
      continue;
    }
    assert.equal(new Set(stage.rewardItems).size, stage.rewardItems.length, index);
    assert.deepEqual(new Set(rewardItems.map(item => item.family)), families, index);
    assert.deepEqual(new Set(rewardItems.map(item => item.slot)), new Set(Object.keys(slots)), index);
    for (const item of rewardItems) {
      assert(Object.hasOwn(catalog.builds, catalog.rewardBuilds[item.family]), item.itemId);
      assert(item.rarity !== 'Poor' && item.maxCount === 1, item.itemId);
      if (accessorySlots.has(item.slot)) assert.notEqual(item.rarity, 'Common', item.itemId);
      assert(!savedRewards.has(item.itemId), item.itemId);
    }
  }
  assert.deepEqual(new Set(catalog.stages[1].rewardItems.map(id => catalog.items[id].rarity)),
    new Set(['Common', 'Uncommon']));
});

test('seeded stages yield supported equipment across the three builds and no post-clear reward', () => {
  const validBuilds = new Set(['pressure', 'guard', 'tempo']);
  for (let stage = 1; stage < 15; stage++) {
    const firstBuilds = new Set();
    for (let seed = 0; seed < 128; seed++) {
      const query = { seed: 'test:' + seed, stage };
      const one = drawGear(query);
      const three = drawGear({ ...query, count: 3 });
      assert.equal(one.length, 1);
      assert.deepEqual(one, three.slice(0, 1));
      assert.deepEqual(drawGear(query), one);
      assert.deepEqual(new Set(three.map(card => card.buildId)), validBuilds);
      assert.equal(new Set(three.map(card => card.family)).size, three.length);
      firstBuilds.add(one[0].buildId);
      for (const card of three) {
        assert(catalog.stages[stage].builds[card.buildId].includes(card.id));
        assert(card.label && card.description && card.cardDetail);
        assert.equal(card.description, catalog.items[card.id].usageZh);
        assert(card.cardDetail.startsWith(card.rarityZh + ' · '));
        assert.equal(card.id, card.itemId);
        assert.notEqual(card.id, starter.itemId);
        assert.notEqual(card.slot, 'Secondary');
      }
    }
    const expectedBuilds = [1, 10].includes(stage) ? ['pressure'] :
      [2, 3, 11, 12].includes(stage) ? ['guard', 'tempo'] : validBuilds;
    assert.deepEqual(firstBuilds, new Set(expectedBuilds));
  }
  assert.deepEqual(drawGear({ seed: 0, stage: 15, count: 3 }), []);
  assert.deepEqual(drawGear({ seed: 0, stage: 1, count: 0 }), []);
  const exhausted = drawGear({ seed: 0, stage: 4, count: 1000 });
  const pool = Object.values(catalog.stages[4].builds).flat();
  assert.equal(exhausted.length, new Set(pool.map(id => catalog.items[id].family)).size);
  assert.equal(new Set(exhausted.map(card => card.family)).size, exhausted.length);
});

test('seeded decks guarantee a white opening upgrade and a stronger purple stage ten main weapon', () => {
  const nominal = Object.values(catalog.items);
  const examples = Object.fromEntries(nominal.filter(item => item.rarity === 'Common').map(item => [item.family, item.cardDetail]));
  assert.equal(examples.BattleAxe, '普通 · 双手斧　伤害 38–41　持握移速 −45');
  assert.equal(examples.VikingSword, '普通 · 单手剑　伤害 28–30　持握移速 −22');
  assert.equal(examples.LightfootBoots, '普通 · 鞋靴　护甲 +3　移速 +8');
  assert.equal(catalog.items['DesignDataItem:Id_Item_RingOfQuickness_3001'].cardDetail, '非凡 · 戒指　敏捷 +1');
  const openingFamilies = new Set(['BattleAxe', 'Bardiche', 'WarMaul']);
  const bossFamilies = new Set(['BattleAxe', 'DoubleAxe', 'Bardiche', 'WarMaul']);
  const sampledArmorSlots = new Set();
  for (let seed = 0; seed < 128; seed++) {
    const rewards = Array.from({ length: 14 }, (_, index) => drawGear({ seed, stage: index + 1 })[0]);
    assert(openingFamilies.has(rewards[0].family));
    assert.deepEqual([rewards[0].rarity, rewards[0].slot], ['Common', 'Primary']);
    assert(bossFamilies.has(rewards[9].family));
    assert.deepEqual([rewards[9].rarity, rewards[9].slot], ['Epic', 'Primary']);
    for (let index = 0; index < 12; index += 3) {
      const builds = new Set(rewards.slice(index, index + 3).map(item => item.buildId));
      assert.deepEqual(builds, new Set(['pressure', 'guard', 'tempo']));
    }
    assert.notEqual(rewards[12].buildId, rewards[13].buildId);
    for (const item of rewards) {
      if (['Head', 'Chest', 'Hands', 'Legs', 'Foot'].includes(item.slot)) sampledArmorSlots.add(item.slot);
    }
  }
  assert.deepEqual(sampledArmorSlots, new Set(['Head', 'Chest', 'Hands', 'Legs', 'Foot']));
});

test('draws reject malformed calls and can be edited by callers without affecting later draws', () => {
  assert.throws(() => drawGear({ seed: 1, stage: 0 }), RangeError);
  assert.throws(() => drawGear({ seed: 1, stage: 16 }), RangeError);
  assert.throws(() => drawGear({ seed: null, stage: 1 }), TypeError);
  assert.throws(() => drawGear({ seed: 'match', stage: 1, count: -1 }), RangeError);
  const query = { seed: 'match', stage: 4 };
  const expected = drawGear(query);
  const edited = drawGear(query);
  edited[0].classRequirements.length = 0;
  edited[0].weaponTags.push('caller data');
  assert.deepEqual(drawGear(query), expected);
});
