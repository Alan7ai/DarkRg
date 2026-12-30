'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const src = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend/src');
const handlers = require(path.join(src, 'app/pages-shop.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {Codec} = require(path.join(src, 'protocol/codec.cjs'));
const schema = loadSchema(path.resolve(__dirname, '../../research/evidence/descriptors'));
const codec = new Codec(schema);
const commands = schema.enums['DC.Packet.PacketCommand'].values;
const app = Object.freeze({generic: schema.enums['DC.Packet.PacketResult'].values});
const context = Object.freeze({state: 'authenticated'});

function check(id, name, input, expected) {
    const response = name.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
    assert.equal(commands[name], id);
    assert.equal(commands[response], id + 1);
    const req = 'DC.Packet.S' + name;
    const res = 'DC.Packet.S' + response;
    const request = Object.freeze(codec.decode(req, codec.encode(req, input)));
    const body = handlers[name]({app, context, request, name});
    assert.deepEqual(body, expected);
    // Empty repeated fields have no wire representation.
    const wire = Object.fromEntries(Object.entries(expected).filter(([,v]) => !Array.isArray(v) || v.length));
    assert.deepEqual(codec.decode(res, codec.encode(res, body)), wire);
}

test('shop and platform pages expose no products, platform IDs, or external links', () => {
    check(2502, 'C2S_SHOP_ITEM_LIST_REQ', {}, {loopFlag: 0, infos: []});
    check(2555, 'C2S_SHOP_RED_STONE_SHARD_INFO_REQ', {}, {infos: []});
    check(10605, 'C2S_PLATFORM_LINK_INFO_LIST_REQ', {}, {infos: []});
    check(10607, 'C2S_PLATFORM_LINK_FAQ_URL_REQ', {}, {faqUrl: ''});
    check(10609, 'C2S_PLATFORM_LINK_SELECT_FAQ_URL_REQ', {}, {faqUrl: ''});
});

test('shop refresh acknowledges once without returning an identifier or an invented balance', () => {
    assert.deepEqual(schema.messages['DC.Packet.SS2C_REFRESH_RED_STONE_SHARD_RES'].fields, []);
    for (const input of [{}, {accessId: 'offline-refresh-test'}])
        check(10650, 'C2S_REFRESH_RED_STONE_SHARD_REQ', input, {});
});

test('customization checks cannot add items or register purchase and linking handlers', () => {
    check(2331, 'C2S_CUSTOMIZE_NEW_ITEM_CHECK_REQ', {itemId: 'unknown'}, {});
    check(2331, 'C2S_CUSTOMIZE_NEW_ITEM_CHECK_REQ', {}, {});
    assert.equal(Object.keys(handlers).length, 9);
});

test('unavailable ping discovery and news receipts never imply success', () => {
    check(10690, 'C2S_PING_INFO_REQ', {}, {result: app.generic.FAIL_GENERAL});
    for (const input of [{}, {latestArticleId: 0n}]) {
        check(10713, 'C2S_NEWS_READ_ARTICLE_REQ', input, {result: app.generic.FAIL_NEWS_ZERO_LATEST_ARTICLE_ID});
    }
    check(10713, 'C2S_NEWS_READ_ARTICLE_REQ', {latestArticleId: 0xffffffffffffffffn}, {result: app.generic.FAIL_GENERAL});
});
