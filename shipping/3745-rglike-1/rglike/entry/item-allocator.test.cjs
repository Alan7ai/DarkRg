'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {DatabaseSync} = require('node:sqlite');
const test = require('node:test');
const {BARBARIAN, reserveStarter, roguelikeItemAllocator} = require('./barbarian-entry.cjs');
const {allocatePersistentItemId} = require('../../runtime/lower-floor-3744/backend/src/store/native-item-identity.cjs');

const base = 8300000000000000000n;
const itemId = offset => String(base + BigInt(offset));

function database(t) {
  // Other test workers copy the production entry module while these temporary
  // databases are live. Keep all scratch files outside the module directory.
  const scratch = fs.mkdtempDisposableSync(path.join(__dirname, '../tests/.item-allocator-'));
  const file = path.join(scratch.path, 'test.sqlite');
  const db = new DatabaseSync(file);
  t.after(() => { try { db.close(); } finally { scratch.remove(); } });
  db.exec(`
    PRAGMA journal_mode=WAL;
    CREATE TABLE items(id TEXT PRIMARY KEY) STRICT;
    CREATE TABLE matches(id TEXT PRIMARY KEY, state TEXT, snapshot TEXT) STRICT;
    CREATE TABLE express_items(ticket TEXT PRIMARY KEY, match_id TEXT, native_id TEXT, claimed_id TEXT,
      UNIQUE(match_id,native_id)) STRICT;
    CREATE TABLE match_item_identities(match_id TEXT, native_item_id TEXT, persistent_item_id TEXT,
      PRIMARY KEY(match_id,native_item_id), UNIQUE(match_id,persistent_item_id)) STRICT;`);
  return {db, file};
}

function transaction(db, action) {
  db.exec('BEGIN IMMEDIATE');
  try {
    const result = action();
    db.exec('COMMIT');
    return result;
  } catch (error) {
    db.exec('ROLLBACK');
    throw error;
  }
}

function insertMatch(db, id, state, rglike) {
  db.prepare('INSERT INTO matches VALUES(?,?,?)').run(id, state, JSON.stringify({rglike}));
}

function controlRandom(t) {
  const queued = [];
  let next = 1000000;
  t.mock.method(crypto, 'randomBytes', size => {
    assert.equal(size, 8);
    const result = Buffer.alloc(size);
    result.writeBigUInt64BE(BigInt(queued.shift() ?? itemId(++next)));
    return result;
  });
  return {queued, reset() { next = 1000000; }};
}

function recordHistoryReads(db) {
  const reads = {get: 0, iterate: 0};
  return {reads, prepare(sql) {
    const statement = db.prepare(sql);
    if (!sql.includes('json_each')) return statement;
    return {
      get(...args) { reads.get++; return statement.get(...args); },
      iterate(...args) { reads.iterate++; return statement.iterate(...args); },
    };
  }};
}

test('skips collisions in every item source and sparse history across all lease states', t => {
  const {db} = database(t);
  db.prepare('INSERT INTO items VALUES(?)').run(itemId(1));
  db.prepare('INSERT INTO express_items VALUES(?,?,?,?)').run(itemId(2), 'courier', itemId(3), itemId(4));
  db.prepare('INSERT INTO match_item_identities VALUES(?,?,?)').run('mapped', itemId(5), itemId(6));
  insertMatch(db, 'ordinary', 'extracted');
  insertMatch(db, 'old', 'aborted', {starterItemUniqueId: itemId(7), gear: {version: 1, items: [{uid: itemId(8)}]}});
  insertMatch(db, 'sparse', 'prepared', {starterItemUniqueId: itemId(9)});
  insertMatch(db, 'active', 'entered', {starterItemUniqueId: itemId(10), gear: {version: 2, items: [{uid: itemId(11)}]}});
  insertMatch(db, 'cleared', 'extracted', {starterItemUniqueId: itemId(12), gear: {version: 2, items: [{}, {uid: itemId(13)}]}});
  insertMatch(db, 'with-supplies', 'entered', {version: 2, starterItemUniqueId: itemId(19),
    starterConsumableUniqueIds: [itemId(20), itemId(21), itemId(22)]});
  db.prepare('INSERT INTO matches VALUES(?,?,?)').run('numeric', 'aborted', `{"rglike":{"gear":{"items":[{"uid":${itemId(17)}}]}}}`);

  const {queued} = controlRandom(t);
  const tracked = recordHistoryReads(db);
  queued.push(...Array.from({length: 15}, (_, index) => itemId(index + 1)),
    itemId(14), itemId(13), itemId(17), itemId(16));
  transaction(db, () => {
    const allocate = roguelikeItemAllocator(tracked);
    assert.deepEqual([allocate(), allocate(), allocate()], [itemId(14), itemId(15), itemId(16)]);
  });
  assert.deepEqual(queued, []);
  assert.deepEqual(tracked.reads, {get: 0, iterate: 1});

  queued.push(itemId(13), itemId(17), itemId(18), itemId(20), itemId(23), itemId(18), itemId(24), itemId(22), itemId(25));
  transaction(db, () => {
    const starter = reserveStarter(tracked, {class_id: BARBARIAN}, 'new-run');
    assert.equal(starter.starterItemUniqueId, itemId(18));
    assert.deepEqual(starter.starterConsumableUniqueIds, [itemId(23), itemId(24), itemId(25)]);
  });
  assert.deepEqual(queued, []);
  assert.deepEqual(tracked.reads, {get: 0, iterate: 2});
});

