'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const {cells, placement, shape} = require('../../runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');

const classes = ['Barbarian', 'Bard', 'Cleric', 'Druid', 'Fighter', 'Ranger', 'Rogue', 'Sorcerer', 'Warlock', 'Wizard'];
const classId = name => 'DesignDataPlayerCharacter:Id_PlayerCharacter_' + name;

function item(name, inventoryId = 2, slotId = 0, itemCount = 1, prefix = 'DesignDataItem') {
  const itemId = `${prefix}:Id_Item_${name}`;
  return {id: `${itemId}/${inventoryId}/${slotId}`, payload: {itemId, inventoryId, slotId, itemCount}};
}

function assertRejected(action, message) {
  assert.throws(action, {code: 'INVENTORY_MOVE_REJECTED', message});
}

test('all ten classes can equip unrestricted clothing and utilities from their backpack or stash', () => {
  const examples = [['AdventurerTunic_1001', 2], ['ClothPants_1001', 4], ['Torch_1001', 8], ['Bandage_1001', 14]];
  for (const name of classes) {
    for (const [itemName, destination] of examples) {
      for (const inventoryId of [2, 4, 13]) {
        const moving = item(itemName, inventoryId, 0, 1, inventoryId === 2 ? 'DesignDataItem' : 'ItemData');
        const character = {class_id: classId(name), items: [moving]};
        assert.deepEqual(shape(moving.payload.itemId).classRequirements, []);
        assert.doesNotThrow(() => placement(character, moving, 3, destination), `${name} / ${itemName} / ${inventoryId}`);
      }
    }
  }
});

test('explicit class qualification applies to equipment while storage accepts known items', () => {
  const bow = item('RecurveBow_1001', 4);
  const sword = item('ArmingSword_1001', 4);
  for (const name of classes) {
    const character = {class_id: classId(name), items: [bow, sword]};
    assert.doesNotThrow(() => placement(character, bow, 2, 0));
    assert.doesNotThrow(() => placement(character, bow, 13, 0));
    for (const [moving, permitted] of [[bow, ['Ranger']], [sword, ['Bard', 'Fighter', 'Ranger']]]) {
      const equip = () => placement(character, moving, 3, 10);
      if (permitted.includes(name)) assert.doesNotThrow(equip);
      else assertRejected(equip, 'Native class requirement not met');
    }
  }
});

test('unrestricted equipment still rejects unknown classes, missing shapes and attribute requirements', () => {
  const tunic = item('AdventurerTunic_1001');
  for (const id of [undefined, 'constructor', 'Wizard', classId('Unknown')]) {
    assertRejected(() => placement({class_id: id, items: [tunic]}, tunic, 3, 2), 'Native class requirement not met');
  }
  const character = {class_id: classId('Wizard'), items: [tunic]};
  const unknown = item('DefinitelyMissing_1001');
  const potion = item('InvisibilityPotion_1001');
  assertRejected(() => placement(character, unknown, 3, 2), 'Native item footprint unavailable');
  assertRejected(() => placement(character, unknown, 4, 0), 'Native item footprint unavailable');
  assertRejected(() => placement(character, potion, 3, 8), 'Native attribute requirement needs actual attribute verification');
  assertRejected(() => placement(character, tunic, 3, 4), 'Item is incompatible with equipment slot');
});

test('two-handed weapons conflict in either direction only within the same hand pair', () => {
  const bow = item('RecurveBow_1001', 3, 10);
  const sword = item('ShortSword_1001', 3, 11);
  const character = {class_id: classId('Ranger'), items: [bow, sword]};
  assertRejected(() => placement(character, bow, 3, 10), 'Two-handed equipment conflicts with paired hand');
  assertRejected(() => placement(character, sword, 3, 11), 'Two-handed equipment conflicts with paired hand');
  assert.doesNotThrow(() => placement(character, sword, 3, 13));
  assert.doesNotThrow(() => placement(character, bow, 3, 12));
  const duplicate = item('RecurveBow_1001');
  assertRejected(() => placement(character, duplicate, 3, 10), 'Equipment destination occupied');
});

test('starter arrow stacks fit the backpack and stay in storage slots', () => {
  const first = item('Arrow_2001', 2, 0, 30);
  const second = item('Arrow_2001', 2, 1, 30);
  const character = {class_id: classId('Ranger'), items: [first, second]};
  const arrow = shape(first.payload.itemId);
  assert.equal(arrow.maxCount, 30);
  assert.deepEqual(cells(0, arrow), [0, 10, 20]);
  assert.deepEqual(cells(1, arrow), [1, 11, 21]);
  assert.doesNotThrow(() => placement(character, first, 2, 0));
  assert.doesNotThrow(() => placement(character, second, 2, 1));
  assert.doesNotThrow(() => placement(character, second, 4, 0));
  assertRejected(() => placement(character, second, 2, 10), 'Item footprint overlaps another item');
  assertRejected(() => placement(character, second, 2, 40), 'Item footprint crosses backpack edge');
  assertRejected(() => placement(character, second, 3, 14), 'Item is incompatible with equipment slot');
});
