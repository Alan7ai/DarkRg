'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {buildDeck} = require('../core/plan.cjs');
const {BARBARIAN, bindEntryStarter} = require('./barbarian-entry.cjs');
const {bindPreparedGear} = require('./gear-prepare.cjs');

const candidate = path.resolve(__dirname, '../..');
const instance = path.join(candidate, 'runtime/lower-floor-3744');
const backend = path.join(instance, 'backend/src');
const {Store} = require(path.join(backend, 'store/store.cjs'));
const {Application} = require(path.join(backend, 'app/application.cjs'));
const {initializationPlan} = require(path.join(backend, 'app/character-defaults.cjs'));
const {loadSchema} = require(path.join(backend, 'protocol/schema.cjs'));

const binding = {
  version: 1, runId: 'RewardGearTest', clientPid: 123,
  clientStartUtc: '2026-12-26T12:00:00.000Z', nonce: 'a'.repeat(64)
};
const lobby = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

function makeDeck(matchId, generation = 1, seed = '34') {
  const matchKey = crypto.createHash('sha256').update(matchId).digest('hex').slice(0, 32);
  return buildDeck({seed, identity: {matchKey, generation, planDigest: 'c'.repeat(64)}});
}

function setup(t) {
  const scratch = fs.mkdtempDisposableSync(path.join(instance, 'RewardGearTest-'));
  let store;
  t.after(() => { try { store?.close(); } finally { scratch.remove(); } });
  store = new Store(path.join(scratch.path, 'test.sqlite'));
  const app = new Application(loadSchema(path.join(candidate, 'research/evidence/descriptors')), store);
  const accountId = app.localAccount;
  const character = store.createInitializedCharacter(accountId, {nickname: 'RewardGearTest'}, initializationPlan(BARBARIAN));
  const characterId = character.id;
  const prepare = () => {
    const {id: matchId} = store.prepareMatch(accountId, characterId, binding);
    return {accountId, characterId, matchId, runId: binding.runId, codec: app.codec, deck: makeDeck(matchId)};
  };
  const snapshot = matchId => JSON.parse(store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(matchId).snapshot);
  return {store, character, prepare, snapshot};
}

test('all initial and refresh offers have distinct native item wires without changing inventory', t => {
  const {store, character, prepare, snapshot} = setup(t);
  const input = prepare();
  const {accountId, characterId, matchId, deck, codec} = input;
  const {starterItems} = bindEntryStarter(store, input);
  const gear = bindPreparedGear(store, input);
  assert.equal(gear.version, 3);
  assert.equal(gear.items.length, 252);
  assert.deepEqual(snapshot(matchId).rglike.gear, gear);
  assert.deepEqual(bindPreparedGear(store, input), gear);
  assert.equal(new Set(gear.items.map(item => item.uid)).size, 252);
  for (const [position, {uid, stage, card, itemId, stageNonce, wire44Hex}] of gear.items.entries()) {
    assert.equal(stage, Math.floor(position / 18) + 1);
    assert.equal(card, position % 18 + 1);
    assert(!starterItems.some(item => item.id === uid));
    assert(!character.items.some(item => item.id === uid));
    const {nonce, rewards, rerolls} = deck.stages[stage - 1];
    assert.equal(nonce, stageNonce);
    assert.equal([...rewards, ...rerolls][card - 1].id, itemId);
    const {characterDataBase} = codec.decode(lobby, Buffer.from(wire44Hex, 'hex'));
    const [item] = characterDataBase.CharacterItemList;
    assert.deepEqual([String(item.itemUniqueId), item.itemId, item.inventoryId, item.itemCount], [uid, itemId, 2, 1]);
    assert.deepEqual([item.lootState, item.tradable, item.originType], [2, 1, 0]);
  }
  assert.deepEqual(store.getCharacter(accountId, characterId), character);
  assert.equal(store.db.prepare('SELECT COUNT(*) AS n FROM express_items').get().n, 0);
  store.abortMatch(accountId, matchId);
  assert.deepEqual(store.getCharacter(accountId, characterId), character);
  assert.throws(() => bindPreparedGear(store, input), /current prepared lease/);
});

