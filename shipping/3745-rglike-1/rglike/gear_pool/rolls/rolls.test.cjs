'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const catalog = require('../catalog.json');
const { groups, primaryByItem, pools } = require('./native-rolls.json');
const { rollGear, validateGearRoll } = require('./index.cjs');

const itemPropertyPrefix = 'DesignDataItemPropertyType:';
const rarityCounts = { Poor: 0, Common: 0, Uncommon: 1, Rare: 2, Epic: 3, Legend: 4, Unique: 5 };

function checkNativeRow(row, [type, min, max]) {
  assert.deepEqual(Object.keys(row).sort(), ['propertyTypeId', 'propertyValue']);
  assert.equal(row.propertyTypeId, itemPropertyPrefix + type);
  assert(Number.isSafeInteger(row.propertyValue));
  assert(row.propertyValue >= min && row.propertyValue <= max, row.propertyTypeId);
}

test('all reward templates retain their innate rows and unique allowed groups at every stage', () => {
  const all = Object.values(catalog.items);
  assert.deepEqual(new Set(Object.keys(primaryByItem)), new Set(all.map(item => item.itemId)));
  all.forEach((item, index) => {
    const primary = primaryByItem[item.itemId];
    const originalPools = item.secondaryPropertyPaths.map(path => pools[path.split('.').at(-1)]);
    for (let stage = 1; stage <= 14; stage++) {
      const card = (index + stage) % 18 + 1;
      const rolled = rollGear({ item, seed: '装备回归', stage, card });
      assert.doesNotThrow(() => validateGearRoll(item, rolled));
      const { primaryPropertyArray, secondaryPropertyArray } = rolled;
      assert.equal(primaryPropertyArray.length, primary.length, item.itemId);
      primaryPropertyArray.forEach((row, slot) => checkNativeRow(row, primary[slot]));
      assert.equal(secondaryPropertyArray.length, rarityCounts[item.rarity], item.itemId);
      const usedGroups = new Set(primary.map(([type]) => groups[type]));
      secondaryPropertyArray.forEach((row, slot) => {
        const type = row.propertyTypeId.slice(itemPropertyPrefix.length);
        const nativeRow = originalPools[slot].find(([nativeType]) => nativeType === type);
        assert(nativeRow && nativeRow[3] > 0, row.propertyTypeId);
        assert(!usedGroups.has(groups[type]), row.propertyTypeId);
        usedGroups.add(groups[type]);
        checkNativeRow(row, nativeRow);
      });
    }
  });
});

test('rolls replay by address and can reach both endpoints without dropping item penalties', () => {
  const item = catalog.items['DesignDataItem:Id_Item_BattleAxe_7001'];
  const args = { item, seed: 'r5-audit', stage: 14, card: 1 };
  assert.deepEqual(rollGear(args), rollGear(args));
  for (const changed of [{ seed: 'new-run' }, { stage: 13 }, { card: 2 }]) {
    assert.notDeepEqual(rollGear({ ...args, ...changed }), rollGear(args));
  }

  const variants = Array.from({ length: 72 }, (_, draw) =>
    rollGear({ ...args, seed: 'endpoint-' + draw, card: draw % 18 + 1 }));
  const [damage, movement] = primaryByItem[item.itemId];
  const values = variants.map(({ primaryPropertyArray }) => primaryPropertyArray[0].propertyValue);
  assert.equal(Math.min(...values), damage[1]);
  assert.equal(Math.max(...values), damage[2]);
  assert(movement[1] < 0 && movement[1] === movement[2]);
  assert(variants.every(({ primaryPropertyArray }) => primaryPropertyArray[1].propertyValue === movement[1]));

  const rolled = rollGear(args);
  const replay = rollGear(args);
  rolled.primaryPropertyArray[0].propertyValue = 0;
  rolled.secondaryPropertyArray.length = 0;
  assert.deepEqual(rollGear(args), replay);
});

test('unknown templates and invalid draw addresses fail immediately', () => {
  const item = catalog.items[catalog.starter.itemId];
  const args = { item, seed: 'run', stage: 1, card: 1 };
  assert.throws(() => rollGear({ ...args, item: { itemId: '__proto__' } }), /Unknown gear item/);
  assert.throws(() => rollGear({ ...args, seed: '' }), TypeError);
  assert.throws(() => rollGear({ ...args, stage: 15 }), RangeError);
  assert.throws(() => rollGear({ ...args, card: 19 }), RangeError);
});

test('stored rolls reject incorrect counts, types, order, values and overlapping groups', () => {
  const item = catalog.items['DesignDataItem:Id_Item_BattleAxe_7001'];
  const rolled = rollGear({ item, seed: 'validate', stage: 14, card: 1 });
  const { primaryPropertyArray: primary, secondaryPropertyArray: secondary } = rolled;
  const [damage, movement] = primary;
  const [first, second] = secondary;
  assert.throws(() => validateGearRoll(item, { ...rolled, primaryPropertyArray: [] }), /primary property count/);
  assert.throws(() => validateGearRoll(item, { ...rolled, secondaryPropertyArray: [] }), /secondary property count/);
  assert.throws(() => validateGearRoll(item, { ...rolled, primaryPropertyArray: [movement, damage] }), /primary 1/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, primaryPropertyArray: [{ ...damage, propertyValue: 1_000 }, movement],
  }), /primary 1/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, primaryPropertyArray: [{ ...damage, propertyValue: damage.propertyValue + 0.5 }, movement],
  }), /primary 1/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, secondaryPropertyArray: [{ ...first, propertyTypeId: 'unknown' }, ...secondary.slice(1)],
  }), /secondary 1/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, secondaryPropertyArray: [first, first, ...secondary.slice(2)],
  }), /secondary 2/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, secondaryPropertyArray: [first, { ...second, propertyValue: 1_000 }, ...secondary.slice(2)],
  }), /secondary 2/);
  assert.throws(() => validateGearRoll(item, {
    ...rolled, secondaryPropertyArray: Array(secondary.length),
  }), /secondary 1/);
});
