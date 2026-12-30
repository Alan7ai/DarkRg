'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { canonicalItemId, createShopCatalog } = require('./catalog.cjs');
const { purchaseRows, supplyItems } = require('./catalog-buy.cjs');
const { goldQuotes, scopes } = require('./catalog-buy-evidence.json');
const settings = require('./catalog.json');

const catalog = createShopCatalog();

test('uses one offer for all three item identifiers and keeps native stock provenance', () => {
  const item = 'Id_Item_GoldCandelabra_6001';
  const offer = catalog.sellOffer(item);
  assert.equal(offer.price, 400);
  assert.equal(offer.stockId, 'DesignDataStockSellBack:Id_StockSellBack_TheCollector');
  assert.equal(offer.stockUniqueId, '167');
  assert.equal(offer.maxCount, 1);
  assert.equal(catalog.sellOffer(`DesignDataItem:${item}`), offer);
  assert.equal(catalog.sellOffer(`ItemData:${item}`), offer);
  assert.equal(canonicalItemId(`${item}\n`), null);
  assert.equal(canonicalItemId(`DesignDataStockSellBack:${item}`), null);
  assert.equal(catalog.sellOffer(` ${item}`), null);
  assert.ok(Object.isFrozen(offer));
});

test('honors the original mixed collector prices and checks explicitly supplied stock rows', () => {
  const rows = [
    ['MysticGloves_7001', 'Tailor', '1759', 120],
    ['Zweihander_5001', 'Weaponsmith', '1268', 40],
    ['TemplarArmor_7001', 'Tailor', '4684', 180],
  ];
  let total = 0;
  for (const [item, merchant, stockUniqueId, expected] of rows) {
    const itemId = `Id_Item_${item}`;
    const stockId = `DesignDataStockSellBack:Id_StockSellBack_${merchant}`;
    assert.equal(catalog.quoteSell({ itemId, itemCount: 1 }).total, expected);
    const quote = catalog.quoteSell({ itemId, itemCount: 1, stockId, stockUniqueId });
    assert.equal(quote.stockId, stockId);
    assert.equal(quote.stockUniqueId, stockUniqueId);
    assert.equal(quote.total, expected);
    assert.equal(catalog.quoteSell({ itemId, itemCount: 1, stockId, stockUniqueId: '9999' }), null);
    total += quote.total;
  }
  assert.equal(total, 340);
});

test('quotes full stacks and accepts partial quantities only in complete trade lots', () => {
  const itemId = 'ItemData:Id_Item_IronOres_2001';
  assert.equal(catalog.quoteSell({ itemId, itemCount: 6 }).total, 150);
  assert.equal(catalog.quoteSell({ itemId, itemCount: 6, quantity: 2 }).total, 50);
  for (const quantity of [0, -1, 7, 1.5, '2', NaN]) {
    assert.equal(catalog.quoteSell({ itemId, itemCount: 6, quantity }), null);
  }
  assert.equal(catalog.quoteSell({ itemId, itemCount: 7, quantity: 1 }), null);
  const saltvine = 'Id_Item_Saltvine_1001';
  assert.equal(catalog.sellOffer(saltvine).inputCount, 2);
  assert.equal(catalog.quoteSell({ itemId: saltvine, itemCount: 4 }).total, 12);
  assert.equal(catalog.quoteSell({ itemId: saltvine, itemCount: 5 }), null);
  assert.equal(catalog.quoteSell({ itemId: saltvine, itemCount: 5, quantity: 4 }).total, 12);
  assert.equal(catalog.sellOffer('Id_Item_Saltvine_7001'), null);
});

test('rejects currency, filled containers, unknown items and explicit zero native quotes', () => {
  for (const itemId of ['Id_Item_GoldCoins', 'Id_Item_HealingPotion_1001', 'Id_Item_Torch_1001', 'Id_Item_Unknown_9999']) {
    assert.equal(catalog.sellOffer(itemId), null);
    assert.equal(catalog.quoteSell({ itemId, itemCount: 1 }), null);
  }
  assert.equal(catalog.sellOffer('Id_Item_BattleAxe_1001'), null);
  const itemId = 'ItemData:Id_Item_GoldCoinPouch';
  assert.equal(catalog.quoteSell({ itemId, itemCount: 1, itemContentsCount: 0 }).total, 1);
  assert.equal(catalog.quoteSell({ itemId, itemCount: 1, itemContentsCount: 2 }), null);
  assert.equal(catalog.quoteSell({ itemId, itemCount: 1, itemContentsCount: -1 }), null);
});

