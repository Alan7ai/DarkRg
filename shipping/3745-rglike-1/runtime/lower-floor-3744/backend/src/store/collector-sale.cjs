'use strict';

const {shape, storageKey, STASH_ID, BAG_WIDTH, BAG_HEIGHT, STASH_WIDTH, STASH_HEIGHT} = require('./inventory-rules.cjs');
const {goldItemId, goldMerchantResult, planGoldCredit} = require('./local-gold.cjs');
const {collectorUnitPrice, collectorTradeId} = require('./collector-prices.cjs');
const {relatedStockQuote} = require('./collector-related-stock.cjs');

const collectorAsset = 'Id_Merchant_TheCollector';
const merchantId = 'DesignDataMerchant:' + collectorAsset;
const invalid = 'FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST';
const noSpace = 'FAIL_MERCHANT_SELL_BACK_DISTRIBUTION_FAILED';
const stockId = 'Id_StockSellBack_TheCollector';

function reject(detail, jewelerResult = invalid) {
  throw Object.assign(new Error(detail), {jewelerResult, saleDetail:detail});
}

function saleQuote(itemId, row) {
  const tradeId = row.tradeId ?? '';
  const stockUniqueId = String(row.stockUniqueId ?? 0);
  const key = collectorTradeId(itemId);

  // The native Collector basket may include rows from other sell-back stocks.
  // For those rows the full stock asset and its row ID must identify the owned item.
  if (tradeId && ![stockId, 'DesignDataStockSellBack:' + stockId, key].includes(tradeId)) {
    const quote = relatedStockQuote(tradeId, stockUniqueId);
    if (!quote || quote[0] !== itemId) reject('trade_or_stock');
    return {price:quote[1], inputCount:quote[2]};
  }

  // A Collector row may be submitted without a 1355 stock query. The owned
  // item determines the native quote if the stock reference is absent.
  if (stockUniqueId !== '0' && stockUniqueId !== key) reject('stock');
  return {price:collectorUnitPrice(itemId), inputCount:1};
}

// Shared with dungeon stalls. This step only reads native stock and item
// data. Each caller must identify the owner and credit its own inventory.
function quoteCollectorStack(p, row) {
  const itemId = p.itemId.replace(/^ItemData:/, 'DesignDataItem:');
  const {price, inputCount} = saleQuote(itemId, row);
  if (!Number.isSafeInteger(price) || price < 1 || itemId === goldItemId || (p.itemContentsCount ?? 0) !== 0)
    reject('unpriced_or_filled');
  const count = p.itemCount;
  if (!Number.isSafeInteger(count) || count < inputCount || count > shape(itemId).maxCount || count % inputCount !== 0)
    reject('quantity');
  const total = count / inputCount * price;
  if (!Number.isSafeInteger(total)) reject('total');
  return {itemId, price, inputCount, count, total};
}

function planCollectorSale(character, request, allocateItemId) {
  if (request.merchantId !== merchantId) reject('merchant', 'FAIL_MERCHANT_SELL_BACK_INVALID_MERCHANT');
  const rows = request.sellBackInfos;
  if (!Array.isArray(rows) || !rows.length) reject('empty');
  const pages = character.stashPageIds ?? [STASH_ID];
  const capacity = BAG_WIDTH * BAG_HEIGHT + pages.length * STASH_WIDTH * STASH_HEIGHT;
  if (rows.length > capacity) reject('size', 'FAIL_MERCHANT_SELL_BACK_SIZE_OVER_FAILED');

  // The request has no quantity or price field. Resolve each complete stack
  // once against the selected character, including only unlocked storage pages.
  const owned = new Map(character.items.map(item => [item.id, item]));
  const sold = new Set(), lines = [];
  let amount = 0;
  for (const row of rows) {
    const id = String(row?.itemUniqueId ?? 0);
    if (sold.has(id)) reject('duplicate');
    const item = owned.get(id);
    if (!item || id === '0') reject('absent');
    const p = item.payload;
    if ((p.inventoryId !== 2 && !pages.includes(p.inventoryId)) || p.inventoryId === 3 ||
        item.slot !== storageKey(p.inventoryId, p.slotId ?? 0) || String(p.itemUniqueId ?? item.id) !== id)
      reject('location');
    const {itemId, price, inputCount, count, total} = quoteCollectorStack(p, row);
    amount += total;
    if (!Number.isSafeInteger(amount)) reject('total');
    sold.add(id);
    lines.push({itemId, count, price, inventoryId:p.inventoryId, ...(inputCount === 1 ? {} : {inputCount})});
  }

  // Vacated cells may receive coins. The client suggests positions only.
  // The wallet determines the credited amount, capacity and persistent IDs.
  const after = {...character, items:character.items.filter(item => !sold.has(item.id))};
  const credit = planGoldCredit(after, amount, {allocateItemId, hints:request.receivedInfos, failure:noSpace});
  const updates = [...Array.from(sold, id => ({id, payload:null})), ...credit.updates];
  const inserts = credit.inserts;
  const merchantResult = goldMerchantResult(updates, inserts);
  return {
    updates, inserts, response:{givenItemIds:[goldItemId], merchantResult},
    operation:{type:'collector_sale', accepted:true, amount, lines,
      merged:credit.updates.length, inserted:inserts.length}
  };
}

module.exports = {collectorAsset, merchantId, planCollectorSale, quoteCollectorStack};
