'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {after, before, test} = require('node:test');
const {randomUUID} = require('node:crypto');
const {installSettlement} = require('./install-settlement.cjs');

const baseline = path.resolve(__dirname, '../../../3745/runtime/lower-floor-3744/backend');
const temporary = fs.mkdtempSync(path.join(__dirname, '.settlement-test-'));
after(() => {
  assert.equal(path.dirname(fs.realpathSync(temporary)), fs.realpathSync(__dirname));
  fs.rmSync(temporary, {recursive: true, force: true});
});
const backend = path.join(temporary, 'runtime/lower-floor-3744/backend');
let Store, native, cells, shape, storageKey, initializationPlan, settleRun;
before(() => {
  for (const directory of ['src/store', 'config']) {
    fs.cpSync(path.join(baseline, directory), path.join(backend, directory), {recursive: true});
  }
  const defaultsPath = 'src/app/character-defaults.cjs';
  fs.mkdirSync(path.join(backend, 'src/app'));
  fs.copyFileSync(path.join(baseline, defaultsPath), path.join(backend, defaultsPath));
  const catalogPath = 'research/evidence/3094-native-all-item-catalog.json';
  fs.mkdirSync(path.join(temporary, 'research/evidence'), {recursive: true});
  fs.copyFileSync(path.join(baseline, '../../..', catalogPath), path.join(temporary, catalogPath));
  const edits = installSettlement(backend);
  const installed = edits.map(file => fs.readFileSync(file));
  assert.deepEqual(installSettlement(backend).map(file => fs.readFileSync(file)), installed);
  const capturePath = path.join(backend, 'src/store/courier-room.cjs');
  const currentCapture = fs.readFileSync(capturePath, 'utf8');
  const oldCapture = currentCapture.replace('[1, 2].includes(snapshot.rglike?.version)', 'snapshot.rglike?.version === 1');
  assert.notEqual(oldCapture, currentCapture);
  fs.writeFileSync(capturePath, oldCapture);
  assert.deepEqual(installSettlement(backend).map(file => fs.readFileSync(file)), installed);

  ({Store} = require(path.join(backend, 'src/store/store.cjs')));
  native = require(path.join(backend, 'src/store/match-inventory-capture.cjs'));
  ({cells, shape, storageKey} = require(path.join(backend, 'src/store/inventory-rules.cjs')));
  ({initializationPlan} = require(path.join(backend, defaultsPath)));
  ({settleRun} = require(path.join(backend, 'src/store/rglike-settle-run.cjs')));
});
const timestamp = Date.parse('2026-12-26T12:00:00Z');
const barbarian = 'DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian';

function item(id, asset, inventoryId, slotId, fields = {}) {
  return {
    id: String(id), slot: storageKey(inventoryId, slotId),
    payload: {itemId: `DesignDataItem:Id_Item_${asset}`, inventoryId, slotId, itemUniqueId: String(id), itemCount: 1, ...fields},
  };
}

const cost = parcels => parcels.reduce((total, parcel) => total + parcel.salePriceList[0].amount, 0);
const payment = (wallet, amount) => [{itemUniqueId: wallet.id, itemContentsCount: amount}];

function fund(f) {
  const wallet = item(321234567890n, 'GoldCoinChest', 4, 100, {itemContentsCount: 2000});
  f.insert(wallet);
  return wallet;
}

function fixture(t) {
  const file = path.join(backend, 'data', randomUUID() + '.sqlite');
  let store = new Store(file, () => timestamp);
  t.after(() => store.close());
  const account = store.account('lobby-account', 'local-password');
  const character = store.createInitializedCharacter(account.id, {nickname: 'LobbyBarbarian'}, initializationPlan(barbarian));
  const {id: characterId} = character;
  return {
    get store() { return store; },
    reopen() { store.close(); store = new Store(file, () => timestamp); },
    accountId: account.id,
    characterId,
    ordinary() {
      return {
        loadout: store.characterLoadout(account.id, characterId),
        stash: store.storageItems(account.id, characterId),
        provenance: store.characterInitialization(account.id, characterId),
      };
    },
    insert(row) {
      store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(row.id, characterId, row.slot, JSON.stringify(row.payload));
    },
    list() { return store.expressList(account.id, characterId); },
    claim(ids, dealItemList) {
      return store.claimExpress(account.id, characterId, {expressUniqueIds: ids, dealItemList});
    },
  };
}

