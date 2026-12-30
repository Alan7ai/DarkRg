'use strict';

const path = require('node:path');
const defaults = require('./catalog.json');
const { purchaseRows, stoneRows } = require('./catalog-buy.cjs');

const defaultBackend = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend');
const collectorStockId = 'DesignDataStockSellBack:Id_StockSellBack_TheCollector';
const relatedStockPrefix = 'DesignDataStockSellBack:Id_StockSellBack_';
const supplyStockId = 'Id_RglikeShop_Supplies';
const goldItemId = 'DesignDataItem:Id_Item_GoldCoins';

// The source table also prices supplies that this station does not stock.
const stationItems = new Set([
  ...['HealingPotion', 'Bandage', 'ProtectionPotion', 'CampfireKit',
    'ExplosiveBottle', 'FranciscaAxe', 'SurgicalKit', 'ThrowingKnife']
    .flatMap(family => [1001, 2001, 3001].map(suffix => `Id_Item_${family}_${suffix}`)),
  // Only these three native records use the GreatLuckPotion name key.
  'Id_Item_LuckPotion_4001', 'Id_Item_LuckPotion_5001', 'Id_Item_LuckPotion_6001',
  'Id_Item_TrollBlood_5001',
].map(canonicalItemId));

function canonicalItemId(id) {
  if (typeof id !== 'string') return null;
  const match = /^(?:DesignDataItem:|ItemData:)?(Id_Item_[A-Za-z0-9_]+)$/.exec(id);
  return match?.[0] === id ? `DesignDataItem:${match[1]}` : null;
}

function itemFields(itemId) {
  const rawItemId = itemId.slice('DesignDataItem:'.length);
  return { itemId, nativeItemId: `ItemData:${rawItemId}`, rawItemId };
}

function positiveInteger(value) {
  return Number.isSafeInteger(value) && value > 0;
}

function relatedSales(lookup, { merchants, maximumRowId, expectedRows }) {
  const offers = new Map();
  let rows = 0;
  for (const merchant of merchants) {
    const stockId = relatedStockPrefix + merchant;
    for (let number = 1; number <= maximumRowId; number++) {
      const stockUniqueId = String(number);
      const row = lookup(stockId, stockUniqueId);
      if (!row) continue;
      rows++;
      const [itemId, price, inputCount] = row;
      const previous = offers.get(itemId);
      // The eight supported stock tables can share equipment. Their rows must
      // agree economically before we display one deterministic offer per item.
      if (previous && (previous.price !== price || previous.inputCount !== inputCount)) {
        throw new Error(`Conflicting related shop quotes for ${itemId}`);
      }
      if (!previous) offers.set(itemId, { price, inputCount, stockId, stockUniqueId });
    }
  }
  if (rows !== expectedRows) throw new Error(`Expected ${expectedRows} related shop rows, found ${rows}`);
  return offers;
}

