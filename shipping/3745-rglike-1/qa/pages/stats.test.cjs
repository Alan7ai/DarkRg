'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const handlers = require('../../runtime/lower-floor-3744/backend/src/app/pages-stats.cjs');
const schema = loadSchema(path.resolve(__dirname, '../../research/evidence/descriptors'));
const codec = new Codec(schema);
const commands = schema.enums['DC.Packet.PacketCommand'].values;
const app = Object.freeze({
  generic: schema.enums['DC.Packet.PacketResult'].values,
  get store() { assert.fail('No player lookup or adventure-result replay for these queries'); }
});
const context = Object.freeze({accountId: 'local', selectedCharacter: 'self', worldSessionId: 'adventure'});

function exchange(id, input = {}) {
  const name = Object.keys(handlers).find(key => commands[key] === id);
  const reply = name.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
  assert.equal(commands[reply], id + 1);
  const req = 'DC.Packet.S' + name;
  const res = 'DC.Packet.S' + reply;
  const request = codec.decode(req, codec.encode(req, input));
  const body = handlers[name]({app, context, request, name});
  return codec.decode(res, codec.encode(res, body));
}

test('only read queries are handled here, leaving adventure results and paid unlocks alone', () => {
  assert.deepEqual(Object.keys(handlers).map(k => commands[k]).sort((a, b) => a - b),
    [56, 71, 73, 75, 80, 10080]);
});

test('empty stats echo the filters without inventing scores or a previous placement', () => {
  const filters = {seasonId: 'season', gameType: 3, dungeonIdTag: 'Id.Dungeon.Ruins.Normal'};
  assert.deepEqual(exchange(56, filters), filters);
  assert.deepEqual(exchange(56), {seasonId: '', gameType: 0, dungeonIdTag: ''});
  assert.deepEqual(exchange(71), {result: 12});
});

test('arena history is empty and no matching game or winning team is reported', () => {
  assert.deepEqual(exchange(73), {result: 1, pageIndex: 0, maxPageCount: 0});
  assert.deepEqual(exchange(73, {pageIndex: 3, gameType: 7}), {result: 1, pageIndex: 3, maxPageCount: 0});
  assert.deepEqual(exchange(73, {pageIndex: -1}), {result: 10});
  assert.deepEqual(exchange(75, {historyIndex: 19, gameType: 7}), {result: 12, historyIndex: 19, gameType: 7});
});

test('unknown content has no open status and an empty acknowledgement cannot expose other players', () => {
  assert.deepEqual(exchange(80, {toggleContentType: 42}), {result: 12, toggleContentType: 42});
  assert.deepEqual(exchange(10080, {
    accountId: 'other', characterId: 'foreign', originNickname: 'foreign', callbackType: 1,
    reportId: 'report', hIds: ['id'], blob: [1, 2, 3], blobTagName: 'test'
  }), {});
});