function start(f, starterId = '371234567890', runId = 'test-' + randomUUID(), consumables = []) {
  const {store, accountId, characterId} = f;
  const binding = {
    version: 1, runId, clientPid: 123, clientStartUtc: new Date(timestamp).toISOString(), nonce: '1'.repeat(64),
  };
  const {id: matchId} = store.prepareMatch(accountId, characterId, binding);
  const starter = item(starterId, 'BattleAxe_1001', 3, 10);
  const identify = {accountId, characterId, matchId};
  const phaseCapture = (phase, items, sequence = 7) => ({
    version: 1, binding, ...identify, phase, items, sequence, playerKey: 'local-player', worldKey: 'local-arena',
    capturedAt: new Date(timestamp + sequence * 1000).toISOString(), errors: [], itemsSHA256: native.itemFingerprint(items),
    inventories: [2, 3].map(inventoryId => {
      const count = items.filter(row => row.payload.inventoryId === inventoryId).length;
      return {inventoryId, expectedCount: count, readCount: count, complete: true};
    }),
    ...(phase === 'final' ? {extraction: {kind: 'native-extraction-accepted', accepted: true, sequence}} : {}),
  });
  // Keep the normal role snapshot for the boundary test and run the real
  // entry validator on the arena loadout.
  const snapshot = JSON.parse(store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(matchId).snapshot);
  snapshot.roundMode = 'rglike';
  snapshot.rglike = {version: consumables.length ? 2 : 1, runId, starterItemUniqueId: starter.id};
  if (consumables.length) snapshot.rglike.starterConsumableUniqueIds = consumables.map(({id}) => id);
  const entryItems = [starter, ...consumables];
  snapshot.inventoryEntryCapture = native.capture(phaseCapture('entry', entryItems, 1), {
    binding, ...identify, phase: 'entry', items: entryItems,
  });
  store.db.prepare("UPDATE matches SET state='entered',snapshot=? WHERE id=?").run(JSON.stringify(snapshot), matchId);
  return {
    matchId, runId, snapshot, starter, phaseCapture,
    request(outcome, capture) { return {...identify, runId, outcome, capture}; },
    settle(outcome, capture) { return settleRun(f.store, this.request(outcome, capture)); },
    state() { return f.store.db.prepare('SELECT state FROM matches WHERE id=?').get(matchId).state; },
  };
}

