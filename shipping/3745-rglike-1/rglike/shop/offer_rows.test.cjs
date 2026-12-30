'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const { createShopCatalog } = require('./catalog.cjs');
const { rows, supplyPaths } = require('./offer_rows.cjs');

const gold = 'Id_Item_GoldCoins';
const itemPrefix = 'Id_Item_';
const plan = rows();
const catalog = createShopCatalog();

test('assigns one sorted asset and a unique numeric ID to all station offers', () => {
  assert.equal(plan.length, 2222);
  assert.equal(plan.filter(row => row.side === 'sell').length, 2189);
  const buys = plan.filter(row => row.side === 'buy');
  assert.equal(buys.length, 33);
  assert.deepEqual(buys.filter(row => row.uniqueId < 374510000).map(row => [row.itemId, row.uniqueId]), [
    ['Id_Item_Bandage_2001', 374500000],
    ['Id_Item_HealingPotion_2001', 374500001],
    ['Id_Item_ProtectionPotion_2001', 374500003],
  ]);
  assert.deepEqual(buys.filter(row => row.uniqueId >= 374510000 && row.uniqueId < 374510025).map(row => row.uniqueId),
    Array.from({ length: 25 }, (_, index) => 374510000 + index));
  const assets = plan.map(row => row.asset);
  assert.deepEqual(assets, [...assets].sort());
  assert.equal(new Set(assets.map(asset => asset.toLowerCase())).size, assets.length);
  assert.equal(new Set(plan.map(row => row.uniqueId)).size, plan.length);
  for (const [index, row] of plan.filter(row => row.side === 'sell').entries()) {
    assert.equal(row.uniqueId, 374500004 + index);
  }
  for (const row of plan) {
    assert.ok(Number.isSafeInteger(row.uniqueId));
    assert.equal(row.itemRate, 1000);
    assert.equal(row.stock, 100);
    assert.match(row.itemId, /^Id_Item_[A-Za-z0-9_]+$/);
    assert.match(row.requiredItemId, /^Id_Item_[A-Za-z0-9_]+$/);
  }
});

test('keeps the entire pre-stone stock unchanged and appends stable stone IDs', () => {
  const stones = ['Divine', 'Chaos', 'Exalt', 'Annul', 'Fracture'];
  const legacy = plan.filter(row => row.uniqueId < 374510025);
  assert.equal(require('node:crypto').createHash('sha256').update(JSON.stringify(legacy)).digest('hex'),
    '0839c9833bec2edd232da20cb2977c00c9424d5fca344f2c8bdd4f182f873613');
  for (const [index, stone] of stones.entries()) {
    const row = plan.find(row => row.uniqueId === 374510025 + index);
    assert.deepEqual([row.itemId, row.itemCount, row.requiredItemId, row.requiredAmount],
      [`Id_Item_Affix${stone}Stone`, 1, gold, 50]);
  }
});

test('preserves every sale lot and the full gold payout', () => {
  const sells = new Map(plan.filter(row => row.side === 'sell').map(row => [row.requiredItemId, row]));
  for (const offer of catalog.sellOffers()) {
    const row = sells.get(offer.rawItemId);
    assert.equal(row.asset, `/Game/DNDLocal/Roguelike/Stock/DA_RglTrade_${offer.rawItemId.slice(itemPrefix.length)}`);
    assert.equal(row.itemId, gold);
    assert.equal(row.requiredAmount, offer.inputCount);
    assert.equal(row.itemCount, offer.price);
  }
  assert.equal(sells.get('Id_Item_Saltvine_1001').requiredAmount, 2);
  assert.equal(sells.get('Id_Item_GoldCandelabra_6001').itemCount, 400);
});

test('prices each supply in gold and grants its exact lot size', () => {
  const buys = new Map(plan.filter(row => row.side === 'buy').map(row => [row.itemId, row]));
  for (const offer of catalog.buyOffers()) {
    const row = buys.get(offer.rawItemId);
    assert.equal(row.asset, `/Game/DNDLocal/Roguelike/Stock/DA_RglSupply_${offer.rawItemId.slice(itemPrefix.length)}`);
    assert.equal(row.itemCount, offer.itemCount);
    assert.equal(row.requiredItemId, gold);
    assert.equal(row.requiredAmount, offer.price);
  }
});

test('rejects a matching item filename under the wrong package path', context => {
  const index = path.resolve(__dirname, '../../research/evidence/asset-index.tsv');
  const readFile = fs.readFileSync;
  context.mock.method(fs, 'readFileSync', (file, ...options) => {
    const contents = readFile(file, ...options);
    return file === index
      ? contents.replaceAll('/Item/Item/Id_Item_GoldCoins.uasset', '/Item/Other/Id_Item_GoldCoins.uasset')
      : contents;
  });
  assert.throws(rows, /Missing \/Game\/DungeonCrawler\/Data\/Generated\/V2\/Item\/Item\/Id_Item_GoldCoins/);
});

test('prints exactly the same JSON array from the command line', () => {
  const output = execFileSync(process.execPath, [require.resolve('./offer_rows.cjs')], { encoding: 'utf8' });
  assert.deepEqual(JSON.parse(output), plan);
  assert.deepEqual(rows(), plan);
});

test('lists all and only private supply soft paths for the safety-stop shelf', () => {
  const result = execFileSync(process.execPath, [require.resolve('./offer_rows.cjs'), '--supplies'], { encoding: 'utf8' });
  assert.deepEqual(JSON.parse(result), supplyPaths());
  assert.deepEqual(new Set(supplyPaths()), new Set(plan.filter(row => row.side === 'buy')
    .map(row => `${row.asset}.${path.posix.basename(row.asset)}`)));
});
