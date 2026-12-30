'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const catalog = require('./catalog.json');
const { templates } = require('./consumables.cjs');
const { drawItemHand, isAllowedItem, itemLabel } = require('./offers.cjs');
const { readRolledCard } = require('./rolled_card.cjs');
const { rarities } = require('./plan.cjs');
const inventory = require('../../runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');
const nativeItems = require('../../research/evidence/3094-native-all-item-catalog.json');
// The compact fixture contains just the 35 relevant IDs, hashes and field names.
const nativeRequirements = require('./consumable-requirements.test.json');

const items = new Map(nativeItems.records.map(row => [row.id, row]));
const requirements = new Map(nativeRequirements.map(row => [row.id, row]));
const consumables = new Map(templates.map(item => [item.card.id, item]));

test('all consumable templates have native usage and no equip requirements', () => {
  assert.equal(consumables.size, templates.length);
  const singleItems = [];
  const stackableItems = [];
  for (const { card, family, tier, maxCount } of templates) {
    const row = items.get(card.id);
    const fields = row.decoded.Properties;
    const nativeName = card.id.split(':')[1];
    assert.equal(row.decoded.Name, nativeName);
    assert.equal(row.decoded.Type, 'DCItemDataAsset');
    assert.equal(fields['ItemType[5]'], 3, card.id);
    assert.equal(fields['SlotType[6]'].TagName, 'Type.Item.Slot.Utility', card.id);
    assert.equal(fields['RarityType[13]'].TagName, `Type.Item.Rarity.${rarities[tier].tag}`, card.id);
    assert.equal(fields['MaxCount[14]'], maxCount, card.id);
    assert.equal(fields['CanDrop[22]'], true, card.id);
    assert(fields['Name[3]'].Key.includes(nativeName.replace('Id_Item_', '')), card.id);
    assert(fields.V1Data.AssetPathName.endsWith(`/${nativeName}.${nativeName}`), card.id);
    assert(fields['ActorClass[31]'].ObjectPath, card.id);
    const abilities = fields['Abilities[38]'].map(ability => ability.AssetPathName.split('.').at(-1));
    const abilityFamily = family === 'CampfireKit' ? 'CampfireInstall' : family;
    assert(abilities.some(name => name.startsWith(`Id_ItemAbility_${abilityFamily}`)), card.id);
    if (family === 'SurgicalKit') {
      assert(abilities.includes(`Id_ItemAbility_SurgicalKitConsume_${tier}001`), card.id);
      assert(abilities.includes(`Id_ItemAbility_SurgicalKitConsumeToTarget_${tier}001`), card.id);
      assert(fields['ConsumeData[30]'].AssetPathName.includes(`Id_ItemConsume_SurgicalKit_${tier}001`), card.id);
    }

    const requirementId = /'([^']+)'/.exec(fields['Requirement[44]'].ObjectName)[1];
    const requirement = requirements.get(requirementId);
    assert.deepEqual(requirement.fields, ['V1Data'], card.id);
    for (const id of [card.id, `ItemData:${nativeName}`]) {
      const shape = inventory.shape(id);
      assert.deepEqual([shape.width, shape.height, shape.maxCount],
        [fields['InventoryWidth[33]'], fields['InventoryHeight[34]'], maxCount], id);
      assert.equal(shape.sourceSHA256, row.sha256, id);
      assert.equal(shape.qualificationSourceSHA256, requirement.sha256, id);
      const player = { class_id: catalog.classId, items: [] };
      const reward = { id: 'reserved', payload: { itemId: id, itemCount: 1, inventoryId: 2, slotId: 0 } };
      inventory.placement(player, reward, 2, 0);
      inventory.placement(player, reward, 3, 8);
      if (maxCount === 1) {
        // A previously carried copy occupies its own space, even with this same item ID.
        player.items.push({ id: 'carried', payload: { ...reward.payload, slotId: 4 } });
        inventory.placement(player, reward, 2, 0);
      }
    }
    assert.equal(isAllowedItem('consumable', card.id), true, card.id);
    assert.equal(itemLabel('consumable', card.id), card.label, card.id);
    assert.equal(isAllowedItem('gear', card.id), false, card.id);
    if (maxCount === 1) singleItems.push(family);
    else {
      assert.equal(maxCount, 3, card.id);
      stackableItems.push(family);
    }
  }
  assert.equal(singleItems.length, 15);
  assert.deepEqual(new Set(singleItems), new Set(['SurgicalKit', 'CampfireKit', 'ExplosiveBottle']));
  assert.equal(stackableItems.length, 20);
  assert.deepEqual(new Set(stackableItems), new Set(['Bandage', 'HealingPotion', 'ProtectionPotion', 'MagicProtectionPotion']));
});