test('extraction preserves ordinary role and delivers real gear and loot through the native Expressman', t => {
  const f = fixture(t);
  const stashRow = item(321234567891n, 'Bandage_1001', 4, 10);
  f.insert(stashRow);
  const wallet = fund(f);
  const before = f.ordinary();
  const round = start(f);
  const axe = item(113, 'BattleAxe_1001', 2, 0, {secondaryPropertyArray: [{propertyTypeId: 'PhysicalPower', propertyValue: 2}]});
  const gold = item(114, 'GoldCoins', 2, 9, {itemCount: 21});
  const capture = round.phaseCapture('final', [round.starter, axe, gold]);
  const receipt = round.settle('extracted', capture);
  assert.equal(receipt.itemCount, 2);
  assert.equal(round.state(), 'extracted');
  assert.deepEqual(f.ordinary(), before);
  assert.equal(f.list().length, 2);
  assert.deepEqual(f.list().map(row => row.salePriceList[0].amount).sort((a, b) => a - b), [5, 105]);

  f.reopen();
  assert.deepEqual(round.settle('extracted', capture), receipt);
  const pending = f.list();
  const tickets = pending.map(ticket => ticket.expressUniqueId);
  assert.throws(() => f.claim(tickets), /FAIL_EXPRESS_SHORTAGE_AMOUNT/);
  assert.throws(() => f.claim(tickets, payment(wallet, cost(pending) - 1)), /FAIL_EXPRESS_SHORTAGE_AMOUNT/);
  assert.deepEqual(f.list(), pending);
  assert.deepEqual(f.ordinary(), before);
  f.claim(tickets, payment(wallet, cost(pending)));
  assert.deepEqual(f.list(), []);
  const afterClaim = f.ordinary();
  assert.equal(afterClaim.stash.find(row => row.id === wallet.id).payload.itemContentsCount, 1890);
  const all = [...afterClaim.loadout.character.items, ...afterClaim.stash];
  const prior = new Set([...before.loadout.character.items, ...before.stash].map(({id}) => id));
  const claimed = all.filter(row => !prior.has(row.id));
  assert.equal(claimed.length, 2);
  const realAxe = claimed.find(row => row.payload.itemId === axe.payload.itemId);
  assert.deepEqual(realAxe.payload.secondaryPropertyArray, axe.payload.secondaryPropertyArray);
  assert.ok(claimed.some(row => row.payload.itemId === gold.payload.itemId && row.payload.itemCount === 21));
  assert.ok(claimed.every(row => row.id !== round.starter.id && row.id !== axe.id && row.id !== gold.id));
  f.claim(tickets);
  assert.deepEqual(round.settle('extracted', capture), receipt);
  assert.deepEqual(f.list(), []);
  assert.deepEqual(f.ordinary(), afterClaim);
});

test('withdrawal and clear exclude bound supplies and ship matching finds with their captured counts', t => {
  const f = fixture(t);
  const before = f.ordinary();
  for (const [outcome, phase] of [['extracted', 'final'], ['cleared', 'rglike-cleared']]) {
    const torch = item(371234567891n, 'Torch_1001', 3, 8);
    const thrownTorch = item(371234567892n, 'Torch_1001', 3, 9);
    const potion = item(371234567893n, 'HealingPotion_1001', 3, 15, {itemCount: 3});
    const round = start(f, undefined, undefined, [torch, thrownTorch, potion]);
    const unusedTorch = item(torch.id, 'Torch_1001', 2, 0);
    const unusedPotion = item(potion.id, 'HealingPotion_1001', 2, 1, {itemCount: 2});
    const foundTorch = item(121, 'Torch_1001', 2, 2, {lootState: 2, tradable: 1});
    const foundPotion = item(122, 'HealingPotion_1001', 2, 3, {itemCount: 2, lootState: 2, tradable: 1});
    const purchasedPotion = item(123, 'HealingPotion_1001', 2, 4);
    const capture = round.phaseCapture(phase,
      [round.starter, unusedTorch, unusedPotion, foundTorch, foundPotion, purchasedPotion]);
    const receipt = round.settle(outcome, capture);
    assert.equal(receipt.itemCount, 3);
    const rows = f.store.db.prepare('SELECT native_item_id AS observed FROM match_item_identities WHERE match_id=? ORDER BY observed')
      .all(round.matchId).map(row => row.observed);
    assert.deepEqual(rows, [foundTorch.id, foundPotion.id, purchasedPotion.id]);
    const shipment = f.store.db.prepare('SELECT manifest FROM express_shipments WHERE match_id=?').get(round.matchId);
    assert.deepEqual(JSON.parse(shipment.manifest).map(({itemCount}) => itemCount), [1, 2, 1]);
    assert.deepEqual(round.settle(outcome, capture), receipt);
    assert.deepEqual(f.ordinary(), before);
  }
});

