'use strict';

const {reject, supportedInventory} = require('./inventory-rules.cjs');
const {goldCapacity, goldContainers, goldItemId} = require('./local-gold.cjs');

const designId = itemId => itemId.replace(/^ItemData:/, 'DesignDataItem:');
function contents(item, container) {
  const p = item.payload;
  if (!supportedInventory(p.inventoryId) || p.inventoryId === 3 ||
      (p.itemUniqueId !== undefined && String(p.itemUniqueId) !== item.id)) {
    reject('Invalid gold transfer identity or location');
  }
  const amount = container ? p.itemContentsCount ?? 0 : p.itemCount;
  if (!Number.isSafeInteger(amount) || amount < (container ? 0 : 1) ||
      amount > goldCapacity(p.itemId) ||
      (container ? p.itemCount !== 1 : (p.itemContentsCount ?? 0) !== 0)) {
    reject('Invalid gold stack or container balance');
  }
  return amount;
}

// The Store resolves both identities and their exact locations in one transaction.
// 509 has no amount. 515 supplies a count. A box is always one SItem, including
// when empty. Different loot states do not change the currency stored inside it.
function planGoldContainerMerge(src, dst, count) {
  const target = designId(dst.payload.itemId);
  if (!goldContainers.has(target)) return null;
  const source = designId(src.payload.itemId);
  const fromContainer = goldContainers.has(source);
  if (src.id === dst.id || (!fromContainer && source !== goldItemId)) {
    reject('Gold containers accept only gold');
  }
  const available = contents(src, fromContainer);
  const balance = contents(dst, true);
  const capacity = goldCapacity(target);
  const requested = count === undefined ? available : count;
  if (!Number.isSafeInteger(requested) || requested < 1 || requested > available) {
    reject('Invalid gold transfer amount');
  }
  const transferred = Math.min(requested, capacity - balance);
  if (!transferred) reject('Gold container is full');
  const remaining = available - transferred;
  const outgoing = fromContainer ? {...src.payload, itemContentsCount: remaining} :
    remaining ? {...src.payload, itemCount: remaining} : null;
  return {
    updates: [
      {id: src.id, payload: outgoing},
      {id: dst.id, payload: {...dst.payload, itemContentsCount: balance + transferred}},
    ],
    log: {source, target, transferred, remaining, balance: balance + transferred, capacity},
  };
}

module.exports = {planGoldContainerMerge};
