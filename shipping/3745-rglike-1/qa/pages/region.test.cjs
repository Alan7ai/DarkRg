'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {fixture, enter} = require('./lobby-fixture.cjs');

const dungeonIdTag = 'Id.Dungeon.Ruins.Normal';
const selection = {gameTypeIndex: 3, dungeonIdTag, gearPoolIndex: 0};
const registration = {mode: 1, gameType: 3, dungeonIdTag, gearPoolIndex: 0, isRandomMatchmaking: 0};

test('Ordinary lobby confirms East Asia for all local selections and logs the original requests', async t => {
  const {app, db, audit, connect} = await fixture(t);
  const {socket, exchange} = await connect();
  try {
    const {role} = await enter(app, exchange);
    const writes = () => db.prepare('SELECT total_changes() AS n').get().n;
    const before = writes();
    // Replay 003119 up to the blocked Start, without the player's manual
    // switch back to 8. Check repeated choices and protobuf boundaries too.
    const regions = [5, 6, 8, 1, 2, 5, 5, 3, 4, 7, 9, 10, 11, 12, 0xffffffff, 0, undefined, 5];
    for (const region of regions) {
      const [reply, alive, reverse] = await exchange([[47, region === undefined ? {} : {region}], [1], [6]]);
      assert.deepEqual(reply, {result: app.generic.SUCCESS, region: 8});
      assert.deepEqual([alive, reverse], [{}, {}]);
    }
    const [map, merchants, current] = await exchange([[45], [1351], [43]]);
    assert.deepEqual(map, {});
    assert.ok(merchants.merchantList.length > 0);
    assert.deepEqual(current, role);
    assert.equal(writes(), before);
    const events = audit();
    assert.deepEqual(events.filter(e => e.event === 'tcp_message' && e.requestCommand === 47)
      .map(e => e.requestRegion), regions);
    assert.equal(events.filter(e => e.event === 'tcp_connected').length, 1);
    assert.deepEqual(events.filter(e => ['tcp_closed', 'tcp_socket_error', 'tcp_protocol_error'].includes(e.event)), []);
  } finally { socket.destroy(); }
});

for (const [label, regions, match] of [
  ['a registration using the confirmed region', [5, 6, 8, 1, 2], {region: 8}],
  ['a stale registration using the requested region', [8, 5], {region: 5}],
  ['no region selection or field', [], {}],
]) {
  test('Local match admission and server notification after ' + label, async t => {
    const {app, db, connect} = await fixture(t);
    const {socket, exchange} = await connect();
    try {
      const {role} = await enter(app, exchange);
      const results = app.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values;
      // Supply only the world assignment. Admission, session storage and
      // the ordered TCP response and notification run through the service.
      const world = {endpoint: {host: '127.0.0.1', port: 18081}, serviceUrl: 'http://127.0.0.1:18080'};
      const assignments = [];
      app.worldService = {assignmentFor(input) { assignments.push(input); return world; }};
      const [selected] = await exchange([[51, selection]]);
      assert.deepEqual(selected, {result: app.generic.SUCCESS, ...selection});
      for (const region of regions) {
        const [reply] = await exchange([[47, {region}]]);
        assert.deepEqual(reply, {result: app.generic.SUCCESS, region: 8});
      }
      const request = {...registration, ...match};
      const [badMode, badDungeon] = await exchange([
        [751, {...request, mode: 2}], [751, {...request, dungeonIdTag: 'Id.Dungeon.Crypts.Normal'}],
      ]);
      assert.deepEqual(badMode, {result: results.FAIL});
      assert.deepEqual(badDungeon, {result: results.FAIL_CONTENT_NOT_ALLOWED_FOR_MATCHING});
      assert.deepEqual(assignments, []);
      const [accepted, server] = await exchange([[751, request]], [752, 753]);
      assert.deepEqual(accepted, {result: results.SUCCESS, contentId: dungeonIdTag});
      assert.deepEqual(assignments, [{contentId: dungeonIdTag}]);
      assert.equal(server.ip, world.endpoint.host);
      assert.equal(server.port, world.endpoint.port);
      assert.equal(server.serviceUrl, world.serviceUrl);
      assert.equal(server.accountId, role.characterDataBase.accountId);
      assert.deepEqual(db.prepare('SELECT id, account_id, character_id, content_id FROM world_sessions').all()
        .map(row => ({...row})), [{id: server.sessionId, account_id: server.accountId,
          character_id: role.characterDataBase.characterId, content_id: dungeonIdTag}]);
    } finally { socket.destroy(); }
  });
}

test('Region and match requests still require login', async t => {
  const {connect, frame, db, audit} = await fixture(t);
  for (const request of [[47, {region: 5}], [751, {...registration, region: 5}]]) {
    const {socket, stream} = await connect();
    try {
      socket.write(frame(request));
      assert.equal((await stream.next()).done, true);
    } finally { socket.destroy(); }
  }
  assert.deepEqual(audit().filter(e => e.event === 'tcp_protocol_error').map(e => e.error),
    ['Local login required', 'Local login required']);
  assert.equal(db.prepare('SELECT count(*) AS n FROM sessions').get().n, 0);
  assert.equal(db.prepare('SELECT count(*) AS n FROM world_sessions').get().n, 0);
});