test('a stale or duplicate starter binding cannot settle a run with supplies', t => {
  const f = fixture(t);
  const firstTorch = item(371234567891n, 'Torch_1001', 3, 8);
  const secondTorch = item(371234567892n, 'Torch_1001', 3, 9);
  const potion = item(371234567893n, 'HealingPotion_1001', 3, 15, {itemCount: 3});
  const round = start(f, undefined, undefined, [firstTorch, secondTorch, potion]);
  const accepted = round.phaseCapture('final', []);
  const update = f.store.db.prepare('UPDATE matches SET snapshot=? WHERE id=?');
  for (const [id, error] of [[firstTorch.id, /Invalid Roguelike starter inventory binding/],
    ['371234567894', /Bound Roguelike entry/]]) {
    const snapshot = structuredClone(round.snapshot);
    snapshot.rglike.starterConsumableUniqueIds[2] = id;
    update.run(JSON.stringify(snapshot), round.matchId);
    assert.throws(() => round.settle('extracted', accepted), error);
    assert.equal(round.state(), 'entered');
    assert.deepEqual(f.list(), []);
  }
  update.run(JSON.stringify(round.snapshot), round.matchId);
  assert.equal(round.settle('extracted', accepted).itemCount, 0);
});

test('full bag and stash preserve the clear parcel until there is space', t => {
  const f = fixture(t);
  const wallet = fund(f);
  const occupied = new Set(f.ordinary().loadout.character.items.filter(row => row.payload.inventoryId === 2)
    .flatMap(row => cells(row.payload.slotId, shape(row.payload.itemId))));
  for (let slot = 0; slot < 50; slot++) {
    if (!occupied.has(slot)) f.insert(item(422222220000n + BigInt(slot), 'Bandage_1001', 2, slot));
  }
  const walletCells = cells(wallet.payload.slotId, shape(wallet.payload.itemId), 4);
  for (let slot = 0; slot < 240; slot++) {
    if (!walletCells.includes(slot)) f.insert(item(433333330000n + BigInt(slot), 'Bandage_1001', 4, slot));
  }
  const before = f.ordinary();
  const clear = start(f);
  const bandage = item(225, 'Bandage_1001', 2, 0);
  const capture = clear.phaseCapture('rglike-cleared', [clear.starter, bandage]);
  assert.equal(clear.settle('cleared', capture).itemCount, 1);
  assert.deepEqual(f.ordinary(), before);
  const [pending] = f.list();
  const fee = payment(wallet, cost([pending]));
  assert.throws(() => f.claim([pending.expressUniqueId], fee), /FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED/);
  assert.deepEqual(f.list(), [pending]);
  assert.deepEqual(f.ordinary(), before);
  f.store.db.prepare('DELETE FROM items WHERE id=?').run('433333330000');
  f.claim([pending.expressUniqueId], fee);
  assert.deepEqual(f.list(), []);
  assert.ok(f.ordinary().stash.some(row => row.payload.slotId === 0 && row.payload.itemId === bandage.payload.itemId));
});

test('death and abandonment discard gear and allow fresh rounds', t => {
  const f = fixture(t);
  const before = f.ordinary();
  const failed = start(f);
  const stale = failed.phaseCapture('final', [failed.starter, item(9, 'Bandage_1001', 2, 0)]);
  assert.throws(() => failed.settle('dead'), /no matching confirmed outcome/);
  f.store.abortMatch(f.accountId, failed.matchId, {reason: 'player-health-zero', generation: 1});
  const receipt = failed.settle('dead');
  assert.equal(receipt.itemCount, 0);
  assert.throws(() => failed.settle('extracted', stale), /cannot return items/);
  assert.deepEqual(f.list(), []);
  assert.deepEqual(f.ordinary(), before);

  f.reopen();
  assert.deepEqual(failed.settle('dead'), receipt);
  const abandoned = start(f, '371234567891', failed.runId);
  assert.throws(() => abandoned.settle('extracted', stale), /phase mismatch/);
  f.store.abandonMatch(f.accountId, f.characterId, abandoned.matchId,
    abandoned.snapshot.inventoryCaptureBinding, {reason: 'native-level-transition-to-lobby', lobbyLoadStartedAt: stale.capturedAt});
  assert.equal(abandoned.settle('abandoned').itemCount, 0);
  assert.throws(() => abandoned.settle('dead'), /no matching confirmed outcome/);
  const third = start(f, '371234567892', failed.runId);
  assert.equal(third.settle('cleared', third.phaseCapture('rglike-cleared', [third.starter])).itemCount, 0);
  assert.deepEqual(f.list(), []);
  assert.deepEqual(f.ordinary(), before);
});

