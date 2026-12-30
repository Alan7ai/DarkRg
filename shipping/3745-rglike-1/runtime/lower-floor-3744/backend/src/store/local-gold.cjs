'use strict';

// These planners never mutate the loaded character. Commit their rows together
// with the purchase/sale in the owning Store transaction after encoding the reply.
const {BAG_WIDTH, BAG_HEIGHT, STASH_WIDTH, STASH_HEIGHT, STASH_ID, cells, shape, storageKey, supportedInventory} =
  require('./inventory-rules.cjs');
const {goldContainers, goldItemId, materialChanges, refuse} = require('./jeweler-affixes.cjs');
const stackLimit = shape(goldItemId).maxCount;

function canonicalId(itemId) {
  return typeof itemId === 'string' ? itemId.replace(/^ItemData:/, 'DesignDataItem:') : '';
}

function goldCapacity(itemId) {
  const id = canonicalId(itemId);
  return id === goldItemId ? stackLimit : goldContainers.get(id) ?? 0;
}

function locations(character, inventoryIds, failure) {
  const owned = [2, ...(character.stashPageIds ?? [STASH_ID])];
  const ids = inventoryIds ?? owned;
  if (!Array.isArray(ids) || new Set(ids).size !== ids.length ||
      ids.some(id => !owned.includes(id) || id === 3 || !supportedInventory(id))) refuse(failure);
  return ids;
}

function balances(character, ids, failure) {
  const rows = [];
  for (const {id, payload, slot} of character.items) {
    const capacity = goldCapacity(payload.itemId);
    if (!capacity || !ids.includes(payload.inventoryId)) continue;
    const container = canonicalId(payload.itemId) !== goldItemId;
    const count = container ? payload.itemContentsCount ?? 0 : payload.itemCount;
    if (!Number.isSafeInteger(count) || count > capacity ||
        (container ? count < 0 || payload.itemCount !== 1 : count < 1 || (payload.itemContentsCount ?? 0) !== 0) ||
        (payload.itemUniqueId !== undefined && String(payload.itemUniqueId) !== id) ||
        (slot !== undefined && slot !== storageKey(payload.inventoryId, payload.slotId ?? 0))) refuse(failure);
    rows.push({id, payload, container, count, capacity});
  }
  return rows;
}

function goldBalance(character, {inventoryIds, failure = 'FAIL_GENERAL'} = {}) {
  return balances(character, locations(character, inventoryIds, failure), failure)
    .reduce((sum, row) => sum + row.count, 0);
}

function planGoldPayment(character, amount, {requested, inventoryIds, failure = 'FAIL_GENERAL'} = {}) {
  if (!Number.isSafeInteger(amount) || amount < 1) refuse(failure);
  const ids = locations(character, inventoryIds, failure);
  const rows = balances(character, ids, failure);
  if (requested === undefined) {
    // Only operations without a client payment list may choose the source.
    requested = [];
    let remaining = amount;
    rows.sort((a,b) => a.container - b.container ||
      ids.indexOf(a.payload.inventoryId) - ids.indexOf(b.payload.inventoryId) || a.count - b.count);
    for (const row of rows) {
      if (!row.count) continue;
      const take = Math.min(remaining, row.count);
      requested.push({itemUniqueId: row.id, [row.container ? 'itemContentsCount' : 'itemCount']: take});
      remaining -= take;
      if (!remaining) break;
    }
    if (remaining) refuse(failure);
  }
  return materialChanges({...character, items: rows}, null, requested, [{itemId: goldItemId, count: amount}],
    shape, {failure, maxRows: rows.length});
}

// A coin stack occupies one cell. Reserve all cells of every other item,
// including the non-anchor cells of containers and large equipment.
function freeSlots(character, ids, hints, failure) {
  const empty = new Map(ids.map(id => [id, new Set(Array.from({length:
    id === 2 ? BAG_WIDTH * BAG_HEIGHT : STASH_WIDTH * STASH_HEIGHT}, (_, index) => index))]));
  for (const {payload} of character.items) {
    const slots = empty.get(payload.inventoryId);
    if (!slots) continue;
    try {
      for (const slot of cells(payload.slotId ?? 0, shape(payload.itemId), payload.inventoryId)) {
        if (!slots.delete(slot)) refuse(failure);
      }
    } catch (error) {
      if (error.code === 'INVENTORY_MOVE_REJECTED') refuse(failure);
      throw error;
    }
  }
  const result = [];
  for (const hint of hints) {
    const {inventoryId, slotId = 0} = hint;
    if (String(hint.itemUniqueId ?? 0) === '0' && empty.get(inventoryId)?.delete(slotId)) {
      result.push({inventoryId, slotId});
    }
  }
  for (const [inventoryId, slots] of empty) for (const slotId of slots) result.push({inventoryId, slotId});
  return result;
}

function planGoldCredit(character, amount, {allocateItemId, inventoryIds, hints = [], failure = 'FAIL_GENERAL'} = {}) {
  if (!Number.isSafeInteger(amount) || amount < 1 || !Array.isArray(hints) ||
      hints.some(hint => !hint || typeof hint !== 'object')) refuse(failure);
  const ids = locations(character, inventoryIds, failure);
  if (inventoryIds === undefined) ids.push(ids.shift()); // use stash before backpack
  const rows = balances(character, ids, failure);
  // Client locations are preferences only. Never accept a value, capacity or
  // new identity from the request, even when the player sold the last item.
  const preference = new Map(hints.map((hint, i) => [String(hint.itemUniqueId ?? 0), i]));
  const rank = row => preference.get(row.id) ?? hints.length;
  rows.sort((a,b) => rank(a) - rank(b) || b.container - a.container ||
    ids.indexOf(a.payload.inventoryId) - ids.indexOf(b.payload.inventoryId));
  const updates = [], inserts = [];
  let remaining = amount;
  for (const {id, payload, count, capacity, container} of rows) {
    const add = Math.min(remaining, capacity - count);
    if (!add) continue;
    updates.push({id, payload: {...payload, [container ? 'itemContentsCount' : 'itemCount']: count + add}});
    remaining -= add;
    if (!remaining) return {updates, inserts};
  }
  const slots = freeSlots(character, ids, hints, failure);
  if (remaining > slots.length * stackLimit || typeof allocateItemId !== 'function') refuse(failure);
  const reserved = new Set(character.items.map(item => item.id));
  for (const {inventoryId, slotId} of slots) {
    const id = allocateItemId(reserved);
    if (typeof id !== 'string' || !/^[1-9][0-9]{0,18}$/.test(id) || reserved.has(id) ||
        BigInt(id) <= 0x7fffffffn || BigInt(id) > 0x7fffffffffffffffn) refuse(failure);
    reserved.add(id);
    const itemCount = Math.min(remaining, stackLimit);
    inserts.push({id, slot: storageKey(inventoryId, slotId),
      payload: {itemId: goldItemId, itemUniqueId: id, inventoryId, slotId, itemCount}});
    remaining -= itemCount;
    if (!remaining) break;
  }
  return {updates, inserts};
}

function goldMerchantResult(updates, inserts = []) {
  return {
    insertItems: inserts.map(row => row.payload),
    updateItems: updates.filter(row => row.payload !== null).map(row => row.payload),
    deleteUniqueIds: updates.filter(row => row.payload === null).map(row => BigInt.asIntN(64, BigInt(row.id))),
  };
}

module.exports = {goldItemId, goldContainers, goldCapacity, goldBalance, planGoldPayment, planGoldCredit, goldMerchantResult};
