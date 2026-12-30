'use strict';

// Compare station quotes with the real Collector planner on invented,
// backpack-only items. No store, save, account or database is opened.
const assert = require('node:assert/strict');
const {createShopCatalog} = require('../../shop/catalog.cjs');
const {storageKey} = require('../../../runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');
const {merchantId,planCollectorSale} = require('../../../runtime/lower-floor-3744/backend/src/store/collector-sale.cjs');
const catalog = createShopCatalog();
const id = '4294967296';
let accepted = 0, rejected = 0;
for (const offer of catalog.sellOffers()) {
    if (offer.maxCount === 1) continue;
    const row = {itemUniqueId:id, tradeId:offer.stockId, stockUniqueId:offer.stockUniqueId};
    for (let itemCount=1;itemCount<=offer.maxCount+1;++itemCount) {
        const payload = {itemId:offer.nativeItemId, itemUniqueId:id, inventoryId:2, slotId:0, itemCount};
        const wallet = {id:'4294967297', slot:storageKey(2,1), payload:{
            itemId:'DesignDataItem:Id_Item_GoldCoinChest', inventoryId:2, slotId:1, itemCount:1, itemContentsCount:0
        }};
        const character = {stashPageIds:[], items:[{id, slot:storageKey(2,0), payload},wallet]};
        let next = 5000000000;
        const submit = () => planCollectorSale(character,{merchantId,sellBackInfos:[row]},()=>String(next++));
        const quote = catalog.quoteSell(payload);
        if (!quote) {
            assert.throws(submit, error=>error.saleDetail==='quantity');
            ++rejected;
            continue;
        }
        const result = submit();
        assert.equal(result.operation.amount, quote.total, offer.itemId);
        assert.equal(result.operation.lines[0].count, quote.quantity);
        assert.deepEqual(result.updates,[{id,payload:null},{id:wallet.id,payload:{...wallet.payload,itemContentsCount:quote.total}}]);
        assert.deepEqual(result.inserts,[]);
        ++accepted;
    }
}
assert.ok(accepted>280 && rejected>280);
console.log('Backpack Collector comparison passed', {accepted,rejected});