test('foreign/stale capture, partial inventory and conflicting replays leave parcels unchanged', t => {
  const f = fixture(t);
  const wallet = fund(f);
  const ordinaryBag = item(321234567892n, 'Bandage_1001', 2, 0);
  f.insert(ordinaryBag);
  const round = start(f);
  const loot = item(42, 'Bandage_1001', 2, 0);
  const accepted = round.phaseCapture('final', [loot]);
  assert.throws(() => round.settle('extracted', {...accepted, worldKey: 'elsewhere'}), /player\/world changed/);
  assert.throws(() => round.settle('extracted', {...accepted, extraction: undefined}), /accepted extraction/);
  assert.throws(() => round.settle('extracted', {...accepted, inventories: accepted.inventories.slice(0, 1)}), /incomplete/);
  assert.throws(() => settleRun(f.store, {...round.request('extracted', accepted), runId: 'other-round'}), /Unbound/);
  const other = f.store.account('second-account', 'local-password');
  assert.throws(() => settleRun(f.store, {...round.request('extracted', accepted), accountId: other.id}), /Character not found/);
  assert.deepEqual(f.list(), []);
  assert.equal(round.state(), 'entered');
  assert.throws(() => round.settle('extracted', round.phaseCapture('final', [ordinaryBag])), /Ordinary inventory/);

  round.settle('extracted', accepted);
  const pending = f.list();
  assert.throws(() => round.settle('extracted', round.phaseCapture('final', [])), /Conflicting/);
  assert.throws(() => round.settle('cleared', round.phaseCapture('rglike-cleared', [loot])), /Conflicting/);
  const second = start(f, '371234567891');
  second.settle('extracted', second.phaseCapture('final', [loot]));
  assert.equal(f.list().length, pending.length + 1);
  f.claim(f.list().map(row => row.expressUniqueId), payment(wallet, cost(f.list())));
  assert.deepEqual(f.list(), []);
});

test('a mid-shipment write failure rolls back the match and succeeds exactly once on retry', t => {
  const f = fixture(t);
  const round = start(f);
  const capture = round.phaseCapture('final', [item(37, 'Bandage_1001', 2, 0), item(38, 'GoldCoins', 2, 1)]);
  f.store.db.exec(`CREATE TRIGGER injected_parcel_error BEFORE INSERT ON express_items
    WHEN EXISTS (SELECT 1 FROM express_items WHERE match_id=NEW.match_id)
    BEGIN SELECT RAISE(ABORT,'injected second parcel failure'); END`);
  assert.throws(() => round.settle('extracted', capture), /injected second parcel failure/);
  for (const table of ['express_shipments', 'express_items', 'match_item_identities', 'settlements']) {
    assert.equal(f.store.db.prepare('SELECT count(*) AS count FROM ' + table).get().count, 0);
  }
  assert.equal(round.state(), 'entered');
  f.store.db.exec('DROP TRIGGER injected_parcel_error');
  assert.equal(round.settle('extracted', capture).itemCount, 2);
  assert.equal(f.list().length, 2);
});

test('ordinary matches and Expressman fees follow the existing path', t => {
  const f = fixture(t);
  const {store, accountId, characterId} = f;
  const {id: matchId} = store.prepareMatch(accountId, characterId);
  store.enterMatch(accountId, matchId);
  const character = store.getCharacter(accountId, characterId);
  assert.throws(() => settleRun(store, {accountId, characterId, matchId, runId: 'test', outcome: 'cleared'}), /Unbound/);
  store.extract(accountId, matchId, character.items.map(({id, slot, payload}) => ({id, slot, payload})));
  const bandage = item(37, 'Bandage_1001', 2, 0).payload;
  store.db.prepare('INSERT INTO express_shipments VALUES(?,?)').run(matchId, JSON.stringify([bandage]));
  store.db.prepare('INSERT INTO express_items(ticket,match_id,native_id,payload) VALUES(?,?,?,?)')
    .run('411111111111', matchId, '37', JSON.stringify(bandage));
  const [pending] = f.list();
  assert.ok(pending.salePriceList[0].amount > 0);
  assert.throws(() => f.claim([pending.expressUniqueId]), /FAIL_EXPRESS_SHORTAGE_AMOUNT/);
  assert.deepEqual(f.list(), [pending]);
  const cash = item(321234567891n, 'GoldCoins', 4, 10, {itemCount: 25});
  f.insert(cash);
  f.claim([pending.expressUniqueId], [{itemUniqueId: cash.id, itemCount: pending.salePriceList[0].amount}]);
  assert.deepEqual(f.list(), []);
  assert.equal(f.ordinary().stash.find(row => row.id === cash.id).payload.itemCount, 25 - pending.salePriceList[0].amount);
});

