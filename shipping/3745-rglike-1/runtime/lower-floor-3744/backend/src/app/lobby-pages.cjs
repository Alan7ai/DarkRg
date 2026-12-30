'use strict';

// Page requests only reach this dispatcher after login and session validation.
// Each page supplies the payload for its own descriptor. Existing game handlers
// (including courier collection and the jeweler) take precedence.
const pages = {
  C2S_KNIGHT_PROGRAM_LINK_SELECT_REQ: ({app}) => ({result:app.generic.FAIL_NO_VALUE}),
  C2S_TRUSTED_ACCOUNT_INFO_REQ: ({app}) => ({result:app.generic.FAIL_NO_VALUE}),
  C2S_DLC_INSTALLED_CHECK_REQ: ({app,request}) => ({
    result:app.generic.FAIL_NO_VALUE, dlcType:request.dlcType ?? 0, dlcInstallInfos:[]
  }),
  // These four messages have no fields. There are no friend recovery
  // notifications outstanding in the single-profile service.
  C2S_FRIEND_ITEM_RECOVERED_NOT_CHECK_REQ: () => ({}),
  C2S_FRIEND_ITEM_RECOVERY_RECEIVE_NOT_CHECK_REQ: () => ({}),
};
for (const group of [
  require('./pages-merchant.cjs'), require('./pages-market.cjs'), require('./pages-season.cjs'),
  require('./pages-social.cjs'), require('./pages-shop.cjs'), require('./pages-stats.cjs')
]) {
  for (const [name, handler] of Object.entries(group)) {
    if (Object.hasOwn(pages, name)) throw Error('Duplicate lobby request ' + name);
    pages[name] = handler;
  }
}
Object.freeze(pages);

// Explicitly unavailable actions. Reply with a failure only when this build
// actually defines a result field. Never issue currency, equipment or progress
// in response to browsing. Unknown commands retain the original error path.
const unavailable = new Set([
  91,95,812,905,907,909,911,913,915,917,919,1001,1004,1007,1010,1020,1022,1028,1036,
  1369,1373,1402,1404,1406,1454,1456,1460,1462,1464,1482,1490,1504,1507,1511,
  1653,2011,2032,2034,2037,2051,2053,2055,2057,2061,2064,2067,
  2351,2353,2360,2362,2521,2550,2557,2560,2562,2564,2566,2705,2707,2709,2711,
  3073,3075,3078,3080,3082,3084,3220,3258,3282,3290,3320,3531,3533,3535,3551,
  3805,3809,3817,4002,4004,4006,4009,4011,4013,4015,4019,4203,4205,4207,4209,4213,
  10010,10012
]);

function pageReply(app, context, name, request) {
  if (Object.hasOwn(pages, name)) return pages[name]({app,context,name,request});
  if (!unavailable.has(app.commands[name])) return null;
  const suffix = name.slice(4).replace(/_REQ$/, '_RES');
  const message = app.schema.messages['DC.Packet.SS2C_' + suffix];
  if (message?.fields.some(field => field.name === 'result' && [5,13].includes(field.type))) {
    return {result:app.generic.FAIL_GENERAL};
  }
  return null;
}

module.exports = {pageReply, pages, unavailable};
