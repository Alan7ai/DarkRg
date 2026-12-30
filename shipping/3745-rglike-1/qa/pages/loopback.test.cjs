'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const src = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend/src');
const {encodeFrame} = require(path.join(src, 'protocol/frame.cjs'));
const {fixture, enter} = require('./lobby-fixture.cjs');

// Keep an independent minimum set. A missing handler must not shrink this test.
const required = {
  merchant: [1367, 1371, 1376, 1450, 1452, 1466, 1495, 1500, 1502, 4017],
  market: [2001, 2003, 2005, 2007, 2013, 2030, 3511, 3513, 3565],
  season: [801, 805, 807, 809, 3801, 3803, 3807, 3811, 3813, 3815, 3819, 10641],
  social: [940, 942, 944, 1651, 3201, 3203, 3205, 3207, 3230, 3250, 3254, 3256, 3280, 3300, 3302, 3304],
  shop: [2331, 2502, 2555, 10605, 10607, 10609, 10650, 10690, 10713],
  stats: [56, 71, 73, 75, 80, 10080],
};
const otherQueries = [58, 61, 66, 10680, 10701];
const cockatrice = {merchantId: 'DesignDataMerchant:Id_Merchant_Cockatrice'};
const goldsmith = {merchantId: 'DesignDataMerchant:Id_Merchant_Goldsmith'};
const squire = {merchantId: 'DesignDataMerchant:Id_Merchant_Squire'};
const inputs = {
  56: {seasonId: 'S', dungeonIdTag: 'Id.Dungeon.Ruins.Normal', gameType: 3},
  73: {pageIndex: 2}, 75: {historyIndex: 8, gameType: 7}, 80: {toggleContentType: 42},
  801: {seasonId: 'S', sheetId: 'A', startIndex: 21, endIndex: 40},
  940: {pageIndex: 1, pageCapacity: 25}, 944: {originalNickName: 'Missing'},
  1450: squire, 1495: cockatrice, 1500: {pageIndex: 3, parcelsPerPage: 10}, 1502: {parcelIndex: 9},
  3250: {currentPage: 1, perPage: 20}, 3511: {currentPage: 1}, 3513: {currentPage: 1, perPage: 20},
  4017: {workshopId: 'Id_Workshop_ArmorySmithy'}, 10080: {characterId: 'other'},
  10650: {accessId: 'offline-refresh-test'},
  10680: {dlcType: 2}, 10713: {latestArticleId: 1n},
};

function pageIds(app) {
  const all = [];
  for (const [group, expected] of Object.entries(required)) {
    const handlers = require(path.join(src, 'app/pages-' + group + '.cjs'));
    const ids = Object.keys(handlers).filter(k => /^C2S_.*_REQ$/.test(k)).map(k => {
      assert.equal(typeof handlers[k], 'function', k);
      assert.ok(Number.isInteger(app.commands[k]), k);
      return app.commands[k];
    });
    for (const id of expected) assert.ok(ids.includes(id), group + ' missing ' + id);
    all.push(...ids);
  }
  assert.equal(new Set(all).size, all.length, 'duplicate page handler');
  return [...new Set([...all, ...otherQueries])];
}

test('Every advertised merchant can be revisited and unsupported actions cannot change the profile', async t => {
  const {app, db, connect, audit} = await fixture(t);
  const {socket, exchange} = await connect();
  try {
    await enter(app, exchange);
    const changes = () => db.prepare('SELECT total_changes() AS n').get().n;
    const before = changes();
    const [directory] = await exchange([[1351]]);
    assert.equal(directory.merchantList.length, 26);
    const requests = [1353,1355,1361,1400,1495];
    for (const {merchantId} of directory.merchantList) {
      const reply = await exchange(requests.map(id => [id, {merchantId}]));
      for (const result of reply) assert.equal(result.result, app.generic.SUCCESS, merchantId);
    }
    const {unavailable} = require(path.join(src, 'app/lobby-pages.cjs'));
    const actions = [...unavailable].map(id => [id, {}]);
    const results = await exchange(actions, actions.map(([id]) => {
      const response = app.names.get(id).replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
      assert.ok(Number.isInteger(app.commands[response]), response);
      return app.commands[response];
    }));
    for (const value of results) assert.deepEqual(value, {result: app.generic.FAIL_GENERAL});
    // The reserved repair IDs have no request or response descriptor. There
    // must be no fabricated confirmation, and the next request must work.
    socket.write(encodeFrame(1365, Buffer.alloc(0)));
    const [firstPage,badPage] = await exchange([[4201,{currentPage:0,perPage:0}],
      [4201,{currentPage:-1,perPage:10}], [1]]);
    assert.equal(firstPage.result, app.generic.SUCCESS);
    assert.equal(badPage.result, app.generic.FAIL_GENERAL);
    assert.equal(changes(), before);
    assert(!audit().some(e => ['tcp_protocol_error', 'tcp_closed'].includes(e.event)));
    t.diagnostic(directory.merchantList.length + ' merchants, ' + actions.length + ' refused actions');
  } finally { socket.destroy(); }
});

