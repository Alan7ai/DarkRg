'use strict';

// EDCInventoryId in 193306227: Stash=4, StashPurchased_0..4=5..9.
// 10..13 continue the local character sequence, separate from SharedStash
// (20/21/30), merchant inventories and RewardStash (200+).
const pageIds = Object.freeze([4,5,6,7,8,9,10,11,12,13]);
const sqlIds = pageIds.join(',');
const prices = Object.freeze(pageIds.map((_, index) => Math.min(5000 * index, 20000)));
const isStash = id => pageIds.includes(id);

function storageKey(id, slot = 0) {
  if (id === 2) return -(slot + 1);
  const page = pageIds.indexOf(id);
  // Keep the original primary page keys and leave a whole 12x20 grid
  // inside each range. Equipment and bag keys remain unchanged.
  return page < 0 ? slot : -(1000 * (page + 1) + slot);
}

function requestedInventories(request) {
  return [request.srcInfo?.inventoryId, request.dstInfo?.inventoryId, request.dstInventoryId,
    ...(request.swapInfos ?? []).flatMap(row => [row.dstInfo?.inventoryId, row.newInventoryId])];
}
function touchesStash(request) { return requestedInventories(request).some(isStash); }
function reject(reason) {
  throw Object.assign(new Error(reason), {code:'INVENTORY_MOVE_REJECTED'});
}

function initialize(db) {
  // A missing row means one free page, including all pre-upgrade characters.
  db.exec(`CREATE TABLE IF NOT EXISTS character_stash_pages(
    character_id TEXT PRIMARY KEY REFERENCES characters(id) ON DELETE CASCADE,
    page_count INTEGER NOT NULL CHECK(page_count BETWEEN 1 AND ${pageIds.length})
  ) STRICT;`);
}
function owned(db, characterId) {
  const row = db.prepare('SELECT page_count FROM character_stash_pages WHERE character_id=?').get(characterId);
  return pageIds.slice(0, row?.page_count ?? 1);
}
function requireOwned(db, characterId, request) {
  const pages = owned(db, characterId);
  if (requestedInventories(request).some(id => isStash(id) && !pages.includes(id))) {
    reject('Stash page has not been purchased');
  }
}

function purchase(db, character, request, commit) {
  if (!db.isTransaction) throw new Error('Stash purchase requires a Store transaction');
  const pages = owned(db, character.id);
  const id = request.buyInventoryId;
  if (!isStash(id) || id === pageIds[0]) reject('Invalid stash page');
  // No nonce in 521. A repeated absolute ID is idempotent across restarts.
  if (pages.includes(id)) return {changed:false, pageCount:pages.length, paid:0};
  if (id !== pageIds[pages.length]) reject('Stash pages must be purchased in order');
  const paid = prices[pages.length];
  const {planGoldPayment} = require('./local-gold.cjs');
  const updates = planGoldPayment({...character, stashPageIds:pages}, paid,
    {failure:'FAIL_SHOP_ITEM_SHORTAGE_CURRENCY'});
  commit(updates);
  const write = db.prepare(`INSERT INTO character_stash_pages(character_id,page_count)
    VALUES(?,?) ON CONFLICT(character_id) DO UPDATE SET page_count=excluded.page_count
    WHERE page_count=excluded.page_count-1`).run(character.id, pages.length + 1);
  if (write.changes !== 1) throw new Error('Stash ownership changed during payment');
  return {changed:true, pageCount:pages.length+1, paid};
}

module.exports = {pageIds, sqlIds, prices, isStash, storageKey, touchesStash,
  initialize, owned, requireOwned, purchase};
