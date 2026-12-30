'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {
  families, builds, additionalBuildFamilies, bands, reservedFamilies, openingWeapons, rarities, slotLabels,
} = require('./plan.cjs');

const root = path.resolve(__dirname, '../../../..');
const baselineConfig = 'candidates/3745/runtime/lower-floor-3744/backend/config';
const classId = 'DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian';
const sources = {
  items: 'research/evidence/3094-native-all-item-catalog.json',
  requirements: 'research/evidence/3097-native-all-item-requirements.json',
  shapes: baselineConfig + '/native-inventory-shapes.v5.json',
  starters: baselineConfig + '/new-character-defaults.v2.json',
  primary: 'research/evidence/craft-stones-3712/backend/native-primary-assets.json',
  loot: 'research/evidence/loot-quality-audit-20261107/loot-assets.json',
};
const provenance = {};
function readSource(name) {
  const source = sources[name];
  const bytes = fs.readFileSync(path.join(root, source));
  provenance[name] = { path: source, sha256: createHash('sha256').update(bytes).digest('hex') };
  return JSON.parse(bytes);
}

function collectRecords(name) {
  const source = readSource(name);
  assert.equal(source.failedCount, 0);
  assert.equal(source.indexedCount, source.records.length);
  assert.equal(source.decodedCount, source.records.length);
  const records = new Map(source.records.map(row => [row.id, row]));
  assert.equal(records.size, source.records.length);
  return records;
}

const itemRecords = collectRecords('items');
const requirementRecords = collectRecords('requirements');
const shapeCatalog = readSource('shapes');
const nativeStarters = readSource('starters');
const primaryRecords = collectRecords('primary');
const lootPaths = new Set(readSource('loot').flatMap(({ data }) =>
  data?.Type === 'DCLootDropDataAsset' ?
    data.Properties.LootDropItemArray.filter(row => row['ItemCount[1]'] > 0).map(row => row.ItemId.AssetPathName) : []));
assert.equal(provenance.items.sha256, shapeCatalog.sourceSHA256);
assert.equal(provenance.requirements.sha256, shapeCatalog.requirementSourceSHA256);

function designId(family, tier) {
  return `DesignDataItem:Id_Item_${family}_${tier}001`;
}

const primaryLabels = {
  PhysicalWeaponDamage: '伤害',
  ArmorRating: '护甲',
  MoveSpeed: '移速',
  Strength: '力量',
  Agility: '敏捷',
  Vigor: '体魄',
  Will: '意志',
  Dexterity: '手巧',
  Knowledge: '知识',
  Resourcefulness: '机敏',
  MaxHealthAdd: '生命',
  PhysicalDamageTrue: '真实物伤',
  MagicalDamageTrue: '真实魔伤',
  MagicRegistance: '魔抗',
  ArmorRatingAdd: '护甲',
};
const weaponLabels = { Axe: '斧', Sword: '剑', Mace: '锤' };
const weaponFamilyLabels = { Club: '棍', Glaive: '长柄', Quarterstaff: '棍' };
const weaponDamage = new Map();

function readPrimaryRows(resource, itemId) {
  const record = primaryRecords.get(resource.split('.').at(-1));
  assert(record, 'Missing primary property resource ' + itemId);
  assert.equal(record.decoded.Package + '.' + record.decoded.Name, resource, itemId);
  assert.equal(record.decoded.Type, 'DCItemPropertyDataAsset', itemId);
  const rows = record.decoded.Properties.ItemPropertyItemArray;
  assert(rows.length > 0, itemId);
  return new Map(rows.map(row => {
    const property = row.PropertyTypeId.AssetPathName.split('.').at(-1).replace('Id_ItemPropertyType_Effect_', '');
    const min = row['MinValue[1]'];
    const max = row['MaxValue[2]'];
    assert(Number.isSafeInteger(min) && Number.isSafeInteger(max) && min <= max, itemId);
    return [property, { min, max }];
  }));
}

function shortAttribute(property, range, label = primaryLabels[property]) {
  assert(label, 'Untranslated card attribute ' + property);
  const sign = value => value < 0 ? '−' + Math.abs(value) : '+' + value;
  if (property === 'PhysicalWeaponDamage') {
    return label + ' ' + (range.min === range.max ? range.min : range.min + '–' + range.max);
  }
  return label + ' ' + (range.min === range.max ? sign(range.min) : sign(range.min) + '…' + sign(range.max));
}