test('each hand preserves 18 distinct real choices across every round', () => {
  const stageItems = Object.values(catalog.stages).map(stage => new Set(stage.rewardItems));
  for (let seed = 0; seed < 128; seed++) {
    for (let stage = 1; stage < 15; stage++) {
      const query = { seed, stage };
      const { rewards, rerolls } = drawItemHand(query);
      assert.deepEqual(drawItemHand(query), { rewards, rerolls });
      assert.equal(rewards.length, 3);
      assert.equal(rerolls.length, 15);
      const cards = [...rewards, ...rerolls];
      assert.equal(new Set(cards.map(card => card.id)).size, 18);
      assert.equal(new Set(cards.map(card => catalog.items[card.id].family)).size, 18);
      for (const card of cards) {
        assert.deepEqual(Object.keys(card), ['kind', 'id', 'label', 'detail', 'build']);
        assert(Object.values(card).every(value => typeof value === 'string'));
        assert.equal(card.kind, 'gear');
        assert(isAllowedItem(card.kind, card.id), card.id);
        assert(stageItems[stage - 1].has(card.id), `unexpected item for stage ${stage}: ${card.id}`);
        assert.equal(itemLabel(card.kind, card.id), card.label);
        const item = catalog.items[card.id];
        assert.equal(items.get(card.id).decoded.Properties['RarityType[13]'].TagName, 'Type.Item.Rarity.' + item.rarity);
        const roll = readRolledCard(card);
        const [caption, main, bonus] = card.detail.split('　');
        assert(caption.startsWith(item.rarityZh));
        assert.equal(main.split('\n').filter(Boolean).length, roll.primaryPropertyArray.length);
        assert.equal(bonus?.split('\n').length ?? 0, roll.secondaryPropertyArray.length);
        assert.equal(roll.secondaryPropertyArray.length, item.secondaryPropertyPaths.length);
        if (['Back','Necklace','Ring'].includes(item.slot)) assert.notEqual(item.rarity, 'Common');
      }
    }
  }
});

test('each position at every stage and refresh can draw every equipment family at the expected quality rate', () => {
  const equipmentSlots = new Set(['Primary', 'Secondary', 'Head', 'Chest', 'Hands', 'Legs', 'Foot', 'Back', 'Necklace', 'Ring']);
  const families = new Set(Object.keys(catalog.rewardBuilds));
  const bands = [[2, 3, 0.9], [2, 3, 0.9], [2, 3, 1 / 6], [3], [3], [3, 4, 1 / 3], [4], [4],
    [4, 5, 1 / 3], [5], [5], [5, 6, 1 / 3], [6, 7, 1 / 3], [7]];
  for (const [index, [low, high, lowShare]] of bands.entries()) {
    const stage = index + 1;
    const observed = Array.from({ length: 18 }, () => ({ slots: new Set(), families: new Set(), lower: 0 }));
    const sameSlot = Array(6).fill(false);
    let samples = 0;
    while (samples < 10000 && (samples < 2048 || observed.some(tally => tally.families.size < families.size))) {
      const { rewards, rerolls } = drawItemHand({ seed: `full-family-${samples++}`, stage });
      const items = [...rewards, ...rerolls].map(card => catalog.items[card.id]);
      for (const [position, { rarity, slot, family }] of items.entries()) {
        const tally = observed[position];
        tally.slots.add(slot);
        tally.families.add(family);
        if (rarity === rarities[low].tag) tally.lower++;
        else assert.equal(rarity, rarities[high]?.tag);
      }
      for (let round = 0; round < 6; round++) {
        const group = items.slice(round * 3, round * 3 + 3);
        sameSlot[round] ||= new Set(group.map(item => item.slot)).size < 3;
      }
    }
    for (const [position, tally] of observed.entries()) {
      const message = `stage ${stage}, round ${Math.floor(position / 3)}, slot ${1 + position % 3}`;
      assert.deepEqual(tally.slots, equipmentSlots, message);
      assert.deepEqual(tally.families, families, message);
      const actualLowShare = tally.lower / samples;
      if (high) assert(Math.abs(actualLowShare - lowShare) < 0.05, `${message}, low quality share ${actualLowShare}`);
    }
    assert(sameSlot.every(Boolean), `stage ${stage} must allow two cards of the same equipment slot`);
  }
});

