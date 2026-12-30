'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const instance = path.resolve(__dirname, '../../runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const helper = require.resolve('../../tools/Build-TutorialInventoryEnvelope3744.cjs');
// Load the shipped helper first so a missing catalog fails even before a match starts.
const {envelope, abortBoundMatch} = require(helper);
const {Store} = require(path.join(src, 'store/store.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const start = Date.parse('2026-12-19T12:00:00Z');
const iso = seconds => new Date(start + seconds * 1000).toISOString();

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(instance, '.inventory-envelope-'));
  let store;
  t.after(() => {
    store?.close();
    assert.equal(path.dirname(fs.realpathSync(dir)), fs.realpathSync(instance));
    assert.ok(path.basename(dir).startsWith('.inventory-envelope-'));
    fs.rmSync(dir, {recursive: true});
  });
  store = new Store(path.join(dir, 'test.sqlite'), () => start);
  const accountId = store.account('EnvelopeTester', 'test').id;
  const role = store.createInitializedCharacter(accountId, {nickname: 'EnvelopeRole'},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  const characterId = role.id;
  const gold = {itemId: 'DesignDataItem:Id_Item_GoldCoins', itemUniqueId: '3000000001',
    itemCount: 3, inventoryId: 2, slotId: 0};
  store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(gold.itemUniqueId, characterId, -1, JSON.stringify(gold));
  const binding = {version: 1, runId: 'test-envelope', clientPid: 123, clientStartUtc: iso(0), nonce: 'a'.repeat(64)};
  const config = {version: 3032, followSelection: true, repeatRounds: true, binding};
  const matchId = store.prepareMatch(accountId, characterId, binding).id;
  const prepared = {version: 1, accountId, characterId, matchId, binding: {...binding}};
  const loadout = () => store.characterLoadout(accountId, characterId);
  const state = () => store.db.prepare('SELECT state FROM matches WHERE id=?').get(matchId).state;
  const settlements = () => store.db.prepare('SELECT count(*) AS n FROM settlements').get().n;
  const snapshot = (phase, count) => ({
    phase, complete: true, nativeStatus: 100, nativeSequence: 2,
    playerKey: 'Pawn-' + phase, worldKey: 'TestWorld', characterBindingVerified: true,
    controlledPawnVerified: phase === 'final', sequence: phase === 'entry' ? 1 : 2, capturedAt: iso(phase === 'entry' ? 1 : 2),
    bagCount: 1, equipCount: role.items.length,
    items: [...role.items, {id: gold.itemUniqueId, slot: -1, payload: {...gold, itemCount: count}}],
  });
  return {store, config, prepared, loadout, state, settlements, snapshot};
}

test('the published inventory helper uses the capture module from this Store instance', () => {
  const capture = require.resolve(path.join(src, 'store/match-inventory-capture.cjs'));
  assert.ok(require.cache[helper].children.some(child => child.filename === capture),
    'Inventory helper must resolve the instance capture module and its pinned configuration');
});

test('entry checks saved bag contents and final capture binds the changed bag to one extraction', t => {
  const {store, config, prepared, loadout, state, settlements, snapshot} = fixture(t);
  const enter = input => {
    const body = envelope(config, prepared, input);
    return store.enterMatch(body.accountId, body.matchId, body.capture);
  };
  const entry = snapshot('entry', 3);
  assert.throws(() => enter({...entry, bagCount: 0}), /inventory coverage mismatch/);
  assert.throws(() => enter(snapshot('entry', 4)), /native entry differs/);
  assert.equal(state(), 'prepared');
  assert.equal(enter(entry).state, 'entered');

  const final = snapshot('final', 7);
  assert.throws(() => envelope(config, prepared, {...final, equipCount: 0}), /inventory coverage mismatch/);
  assert.throws(() => envelope(config, prepared, {...final, controlledPawnVerified: false}), /not controlled/);
  const body = envelope(config, prepared, final);
  const extract = items => store.extract(body.accountId, body.matchId, items, body.capture);
  assert.throws(() => extract(snapshot('final', 8).items), /inventory digest mismatch/);
  assert.equal(state(), 'entered');
  assert.equal(settlements(), 0);
  const receipt = extract(body.items);
  assert.equal(state(), 'extracted');
  assert.deepEqual(extract(body.items), receipt);
  assert.equal(settlements(), 1);
  const saved = loadout();
  assert.deepEqual(saved.character.items.find(item => item.slot === -1), final.items.at(-1));
  assert.equal(abortBoundMatch(store, config, prepared).state, 'extracted');
  assert.deepEqual(loadout(), saved);
});

test('cleanup before entry rejects a mismatched stored or prepared session binding', t => {
  const {store, config, prepared, loadout, state, settlements} = fixture(t);
  const before = loadout();
  const other = {...config.binding, runId: 'other-run'};
  const abort = (settings, round) => abortBoundMatch(store, settings, round);
  assert.throws(() => abort({...config, binding: other}, {...prepared, binding: other}), /binding mismatch/i);
  assert.throws(() => abort(config, {...prepared, binding: other}), /binding mismatch|identity mismatch/i);
  assert.throws(() => abort(config, {...prepared, binding: undefined}), /binding mismatch|identity mismatch/i);
  assert.equal(state(), 'prepared');
  assert.equal(settlements(), 0);
  assert.deepEqual(loadout(), before);
});

test('repeated cleanup before entry aborts once without changing inventory or settling', t => {
  const {store, config, prepared, loadout, state, settlements} = fixture(t);
  const before = loadout();
  const expected = {matchId: prepared.matchId, state: 'aborted', characterUnchanged: true};
  assert.deepEqual(abortBoundMatch(store, config, prepared), expected);
  assert.deepEqual(abortBoundMatch(store, config, prepared), expected);
  assert.equal(state(), 'aborted');
  assert.equal(settlements(), 0);
  assert.deepEqual(loadout(), before);
});
