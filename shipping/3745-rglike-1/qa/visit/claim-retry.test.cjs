'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const instance = path.resolve(__dirname, '../../runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {Store} = require(path.join(src, 'store/store.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {courierRoom} = require(path.join(src, 'store/courier-room.cjs'));
const {itemFingerprint} = require(path.join(src, 'store/match-inventory-capture.cjs'));

const bag = (id, name, itemCount) => ({id, slot: -1, payload: {
  itemId: 'DesignDataItem:Id_Item_' + name, itemUniqueId: id, itemCount, inventoryId: 2, slotId: 0,
}});
const gold = bag('3000000001', 'GoldCoins', 25);
// World loot, unlike the existing entry-item fixture, needs new persistent IDs at checkout.
const cargo = [bag('10010003', 'Bandage_1001', 1), bag('30010008', 'HealingPotion_1001', 2)];

function settledRound(t) {
  const dir = fs.mkdtempSync(path.join(instance, '.claim-retry-'));
  const file = path.join(dir, 'test.sqlite');
  const start = Date.parse('2026-12-19T04:00:00Z');
  const iso = seconds => new Date(start + seconds * 1000).toISOString();
  let now = 0;
  let store;
  function reopen() {
    store?.close();
    store = new Store(file, () => start + now * 1000);
  }
  t.after(() => {
    store?.close();
    assert.equal(path.dirname(fs.realpathSync(dir)), fs.realpathSync(instance));
    fs.rmSync(dir, {recursive: true});
  });
  reopen();
  const accountId = store.account('claim-retry', 'password').id;
  const role = store.createInitializedCharacter(accountId, {nickname: 'RetryRole'},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  const characterId = role.id;
  const binding = {version: 1, runId: 'claim-retry', clientPid: 123, clientStartUtc: iso(0), nonce: 'a'.repeat(64)};
  const matchId = store.prepareMatch(accountId, characterId, binding).id;
  const owner = {accountId, characterId, matchId};
  const world = {playerKey: 'Player', worldKey: 'World'};
  const capture = (phase, sequence, seconds) => ({...owner, ...world, version: 1, binding, phase,
    sequence, capturedAt: iso(seconds), errors: []});
  const full = (phase, sequence, items) => ({
    ...capture(phase, sequence, now), items, itemsSHA256: itemFingerprint(items),
    inventories: [2, 3].map(inventoryId => {
      const count = items.filter(item => item.payload.inventoryId === inventoryId).length;
      return {inventoryId, complete: true, readCount: count, expectedCount: count};
    }),
  });
  store.enterMatch(accountId, matchId, full('entry', 1, role.items));
  for (const [index, item] of cargo.entries()) {
    const roomVisit = index + 1;
    const arrival = 2 + index * 35;
    now = arrival + 30;
    const identity = {pawn: 'Pawn', controller: 'Controller', playerState: 'PlayerState'};
    const receiverKey = 'Courier-' + roomVisit;
    const journal = courierRoom(store, 'room-journal', {...owner, roomVisit,
      interaction: {...world, receiverKey, roomAgeSeconds: 1, observedAt: iso(arrival + 1)},
      events: [
        {kind: 'room-arrival', seconds: arrival, identity,
          capture: {...capture('room-arrival', 2, arrival), carriedIds: [gold.id, item.id]}},
        {kind: 'room-expired', seconds: now, identity,
          capture: {...capture('room-expired', 3, now), carriedIds: [gold.id]},
          receiver: {key: receiverKey, inventoryKey: 'Grid-' + roomVisit, inventoryId: 40,
            grid: {width: 6, height: 5}, complete: true, expectedCount: 1, slots: [{slot: 0, item}]}},
      ]});
    assert.equal(journal.sealed, true);
  }
  now++;
  const final = {...full('final', 4, [...role.items, gold]),
    extraction: {kind: 'native-extraction-accepted', accepted: true, sequence: 7}};
  const extract = () => store.extract(accountId, matchId, final.items, final);
  const receipt = extract();
  const tickets = () => store.db.prepare(`SELECT visit, e.ticket, native_id, claimed_id
    FROM courier_visit_tickets v JOIN express_items e USING(ticket,match_id)
    WHERE match_id=? ORDER BY visit`).all(matchId);
  const list = () => store.expressList(accountId, characterId);
  const offers = list();
  const rows = tickets();
  assert.deepEqual(rows.map(r => [r.visit, r.native_id, r.claimed_id]), [[1, cargo[0].id, null], [2, cargo[1].id, null]]);
  const prices = rows.map(r => offers.find(o => o.expressUniqueId === r.ticket).salePriceList[0].amount);
  assert.deepEqual(prices, [5, 10]);
  function buy(...visits) {
    return store.claimExpress(accountId, characterId, {
      expressUniqueIds: visits.map(v => rows[v - 1].ticket),
      dealItemList: [{itemUniqueId: gold.id, itemCount: visits.reduce((sum, v) => sum + prices[v - 1], 0)}],
    });
  }
  function snapshot() {
    return {tickets: tickets(), offers: list(), role: store.getCharacter(accountId, characterId),
      settlements: store.db.prepare('SELECT * FROM settlements WHERE match_id=?').all(matchId),
      stash: store.storageItems(accountId, characterId),
      equipment: store.db.prepare('SELECT * FROM character_equipment_state WHERE character_id=?').get(characterId)};
  }
  function check(claimed, balance) {
    const state = snapshot();
    assert.equal(state.settlements.length, 1);
    const inventory = [...state.role.items, ...state.stash];
    // A new fighter already has supplies of the same types in equipment slots.
    const items = inventory.filter(i => !role.items.some(starter => starter.id === i.id));
    assert.equal(inventory.length, role.items.length + 1 + claimed.length);
    assert.equal(items.length, 1 + claimed.length);
    assert.equal(items.find(i => i.id === gold.id).payload.itemCount, balance);
    assert.equal(state.offers.length, 2 - claimed.length);
    assert.equal(state.tickets.length, 2);
    for (const {visit, ticket, claimed_id} of state.tickets) {
      const {itemId, itemCount} = cargo[visit - 1].payload;
      const delivered = items.filter(i => i.payload.itemId === itemId);
      const received = claimed.includes(visit);
      assert.equal(state.offers.some(o => o.expressUniqueId === ticket), !received);
      assert.equal(delivered.length, received ? 1 : 0);
      if (!received) assert.equal(claimed_id, null);
      else {
        assert.ok(BigInt(claimed_id) > 0x7fffffffn);
        assert.equal(delivered[0].id, claimed_id);
        assert.equal(delivered[0].payload.itemUniqueId, claimed_id);
        assert.equal(delivered[0].payload.itemCount, itemCount);
      }
    }
    return state;
  }
  return {buy, check, snapshot, reopen, extract, receipt, get db() { return store.db; }};
}

test('claim room 2 first and replay both claims and extraction after reopening SQLite', t => {
  const f = settledRound(t);
  const second = f.buy(2);
  assert.equal(second.givenItemId, cargo[1].payload.itemId);
  const partial = f.check([2], 15);
  f.reopen();
  assert.deepEqual(f.buy(2), second);
  assert.throws(() => f.buy(1, 2), /FAIL_EXPRESS_NOT_FOUND_ITEM/);
  assert.throws(() => f.buy(1, 1), /FAIL_EXPRESS_NOT_FOUND_ITEM/);
  assert.deepEqual(f.extract(), f.receipt);
  assert.deepEqual(f.snapshot(), partial);
  const first = f.buy(1);
  assert.equal(first.givenItemId, cargo[0].payload.itemId);
  const complete = f.check([1, 2], 10);
  f.reopen();
  assert.deepEqual(f.buy(1), first);
  assert.deepEqual(f.buy(2), second);
  assert.deepEqual(f.extract(), f.receipt);
  assert.deepEqual(f.snapshot(), complete);
});

test('a two-ticket checkout rolls back the first mark if the second fails and retries only once', t => {
  const f = settledRound(t);
  const before = f.check([], 25);
  f.db.exec(`CREATE TEMP TRIGGER reject_second BEFORE UPDATE OF claimed_id ON express_items
    WHEN (SELECT count(*) FROM express_items WHERE claimed_id IS NOT NULL)=1
    BEGIN SELECT raise(ABORT, 'second mark failed'); END`);
  assert.throws(() => f.buy(1, 2), /second mark failed/);
  assert.deepEqual(f.snapshot(), before);
  f.db.exec('DROP TRIGGER reject_second');
  const result = f.buy(1, 2);
  const complete = f.check([1, 2], 10);
  f.reopen();
  assert.deepEqual(f.buy(1, 2), result);
  assert.deepEqual(f.snapshot(), complete);
});