test('exhaustion leaves no reservation and a fresh write transaction sees newly committed history', t => {
  const {db, file} = database(t);
  const other = new DatabaseSync(file);
  try {
    const {queued} = controlRandom(t);
    insertMatch(db, 'old', 'aborted', {gear: {items: [{uid: itemId(1)}]}});
    queued.push(itemId(2), ...Array(32).fill(itemId(1)));
    assert.throws(() => transaction(db, () => {
      const allocate = roguelikeItemAllocator(db);
      assert.throws(() => other.exec('BEGIN IMMEDIATE'), /database is locked/);
      insertMatch(db, 'failed', 'prepared', {starterItemUniqueId: allocate()});
      allocate();
    }), /Persistent item identity allocation exhausted/);
    assert.deepEqual(queued, []);
    assert.equal(db.prepare("SELECT id FROM matches WHERE id='failed'").get(), undefined);

    transaction(other, () => insertMatch(other, 'new', 'aborted', {gear: {items: [{uid: itemId(3)}]}}));
    queued.push(itemId(3), itemId(2));
    assert.equal(transaction(db, () => roguelikeItemAllocator(db)()), itemId(2));
    assert.deepEqual(queued, []);
  } finally {
    other.close();
  }
});

// Keep a reference to the previous point lookup to measure the change on the same database.
function previousAllocator(db) {
  const alreadyUsed = db.prepare(`
    SELECT 1 FROM items WHERE id=$id
    UNION ALL SELECT 1 FROM express_items WHERE native_id=$id OR ticket=$id OR claimed_id=$id
    UNION ALL SELECT 1 FROM match_item_identities WHERE native_item_id=$id OR persistent_item_id=$id
    UNION ALL SELECT 1 FROM matches WHERE json_extract(snapshot, '$.rglike.starterItemUniqueId')=$id
    UNION ALL SELECT 1 FROM matches m, json_each(m.snapshot, '$.rglike.gear.items') gear
      WHERE json_extract(gear.value, '$.uid')=$id
    LIMIT 1`);
  const batch = new Set();
  return () => {
    const id = allocatePersistentItemId(value => batch.has(value) || Boolean(alreadyUsed.get({$id: value})));
    batch.add(id);
    return id;
  };
}

test('84 reservations scan long history once and agree with the previous point lookup', t => {
  const {db} = database(t);
  const rounds = 1000;
  transaction(db, () => {
    for (let round = 0; round < rounds; round++) {
      const start = round * 85;
      const items = Array.from({length: 84}, (_, index) => ({
        uid: itemId(start + index + 1), itemId: 'DesignDataItem:Id_Item_BattleAxe_1001',
        stage: Math.floor(index / 6) + 1, card: index % 6 + 1,
        stageNonce: '1'.repeat(32), wire44Hex: 'ab'.repeat(60),
      }));
      insertMatch(db, `round-${round}`, 'aborted', {starterItemUniqueId: itemId(start), gear: {version: 2, items}});
    }
  });

  const random = controlRandom(t);
  function measure(allocator) {
    random.reset();
    random.queued.push(itemId(rounds * 85 - 1));
    const tracked = recordHistoryReads(db);
    const started = performance.now();
    const ids = transaction(db, () => {
      const allocate = allocator(tracked);
      return Array.from({length: 84}, () => allocate());
    });
    return {ids, reads: tracked.reads, elapsed: performance.now() - started};
  }

  const before = measure(previousAllocator);
  const after = measure(roguelikeItemAllocator);
  assert.deepEqual(before.reads, {get: 85, iterate: 0});
  assert.deepEqual(after.reads, {get: 0, iterate: 1});
  assert.deepEqual(after.ids, before.ids);
  assert.equal(new Set(after.ids).size, 84);
  t.diagnostic(`${rounds} historical matches, 84000 historical reward IDs, 84 reservations ` +
    `(including one collision retry): ${before.elapsed.toFixed(1)} ms before, ${after.elapsed.toFixed(1)} ms after`);
});
