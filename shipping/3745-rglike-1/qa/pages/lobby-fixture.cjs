'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {once} = require('node:events');
const src = path.resolve(__dirname, '../../runtime/lower-floor-3744/backend/src');
const {createService} = require(path.join(src, 'server.cjs'));
const {FrameDecoder, encodeFrame} = require(path.join(src, 'protocol/frame.cjs'));

async function fixture(t) {
  const dir = fs.mkdtempDisposableSync(path.resolve(src, '../../Test3745Pages-'));
  const log = path.join(dir.path, 'service.jsonl');
  let service;
  t.after(async () => {
    try { await service?.close(); } finally { dir.remove(); }
  });
  service = createService({database: path.join(dir.path, 'qa.sqlite'), log});
  await service.start(0);
  const {application: app, store: {db}} = service;
  const message = id => 'DC.Packet.S' + app.names.get(id);
  const frame = ([id, value = {}]) => encodeFrame(id, app.codec.encode(message(id), value));
  const audit = () => fs.readFileSync(log, 'utf8').trim().split(/\r?\n/).map(line => JSON.parse(line));
  async function connect() {
    const socket = net.connect(service.lobby.server.address().port, '127.0.0.1');
    socket.setTimeout(5000, () => socket.destroy(new Error('No reply on loopback')));
    await once(socket, 'connect');
    const decoder = new FrameDecoder(), stream = socket[Symbol.asyncIterator](), pending = [];
    async function exchange(requests, expected = requests.map(([id]) => id + 1)) {
      socket.write(Buffer.concat(requests.map(frame)));
      const values = [];
      for (const id of expected) {
        while (!pending.length) {
          const chunk = await stream.next();
          assert.ok(!chunk.done, 'Disconnected before ' + message(id));
          pending.push(...decoder.push(chunk.value));
        }
        const response = pending.shift();
        assert.equal(response.commandId, id, message(id));
        assert.equal(response.unknown, 0x0100);
        values.push(app.codec.decode(message(id), response.body));
      }
      assert.equal(pending.length, 0, 'unexpected extra frames');
      return values;
    }
    return {socket, exchange, stream};
  }
  return {app, db, audit, connect, frame};
}

async function enter(app, exchange) {
  const eulaHash = 'a'.repeat(64);
  const [name, login, , agreed, selected, , empty] = await exchange(
    [[11, {eulaHash}], [26], [23, {eulaHash, isAgree: 1}], [41], [17]], [921, 12, 27, 24, 42, 25, 18]);
  assert.equal(login.Result, app.loginResults.SUCCESS);
  assert.equal(agreed.result, app.generic.SUCCESS);
  assert.equal(name.accountNickname, 'LocalLearner');
  assert.equal(selected.result, app.generic.SUCCESS);
  assert.equal(empty.totalCharacterCount ?? 0, 0);
  const [created, , list] = await exchange([[15, {
    nickName: 'PageTester', characterClass: 'DesignDataPlayerCharacter:Id_PlayerCharacter_Fighter', gender: 1,
  }], [17]], [16, 25, 18]);
  assert.equal(created.result, app.generic.SUCCESS);
  assert.equal(list.totalCharacterCount, 1);
  const {characterId, nickName} = list.characterList[0];
  assert.equal(nickName.originalNickName, 'PageTester');
  // This branch publishes the two Arena notices before acknowledging lobby entry.
  const [, , role, , policy, schedule, entry] = await exchange([[21, {characterId}]],
    [10550, 3032, 44, 10101, app.commands.S2C_SERVICE_POLICY_NOT, app.commands.S2C_ARENA_SCHEDULE_NOT, 22]);
  assert(policy.policyList.some(row => row.policyType === 59 && row.policyValue === 1));
  assert(schedule.schedules.some(row => row.gameType === 8));
  assert.equal(entry.result, app.generic.SUCCESS);
  assert.equal(entry.accountId, login.accountId);
  assert.equal(role.characterDataBase.characterId, characterId);
  assert.ok(role.characterDataBase.CharacterItemList.length > 0);
  return {list, role};
}

module.exports = {fixture, enter};
