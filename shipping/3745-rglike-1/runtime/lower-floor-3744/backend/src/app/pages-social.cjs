'use strict';

// Single-profile browsing has no peers, active channels, or rented halls.
// Keep the native empty list and the native lookup failure distinct.
module.exports = {
  C2S_FRIEND_LIST_REQ: ({request}) => ({
    friendInfoList: [], pageIndex: request.pageIndex ?? 0,
    totalFriendCount: 0, lobbyLocateCount: 0, dungeonLocateCount: 0,
  }),
  C2S_FRIEND_LIST_ALL_REQ: () => ({
    friendInfoList: [], loopFlag: 0, totalUserCount: 0, lobbyLocateCount: 0, dungeonLocateCount: 0,
  }),
  C2S_FRIEND_FIND_REQ: ({app}) => ({result: app.generic.FAIL_FRIEND_FIND_NOT_FOUND}),
  C2S_KARMA_REPORT_LIST_REQ: () => ({
    matchInfos: [], currentTicketCount: 0, collectionStepCount: 0, maxCollectionCount: 0, maxTicketCount: 0,
  }),

  C2S_GATHERING_HALL_CHANNEL_LIST_REQ: () => ({channels: []}),
  C2S_GATHERING_HALL_CHANNEL_SELECT_REQ: ({app}) => ({result: app.generic.FAIL_GATHERING_HALL_INVALID_REQUEST}),
  C2S_GATHERING_HALL_CHANNEL_EXIT_REQ: ({app}) => ({result: app.generic.SUCCESS}),
  C2S_GATHERING_HALL_CHANNEL_USER_LIST_REQ: () => ({loopFlag: 0, characters: []}),
  C2S_GATHERING_HALL_TARGET_EQUIPPED_ITEM_REQ: ({app}) => ({
    result: app.generic.FAIL_GATHERING_HALL_NOT_FOUND_USER, equippedItems: [],
  }),
  C2S_GATHERING_HALL_ROOM_LIST_REQ: ({request}) => ({
    currentPage: Math.max(1, request.currentPage ?? 1), maxPage: 1,
    sortType: request.sortType ?? 0, sortMethod: request.sortMethod ?? 0, roomInfos: [],
  }),
  C2S_GATHERING_HALL_ROOM_SELECT_REQ: ({app}) => ({result: app.generic.FAIL_GATHERING_HALL_NOT_FOUND_ROOM}),
  // ROOM_SEARCH_RES has only a result, unlike ROOM_LIST_RES.
  C2S_GATHERING_HALL_ROOM_SEARCH_REQ: ({app}) => ({result: app.generic.FAIL_GATHERING_HALL_NOT_FOUND_ROOM}),
  C2S_GATHERING_HALL_MY_HALL_LIST_REQ: () => ({myHallInfos: [], rentInfos: []}),
  C2S_GATHERING_HALL_MY_HALL_PLAYER_LIST_REQ: () => ({infos: []}),
  C2S_GATHERING_HALL_MY_HALL_HALL_MASTER_LIST_REQ: () => ({infos: []}),
  C2S_GATHERING_HALL_MY_HALL_BANNED_LIST_REQ: () => ({infos: []}),
};