test('last stage, invalid inputs and mutation cannot introduce rewards', () => {
  assert.deepEqual(drawItemHand({ seed: 'final', stage: 15 }), { rewards: [], rerolls: [] });
  assert.throws(() => drawItemHand({ seed: 0, stage: 0 }), RangeError);
  assert.throws(() => drawItemHand({ seed: 0, stage: 16 }), RangeError);
  assert.throws(() => drawItemHand({ seed: 0, stage: 5.5 }), RangeError);
  assert.throws(() => drawItemHand({ seed: {}, stage: 1 }), TypeError);
  assert.equal(isAllowedItem('gear', catalog.starter.itemId), false);
  assert.equal(isAllowedItem('gear', 'DesignDataItem:Id_Item_RoundShield_2001'), true);
  assert.equal(isAllowedItem('trait', 'DesignDataItem:Id_Item_SurgicalKit_2001'), false);
  assert.equal(isAllowedItem('consumable', 'DesignDataItem:Id_Item_Bandage_1001'), false);
  assert.equal(isAllowedItem('consumable', 'DesignDataItem:Id_Item_Bandage_7001'), false);
  assert.equal(isAllowedItem('consumable', 'DesignDataItem:Id_Item_InvisibilityPotion_2001'), false);
  assert.equal(itemLabel('gear', '__proto__'), null);

  const query = { seed: 'copy-check', stage: 1 };
  const first = drawItemHand(query);
  const edited = drawItemHand(query);
  edited.rewards[0].label = 'changed';
  edited.rerolls[1].detail = 'changed';
  assert.deepEqual(drawItemHand(query), first);
});

test('T2 and T3 follow the per-stage weights at every initial and replacement position', () => {
  const {createHash} = require('node:crypto');
  const tags = {B:'Rare', P:'Epic', O:'Legend', U:'Unique'};
  const schedules = {
    2: 'B B B BBPP P P P O O O OOUU U U U',
    3: 'P P P P PPO O O O O OUU U U U U',
  };
  for (const tier of [2, 3]) {
    const bands = schedules[tier].split(' ');
    const k = tier === 2 ? 4 : 3;
    const units = bands.flatMap(band => [...band.repeat(k / band.length)]);
    assert.equal(new Set(units).size, k);
    for (const tag of new Set(units)) assert.equal(units.filter(u => u === tag).length, 14);
    for (let stage = 1; stage <= 14; stage++) {
      const band = bands[stage - 1];
      for (let seed = 0; seed < 256; seed++) {
        const {rewards, rerolls} = drawItemHand({tier, stage, seed});
        const hand = [...rewards, ...rerolls].map(card => catalog.items[card.id]);
        assert.equal(rewards.length, 3);
        assert.equal(new Set(hand.map(item => item.family)).size, 18);
        hand.forEach((item, position) => {
          const roll = createHash('sha256').update(JSON.stringify(
            ['rglike-item-offers-v3', seed, stage, position])).digest().readUInt32BE(0);
          assert.equal(item.rarity, tags[band[roll % band.length]], [tier, stage, position].join('/'));
        });
      }
    }
    assert.deepEqual(drawItemHand({tier, stage: 15, seed: 0}), {rewards: [], rerolls: []});
  }
  for (const tier of [null, '3', 0, 4]) {
    assert.throws(() => drawItemHand({tier, seed: 0, stage: 1}), /Invalid RGL tier/);
  }
});
