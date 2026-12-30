'use strict';

// Store.game_results contains adventure responses (82/83). It supplies neither
// a statType mapping nor ranked placements, scores or arena history.
module.exports = {
  C2S_USER_CHARACTER_GAME_STAT_INFO_REQ({request}) {
    const {seasonId = '', gameType = 0, dungeonIdTag = ''} = request;
    return {seasonId, gameType, dungeonIdTag, gameStats: []};
  },

  C2S_LAST_GAME_RESULT_REQ({app}) {
    return {result: app.generic.FAIL_NO_VALUE};
  },

  C2S_ARENA_RECENT_MATCH_REQ({app, request}) {
    const pageIndex = request.pageIndex ?? 0;
    if (pageIndex < 0) return {result: app.generic.FAIL_GENERAL};
    return {result: app.generic.SUCCESS, pageIndex, maxPageCount: 0, history: []};
  },

  C2S_ARENA_RECENT_MATCH_DETAIL_REQ({app, request}) {
    const {historyIndex = 0, gameType = 0} = request;
    return {result: app.generic.FAIL_NO_VALUE, historyIndex, gameType, users: []};
  },

  C2S_CONTENTS_OPEN_STATUS_REQ({app, request}) {
    // The dungeon directory does not establish a toggle schedule or expiry.
    return {result: app.generic.FAIL_NO_VALUE, toggleContentType: request.toggleContentType ?? 0};
  },

  // Common.proto declares an empty 10081. Never look up a requested player
  // or reflect report IDs, nicknames or opaque data from 10080.
  C2S_USER_CHARACTER_INFO_REQ() {
    return {};
  }
};
