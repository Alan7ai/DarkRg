'use strict';

// Compare the patched, unencrypted V2 stocks with the independently archived 3740 prices.
// Run with --write to regenerate the standalone server tables. No player data is read.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {execFileSync} = require('node:child_process');
const project = path.resolve(__dirname, '../../../..');
const evidence = path.join(project, 'research/evidence');
const target = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend/src/store/collector-prices.cjs');
const relatedTarget = path.join(path.dirname(target), 'collector-related-stock.cjs');
const snapshot = require(path.join(evidence, '3740-native-stock-sellback-by-item.json'));
const catalog = require(path.join(evidence, '3094-native-all-item-catalog.json'));
const maxCount = new Map(catalog.records.map(row => [row.id, row.decoded.Properties['MaxCount[14]']]));
const nativeEntries = {Alchemist:3479, Armourer:1167, Leathersmith:3340, Surgeon:3158,
    Tailor:412, TheCollector:1351, Weaponsmith:1967, Wood:3410, Woodsman:1493};
const entries = Object.entries(nativeEntries);
const stockBytes = execFileSync('pwsh', ['-NoProfile', '-File', path.join(__dirname, 'read-stock.ps1'),
    '-Indices', entries.map(([, index]) => index).join(',')],
    {encoding:'utf8', maxBuffer:4 * 1024 * 1024}).trim().split(/\r?\n/);
assert.equal(stockBytes.length, entries.length);

function readStock(merchant, encoded) {
    const bytes = Buffer.from(encoded, 'base64');
    const hash = createHash('sha256').update(bytes).digest('hex');
    const expected = snapshot.source[merchant];
    assert.equal(hash, expected.hash, merchant);
    // The pinned UE 5.8 package uses narrow strings. FName suffixes are stored as N + 1.
    const count = bytes.readUInt32LE(60);
    const headers = 76 + count * 8;
    const names = [];
    let at = headers + count * 2;
    for (let i = 0; i < count; i++) {
        const length = bytes.readUInt16BE(headers + i * 2);
        assert(length < 0x8000);
        names.push(bytes.toString('utf8', at, at + length));
        at += length;
    }
    assert(names.includes('Id_StockSellBack_' + merchant));
    const data = bytes.subarray(bytes.readUInt32LE(4));
    const rows = [];
    const ids = new Set();
    const items = new Set();
    const rowCount = data.readUInt32LE(2);
    assert.equal(rowCount, expected.count);
    let pos = 6;
    for (let i = 0; i < rowCount; ++i) {
        // The row's optional zero mask omits one 32-bit scalar for each bit set.
        const header = data.readUInt16LE(pos);
        assert([0x1500, 0x1580].includes(header));
        const mask = header === 0x1580 ? data.readUInt16LE(pos + 2) : 0;
        assert.equal(mask & ~0x2a0, 0);
        const base = pos + (mask ? 4 : 2);
        const tradeId = data.readBigUInt64LE(base).toString();
        assert(!ids.has(tradeId) && tradeId !== '0');
        ids.add(tradeId);
        // Skip the two length-prefixed strings in the localized merchant response.
        let ref = base + 20;
        for (let n = 0; n < 2; n++) ref += 4 + data.readUInt32LE(ref);
        function asset(offset) {
            const name = names[data.readUInt32LE(offset + 8)];
            const suffix = data.readUInt32LE(offset + 12);
            assert.equal(names[data.readUInt32LE(offset)], '/Game/DungeonCrawler/Data/Generated/V2/Item/Item/' + name);
            assert.equal(data.readUInt32LE(offset + 4), suffix);
            assert.equal(data.readUInt32LE(offset + 16), 0);
            return name + (suffix ? '_' + (suffix - 1) : '');
        }
        const key = asset(ref);
        const itemId = 'DesignDataItem:' + key;
        assert(!items.has(itemId));
        items.add(itemId);
        const inputCount = data.readUInt32LE(ref + 20);
        assert(inputCount >= 1);
        assert.equal(asset(ref + 24), 'Id_Item_GoldCoins');
        const gold = mask & 0x20 ? 0 : data.readUInt32LE(ref + 44);
        assert.equal(gold, snapshot.sellBackGoldByAsset[key], `${merchant}: ${key} ${inputCount}`);
        const duplicate = snapshot.duplicateItems[key]?.find(row => row.merchant === merchant);
        if (duplicate) assert.deepEqual([tradeId, gold, inputCount],
            [duplicate.uniqueId, duplicate.amount, duplicate.inputCount], key);
        assert(maxCount.get(itemId) >= 1);
        rows.push([itemId, tradeId, gold, inputCount]);
        const omitted = [0x20, 0x80, 0x200].filter(bit => mask & bit).length;
        pos = ref + 96 - omitted * 4;
    }
    assert.equal(pos + 8, data.length);
    return rows;
}

