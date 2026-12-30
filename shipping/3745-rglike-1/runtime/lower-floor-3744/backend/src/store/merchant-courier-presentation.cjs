'use strict';

const {shape} = require('./inventory-rules.cjs');
const {expressPrice} = require('./merchant-courier-checkout.cjs');

const STOCK_INVENTORY_ID = 41;
const STOCK_WIDTH = 12;
const STOCK_HEIGHT = 150;
// Local parcels stay pending until claimed. Give the native merchant a
// positive remaining time for this list display so it enables checkout.
const DISPLAY_REMAINING_MS = 24 * 60 * 60 * 1000;

function firstFreeSlot(occupied, {width, height}) {
  for (let row = 0; row <= STOCK_HEIGHT - height; row++) {
    for (let col = 0; col <= STOCK_WIDTH - width; col++) {
      const slot = row * STOCK_WIDTH + col;
      const footprint = [];
      for (let y = 0; y < height; y++) {
        for (let x = 0; x < width; x++) footprint.push(slot + y * STOCK_WIDTH + x);
      }
      if (footprint.every(cell => !occupied.has(cell))) {
        for (const cell of footprint) occupied.add(cell);
        return slot;
      }
    }
  }
  return null;
}

function merchantCourierList(rows) {
  const occupied = new Set();
  const offers = [];
  for (const {ticket, payload:serialized} of rows) {
    const payload = JSON.parse(serialized);
    const slotId = firstFreeSlot(occupied, shape(payload.itemId));
    // Overflow remains pending and can be shown after the player claims items.
    if (slotId === null) continue;
    const prices = [expressPrice(payload)];
    offers.push({expressUniqueId:ticket,
      itemInfo:{...payload, itemUniqueId:ticket, inventoryId:STOCK_INVENTORY_ID, slotId},
      originPriceList:prices, salePriceList:prices, remainExpiredTimeMS:DISPLAY_REMAINING_MS});
  }
  return offers;
}

module.exports = {merchantCourierList};
