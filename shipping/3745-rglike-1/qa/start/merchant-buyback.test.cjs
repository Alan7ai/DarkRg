'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {Application} = require(path.join(src, 'app/application.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {Store} = require(path.join(src, 'store/store.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));

test('3745 buyback list requires login and leaves the lobby channel and database intact', t => {
  const scratch = fs.mkdtempDisposableSync(path.join(instance, 'Test3745Buyback-'));
  let store;
  t.after(() => {
    try { store?.close(); } finally { scratch.remove(); }
  });
  store = new Store(path.join(scratch.path, 'qa.sqlite'));
  const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
  const app = new Application(schema, store, {classAssets: ['Id_PlayerCharacter_Fighter']});
  const channel = app.open();
  const send = (id, body = Buffer.alloc(0)) => app.dispatch(channel, id, body);
  assert.throws(() => send(1509), {status: 401});
  assert.equal(send(11).commandId, 12);
  const character = store.createInitializedCharacter(app.localAccount, {nickname: 'BuybackTest'},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  assert.ok(character.items.length > 0);
  const enter = app.codec.encode('DC.Packet.SC2S_LOBBY_ENTER_REQ', {characterId: character.id});
  assert.equal(send(21, enter).commandId, 22);

  store.db.exec('PRAGMA query_only=ON');
  const writes = () => store.db.prepare('SELECT total_changes() AS n').get().n;
  const before = writes();
  for (let i = 0; i < 2; i++) {
    const reply = send(1509);
    assert.equal(reply.commandId, 1510);
    assert.equal(reply.message, 'DC.Packet.SS2C_MERCHANT_BUY_BACK_LIST_RES');
    const list = app.codec.decode(reply.message, reply.body);
    assert.equal(list.result, app.generic.SUCCESS);
    assert.deepEqual(list.buyBackInfos ?? [], []);
    assert.equal(list.loopMessageFlag ?? 0, 0);
    assert.deepEqual(reply.notifications, []);
    assert.deepEqual(reply.postNotifications, []);
    assert.equal(send(1).commandId, 2);
  }
  assert.equal(send(1351).commandId, 1352);
  assert.equal(app.contexts.get(channel).selectedCharacter, character.id);
  assert.equal(writes(), before);
  app.close(channel);
});
