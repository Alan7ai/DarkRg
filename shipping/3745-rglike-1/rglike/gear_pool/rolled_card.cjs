'use strict';

const { items } = require('./catalog.json');
const { describeGear } = require('./affix_text.cjs');
const { validateGearRoll } = require('./rolls/index.cjs');

// The old fifth string was a hidden build hint. Keep the existing five-field
// offsets used by the game, with a versioned, lossless record of the actual
// properties in that slot. Their order and integer values are part of the
// deck digest. Replaying a saved deck never calls the random generator.
const prefix = 'R1:';
const effect = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_';

function compact({propertyTypeId, propertyValue}) {
  if (!propertyTypeId.startsWith(effect)) throw new Error('Unexpected equipment stat type');
  return [propertyTypeId.slice(effect.length), propertyValue];
}

function expand(row) {
  if (!Array.isArray(row) || row.length !== 2 || typeof row[0] !== 'string' ||
      !/^[A-Za-z0-9_]+$/.test(row[0]) || !Number.isSafeInteger(row[1])) {
    throw new Error('Invalid saved equipment stat');
  }
  return {propertyTypeId: effect + row[0], propertyValue: row[1]};
}

function makeRolledCard(item, properties) {
  const {caption, primaryLines, secondaryLines} = describeGear(item, properties);
  const sections = [caption, primaryLines.join('\n')];
  if (secondaryLines.length) sections.push(secondaryLines.join('\n'));
  const build = prefix + JSON.stringify([properties.primaryPropertyArray.map(compact),
    properties.secondaryPropertyArray.map(compact)]);
  return {kind:'gear', id:item.itemId, label:item.nameZh, detail:sections.join('　'), build};
}

function readRolledCard(card) {
  const item = items[card?.id];
  if (!item || !card.build?.startsWith(prefix)) throw new Error('Missing pre-rolled equipment stats');
  const rows = JSON.parse(card.build.slice(prefix.length));
  if (!Array.isArray(rows) || rows.length !== 2 || !rows.every(Array.isArray)) {
    throw new Error('Malformed equipment stats');
  }
  const properties = {primaryPropertyArray: rows[0].map(expand), secondaryPropertyArray: rows[1].map(expand)};
  validateGearRoll(item, properties);
  const expected = makeRolledCard(item, properties);
  if (card.kind !== expected.kind || card.label !== expected.label || card.build !== expected.build ||
      card.detail !== expected.detail) throw new Error('Equipment preview and offered item do not agree');
  return properties;
}

module.exports = { makeRolledCard, readRolledCard };
