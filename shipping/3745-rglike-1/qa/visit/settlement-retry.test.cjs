'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const instance = path.resolve(__dirname, '../../runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {Store} = require(path.join(src, 'store/store.cjs'));
const {courierRoom} = require(path.join(src, 'store/courier-room.cjs'));
const {itemFingerprint} = require(path.join(src, 'store/match-inventory-capture.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));

const start = Date.parse('2026-12-19T12:00:00Z');
const iso = seconds => new Date(start + seconds * 1000).toISOString();
const binding = {version: 1, runId: 'test-settlement', clientPid: 123, clientStartUtc: iso(0), nonce: 'b'.repeat(64)};
const world = {playerKey: 'Player', worldKey: 'World'};
const loot = (id, name, itemCount = 1) => ({id, slot: -1, payload: {
  itemId: 'DesignDataItem:Id_Item_' + name, itemUniqueId: id, itemCount, inventoryId: 2, slotId: 0,
}});

function fixture(t) {
  // Store confines database paths to the instance. Never open the role database.
  const dir = fs.mkdtempSync(path.join(instance, '.settlement-test-'));
  let store, seconds = 0;
  t.after(() => {
    store?.close();
    assert.equal(path.dirname(fs.realpathSync(dir)), fs.realpathSync(instance));
    fs.rmSync(dir, {recursive: true});
  });
  function reopen() {
    store?.close();
    store = new Store(path.join(dir, 'test.sqlite'), () => start + seconds * 1000);
  }
  reopen();
  const accountId = store.account('SettlementTester', 'test').id;
  const role = store.createInitializedCharacter(accountId, {nickname: 'RetryRole'},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  const matchId = store.prepareMatch(accountId, role.id, binding).id;
  const owner = {accountId, characterId: role.id, matchId};
  const capture = (phase, sequence, at) => ({
    version: 1, ...owner, ...world, binding, phase, sequence, capturedAt: iso(at), errors: [],
  });
  function full(items) {
    const inventories = [2, 3].map(inventoryId => {
      const count = items.filter(item => item.payload.inventoryId === inventoryId).length;
      return {inventoryId, complete: true, expectedCount: count, readCount: count};
    });
    return {itemsSHA256: itemFingerprint(items), inventories};
  }
  store.enterMatch(accountId, matchId, {...capture('entry', 1, 0), ...full(role.items), items: role.items});

  function seal(roomVisit, arrival, item) {
    const identity = {pawn: 'Pawn', controller: 'Controller', playerState: 'PlayerState'};
    const key = 'Receiver-' + roomVisit;
    const receiver = {key, inventoryKey: 'Box-' + roomVisit, inventoryId: 40, grid: {width: 6, height: 5},
      complete: true, expectedCount: 1, slots: [{slot: 0, item}]};
    seconds = arrival + 30;
    const result = courierRoom(store, 'room-journal', {...owner, roomVisit,
      interaction: {...world, receiverKey: key, observedAt: iso(arrival + 1), roomAgeSeconds: 1},
      events: [
        {kind: 'room-arrival', seconds: arrival, identity,
          capture: {...capture('room-arrival', 2, arrival), carriedIds: [item.id]}},
        {kind: 'room-expired', seconds, identity, receiver,
          capture: {...capture('room-expired', 3, seconds), carriedIds: []}},
      ]});
    assert.equal(result.sealed, true);
    assert.equal(result.courier[0].item.id, item.id);
  }
  seal(1, 2, loot('10010001', 'Bandage_1001'));
  seal(2, 35, loot('10010002', 'HealingPotion_1001'));
  seconds = 68;
  const items = [...role.items, loot('10010003', 'GoldCoins', 7)];
  function extract(final = items) {
    return store.extract(accountId, matchId, final, {...capture('final', 20, 68), ...full(final),
      extraction: {kind: 'native-extraction-accepted', accepted: true, sequence: 7}});
  }
  function snapshot() {
    const tables = ['characters', 'character_equipment_state', 'items', 'matches', 'match_item_identities',
      'courier_room_visits', 'express_shipments', 'express_items', 'courier_visit_tickets', 'settlements'];
    return Object.fromEntries(tables.map(table => [table, store.db.prepare('SELECT * FROM ' + table + ' ORDER BY rowid').all()]));
  }
  return {get store() { return store; }, owner, items, extract, reopen, snapshot};
}

function assertCommitted(f, before) {
  const saved = f.snapshot();
  assert.equal(saved.matches[0].state, 'extracted');
  assert.equal(saved.characters[0].revision, before.characters[0].revision + 1);
  assert.equal(saved.character_equipment_state[0].revision, before.character_equipment_state[0].revision + 1);
  assert.deepEqual(saved.courier_room_visits, before.courier_room_visits);
  assert.equal(saved.settlements.length, 1);
  const receipt = JSON.parse(saved.settlements[0].receipt);
  assert.equal(receipt.matchId, f.owner.matchId);
  assert.equal(receipt.revision, saved.characters[0].revision);
  assert.deepEqual(receipt.courierVisits.map(v => [v.roomVisit, v.itemCount]), [[1, 1], [2, 1]]);
  assert.equal(saved.express_shipments.length, 1);
  assert.equal(saved.express_items.length, 2);
  const tickets = new Map(saved.express_items.map(row => [row.ticket, row.native_id]));
  assert.deepEqual(saved.courier_visit_tickets.map(row => [row.visit, tickets.get(row.ticket)]).sort(),
    [[1, '10010001'], [2, '10010002']]);
  assert.equal(saved.match_item_identities.length, 1);
  const id = saved.match_item_identities[0].persistent_item_id;
  assert.equal(saved.match_item_identities[0].native_item_id, '10010003');
  assert.ok(BigInt(id) > 0x7fffffffn);
  assert.deepEqual(receipt.itemIdMappings, [{nativeItemId: '10010003', persistentItemId: id}]);
  assert.equal(saved.items.length, f.items.length);
  const expected = {...f.items.at(-1).payload, itemUniqueId: id};
  assert.deepEqual(JSON.parse(saved.items.find(row => row.id === id).payload), expected);
  const equipment = JSON.parse(saved.character_equipment_state[0].state);
  assert.deepEqual(equipment.items.filter(item => item.itemUniqueId === id), [expected]);
  return receipt;
}

test('last settlement write fails after both shipments, item remapping and revision updates', t => {
  const f = fixture(t);
  const before = f.snapshot();
  f.store.db.exec(`CREATE TEMP TRIGGER fail_receipt AFTER INSERT ON settlements
    BEGIN SELECT RAISE(ABORT, 'receipt write failed'); END`);
  assert.throws(() => f.extract(), /receipt write failed/);
  assert.deepEqual(f.snapshot(), before);
  f.reopen(); // Drops the connection-local fault and verifies durable rollback.
  assert.deepEqual(f.snapshot(), before);
  const receipt = f.extract();
  assert.deepEqual(receipt, assertCommitted(f, before));
});

test('lost receipt after commit survives reopen, conflicting retry and a new round without another credit', t => {
  const f = fixture(t);
  const before = f.snapshot();
  f.extract(); // Discard the response as if the connection broke after COMMIT.
  const saved = f.snapshot();
  f.reopen();
  assert.deepEqual(f.snapshot(), saved);
  const receipt = assertCommitted(f, before);
  const conflict = structuredClone(f.items);
  conflict.at(-1).payload.itemCount++;
  assert.throws(() => f.extract(conflict), /Conflicting settlement replay/);
  assert.deepEqual(f.snapshot(), saved);
  assert.deepEqual(f.extract(), receipt);
  assert.deepEqual(f.snapshot(), saved);
  f.store.prepareMatch(f.owner.accountId, f.owner.characterId, binding);
  const next = f.snapshot();
  assert.deepEqual(f.extract([...f.items].reverse()), receipt);
  assert.deepEqual(f.snapshot(), next);
});
