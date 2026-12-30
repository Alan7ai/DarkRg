'use strict';

const nativeItems = require('../../research/evidence/3094-native-all-item-catalog.json');

const kinds = new Set([
  'Type.Item.Utility.Drink',
  'Type.Item.Utility.Food',
  'Type.Item.Utility.Consumable',
  'Type.Item.Utility.Installable.CampfireKit',
  'Type.Item.Utility.Installable.Trap',
  'Type.Item.Utility.Throwable',
]);
const rarities = ['Junk', 'Poor', 'Common', 'Uncommon', 'Rare', 'Epic', 'Legend', 'Unique'];
const familyPrices = {
  Ale: [8, 10, 12, 20, 30, 45, 65],
  Bandage: [5, 12, 30, 60, 80, 110, 150],
  Bolas: [8, 14, 22, 34, 48, 65, 90],
  CampfireKit: [20, 40, 80, 100, 150, 200, 275],
  ClarityPotion: [12, 22, 38, 60, 85, 120, 165],
  ExplosiveBottle: [14, 22, 36, 52, 72, 95, 130],
  FranciscaAxe: [7, 14, 22, 35, 50, 70, 100],
  GhostdustPouch: [10, 18, 28, 42, 60, 82, 110],
  HealingPotion: [6, 12, 30, 34, 67, 95, 130],
  Hemostatic: [8, 15, 25, 38, 55, 78, 105],
  HuntingTrap: [20, 32, 48, 68, 92, 125, 165],
  InvisibilityPotion: [12, 20, 32, 50, 70, 95, 125],
  MagicProtectionPotion: [8, 14, 24, 38, 55, 75, 100],
  PoisonVial: [10, 18, 30, 44, 62, 85, 115],
  PotionofWaterBreathing: [15, 30, 60, 85, 115, 155, 210],
  ProtectionPotion: [8, 14, 24, 38, 55, 75, 100],
  SunburstOrb: [14, 22, 36, 52, 72, 95, 130],
  SurgicalKit: [65, 100, 100, 200, 275, 375, 500],
  ThrowingKnife: [7, 14, 22, 35, 50, 70, 100],
};
const singlePrices = {
  BlessedBarleyLoaf: 90,
  BreathOfTheDeceased: 300,
  BrokenWarHorn: 300,
  CaptainsCorrodedKey: 300,
  CursedBell: 300,
  DivineWater: 100,
  FestiveAle_6001: 60,
  FrostbittenMallet: 300,
  TrapDisarmingKit: 25,
};

function isSupply({ decoded: { Properties: props } }) {
  if (props['MiscType[12]']?.TagName?.startsWith('Type.Item.Misc.Ammo.')) return true;
  if (props['ItemType[5]'] !== 3) return false;
  const tag = props['IdTag[1]']?.TagName;
  return tag === 'Id.Item.ExplosiveBottle' ||
    (tag !== 'Id.Item.Sling' && kinds.has(props['UtilityType[10]']?.TagName));
}

function supplyItems() {
  if (nativeItems.failedCount !== 0 || nativeItems.indexedCount !== nativeItems.records.length) {
    throw new Error('Incomplete native item catalog for the Roguelike shop');
  }
  return nativeItems.records.filter(isSupply);
}

function balancePrice(rawItemId) {
  const name = rawItemId.slice('Id_Item_'.length);
  if (Object.hasOwn(singlePrices, name)) return singlePrices[name];
  const match = /^(.+)_([1-7])001$/.exec(name);
  return match ? familyPrices[match[1]]?.[Number(match[2]) - 1] : undefined;
}

function purchaseRows(featuredIds) {
  const stock = require('./catalog-buy-evidence.json');
  const supplies = new Map();
  for (const { id, decoded: { Name: rawItemId, Properties: props } } of supplyItems()) {
    const quote = stock.goldQuotes[rawItemId];
    const row = {
      itemId: id,
      label: props['Name[3]'].Key,
      tier: rarities.indexOf(props['RarityType[13]']?.TagName?.split('.').at(-1)),
      maxCount: props['MaxCount[14]'],
      ...(quote
        ? { price: quote.price, itemCount: quote.itemCount, priceSource: Object.freeze({ ...quote }) }
        : { price: balancePrice(rawItemId), itemCount: 1, priceSource: 'roguelike-balance' }),
    };
    supplies.set(rawItemId, row);
  }
  for (const id of Object.keys(stock.goldQuotes)) {
    if (!supplies.has(id)) throw new Error(`Native purchase quote for an excluded item: ${id}`);
  }
  if (new Set(featuredIds).size !== featuredIds.length || featuredIds.some(id => !supplies.has(id))) {
    throw new Error('Invalid featured Roguelike supplies');
  }
  return [...featuredIds.map(id => supplies.get(id)),
    ...[...supplies.keys()].filter(id => !featuredIds.includes(id)).sort().map(id => supplies.get(id))];
}

// Display order and persistent offer IDs must survive registry reordering.
const stoneNames = Object.freeze(['Divine', 'Chaos', 'Exalt', 'Annul', 'Fracture']
  .map(name => `Id_Item_Affix${name}Stone`));

function stoneRows({ operations }, inventoryShape) {
  return stoneNames.map(assetName => {
    const matches = operations.filter(row => row.assetName === assetName);
    if (matches.length !== 1 || !matches[0].displayName) throw new Error(`Invalid stone operation: ${assetName}`);
    const itemId = `DesignDataItem:${assetName}`;
    // 3712 inherits the donor gem's footprint and rarity, never its item ID.
    const shape = inventoryShape(itemId);
    return { itemId, label: matches[0].displayName, tier: 1, shape, maxCount: shape.maxCount,
      price: 50, itemCount: 1, priceSource: 'roguelike-balance' };
  });
}

module.exports = { purchaseRows, supplyItems, stoneNames, stoneRows };
