'use strict';

const assert = require('node:assert/strict');

function starterIds(prepared) {
    const {items, rglike} = prepared;
    const ids = items.map(item => item.id);
    assert.deepEqual(items.map(({slot, payload}) => [
        payload.itemId, payload.inventoryId, slot, payload.slotId, payload.itemCount,
    ]), [
        ['DesignDataItem:Id_Item_BattleAxe_1001', 3, 10, 10, 1],
        ['DesignDataItem:Id_Item_Torch_1001', 3, 8, 8, 1],
        ['DesignDataItem:Id_Item_Torch_1001', 3, 9, 9, 1],
        ['DesignDataItem:Id_Item_HealingPotion_1001', 3, 15, 15, 3],
    ]);
    assert.equal(rglike.version, 2);
    assert.deepEqual(ids, [rglike.starterItemUniqueId, ...rglike.starterConsumableUniqueIds]);
    assert.deepEqual(items.map(item => item.payload.itemUniqueId), ids);
    assert.equal(new Set(ids).size, ids.length);
    return ids;
}

module.exports = {starterIds};