function createShopCatalog({ backendDirectory = defaultBackend, settings = defaults } = {}) {
  const backend = path.resolve(backendDirectory);
  const shapes = require(path.join(backend, 'config/native-inventory-shapes.v5.json')).items;
  const { collectorTradeId } = require(path.join(backend, 'src/store/collector-prices.cjs'));
  const { quoteCollectorStack } = require(path.join(backend, 'src/store/collector-sale.cjs'));
  const { relatedStockQuote } = require(path.join(backend, 'src/store/collector-related-stock.cjs'));
  const related = relatedSales(relatedStockQuote, defaults.relatedSales);
  const sells = new Map();
  const buys = new Map();

  for (const [itemId, { width, height, maxCount }] of Object.entries(shapes)) {
    if (canonicalItemId(itemId) !== itemId || itemId === goldItemId || !positiveInteger(maxCount)) continue;
    const tradeId = collectorTradeId(itemId);
    const sale = tradeId
      ? { inputCount: 1, stockId: collectorStockId, stockUniqueId: tradeId }
      : related.get(itemId);
    if (!sale || !positiveInteger(sale.inputCount) || sale.inputCount > maxCount) continue;
    // Compile each native dungeon offer from the exact quote the lobby accepts.
    let quote;
    try {
      quote = quoteCollectorStack({itemId, itemCount: sale.inputCount},
        {tradeId: sale.stockId, stockUniqueId: sale.stockUniqueId});
    } catch (error) {
      if (error.saleDetail === 'unpriced_or_filled') continue;
      throw error;
    }
    sells.set(itemId, Object.freeze({ ...itemFields(itemId), ...sale, price: quote.price,
      inputCount: quote.inputCount, width, height, maxCount }));
  }

  if (settings.version !== defaults.version || !Array.isArray(settings.featuredBuy)) {
    throw new Error('Invalid Roguelike shop settings');
  }
  const purchases = purchaseRows(settings.featuredBuy).filter(row => stationItems.has(row.itemId));
  if (purchases.length !== stationItems.size) throw new Error('Incomplete Roguelike station supplies');
  const registry = require(path.join(backend, 'config/affix-rework-3711-operations.v1.json'));
  const { shape: inventoryShape } = require(path.join(backend, 'src/store/inventory-rules.cjs'));
  purchases.push(...stoneRows(registry, inventoryShape));
  for (const [index, row] of purchases.entries()) {
    const { itemId, label, tier, price, itemCount, priceSource } = row;
    const shape = row.shape ?? shapes[itemId];
    if (canonicalItemId(itemId) !== itemId || !shape || shape.maxCount !== row.maxCount || buys.has(itemId) ||
        !positiveInteger(tier) || !positiveInteger(itemCount) || itemCount > shape.maxCount ||
        !positiveInteger(price) || price > 0x7fffffff || price > Number.MAX_SAFE_INTEGER / shape.maxCount) {
      throw new Error(`Invalid Roguelike purchase offer for ${itemId}`);
    }
    buys.set(itemId, Object.freeze({
      ...itemFields(itemId), label, tier, price, itemCount, priceSource,
      stockId: supplyStockId, stockUniqueId: String(index + 1),
      width: shape.width, height: shape.height, maxCount: shape.maxCount,
    }));
  }

  function sellOffer(itemId, { stockId, stockUniqueId } = {}) {
    const offer = sells.get(canonicalItemId(itemId));
    if (!offer) return null;
    if (stockId === undefined && stockUniqueId === undefined) return offer;
    const rowId = String(stockUniqueId ?? '');
    if (!/^[1-9][0-9]*$/.test(rowId)) return null;
    if (offer.stockId === stockId && offer.stockUniqueId === rowId) return offer;
    const alternate = relatedStockQuote(stockId, rowId);
    if (!alternate || alternate[0] !== offer.itemId || alternate[1] !== offer.price || alternate[2] !== offer.inputCount) {
      return null;
    }
    return Object.freeze({ ...offer, stockId, stockUniqueId: rowId });
  }
  const buyOffer = itemId => buys.get(canonicalItemId(itemId)) ?? null;

  // Inputs describe a live stack. Ownership, source slot and the reserved
  // starter UID are enforced by the transaction adapter before quoting it.
  function quoteSell({ itemId, itemCount, itemContentsCount = 0, quantity = itemCount, stockId, stockUniqueId } = {}) {
    const offer = sellOffer(itemId, { stockId, stockUniqueId });
    if (!offer || itemContentsCount !== 0 || !positiveInteger(itemCount) || itemCount > offer.maxCount ||
        !positiveInteger(quantity) || quantity > itemCount) return null;
    try {
      const {total} = quoteCollectorStack({itemId: offer.itemId, itemCount: quantity, itemContentsCount},
        {tradeId: offer.stockId, stockUniqueId: offer.stockUniqueId});
      return { ...offer, quantity, total };
    } catch (error) {
      if (error.saleDetail) return null;
      throw error;
    }
  }

  function quoteBuy({ itemId, quantity } = {}) {
    const offer = buyOffer(itemId);
    if (!offer) return null;
    const itemQuantity = quantity === undefined ? offer.itemCount : quantity;
    if (!positiveInteger(itemQuantity) || itemQuantity > offer.maxCount || itemQuantity % offer.itemCount !== 0) {
      return null;
    }
    return { ...offer, quantity: itemQuantity, total: (itemQuantity / offer.itemCount) * offer.price };
  }

  const allSells = Object.freeze([...sells.values()]);
  const allBuys = Object.freeze([...buys.values()]);
  return { sellOffer, buyOffer, quoteSell, quoteBuy, sellOffers: () => allSells, buyOffers: () => allBuys };
}

module.exports = { canonicalItemId, createShopCatalog };
