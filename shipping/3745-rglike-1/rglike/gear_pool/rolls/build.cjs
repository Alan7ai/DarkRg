'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const catalog = require('../catalog.json');

const root = path.resolve(__dirname, '../../../../..');
const primarySource = catalog.provenance.primary.path;
const secondarySource = 'backend/config/native-jeweler-affixes.v1.json';
const evidence = 'research/evidence/map-stash-jeweler-20261109/backend';
const metadataSource = evidence + '/native-affix-metadata.json';
const counts = { Poor: 0, Common: 0, Uncommon: 1, Rare: 2, Epic: 3, Legend: 4, Unique: 5 };
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const assetName = resource => resource.split('.').at(-1);
const typePrefix = 'DesignDataItemPropertyType:';
const provenance = {};

function read(source, expectedHash) {
  const bytes = fs.readFileSync(path.join(root, source));
  const hash = sha(bytes);
  if (expectedHash) assert.equal(hash, expectedHash, source);
  provenance[source] = hash;
  return bytes.toString('utf8');
}

const primary = JSON.parse(read(primarySource, catalog.provenance.primary.sha256));
const secondary = JSON.parse(read(secondarySource));
assert.equal(secondary.evidence.nativeItemsSHA256, catalog.provenance.items.sha256);
const metadata = JSON.parse(read(metadataSource, secondary.evidence.nativeMetadataSHA256));
const propertyTypes = new Map(metadata
  .filter(({ decoded }) => decoded.Type === 'DCItemPropertyTypeDataAsset')
  .map(({ decoded }) => [decoded.Name, decoded.Properties.PropertyTypeGroupId]));
const primaryAssets = new Map(primary.records.map(({ id, decoded }) => [id, decoded]));

const groups = {};
const primaryByItem = {};
const pools = {};

function typeGroup(type) {
  const group = propertyTypes.get(type);
  assert(Number.isSafeInteger(group), type);
  assert.equal(secondary.properties[typePrefix + type].group, group, type);
  groups[type] = group;
}

function unpackRow(row) {
  const type = assetName(row.PropertyTypeId.AssetPathName);
  const min = row['MinValue[1]'];
  const max = row['MaxValue[2]'];
  assert([min, max].every(Number.isSafeInteger) && min <= max, type);
  typeGroup(type);
  return [type, min, max];
}

function projectPool(name) {
  const source = evidence + '/' + name + '.log';
  const hash = secondary.evidence.poolHashes[name];
  assert(hash, name);
  const log = read(source, hash);
  const offset = log.indexOf('EXPORT DCItemPropertyDataAsset');
  assert(offset >= 0, name);
  const decoded = JSON.parse(log.slice(log.indexOf('{', offset)));
  assert.equal(decoded.Name, name);
  return decoded.Properties.ItemPropertyItemArray.flatMap(row => {
    const [type, min, max] = unpackRow(row);
    const rate = row['PropertyRate[5]'];
    assert(Number.isSafeInteger(rate) && rate >= 0, name);
    const original = secondary.pools[name][typePrefix + type];
    assert.deepEqual([min, max, rate], [original.min, original.max, original.rate], name);
    return rate ? [[type, min, max, rate]] : [];
  });
}

for (const item of Object.values(catalog.items)) {
  const { itemId, rarity, primaryPropertyPath, secondaryPropertyPaths } = item;
  const original = primaryAssets.get(assetName(primaryPropertyPath));
  assert.equal(original.Type, 'DCItemPropertyDataAsset', itemId);
  assert.equal(original.Package + '.' + original.Name, primaryPropertyPath, itemId);
  const rows = original.Properties.ItemPropertyItemArray;
  assert(rows.length && rows.every(row => row['PropertyRate[5]'] === 0), itemId);
  primaryByItem[itemId] = rows.map(unpackRow);
  assert.equal(secondaryPropertyPaths.length, counts[rarity], itemId);
  const slots = secondaryPropertyPaths.map(assetName);
  const nativeItem = secondary.items[itemId];
  if (slots.length) assert.equal(nativeItem?.rarity, 'Type.Item.Rarity.' + rarity, itemId);
  assert.deepEqual(slots, nativeItem?.slots ?? [], itemId);
  for (const name of slots) pools[name] ??= projectPool(name);
}

// One compact line per item or pool, so the portable data remains reviewable.
function section(records) {
  const lines = Object.entries(records).map(([key, value]) =>
    '    ' + JSON.stringify(key) + ': ' + JSON.stringify(value));
  return '{\n' + lines.join(',\n') + '\n  }';
}

const data = { provenance, groups, primaryByItem, pools };
const output = '{\n' + Object.entries(data)
  .map(([key, records]) => '  ' + JSON.stringify(key) + ': ' + section(records))
  .join(',\n') + '\n}\n';
const target = path.join(__dirname, 'native-rolls.json');
if (process.argv.includes('--write')) fs.writeFileSync(target, output);
else assert.equal(fs.readFileSync(target, 'utf8'), output, 'Run rolls/build.cjs --write to regenerate data');
console.log(`Validated native attributes for ${Object.keys(primaryByItem).length} items and ${Object.keys(pools).length} secondary pools`);
