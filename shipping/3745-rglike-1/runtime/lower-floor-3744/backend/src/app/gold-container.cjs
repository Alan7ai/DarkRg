'use strict';

const {isStash} = require('../store/stash-pages.cjs');
const {goldCapacity} = require('../store/local-gold.cjs');

// Use the same V2 item family as native loose loot for the stash UI.
// Keep the original SItem for persistence, world admission and capture.
function wireGoldItem(item) {
  if (!isStash(item.inventoryId) || !goldCapacity(item.itemId) ||
      !item.itemId.startsWith('DesignDataItem:')) return item;
  return {...item, itemId: item.itemId.replace(/^DesignDataItem:/, 'ItemData:')};
}

module.exports = {wireGoldItem};