const stock = new Map(entries.map(([merchant], i) => [merchant, readStock(merchant, stockBytes[i])]));
const rows = stock.get('TheCollector');
const hash = snapshot.source.TheCollector.hash;
assert(rows.every(row => row[3] === 1));
assert.equal(rows.filter(row => row[2] === 0).length, 19);
assert.equal(rows.filter(row => maxCount.get(row[0]) > 1).length, 168);

const source = `'use strict';

// Generated by qa/collector-prices/verify.cjs from Id_StockSellBack_TheCollector.
// pakchunk500-Windows_0_P entry 1351, SHA-256 ${hash}
// Each row accepts one item. Fields are the native stock ID and the number of gold coins.
// Keep zero quotes distinct from missing stock IDs. Never substitute another merchant's price.
const stock = new Map([
${rows.map(([itemId, id, gold]) => `  ['${itemId}', ['${id}', ${gold}]]`).join(',\n')}
]);

function collectorTradeId(itemId) {
  return stock.get(itemId)?.[0] ?? '';
}

function collectorUnitPrice(itemId) {
  return stock.get(itemId)?.[1] ?? 0;
}

module.exports = {collectorTradeId, collectorUnitPrice};
`;
const related = [...stock].filter(([merchant]) => merchant !== 'TheCollector');
const relatedSource = `'use strict';

// Generated by qa/collector-prices/verify.cjs from the patched V2 sell-back stocks.
// Keys under each stock are the native stock IDs. Each quote lists the owned
// item asset, gold per offer and the input count required by the offer.
const stocks = new Map([
${related.map(([merchant, values]) => `  ['DesignDataStockSellBack:Id_StockSellBack_${merchant}', new Map([
${values.map(([itemId, id, gold, inputCount]) => `    ['${id}', ['${itemId}', ${gold}, ${inputCount}]]`).join(',\n')}
  ])]`).join(',\n')}
]);

function relatedStockQuote(tradeId, stockId) {
  return stocks.get(tradeId)?.get(stockId);
}

module.exports = {relatedStockQuote};
`;
if (process.argv.includes('--write')) {
    fs.writeFileSync(target, source);
    fs.writeFileSync(relatedTarget, relatedSource);
}
assert.equal(fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n'), source);
assert.equal(fs.readFileSync(relatedTarget, 'utf8').replace(/\r\n/g, '\n'), relatedSource);
const {collectorTradeId, collectorUnitPrice} = require(target);
for (const [key, id, gold] of rows) {
    assert.equal(collectorTradeId(key), id);
    assert.equal(collectorUnitPrice(key), gold);
}
for (const id of ['DesignDataItem:Id_Item_GoldCoins', 'DesignDataItem:Id_Item_BarbutaHelm_5001',
    'Id_Item_GemNecklace_4001', 'DesignDataItem:Id_Item_GemNecklace_4001 ', '__proto__', null, {}]) {
    assert.equal(collectorTradeId(id), '');
    assert.equal(collectorUnitPrice(id), 0);
}
assert.equal(collectorTradeId('DesignDataItem:Id_Item_GemNecklace_4001'), '67');
assert.equal(collectorUnitPrice('DesignDataItem:Id_Item_GemNecklace_4001'), 25);
assert.equal(collectorUnitPrice('DesignDataItem:Id_Item_RubysilverIngots_5001') * 5, 625);
const {relatedStockQuote} = require(relatedTarget);
for (const [merchant, values] of related) {
    const tradeId = 'DesignDataStockSellBack:Id_StockSellBack_' + merchant;
    for (const [itemId, id, gold, inputCount] of values) {
        assert.deepEqual(relatedStockQuote(tradeId, id), [itemId, gold, inputCount]);
    }
}
console.log(JSON.stringify({hash, rows: rows.length, distinctTradeIds: new Set(rows.map(row => row[1])).size,
    positive:617, zero:19, stackable:168, related:Object.fromEntries(related.map(([merchant, values]) =>
        [merchant, {rows:values.length, hash:snapshot.source[merchant].hash}]))}));