function makeCardDetail({ family, itemId, rarity, slot, slotLabel, handLabel, weaponTags, stats }) {
  const attributes = [];
  let usage = slotLabel;
  if (stats.has('PhysicalWeaponDamage')) {
    const weapon = weaponFamilyLabels[family] ??
      weaponTags.map(tag => weaponLabels[tag.split('.').at(-1)]).find(Boolean);
    assert(weapon, 'Untranslated weapon category ' + itemId);
    usage = slot === 'Secondary' ? slotLabel + weapon : handLabel + weapon;
    const damage = stats.get('PhysicalWeaponDamage');
    weaponDamage.set(itemId, damage);
    attributes.push(shortAttribute('PhysicalWeaponDamage', damage));
  } else if (stats.has('ArmorRating')) {
    attributes.push(shortAttribute('ArmorRating', stats.get('ArmorRating')));
    if (slot === 'Back') {
      const bonus = [...stats].find(([property]) => property !== 'ArmorRating' && Object.hasOwn(primaryLabels, property));
      if (bonus) attributes.push(shortAttribute(...bonus));
    }
  } else {
    const main = [...stats].find(([property]) => Object.hasOwn(primaryLabels, property));
    assert(main, 'Missing supported card attribute ' + itemId);
    attributes.push(shortAttribute(...main));
  }
  if (stats.has('MoveSpeed')) {
    const speedLabel = ['Primary', 'Secondary'].includes(slot) && family !== 'RoundShield' ? '持握移速' : '移速';
    attributes.push(shortAttribute('MoveSpeed', stats.get('MoveSpeed'), speedLabel));
  }
  return `${rarity} · ${usage}　${attributes.join('　')}`;
}

function materialize(family, tier) {
  const itemId = designId(family, tier);
  const nativeName = itemId.split(':')[1];
  const row = itemRecords.get(itemId);
  const shape = shapeCatalog.items[itemId];
  assert(row && shape, 'Missing original equipment template ' + itemId);
  assert.equal(row.path, shape.source, itemId);
  assert.equal(row.sha256, shape.sourceSHA256, itemId);
  assert.equal(row.decoded.Name, nativeName, itemId);
  assert.equal(row.decoded.Type, 'DCItemDataAsset', itemId);
  const softObjectPath = row.decoded.Package + '.' + nativeName;
  assert(lootPaths.has(softObjectPath), 'Not in an original loot table ' + itemId);
  const fields = row.decoded.Properties;
  const rarity = rarities[tier];
  const slot = shape.slotType?.split('.').at(-1);
  const hand = shape.handType?.split('.').at(-1) ?? null;
  const slotLabel = slotLabels[slot];
  const handLabel = hand === 'TwoHanded' ? '双手' : hand === 'OneHanded' ? '单手' : '';
  const useNote = slot === 'Secondary' ? ' · 与双手武器分开装备' : '';
  const requirementId = /'([^']+)'/.exec(fields['Requirement[44]']?.ObjectName)?.[1];
  const requirement = requirementRecords.get(requirementId);

  assert.equal(fields['RarityType[13]'].TagName, 'Type.Item.Rarity.' + rarity.tag, itemId);
  assert.equal(fields['CanDrop[22]'], true, itemId);
  assert.equal(fields['SlotType[6]']?.TagName, shape.slotType, itemId);
  assert.equal(fields['HandType[7]']?.TagName ?? null, shape.handType ?? null, itemId);
  assert(slotLabel, 'Unsupported equipment slot ' + itemId);
  assert.equal(Boolean(handLabel), ['Primary', 'Secondary'].includes(slot), itemId);
  assert([1, 2, 4].includes(fields['ItemType[5]']), itemId);
  assert.deepEqual([fields['InventoryWidth[33]'], fields['InventoryHeight[34]'], fields['MaxCount[14]']],
    [shape.width, shape.height, 1], itemId);
  assert(shape.width > 0 && shape.height > 0 && shape.maxCount === 1 && !shape.unequipLocked, itemId);
  assert(requirement, 'Missing native equip qualification ' + itemId);
  assert.equal(requirement.path, shape.qualificationSource, itemId);
  assert.equal(requirement.sha256, shape.qualificationSourceSHA256, itemId);
  const originalClasses = (requirement.decoded.Properties.ClassRequirements ?? []).map(condition =>
    condition.PrimaryAssetType.Name + ':' + condition['PrimaryAssetName[1]']);
  assert.deepEqual(originalClasses, shape.classRequirements, itemId);
  assert(originalClasses.length === 0 || originalClasses.includes(classId), itemId);
  assert(shape.allowedClasses.length === 0 || shape.allowedClasses.includes(classId), itemId);
  assert.deepEqual(shape.numericRequirements, {}, itemId);
  assert.deepEqual(shape.perkRequirements, [], itemId);
  assert.equal(shape.pairWeaponRequirements, null, itemId);
  assert(Object.keys(requirement.decoded.Properties).every(field =>
    ['ClassRequirements', 'V1Data'].includes(field)), itemId);
  assert(fields.V1Data?.AssetPathName.endsWith('/' + nativeName + '.' + nativeName), itemId);
  const primaryPropertyPath = fields['PrimaryProperty[42]']?.AssetPathName;
  assert(primaryPropertyPath, itemId);
  assert(fields['Name[3]']?.Key, itemId);
  const weaponTags = (fields['WeaponTypes[8]'] ?? []).map(value => value.TagName);
  const stats = readPrimaryRows(primaryPropertyPath, itemId);

  return {
    itemId, nativeName, nativeItemId: 'ItemData:' + nativeName,
    softObjectPath,
    legacySoftObjectPath: fields.V1Data.AssetPathName,
    nameNamespace: fields['Name[3]'].Namespace,
    nameKey: fields['Name[3]'].Key,
    family, nameZh: families[family], rarity: rarity.tag, rarityZh: rarity.label, rarityColorZh: rarity.color,
    usageZh: `${rarity.label} · ${handLabel}${slotLabel}${useNote}`,
    cardDetail: makeCardDetail({ family, itemId, rarity: rarity.label, slot, slotLabel, handLabel, weaponTags, stats }),
    slot, hand, width: shape.width, height: shape.height, maxCount: shape.maxCount,
    classRequirements: originalClasses,
    weaponTags,
    armorTag: fields['ArmorType[9]']?.TagName ?? null,
    gearScore: fields['GearScore[49]'],
    primaryPropertyPath,
    secondaryPropertyPaths: (fields['SecondaryProperties[43]'] ?? []).map(value => value.AssetPathName),
    sourceSHA256: row.sha256, requirementSHA256: requirement.sha256,
  };
}