test('All lobby page queries require login on a fresh TCP connection', async t => {
  const {app, db, connect, frame, audit} = await fixture(t);
  const ids = [...pageIds(app), 82, 10001];
  for (const id of ids) {
    const {socket, stream} = await connect();
    try {
      socket.write(frame([id, id === 10001 ? {location: 2} : inputs[id]]));
      assert.equal((await stream.next()).done, true, app.names.get(id));
    } finally { socket.destroy(); }
  }
  const errors = audit().filter(e => e.event === 'tcp_protocol_error');
  assert.deepEqual(errors.map(e => e.error), ids.map(() => 'Local login required'));
  assert.equal(db.prepare('SELECT count(*) AS n FROM sessions').get().n, 0);
});

test('One TCP session browses every lobby page, rejects writes and retains the same fighter and gear', async t => {
  const {app, db, connect, audit} = await fixture(t);
  const {socket, exchange} = await connect();
  try {
    const {list, role} = await enter(app, exchange);
    const snapshot = () => db.prepare('SELECT * FROM items ORDER BY id').all();
    const writes = () => db.prepare('SELECT total_changes() AS n').get().n;
    const before = snapshot(), count = writes();
    assert.ok(before.length > 0);

    const locations = Array.from({length: 15}, (_, i) => [10001, {location: i + 1}]);
    assert.deepEqual(await exchange(locations), locations.map(([, input]) => input));
    const [directory, buy, sell, craft, quests, express, log, buyback] = await exchange([
      [1351], [1353, goldsmith], [1355, goldsmith], [1361, goldsmith], [1400, goldsmith], [1380], [1480], [1509],
    ]);
    for (const {merchantId} of [cockatrice, goldsmith, squire])
      assert.ok(directory.merchantList.some(m => m.merchantId === merchantId), merchantId);
    for (const reply of [buy, sell, craft, quests, log, buyback]) assert.equal(reply.result, app.generic.SUCCESS);
    assert.ok(craft.stockCraftList.length && quests.quests.length && quests.chapters.length);
    assert.deepEqual(express.infos ?? [], []);
    assert.deepEqual(buyback.buyBackInfos ?? [], []);

    // Reproduce the observed reward → quest pair in a single client write.
    const [rewards, quest] = await exchange([[1495, cockatrice], [1400, cockatrice]], [1496, 1401]);
    assert.deepEqual(rewards, {result: app.generic.SUCCESS, loopMessageFlag: 0});
    assert.deepEqual(quest, {result: app.generic.SUCCESS});

    const ids = pageIds(app);
    const replies = await exchange(ids.map(id => [id, inputs[id]]));
    const failures = new Set([58, 71, 75, 80, 944, 1502, 2003, 2005, 3203, 3230, 3254, 3256, 10680, 10690, 10701, 10713]);
    for (const [index, id] of ids.entries()) {
      const req = app.names.get(id), res = req.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
      assert.equal(app.commands[res], id + 1, req);
      const value = replies[index];
      for (const field of app.schema.messages['DC.Packet.S' + res].fields) {
        if (field.label === 3) assert.deepEqual(value[field.name] ?? [], [], res + '.' + field.name);
        if (field.name === 'result') {
          assert.ok(Number.isInteger(value.result) && value.result > 0, res);
          assert.equal(value.result === app.generic.SUCCESS, !failures.has(id), res);
        }
      }
    }
    assert.deepEqual(replies[ids.indexOf(56)], inputs[56]);
    assert.deepEqual(replies[ids.indexOf(1495)], rewards);
    assert.deepEqual(replies[ids.indexOf(10650)], {});
    assert.deepEqual(await exchange([[10650], [2555]]), [{}, replies[ids.indexOf(2555)]]);
    const [arena, parcel, hall, market, personal, last] = await exchange([
      [73, {pageIndex: -1}], [1500, {pageIndex: -2}], [3250, {currentPage: -3}],
      [3511, {currentPage: -4}], [3513, {currentPage: -5}], [82],
    ]);
    assert.equal(arena.result, app.generic.FAIL_GENERAL);
    assert.deepEqual(parcel, {pageIndex: 0, pageMax: 0});
    assert.deepEqual([hall.currentPage, market.currentPage, personal.currentPage], [1, 1, 1]);
    assert.deepEqual(last, {result: app.generic.FAIL_NO_VALUE});

    const unsupported = [[1359, goldsmith], [2521, {buyShopItemId: 'Missing'}],
      [3531, {listingId: 42n}], [3817, {seasonId: 'S', offeringRewardId: 'Missing'}]];
    const refusals = await exchange(unsupported);
    for (const [i, value] of refusals.entries())
      assert.deepEqual(value, {result: unsupported[i][0]===1359 ?
        app.generic.FAIL_MERCHANT_SELL_BACK_INVALID_MERCHANT : app.generic.FAIL_GENERAL}, app.names.get(unsupported[i][0]));
    const [, , currentRole, , currentList] = await exchange([[1], [6], [43], [17]], [2, 7, 44, 25, 18]);
    assert.deepEqual(currentRole, role);
    assert.deepEqual(currentList, list);
    assert.deepEqual(snapshot(), before);
    assert.equal(writes(), count);
    const events = audit();
    assert.equal(events.filter(e => e.event === 'tcp_connected').length, 1);
    assert.deepEqual(events.filter(e => ['tcp_closed', 'tcp_protocol_error', 'tcp_socket_error'].includes(e.event)), []);
    t.diagnostic(ids.length + ' queries, 15 locations and ' + unsupported.length + ' refused writes, no SQLite changes');
  } finally { socket.destroy(); }
});
