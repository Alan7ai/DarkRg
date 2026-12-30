'use strict';

// This store has no listings, listing slots or payouts. Use the lobby's
// one-based empty page even for a stale page/filter from an earlier visit.
module.exports = {
  C2S_MARKETPLACE_ENTER_REQ: ({app}) => ({result: app.generic.SUCCESS}),
  C2S_MARKETPLACE_ITEM_LIST_REQ: () => ({
    itemInfos: [], currentPage: 1, maxPage: 1
  }),
  C2S_MARKETPLACE_MY_ITEM_LIST_REQ: () => ({
    myItemInfos: [], mySlotInfos: [], totalItemCount: 0,
    currentPage: 1, availableOrderIndexes: []
  }),

  // No local trade rooms or memberships. Member counts belong to channel
  // records. A stale client selection must not register the player as a trader.
  C2S_TRADE_CHANNEL_LIST_REQ: () => ({isTrader: 0, channels: []}),
  C2S_TRADE_CHANNEL_SELECT_REQ: ({app}) => ({result: app.generic.FAIL_CHAT_SELECT_NOT_EXISTS_ROOM}),
  C2S_TRADE_CHANNEL_EXIT_REQ: ({app}) => ({result: app.generic.FAIL_CHAT_EXIT_NOT_EXISTS_ROOM}),
  C2S_TRADE_CHANNEL_USER_LIST_REQ: () => ({loopFlag: 0, traders: []}),
  C2S_TRADE_CHANNEL_CHAT_TEXT_RANGE_REQ: () => ({chats: []}),
  C2S_TRADE_MEMBERSHIP_REQUIREMENT_REQ: () => ({requirements: []})
};
