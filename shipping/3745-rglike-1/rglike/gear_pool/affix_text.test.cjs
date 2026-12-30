'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { describeGear } = require('./affix_text.cjs');
const { items } = require('./catalog.json');

const primaryAssets = require('../../../../research/evidence/craft-stones-3712/backend/native-primary-assets.json');
const affixMetadata = require('../../../../research/evidence/map-stash-jeweler-20261109/backend/native-affix-metadata.json');
const affixPools = require('../../../../backend/config/native-jeweler-affixes.v1.json').pools;

const assetType = 'DesignDataItemPropertyType:';
const property = (type, propertyValue) => ({
  propertyTypeId: `${assetType}Id_ItemPropertyType_Effect_${type}`,
  propertyValue,
});
const axe = items['DesignDataItem:Id_Item_BattleAxe_2001'];
const ring = items['DesignDataItem:Id_Item_RingOfQuickness_7001'];

test('uses the rolled weapon damage, signed penalty and Chinese quality and slot', () => {
  assert.deepEqual(describeGear(axe, {
    primaryPropertyArray: [property('PhysicalWeaponDamage', 40), property('MoveSpeed', -45)],
    secondaryPropertyArray: [],
  }), {
    caption: '普通 · 双手主武器',
    primaryLines: ['武器伤害 40', '持握移速 −45'],
    secondaryLines: [],
  });
});

test('keeps all secondary lines in order and distinguishes flat points from modifiers', () => {
  const primaryPropertyArray = [property('Agility', 5)];
  const secondaryPropertyArray = [
    property('Luck', 26), property('MemoryCapacityBonus', 125), property('ActionSpeed', 10),
    property('ProjectileReductionMod', 39), property('MoveSpeedBonus', 0),
  ];
  Object.freeze(primaryPropertyArray);
  Object.freeze(secondaryPropertyArray);
  assert.deepEqual(describeGear(ring, { primaryPropertyArray, secondaryPropertyArray }), {
    caption: '独特 · 戒指',
    primaryLines: ['敏捷 +5'],
    secondaryLines: ['幸运 +26', '法术记忆容量 +12.5%', '动作速度 +1%', '投射物伤害减免 +3.9%', '移速加成 0%'],
  });
});

test('rejects invalid and unlabeled property rows so a reward never silently drops one', () => {
  const describe = row => describeGear(ring, { primaryPropertyArray: [], secondaryPropertyArray: [row] });
  assert.throws(() => describe(property('Strength', '3')), /Invalid reward property/);
  assert.throws(() => describe(property('Unknown', 3)), /Missing reward property label/);
});

test('covers every native primary and secondary reward property with the native unit', () => {
  const nativeRatios = new Map(affixMetadata
    .filter(row => row.decoded.Type === 'DCItemPropertyTypeDataAsset')
    .map(({ decoded }) => [assetType + decoded.Name, decoded.Properties['ValueRatio[7]'] ?? 1]));
  const primaryRows = new Map(primaryAssets.records.map(row => [row.id, row.decoded.Properties.ItemPropertyItemArray]));

  function checkLine(line, propertyTypeId, raw) {
    const ratio = nativeRatios.get(propertyTypeId);
    assert([1, 0.001].includes(ratio), propertyTypeId);
    const isPercent = ratio === 0.001 && !propertyTypeId.endsWith('_Luck');
    assert.equal(line.endsWith('%'), isPercent, propertyTypeId);
    const value = line.split(' ').at(-1).replace('−', '-').replace('%', '');
    assert.equal(Number(value), isPercent ? raw / 10 : raw, propertyTypeId);
  }

  for (const item of Object.values(items)) {
    const rows = primaryRows.get(item.primaryPropertyPath.split('.').at(-1));
    for (const bound of ['MinValue[1]', 'MaxValue[2]']) {
      const properties = rows.map(row => ({
        propertyTypeId: assetType + row.PropertyTypeId.AssetPathName.split('.').at(-1),
        propertyValue: row[bound],
      }));
      const { primaryLines } = describeGear(item, { primaryPropertyArray: properties, secondaryPropertyArray: [] });
      assert.equal(primaryLines.length, rows.length, item.itemId);
      properties.forEach((row, index) => checkLine(primaryLines[index], row.propertyTypeId, row.propertyValue));
    }
  }

  for (const pool of Object.values(affixPools)) {
    const properties = Object.entries(pool).flatMap(([propertyTypeId, { min, max }]) => [
      { propertyTypeId, propertyValue: min }, { propertyTypeId, propertyValue: max },
    ]);
    const { secondaryLines } = describeGear(ring, { primaryPropertyArray: [], secondaryPropertyArray: properties });
    assert.equal(secondaryLines.length, properties.length);
    properties.forEach((row, index) => checkLine(secondaryLines[index], row.propertyTypeId, row.propertyValue));
  }
});
