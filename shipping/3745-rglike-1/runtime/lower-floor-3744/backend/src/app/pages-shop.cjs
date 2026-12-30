'use strict';

module.exports = {
    // No local offers, progression record or platform billing identity.
    C2S_SHOP_ITEM_LIST_REQ: () => ({loopFlag: 0, infos: []}),
    C2S_SHOP_RED_STONE_SHARD_INFO_REQ: () => ({infos: []}),
    // The refresh response has no fields. A local profile has no external
    // ledger to poll. Do not consume the access ID or issue a balance update.
    C2S_REFRESH_RED_STONE_SHARD_REQ: () => ({}),

    // CUSTOMIZE_INFO advertises no items. The check response has no fields.
    C2S_CUSTOMIZE_NEW_ITEM_CHECK_REQ: () => ({}),
    C2S_PLATFORM_LINK_INFO_LIST_REQ: () => ({infos: []}),
    C2S_PLATFORM_LINK_FAQ_URL_REQ: () => ({faqUrl: ''}),
    C2S_PLATFORM_LINK_SELECT_FAQ_URL_REQ: () => ({faqUrl: ''}),

    // Ping discovery requires a remote service. Lobby heartbeats are separate.
    C2S_PING_INFO_REQ: ({app}) => ({result: app.generic.FAIL_GENERAL}),

    // NEWS_ENDPOINT has no local articles, so a read receipt cannot be recorded.
    C2S_NEWS_READ_ARTICLE_REQ: ({app, request}) => ({
        result: request.latestArticleId ? app.generic.FAIL_GENERAL : app.generic.FAIL_NEWS_ZERO_LATEST_ARTICLE_ID,
    }),
};
