'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const src = path.join(root, 'runtime/lower-floor-3744/backend/src');
const handlers = require(path.join(src, 'app/pages-social.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {Codec} = require(path.join(src, 'protocol/codec.cjs'));
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const codec = new Codec(schema);
const commands = schema.enums['DC.Packet.PacketCommand'].values;
const app = Object.freeze({generic: schema.enums['DC.Packet.PacketResult'].values});
const context = Object.freeze({accountId: 'local', selectedCharacter: 'fighter'});

function check(id, input, expected) {
  const name = Object.keys(handlers).find(key => commands[key] === id);
  assert.ok(name, 'missing request ' + id);
  const response = name.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
  assert.equal(commands[response], id + 1);
  const req = 'DC.Packet.S' + name;
  const res = 'DC.Packet.S' + response;
  const request = Object.freeze(codec.decode(req, codec.encode(req, input)));
  const body = handlers[name]({app, context, request, name});
  assert.deepEqual(body, expected, name);
  // Empty repeated fields disappear on the wire. Explicit counters and loopFlag must survive.
  const decoded = codec.decode(res, codec.encode(res, body));
  for (const [key, value] of Object.entries(expected)) {
    if (Array.isArray(value)) decoded[key] ??= [];
  }
  assert.deepEqual(decoded, expected, response);
}

test('3745 social handlers exclude invitations, votes, chat and hall mutations', () => {
  assert.deepEqual(Object.keys(handlers).map(name => commands[name]).sort((a, b) => a - b),
    [940, 942, 944, 1651, 3201, 3203, 3205, 3207, 3230, 3250, 3254, 3256, 3280, 3300, 3302, 3304]);
});

test('3745 empty friend pages, completed online list, missing names and no KARMA votes', () => {
  const counts = {friendInfoList: [], lobbyLocateCount: 0, dungeonLocateCount: 0};
  check(940, {}, {...counts, pageIndex: 0, totalFriendCount: 0});
  check(940, {pageIndex: 3, pageCapacity: 10}, {...counts, pageIndex: 3, totalFriendCount: 0});
  check(942, {}, {...counts, loopFlag: 0, totalUserCount: 0});
  check(944, {originalNickName: 'Other'}, {result: 201});
  check(944, {streamingModeNickName: 'Hidden'}, {result: 201});
  check(1651, {}, {
    matchInfos: [], currentTicketCount: 0, collectionStepCount: 0, maxCollectionCount: 0, maxTicketCount: 0,
  });
});

test('3745 empty channel does not admit a user or expose equipment and can be exited repeatedly', () => {
  check(3201, {}, {channels: []});
  check(3203, {channelIndex: 2}, {result: 1503});
  check(3207, {}, {loopFlag: 0, characters: []});
  check(3230, {accountId: 'local', characterId: 'fighter'}, {result: 320, equippedItems: []});
  check(3205, {}, {result: 1});
  check(3205, {}, {result: 1});
});

test('3745 hall browser preserves sort fields and returns no rooms, leases, or members', () => {
  check(3250, {}, {currentPage: 1, maxPage: 1, sortType: 0, sortMethod: 0, roomInfos: []});
  check(3250, {currentPage: 1, perPage: 10, sortType: 2, sortMethod: 6, filterInfos: [{filterType: 2, filter: 1}]},
    {currentPage: 1, maxPage: 1, sortType: 2, sortMethod: 6, roomInfos: []});
  const roomIndex = 9007199254740993n;
  check(3254, {roomIndex, password: 'ignored'}, {result: 1502});
  check(3256, {searchName: 'Hall'}, {result: 1502});
  check(3280, {}, {myHallInfos: [], rentInfos: []});
  for (const id of [3300, 3302, 3304]) check(id, {roomIndex}, {infos: []});
});
