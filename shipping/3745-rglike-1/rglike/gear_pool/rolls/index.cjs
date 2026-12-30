'use strict';

const { createHash } = require('node:crypto');
const catalog = require('../catalog.json');
const { groups, primaryByItem, pools } = require('./native-rolls.json');
const propertyTypePrefix = 'DesignDataItemPropertyType:';

function seededRoll(seed, stage, card, itemId) {
  const context = JSON.stringify(['rglike-gear-roll-v1', seed, stage, card, itemId]);
  let draw = 0;
  return size => {
    if (size === 1) return 0;
    const limit = 2 ** 32 - (2 ** 32 % size);
    let value;
    do {
      value = createHash('sha256').update(context).update(':' + draw++).digest().readUInt32BE(0);
    } while (value >= limit);
    return value % size;
  };
}

function originalItem(item) {
  const itemId = item?.itemId;
  if (!Object.hasOwn(primaryByItem, itemId)) throw new RangeError('Unknown gear item ' + itemId);
  return catalog.items[itemId];
}

function propertyPool(path) {
  return pools[path.split('.').at(-1)];
}

function rollGear({ item, seed, stage, card } = {}) {
  if (typeof seed !== 'string' || !seed.length) throw new TypeError('Gear seed must be a nonempty string');
  if (!Number.isInteger(stage) || stage < 1 || stage > 14) throw new RangeError('Gear stage must be 1–14');
  if (!Number.isInteger(card) || card < 1 || card > 18) throw new RangeError('Gear card must be 1–18');
  const { itemId, secondaryPropertyPaths } = originalItem(item);
  const roll = seededRoll(seed, stage, card, itemId);
  const usedGroups = new Set();

  function materialize([type, min, max]) {
    usedGroups.add(groups[type]);
    return {
      propertyTypeId: propertyTypePrefix + type,
      propertyValue: min + roll(max - min + 1),
    };
  }

  // All innate rows are retained, including movement penalties and fixed values.
  const primaryPropertyArray = primaryByItem[itemId].map(materialize);
  const secondaryPropertyArray = secondaryPropertyPaths.map(path => {
    const pool = propertyPool(path);
    const available = pool.filter(([type]) => !usedGroups.has(groups[type]));
    const totalWeight = available.reduce((total, [, , , weight]) => total + weight, 0);
    if (!totalWeight) throw new Error('Exhausted native affix groups for ' + itemId);
    let ticket = roll(totalWeight);
    return materialize(available.find(([, , , weight]) => (ticket -= weight) < 0));
  });
  return { primaryPropertyArray, secondaryPropertyArray };
}

function validateGearRoll(item, { primaryPropertyArray, secondaryPropertyArray } = {}) {
  const { itemId, secondaryPropertyPaths } = originalItem(item);
  const primary = primaryByItem[itemId];
  if (!Array.isArray(primaryPropertyArray) || primaryPropertyArray.length !== primary.length) {
    throw new RangeError('Invalid native primary property count for ' + itemId);
  }
  if (!Array.isArray(secondaryPropertyArray) || secondaryPropertyArray.length !== secondaryPropertyPaths.length) {
    throw new RangeError('Invalid native secondary property count for ' + itemId);
  }
  const usedGroups = new Set();

  function validateRow(row, [type, min, max], slot) {
    if (!row || row.propertyTypeId !== propertyTypePrefix + type ||
        !Object.hasOwn(row, 'propertyTypeId') || !Object.hasOwn(row, 'propertyValue') ||
        Object.keys(row).length !== 2 || !Number.isSafeInteger(row.propertyValue) ||
        row.propertyValue < min || row.propertyValue > max) {
      throw new RangeError(`Invalid native property at ${slot} for ${itemId}`);
    }
    usedGroups.add(groups[type]);
  }

  for (const [index, row] of primaryPropertyArray.entries()) {
    validateRow(row, primary[index], 'primary ' + (index + 1));
  }
  for (const [index, row] of secondaryPropertyArray.entries()) {
    const slot = 'secondary ' + (index + 1);
    const nativeRow = propertyPool(secondaryPropertyPaths[index])
      .find(([type]) => row?.propertyTypeId === propertyTypePrefix + type);
    if (!nativeRow || usedGroups.has(groups[nativeRow[0]])) {
      throw new RangeError(`Invalid native property group at ${slot} for ${itemId}`);
    }
    validateRow(row, nativeRow, slot);
  }
}

module.exports = { rollGear, validateGearRoll };