test('ordinary leases stay ordinary, failed encoding rolls back, and a different deck cannot rebind IDs', t => {
  const {store, prepare, snapshot} = setup(t);
  const input = prepare();
  const {matchId, deck, codec} = input;
  const ordinary = snapshot(matchId);
  assert.throws(() => bindPreparedGear(store, input), /bound mode and run/);
  assert.deepEqual(snapshot(matchId), ordinary);
  bindEntryStarter(store, input);
  const entryOnly = snapshot(matchId);
  let calls = 0;
  const broken = {
    encode(type, value) {
      if (++calls === 8) throw new Error('Synthetic wire failure');
      return codec.encode(type, value);
    },
    decode: codec.decode.bind(codec)
  };
  assert.throws(() => bindPreparedGear(store, {...input, codec: broken}), /Synthetic wire failure/);
  assert.deepEqual(snapshot(matchId), entryOnly);
  const missingLootState = {
    encode: codec.encode.bind(codec),
    decode(type, wire) {
      const decoded = codec.decode(type, wire);
      delete decoded.characterDataBase.CharacterItemList[0].lootState;
      return decoded;
    },
  };
  assert.throws(() => bindPreparedGear(store, {...input, codec: missingLootState}), /reward item wire mismatch/);
  assert.deepEqual(snapshot(matchId), entryOnly);
  assert.throws(() => bindPreparedGear(store, {...input, runId: 'AlienRun'}), /bound mode and run/);
  assert.throws(() => bindPreparedGear(store, {...input, deck: makeDeck('AlienMatch')}), /does not match/);
  const gear = bindPreparedGear(store, input);
  assert.equal(gear.deckDigest, deck.deckDigest);
  assert.throws(() => bindPreparedGear(store, {...input, deck: makeDeck(matchId, 2)}), /plan changed/);
  assert.deepEqual(snapshot(matchId).rglike.gear, gear);
});

test('allocation retries inventory, courier, live-round, historical and in-batch ID collisions', t => {
  const {store, character, prepare} = setup(t);
  const first = prepare();
  const {starterItems} = bindEntryStarter(store, first);
  const shipmentId = '9000000000000000101';
  const ticket = '9000000000000000102';
  const mappedId = '9000000000000000103';
  store.db.prepare('INSERT INTO express_shipments(match_id,manifest) VALUES(?,?)').run(first.matchId, '[]');
  store.db.prepare('INSERT INTO express_items(ticket,match_id,native_id,payload) VALUES(?,?,?,?)')
    .run(ticket, first.matchId, shipmentId, '{}');
  store.db.prepare('INSERT INTO match_item_identities VALUES(?,?,?)').run(first.matchId, '100', mappedId);
  const firstUid = '9000000000000000201';
  const queued = [character.items[0].id, ...starterItems.map(item => item.id), ticket, shipmentId, mappedId, '100', firstUid, firstUid];
  let next = BigInt(firstUid);
  t.mock.method(crypto, 'randomBytes', size => {
    assert.equal(size, 8);
    const output = Buffer.alloc(8);
    output.writeBigUInt64BE(BigInt(queued.shift() ?? ++next));
    return output;
  });
  const earlier = bindPreparedGear(store, first);
  assert.equal(earlier.items[0].uid, firstUid);
  assert.equal(earlier.items[1].uid, '9000000000000000202');
  assert.equal(queued.length, 0);
  store.abortMatch(first.accountId, first.matchId);

  const later = prepare();
  queued.push(earlier.items[0].uid);
  const {starterItems: newStarters} = bindEntryStarter(store, later);
  const nextUid = BigInt(firstUid) + BigInt(earlier.items.length);
  assert.equal(newStarters[0].id, String(nextUid));
  queued.push(earlier.items[1].uid, ...newStarters.map(item => item.id), earlier.items[2].uid);
  const laterGear = bindPreparedGear(store, later);
  assert.equal(laterGear.items[0].uid, String(nextUid + 4n));
  const reserved = earlier.items.concat(laterGear.items).map(item => item.uid);
  assert.equal(new Set(reserved).size, 504);
});