const items = {};
function register(family, tier) {
  const id = designId(family, tier);
  items[id] ??= materialize(family, tier);
  return id;
}

const starterId = register('BattleAxe', 1);
const nativeWeapon = nativeStarters.supported[classId].items.find(item => item.itemId === starterId);
assert(nativeWeapon, 'Starter must be the original Barbarian battle axe');
assert.deepEqual([nativeWeapon.inventoryId, nativeWeapon.slotId, nativeWeapon.itemCount], [3, 10, 1]);
const starter = {
  itemId: starterId,
  nativeItemId: items[starterId].nativeItemId,
  inventoryId: nativeWeapon.inventoryId,
  slotId: nativeWeapon.slotId,
  itemCount: nativeWeapon.itemCount,
};

const stages = {};
for (let stage = 1; stage <= 15; stage++) {
  const band = bands.find(candidate => stage <= candidate.through);
  const stageBuilds = {};
  if (band) {
    for (const [build, plan] of Object.entries(builds)) {
      const ids = band.tiers.flatMap(tier => {
        const list = [...plan.weapons, ...plan.armor];
        if (tier >= 3) list.push(...plan.accessories);
        return list.map(family => register(family, tier))
          .filter(id => !reservedFamilies.includes(items[id].family));
      });
      assert.equal(ids.length, new Set(ids).size, build);
      assert(ids.some(id => items[id].slot === 'Primary'), build);
      assert(ids.some(id => items[id].hand === null), build);
      stageBuilds[build] = ids;
    }
  }
  const firstOffer = {};
  if (stage === 1 || stage === 10) {
    const earlierWeapons = stage === 1 ? [starterId] : stages[1].firstOffer.pressure;
    const earlierDamageMax = Math.max(...earlierWeapons.map(id => weaponDamage.get(id).max));
    for (const [build, ids] of Object.entries(stageBuilds)) {
      firstOffer[build] = ids.filter(id => {
        const item = items[id];
        if (item.slot !== 'Primary' || weaponDamage.get(id).min <= earlierDamageMax) return false;
        if (stage === 1) {
          return item.rarity === 'Common' && openingWeapons.includes(item.family);
        }
        return item.rarity === 'Epic';
      });
    }
  }
  stages[stage] = {
    boss: stage % 5 === 0, tiers: band?.tiers ?? [], builds: stageBuilds,
    ...(Object.keys(firstOffer).length && { firstOffer }),
  };
}
assert.deepEqual(stages[1].firstOffer.pressure, openingWeapons.map(family => designId(family, 2)));
assert.equal(stages[10].firstOffer.pressure.length, 4);
for (const stage of [1, 10]) {
  assert.deepEqual(Object.keys(stages[stage].firstOffer).filter(build => stages[stage].firstOffer[build].length), ['pressure']);
}

