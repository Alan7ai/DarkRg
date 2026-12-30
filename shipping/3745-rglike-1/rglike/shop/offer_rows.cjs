'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { createShopCatalog } = require('./catalog.cjs');
const { stoneNames } = require('./catalog-buy.cjs');

const assetIndex = path.resolve(__dirname, '../../research/evidence/asset-index.tsv');
const indexedItemDirectory = '../../../DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Item/Item/';
const stockDirectory = '/Game/DNDLocal/Roguelike/Stock';
const goldItemId = 'Id_Item_GoldCoins';
const itemPrefix = 'Id_Item_';
const firstUniqueId = 374500000;
const originalSupplyIds = [
  'Id_Item_Bandage_2001',
  'Id_Item_HealingPotion_2001',
  null, // 374500002 was MagicProtectionPotion. Never reuse it or renumber sales.
  'Id_Item_ProtectionPotion_2001',
];
const firstNewSupplyId = 374510000;
const firstStoneId = 374510025;

function namedOffer(offer, side) {
  const prefix = side === 'sell' ? 'DA_RglTrade_' : 'DA_RglSupply_';
  return { offer, side, asset: `${stockDirectory}/${prefix}${offer.rawItemId.slice(itemPrefix.length)}` };
}

function supplyPaths(catalog = createShopCatalog()) {
  return catalog.buyOffers().map(offer => {
    const { asset } = namedOffer(offer, 'buy');
    return `${asset}.${path.posix.basename(asset)}`;
  });
}

function rows() {
  const itemFiles = new Set();
  for (const line of fs.readFileSync(assetIndex, 'utf8').split(/\r?\n/)) {
    const [, file] = line.split('\t');
    if (file?.startsWith(indexedItemDirectory)) itemFiles.add(file);
  }

  const catalog = createShopCatalog();
  const offers = [
    ...catalog.sellOffers().map(offer => namedOffer(offer, 'sell')),
    ...catalog.buyOffers().map(offer => namedOffer(offer, 'buy')),
  ];
  offers.sort((left, right) => {
    if (left.asset === right.asset) return 0;
    return left.asset < right.asset ? -1 : 1;
  });

  const usedAssets = new Set();
  let saleId = firstUniqueId + originalSupplyIds.length;
  let newSupplyId = firstNewSupplyId;
  return offers.map(({ asset, offer, side }) => {
    const buying = side === 'buy';
    const itemId = buying ? offer.rawItemId : goldItemId;
    const requiredItemId = buying ? goldItemId : offer.rawItemId;
    const stoneIndex = stoneNames.indexOf(itemId);
    for (const id of [itemId, requiredItemId]) {
      // The base index predates 3712. verify-stock.ps1 mounts that overlay at build time.
      if (id === itemId && stoneIndex >= 0) continue;
      if (!itemFiles.has(`${indexedItemDirectory}${id}.uasset`)) {
        throw new Error(`Missing /Game/DungeonCrawler/Data/Generated/V2/Item/Item/${id} for ${asset}`);
      }
    }

    const assetKey = asset.toLowerCase();
    if (usedAssets.has(assetKey)) throw new Error(`Duplicate shop asset ${asset}`);
    usedAssets.add(assetKey);

    const originalId = originalSupplyIds.indexOf(offer.rawItemId);
    let uniqueId;
    if (!buying) uniqueId = saleId++;
    else if (stoneIndex >= 0) uniqueId = firstStoneId + stoneIndex;
    else if (originalId >= 0) uniqueId = firstUniqueId + originalId;
    else {
      if (newSupplyId >= firstStoneId) throw new Error('Shop supply offer ID range has been exhausted');
      uniqueId = newSupplyId++;
    }
    if (!buying && uniqueId >= firstNewSupplyId) throw new Error('Shop sell offer ID range has been exhausted');
    return {
      asset,
      uniqueId,
      itemId,
      itemCount: buying ? offer.itemCount : offer.price,
      itemRate: 1000,
      stock: 100,
      requiredItemId,
      requiredAmount: buying ? offer.price : offer.inputCount,
      side,
    };
  });
}

module.exports = { rows, supplyPaths };

if (require.main === module) {
  process.stdout.write(`${JSON.stringify(process.argv[2] === '--supplies' ? supplyPaths() : rows())}\n`);
}
