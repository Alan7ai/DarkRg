'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const handlers = require('../../runtime/lower-floor-3744/backend/src/app/pages-market.cjs');
const schema = loadSchema(path.resolve(__dirname, '../../research/evidence/descriptors'));
const codec = new Codec(schema);
const commands = schema.enums['DC.Packet.PacketCommand'].values;
const app = Object.freeze({generic: schema.enums['DC.Packet.PacketResult'].values});
const context = Object.freeze({accountId: 'local', selectedCharacter: 'selected'});

// Exercise the actual wire fields without opening a database. Empty repeated
// fields are absent after decoding, while explicit zero flags must survive.
function exchange(name, input = {}) {
  const req = 'DC.Packet.S' + name;
  const reply = name.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
  const res = 'DC.Packet.S' + reply;
  assert.equal(commands[reply], commands[name] + 1);
  const request = codec.decode(req, codec.encode(req, input));
  const body = handlers[name]({app, context, request, name});
  return codec.decode(res, codec.encode(res, body));
}

test('empty marketplace terminates on one page for filtered and stale queries', () => {
  assert.deepEqual(exchange('C2S_MARKETPLACE_ENTER_REQ'), {result: 1});
  for (const currentPage of [undefined, 1, 0, -1, 2147483647]) {
    const page = currentPage === undefined ? {} : {currentPage};
    assert.deepEqual(exchange('C2S_MARKETPLACE_ITEM_LIST_REQ', {
      ...page, filterInfos: [{filterType: 1, filters: ['Sword']}], sortMethod: 2
    }), {currentPage: 1, maxPage: 1});
    assert.deepEqual(exchange('C2S_MARKETPLACE_MY_ITEM_LIST_REQ', {...page, perPage: 10}),
      {totalItemCount: 0, currentPage: 1});
  }
});

test('trade directory is empty and cannot grant membership or enter a missing channel', () => {
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_LIST_REQ'), {isTrader: 0});
  assert.deepEqual(exchange('C2S_TRADE_MEMBERSHIP_REQUIREMENT_REQ'), {});
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_SELECT_REQ', {index: 1}), {result: 133});
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_USER_LIST_REQ'), {loopFlag: 0});
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_CHAT_TEXT_RANGE_REQ', {beginIndex: 4294967295}), {});
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_EXIT_REQ'), {result: 140});
  assert.deepEqual(exchange('C2S_TRADE_CHANNEL_LIST_REQ'), {isTrader: 0});
});

test('order, payment, messaging and bilateral trade operations stay outside page handlers', () => {
  const ids = Object.keys(handlers).map(name => commands[name]).sort((a, b) => a - b);
  assert.deepEqual(ids, [2001, 2003, 2005, 2007, 2013, 2030, 3511, 3513, 3565]);
});