const rewardBuilds = Object.fromEntries(Object.entries(builds).flatMap(([build, plan]) =>
  [...plan.weapons, ...plan.armor, ...plan.accessories, ...additionalBuildFamilies[build]]
    .map(family => [family, build])));
assert.deepEqual(new Set(Object.keys(rewardBuilds)), new Set(Object.keys(families)));

// Standard equipment has a unique-grade template. Its family can be drawn at
// every stage by following the native ladder, including greens for accessories.
// The full item and requirement export catches missing families and prevents
// adding crafted-only variants or special items with no native loot row.
const standardFamilies = new Set();
for (const [id, row] of itemRecords) {
  const named = /^DesignDataItem:Id_Item_(.+)_7001$/.exec(id);
  const shape = shapeCatalog.items[id];
  const fields = row.decoded.Properties;
  if (!named || !shape || !Object.hasOwn(slotLabels, shape.slotType?.split('.').at(-1))) continue;
  if (![1, 2, 4].includes(fields['ItemType[5]']) || fields['CanDrop[22]'] !== true ||
      !lootPaths.has(row.decoded.Package + '.' + row.decoded.Name)) continue;
  if (shape.classRequirements.length && !shape.classRequirements.includes(classId)) continue;
  if (Object.keys(shape.numericRequirements).length || shape.perkRequirements.length ||
      shape.pairWeaponRequirements || shape.unequipLocked) continue;
  standardFamilies.add(named[1]);
}
assert.deepEqual(new Set(Object.keys(families)), standardFamilies);

const rewardsByTier = Object.fromEntries([2, 3, 4, 5, 6, 7].map(tier => [tier, []]));
const legacyRewardItems = [];
for (const family of Object.keys(families)) {
  const reference = items[register(family, 3)];
  const minimumRewardTier = ['Back', 'Necklace', 'Ring'].includes(reference.slot) ? 3 : 2;
  if (reference.slot === 'Back') {
    // White cloaks appeared in saved hands before the new minimum. Retain the
    // native templates so those hands can still be read and claimed.
    legacyRewardItems.push(register(family, 2));
  }
  for (let tier = minimumRewardTier; tier <= 7; tier++) {
    rewardsByTier[tier].push(register(family, tier));
  }
}
for (const [number, stage] of Object.entries(stages)) {
  const tiers = Number(number) <= 2 ? [2, 3] : stage.tiers;
  stage.rewardItems = tiers.flatMap(tier => rewardsByTier[tier]);
  if (!tiers.length) continue;
  assert.deepEqual(new Set(stage.rewardItems.map(id => items[id].family)), standardFamilies);
}
assert.deepEqual(new Set(Object.values(items).map(item => item.family)), standardFamilies);

const catalog = {
  version: 1,
  id: '3745-rglike-1-barbarian-gear',
  classId,
  namesSource: 'zh-CN project display names; native localization references are retained by item',
  provenance, starter, builds, items, stages, rewardBuilds, legacyRewardItems,
};
const output = JSON.stringify(catalog, null, 2) + '\n';
const target = path.join(__dirname, 'catalog.json');
if (process.argv.includes('--write')) fs.writeFileSync(target, output);
else assert.equal(fs.readFileSync(target, 'utf8'), output, 'Run build.cjs --write to regenerate catalog.json');
console.log(`Validated ${Object.keys(items).length} original equipment templates and ${Object.keys(stages).length} stage entries`);
