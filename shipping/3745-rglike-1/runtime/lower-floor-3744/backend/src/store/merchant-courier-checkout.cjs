'use strict';

const {BAG_WIDTH, BAG_HEIGHT, STASH_ID, STASH_WIDTH, STASH_HEIGHT, placement, storageKey} = require('./inventory-rules.cjs');
const {temporaryNativeItemId} = require('./native-item-identity.cjs');
const {refuse} = require('./jeweler-affixes.cjs');
const {planGoldPayment} = require('./local-gold.cjs');
const fees = require('../../config/courier-fees.v1.json');
const sellBackGoldByAsset = new Map(Object.entries(fees.sellBackGoldByAsset));

const wireGoldItemId = 'ItemData:Id_Item_GoldCoins';
const noSpace = 'FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED';

function expressPrice(payload) {
  const asset = payload.itemId.slice(payload.itemId.indexOf(':') + 1);
  // Keep the minimum charge for shippable items absent from the native
  // sellback catalog, so every selected parcel has a price.
  const sellBack = sellBackGoldByAsset.get(asset) ?? 0;
  const unitFee = Math.max(fees.minimumDeliveryCharge,Math.trunc(sellBack*fees.deliveryMagnification));
  return {itemId:wireGoldItemId, amount:unitFee * payload.itemCount};
}

function placeParcel(inventory,item,hint) {
  const deliveryLocations = [[2,BAG_WIDTH*BAG_HEIGHT],
    ...(inventory.stashPageIds ?? [STASH_ID]).map(id => [id,STASH_WIDTH*STASH_HEIGHT])];
  for (const [inventoryId, size] of deliveryLocations) {
    const suggested = hint?.slotId ?? 0;
    const preferred = hint?.inventoryId === inventoryId && Number.isInteger(suggested) &&
      suggested >= 0 && suggested < size ? suggested : null;
    const slots = Array.from({length:size}, (_, slot) => slot).filter(slot => slot !== preferred);
    if (preferred !== null) slots.unshift(preferred);
    for (const slot of slots) {
      try {
        placement(inventory,item,inventoryId,slot);
      } catch (error) {
        if (error.code === 'INVENTORY_MOVE_REJECTED') continue;
        throw error;
      }
      item.slot = storageKey(inventoryId,slot);
      item.payload.inventoryId = inventoryId;
      item.payload.slotId = slot;
      return;
    }
  }
  refuse(noSpace);
}

function planExpressClaim(character, rows, request, allocateItemId) {
  const payloads = rows.map(row => JSON.parse(row.payload));
  const amount = payloads.reduce((total, payload) => total + expressPrice(payload).amount, 0);
  const payment = planGoldPayment(character, amount, {
    requested:request.dealItemList ?? [], failure:'FAIL_EXPRESS_SHORTAGE_AMOUNT'});
  const paid = new Map(payment.map(({id,payload}) => [id,payload]));
  const inventory = {...character, items:character.items.filter(({id}) => paid.get(id) !== null)
    .map(item => ({...item,payload:paid.get(item.id) ?? item.payload}))};
  const unavailable = new Set(character.items.map(item => item.id));
  const reserved = new Set([...unavailable,...rows.map(row => row.native_id)]);
  const destinations = request.merchantSlotInfo ?? [];
  const hintsById = new Map(destinations.map(hint => [String(hint.itemUniqueId ?? '0'),hint]));
  const claims = [];
  for (const [index, row] of rows.entries()) {
    const payload = payloads[index];
    const indexedHint = destinations.length === rows.length ? destinations[index] : undefined;
    const hint = hintsById.get(row.ticket) ?? hintsById.get(row.native_id) ??
      (String(indexedHint?.itemUniqueId ?? '0') === '0' ? indexedHint : undefined);
    const id = temporaryNativeItemId(row.native_id) ? allocateItemId(reserved) : row.native_id;
    if (unavailable.has(id)) refuse(noSpace);
    unavailable.add(id);
    reserved.add(id);
    const item = {id,payload:{...payload,itemUniqueId:id}};
    placeParcel(inventory,item,hint);
    inventory.items.push(item);
    claims.push(item);
  }
  return {payment,claims};
}

module.exports = {expressPrice,planExpressClaim};
