'use strict';

const {collectorAsset, merchantId} = require('../store/collector-sale.cjs');
const {wireGoldItem} = require('./gold-container.cjs');
const {HEADER_BYTES, MAX_FRAME_BYTES} = require('../protocol/frame.cjs');
const response = 'DC.Packet.SS2C_MERCHANT_STOCK_SELL_BACK_RES';
const refresh = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

function handleCollectorSale(app, context, request) {
  const {accountId, selectedCharacter:id} = context;
  const failed = (reason, detail) => ({
    body:app.codec.encode(response, {result:app.generic[reason] ?? app.generic.FAIL_GENERAL}),
    postNotifications:[],
    operation:{type:'collector_sale', accepted:false, reason, detail,
      merchant:request.merchantId?.slice(0, 96), count:request.sellBackInfos?.length ?? 0,
      sample:request.sellBackInfos?.slice(0, 3).map(row => ({
        tradeId:row.tradeId?.slice(0, 96), stock:String(row.stockUniqueId ?? 0)
      })), destinations:request.receivedInfos?.length ?? 0}
  });
  if (!id) return failed('FAIL_MERCHANT_SELL_BACK_INVALID_REQUEST', 'character');
  if (request.merchantId !== merchantId || !app.merchantAssets.includes(collectorAsset))
    return failed('FAIL_MERCHANT_SELL_BACK_INVALID_MERCHANT', 'merchant');
  try {
    return app.store.sellCollector(accountId, id, request, result => {
      // Encode both messages inside Store.tx so a bad persisted SItem or a
      // failed refresh cannot leave an acknowledged or partially applied sale.
      const character = app.store.getCharacter(accountId, id);
      // Keep the two inventory views in sync. givenItemIds has no destination
      // slot and remains the original trade resource identifier.
      const items = result.merchantResult;
      const body = app.codec.encode(response, {result:app.generic.SUCCESS, ...result, merchantResult:{
        ...items, insertItems:items.insertItems.map(wireGoldItem), updateItems:items.updateItems.map(wireGoldItem)
      }});
      const update = app.codec.encode(refresh, app.lobbyCharacterInfo(accountId, character));
      if (Math.max(body.length, update.length) + HEADER_BYTES > MAX_FRAME_BYTES)
        throw new Error('Collector reply exceeds the lobby frame limit');
      return {body, postNotifications:[{commandId:app.commands.S2C_LOBBY_CHARACTER_INFO_RES,
        message:refresh, body:update}]};
    });
  } catch (error) {
    return failed(error.jewelerResult ?? 'FAIL_GENERAL', error.saleDetail ?? error.code ?? error.message.slice(0, 128));
  }
}

module.exports = {handleCollectorSale};
