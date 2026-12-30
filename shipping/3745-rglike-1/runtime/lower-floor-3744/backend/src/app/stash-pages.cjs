'use strict';
const {MAX_FRAME_BYTES, HEADER_BYTES} = require('../protocol/frame.cjs');

// Keep the primary page on the previously observed field 10. The repeated
// field 11 can represent an owned but empty purchased page. Each item is
// sent once in 44. The dedicated 552 response uses its own flat item list.
function characterStorage(pages, storage) {
  return {
    CharacterStorageItemList: storage.filter(item => item.inventoryId === pages[0]),
    CharacterStorageInfos: pages.slice(1).map(inventoryId => ({
      inventoryId, storageStatus:1,
      CharacterStorageItemList:storage.filter(item => item.inventoryId === inventoryId)
    }))
  };
}

function expand(app, context, request, answer, postNotifications) {
  const {accountId, selectedCharacter:id} = context;
  if (!id) throw Object.assign(new Error('Local character selection required'), {status:409});
  let result = app.generic.SUCCESS;
  let outcome, reason = null;
  const message = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
  let body;
  const prepareRefresh = () => {
    const character = app.store.getCharacter(accountId, id);
    body = app.codec.encode(message, app.lobbyCharacterInfo(accountId, character));
    if (body.length + HEADER_BYTES > MAX_FRAME_BYTES) throw new Error('Stash refresh exceeds frame size');
  };
  try {
    outcome = app.store.expandStorage(accountId, id, request, prepareRefresh);
  } catch (error) {
    if (error.code !== 'INVENTORY_MOVE_REJECTED' && !error.jewelerResult) throw error;
    result = app.generic[error.jewelerResult] ?? app.generic.FAIL_GENERAL;
    reason = error.message;
    outcome = {changed:false, paid:0, pageCount:app.store.stashPageIds(accountId,id).length};
    prepareRefresh();
  }
  answer('INVENTORY_EXPAND_STORAGE_RES', {result});
  postNotifications.push({commandId:app.commands.S2C_LOBBY_CHARACTER_INFO_RES, message, body});
  return {type:'inventory_move', action:'expandStorage', buyInventoryId:request.buyInventoryId ?? 0,
    accepted:reason === null, reason, ...outcome};
}

// 526 replaces an entry in field 11. The primary stash is sent in field
// 10, so it needs the native 44 refresh after its 526 acknowledgement.
function sort(app, context, request, toWire) {
  const {accountId, selectedCharacter:id} = context;
  const inventoryId = request.inventoryId ?? 0;
  const response = 'DC.Packet.SS2C_INVENTORY_SORT_RES';
  const result = app.schema.enums[response+'.RESULT_INVENTORY_SORT'].values;
  const operation = {type:'inventory_move', action:'sortStorage', inventoryId};
  function failed(code, reason) {
    return {body:app.codec.encode(response, {result:code, inventoryId}), postNotifications:[],
      operation:{...operation, accepted:false, changed:false, reason}};
  }
  if (!id) return failed(result.FAIL_INVALID_INVENTORY, 'No character selected');
  try {
    const postNotifications = [];
    const {body, moved, count} = app.store.sortStorage(accountId, id, inventoryId, rows => {
      const sortedItems = rows.map(row => toWire({...row, slot:row.payload.slotId ?? 0}));
      const data = app.codec.encode(response, {result:result.OK, inventoryId, sortedItems});
      if (data.length + HEADER_BYTES > MAX_FRAME_BYTES) throw new Error('Sort response exceeds frame limit');
      if (inventoryId === 4) {
        const character = app.store.getCharacter(accountId, id);
        const message = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
        const update = app.codec.encode(message, app.lobbyCharacterInfo(accountId, character));
        if (update.length + HEADER_BYTES > MAX_FRAME_BYTES) throw new Error('Stash refresh exceeds frame limit');
        postNotifications.push({commandId:app.commands.S2C_LOBBY_CHARACTER_INFO_RES, message, body:update});
      }
      return data;
    });
    return {body, postNotifications, operation:{...operation, accepted:true, changed:moved>0, moved, count}};
  } catch (error) {
    // sortStorage rolls back the entire page before a refusal is sent.
    const code = error.code === 'INVALID_STASH_PAGE' ? result.FAIL_INVALID_INVENTORY : result.FAIL;
    return failed(code, error.code ?? error.message.slice(0,128));
  }
}

module.exports = {characterStorage, expand, sort};
