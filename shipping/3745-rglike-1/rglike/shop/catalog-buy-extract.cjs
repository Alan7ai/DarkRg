'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { supplyItems } = require('./catalog-buy.cjs');

const wanted = new Map(supplyItems().map(({ decoded }) => [decoded.Name, decoded.Properties['MaxCount[14]']]));
const gold = 'Id_Item_GoldCoins';
const folders = ['Merchant/StockBuy/', 'InGameMerchant/InGameMerchantStockBuy/'];
const itemId = softPath => softPath?.AssetPathName?.split('.').pop();
const source = JSON.parse(fs.readFileSync(process.argv[2], 'utf8').replace(/^\uFEFF/, ''));
const scopes = {};
const matches = new Map();

for (const folder of folders) {
  const ingame = folder.startsWith('InGame');
  const assets = source[folder];
  assert.ok(Array.isArray(assets) && assets.length, `Missing native assets from ${folder}`);
  scopes[folder] = { packages: assets.length, rows: assets.reduce((sum, asset) => sum + asset.rows.length, 0) };
  for (const { asset, rows } of assets) {
    for (const row of rows) {
      const id = itemId(row[ingame ? 'ItemId[1]' : 'ItemId[3]']);
      if (!wanted.has(id)) continue;
      const itemCount = row[ingame ? 'ItemCount[2]' : 'ItemCount[4]'];
      const price = row[ingame ? 'RequiredAmount[6]' : 'RequiredAmount01[6]'];
      const tender = itemId(row[ingame ? 'RequiredItemId[5]' : 'RequiredItemId_01[5]']);
      const extra = !ingame && [7, 9, 11, 13].some((index, slot) =>
        itemId(row[`RequiredItemId_0${slot + 2}[${index}]`]) ||
        row[`RequiredAmount0${slot + 2}[${index + 1}]`] > 0);
      if (!Number.isSafeInteger(itemCount) || itemCount < 1 || itemCount > wanted.get(id)) {
        throw new Error(`Unusable native item count ${itemCount} for ${id} at ${asset}`);
      }
      // A barter price would need its own tender, never an implicit gold conversion.
      assert.ok(tender === gold && !extra && Number.isSafeInteger(price) && price > 0,
        `Non-gold or malformed native quote for ${id} at ${asset}`);
      const list = matches.get(id) ?? [];
      list.push({ asset, rowId: String(row.UniqueId), itemCount, price });
      matches.set(id, list);
    }
  }
}

function rawStockPriority(asset) {
  if (asset.includes('_Crypts_N_')) return 0;
  if (asset.startsWith('Id_StockBuy_') && !asset.includes('_GoblinMerchant_')) return 1;
  if (asset.includes('_N_')) return 2;
  if (asset.startsWith('Id_InGameMerchantStockBuy_')) return 3;
  return 4;
}

const goldQuotes = Object.fromEntries([...matches.keys()].sort().map(id => {
  const quotes = matches.get(id);
  // Retain an exact native exchange. Prefer the local normal Crypts route, then
  // fixed lobby listings. For equally suitable sources, use the smallest lot.
  quotes.sort((a, b) => rawStockPriority(a.asset) - rawStockPriority(b.asset) ||
    a.itemCount - b.itemCount || a.price - b.price || a.asset.localeCompare(b.asset) ||
    Number(a.rowId) - Number(b.rowId));
  return [id, quotes[0]];
}));

process.stdout.write(`${JSON.stringify({ scopes, goldQuotes }, null, 2)}\n`);