test('the lobby protocol preserves reward and historical item marks through paid courier claims', t => {
  const f = fixture(t);
  const wallet = fund(f);
  const {loadSchema} = require(path.join(baseline, 'src/protocol/schema.cjs'));
  const {Application} = require(path.join(baseline, 'src/app/application.cjs'));
  const schema = loadSchema(path.join(baseline, '../../../research/evidence/descriptors'));
  const {store, accountId, characterId} = f;
  const app = new Application(schema, store, {merchantAssets: ['Id_Merchant_Expressman']});
  const channel = app.open();
  const {token} = store.login('lobby-account', 'local-password');
  Object.assign(app.contexts.get(channel), {state: 'authenticated', accountId, token, selectedCharacter: characterId});
  const request = (name, payload) => {
    const result = app.dispatch(channel, app.commands[name], app.codec.encode('DC.Packet.S' + name, payload));
    return {body: app.codec.decode(result.message, result.body), notifications: result.postNotifications};
  };
  const round = start(f);
  const lootMarks = {lootState: 2, tradable: 1, originType: 0};
  const historicalMarks = {lootState: 0, tradable: 0, originType: 0};
  const reward = item(119, 'VikingSword_2001', 2, 0, lootMarks);
  const historical = item(120, 'HeavyBoots_2001', 2, 4, historicalMarks);
  const capture = round.phaseCapture('rglike-cleared', [round.starter, reward, historical]);
  assert.equal(round.settle('cleared', capture).itemCount, 2);

  const {body} = request('C2S_MERCHANT_EXPRESS_LIST_REQ', {});
  assert.equal(body.infos.length, 2);
  assert.ok(body.infos.every(parcel => parcel.salePriceList[0].amount > 0));
  const purchase = request('C2S_MERCHANT_EXPRESS_BUY_REQ', {
    expressUniqueIds: body.infos.map(parcel => parcel.expressUniqueId),
    dealItemList: payment(wallet, cost(body.infos)),
  });
  assert.equal(purchase.body.result, app.generic.SUCCESS);
  const refresh = purchase.notifications[0];
  assert.equal(refresh.commandId, app.commands.S2C_LOBBY_CHARACTER_INFO_RES);
  const {characterDataBase: character} = app.codec.decode(refresh.message, refresh.body);
  const refreshedItems = [
    ...character.CharacterItemList ?? [],
    ...character.CharacterStorageItemList ?? [],
    ...character.CharacterStorageInfos?.flatMap(page => page.CharacterStorageItemList ?? []) ?? [],
  ];
  const {loadout, stash} = f.ordinary();
  const persistedItems = [...loadout.character.items, ...stash].map(row => row.payload);
  const parcelItems = body.infos.map(parcel => parcel.itemInfo);
  for (const [row, marks] of [[reward, lootMarks], [historical, historicalMarks]]) {
    const asset = row.payload.itemId.split(':').at(-1);
    for (const items of [parcelItems, refreshedItems, persistedItems]) {
      const delivered = items.find(candidate => candidate.itemId.split(':').at(-1) === asset);
      assert.ok(delivered, asset);
      for (const [name, value] of Object.entries(marks)) {
        assert.equal(delivered[name], value, `${asset} ${name}`);
      }
    }
  }
  assert.deepEqual(f.list(), []);
});