test('only offers the requested native families, rarities and large luck variants', () => {
  const rows = catalog.buyOffers();
  assert.equal(rows.length, 33);
  assert.deepEqual(rows.slice(0, 3).map(row => row.rawItemId), settings.featuredBuy);
  assert.deepEqual(rows.slice(0, 3).map(row => row.price), [12, 12, 14]);
  for (const family of ['HealingPotion', 'Bandage', 'ProtectionPotion', 'CampfireKit',
    'ExplosiveBottle', 'FranciscaAxe', 'SurgicalKit', 'ThrowingKnife']) {
    for (const tier of [1, 2, 3]) {
      assert.equal(catalog.buyOffer(`Id_Item_${family}_${tier}001`).tier, tier);
    }
  }
  assert.deepEqual(rows.filter(row => row.label === 'Text_DesignData_Item_Item_GreatLuckPotion')
    .map(row => row.rawItemId).sort(), ['Id_Item_LuckPotion_4001', 'Id_Item_LuckPotion_5001', 'Id_Item_LuckPotion_6001']);
  assert.equal(catalog.buyOffer('Id_Item_TrollBlood_5001').tier, 5);
  for (const row of rows) {
    assert.equal(catalog.buyOffer(row.nativeItemId), row);
    const quote = catalog.quoteBuy({ itemId: row.nativeItemId });
    assert.equal(quote.quantity, row.itemCount);
    assert.equal(quote.total, row.price);
    for (const quantity of [0, -1, row.maxCount + 1, 2.1, '2']) {
      assert.equal(catalog.quoteBuy({ itemId: row.rawItemId, quantity }), null);
    }
  }
  for (const name of ['SoulHeart', 'Sling_2001', 'Lute_2001', 'Quiver_2001', 'GoldCoins']) {
    assert.equal(catalog.buyOffer(`Id_Item_${name}`), null);
  }
  const changed = structuredClone(settings);
  changed.featuredBuy.unshift('Id_Item_MagicProtectionPotion_2001', 'Id_Item_LuckPotion_3001');
  assert.deepEqual(createShopCatalog({ settings: changed }).buyOffers(), rows);
  changed.featuredBuy.push(changed.featuredBuy[0]);
  assert.throws(() => createShopCatalog({ settings: changed }), /Invalid featured Roguelike supplies/);
});

test('retains all source prices and lots but never quotes an unlisted purchase', () => {
  assert.deepEqual(scopes, {
    'Merchant/StockBuy/': { packages: 530, rows: 14584 },
    'InGameMerchant/InGameMerchantStockBuy/': { packages: 123, rows: 4512 },
  });
  assert.equal(Object.keys(goldQuotes).length, 47);
  const prices = purchaseRows([]);
  assert.equal(prices.length, 159);
  assert.deepEqual(new Set(prices.map(row => row.itemId)), new Set(supplyItems().map(item => item.id)));
  assert.equal(prices.filter(row => row.priceSource === 'roguelike-balance').length, 112);
  for (const source of prices) {
    const { itemId, price, itemCount, priceSource } = source;
    const quote = goldQuotes[itemId.slice('DesignDataItem:'.length)];
    if (quote) {
      assert.deepEqual(priceSource, quote);
      assert.equal(price, quote.price);
      assert.equal(itemCount, quote.itemCount);
    }
    const row = catalog.buyOffer(itemId);
    if (!row) {
      assert.equal(catalog.quoteBuy({ itemId, quantity: itemCount }), null);
      continue;
    }
    assert.deepEqual(row.priceSource, priceSource);
    assert.equal(row.price, price);
    assert.equal(row.itemCount, itemCount);
  }
  const bandage = 'Id_Item_Bandage_3001';
  assert.equal(catalog.quoteBuy({ itemId: bandage, quantity: 1 }), null);
  assert.equal(catalog.quoteBuy({ itemId: bandage, quantity: 3 }).total, 90);
  const whiteProtection = catalog.buyOffer('Id_Item_ProtectionPotion_2001');
  assert.equal(whiteProtection.priceSource, 'roguelike-balance');
  assert.equal(whiteProtection.itemCount, 1);
});

test('quotes all five jeweler stones at 50 gold each and respects 3712 stack limits', () => {
  const stones = catalog.buyOffers().slice(28);
  assert.deepEqual(stones.map(row => row.label), ['神圣石', '混沌石', '崇高石', '无效石', '破裂石']);
  for (const { itemId, width, height, maxCount, itemCount, price } of stones) {
    assert.deepEqual([width, height, maxCount, itemCount, price], [1, 1, 3, 1, 50]);
    assert.equal(catalog.quoteBuy({ itemId, quantity: 3 }).total, 150);
    assert.equal(catalog.quoteBuy({ itemId, quantity: 4 }), null);
    assert.equal(catalog.sellOffer(itemId), null);
  }
});

test('builds the lookup once from branch data without publishing a repeated price table', () => {
  const offers = catalog.sellOffers();
  assert.equal(offers.length, 2189);
  assert.equal(new Set(offers.map(row => row.itemId)).size, offers.length);
  assert.equal(new Set(offers.map(row => row.nativeItemId)).size, offers.length);
  assert.ok(offers.every(row => Number.isSafeInteger(row.price) && row.price > 0 && row.maxCount >= row.inputCount));
  assert.equal(catalog.sellOffers(), offers);
  assert.ok(Object.isFrozen(offers));
});
