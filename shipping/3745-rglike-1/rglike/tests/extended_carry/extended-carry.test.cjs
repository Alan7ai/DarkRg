'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {after, before, test} = require('node:test');
const {copyRuntime, createFixture} = require('../carry_check/fixture.cjs');
const {starterIds} = require('../journey/starter.cjs');
const {readSettlement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const {stageNonce} = require('../../core/plan.cjs');
const {readRglResult, resultSlotName} = require('../../ue_exit/read-result.cjs');
const {decodeSlot, encodeSlot} = require('../../../framework/layout/slot.cjs');

const temporary = fs.mkdtempDisposableSync(path.join(__dirname, '.extended-carry-'));
const saveDirectory = path.join(temporary.path, 'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
before(() => copyRuntime(temporary.path));
after(() => temporary.remove());

const armorAndUtilities = [
  [1, 'BarbutaHelm_1001'], [2, 'AdventurerTunic_1001'], [3, 'LeatherGloves_1001'],
  [4, 'ClothPants_1001'], [5, 'RuggedBoots_1001'], [8, 'Bandage_1001'],
  [9, 'HealingPotion_1001'], [12, 'HorsemansAxe_1001'], [13, 'Hatchet_1001'],
  [14, 'FranciscaAxe_1001'], [15, 'ProtectionPotion_1001'], [16, 'Torch_1001'],
  [17, 'Ale_1001'], [22, 'AdventurerCloak_1001'],
];
const jewelry = [[19, 'BearPendant_3001'], [20, 'RingOfVitality_3001'], [21, 'RingOfCourage_3001']];
const trials = [
  {count: 65, stage: 4, keepStarter: true, accessories: []},
  {count: 68, stage: 10, keepStarter: true, accessories: jewelry},
  {count: 69, stage: 14, keepStarter: false, accessories: jewelry},
  {count: 70, stage: 15, keepStarter: false, accessories: [...jewelry, [23, 'WhiteSash_1001']]},
];

function fullCarry(f, round, {count, keepStarter, accessories}) {
  const [starter] = round.prepared.items;
  const items = Array.from({length: 50}, (_, slot) =>
    f.item(9007200510103000n + BigInt(slot), 'GoldCoins', 2, slot, {itemCount: 25, lootState: 2}));
  const equipped = [...armorAndUtilities, ...accessories];
  if (keepStarter) items.push(starter);
  else equipped.push([10, 'Club_1001'], [11, 'Hatchet_1001']);
  for (const [slot, asset] of equipped) {
    items.push(f.item(9007200510103200n + BigInt(slot), asset, 3, slot, {lootState: 2}));
  }
  assert.equal(items.length, count);
  const character = {...f.read().loadout.character, items};
  for (const row of items) {
    f.placement(character, row, row.payload.inventoryId, row.payload.slotId);
  }
  return items;
}

function terminalEvidence(round, stage, items) {
  const {prepared} = round;
  const {matchId, accountId, characterId, rglikePlan} = prepared;
  const {matchKey, generation, planDigest} = rglikePlan;
  const entry = {matchId, accountId, characterId, capture: round.capture('entry', prepared.items, 1)};
  const rows = ['DND3745.RglResult.1', matchKey, String(generation), planDigest,
    String(stage), stageNonce(rglikePlan, stage), stage === 15 ? 'cleared' : 'withdrawn', stage % 5 ? 'kills' : 'boss'];
  const result = path.join(saveDirectory, resultSlotName(matchKey));
  fs.writeFileSync(result, encodeSlot(rows));
  const capture = round.capture('final', items);
  const mtime = Date.parse(capture.capturedAt) / 1000 + 3;
  fs.utimesSync(result, mtime, mtime);
  const pawn = capture.nativeCharacterBinding.pawnKey;
  const snapshot = {...capture, pawn, complete: true, nativeStatus: 100, nativeSequence: 2,
    escapeObservation: {status: 'native_edge_returned', calls: 1, completed: 1, accepted: 1,
      accountMatches: 1, finalStatus: 100, pawn}};
  return changed => readSettlement(prepared, entry, {...snapshot, ...changed},
    expected => readRglResult(saveDirectory, expected, decodeSlot));
}

function manifest(f, matchId) {
  return f.store.db.prepare(`SELECT i.native_item_id AS observed, e.ticket, e.native_id AS itemId,
    e.claimed_id AS claimed, e.payload
    FROM express_items e JOIN match_item_identities i
      ON i.match_id=e.match_id AND i.persistent_item_id=e.native_id
    WHERE e.match_id=? ORDER BY i.native_item_id`).all(matchId);
}

const parcelItemPayload = payload => {
  const {itemUniqueId, inventoryId, slotId, ...properties} = payload;
  return properties;
};

for (const trial of trials) {
  test(`${trial.count} carry rows pass terminal verification and write one exact parcel per eligible UID`, async t => {
    const f = createFixture(t, temporary.path);
    f.fundCourier();
    const fillBag = trial.count === 70 ? f.fill(2) : [];
    const fillStash = trial.count === 70 ? f.fill(4) : [];
    const prior = f.read();
    const round = await f.start('rglike');
    const initialIds = starterIds(round.prepared);
    const items = fullCarry(f, round, trial);
    const eligible = new Map(items.filter(row => !initialIds.includes(row.id)).map(row => [row.id, row.payload]));
    const operation = trial.stage === 15 ? 'rglike-cleared' : 'rglike-extract';
    const outcome = trial.stage === 15 ? 'cleared' : 'extracted';
    const terminal = terminalEvidence(round, trial.stage, items);
    assert.equal(terminal().operation, operation);
    const receipt = round.finish(trial.stage, items);
    assert.equal(receipt.outcome, outcome);
    assert.equal(receipt.itemCount, eligible.size);
    assert.equal(round.state(), 'extracted');
    assert.deepEqual(f.read(), prior);
    assert.deepEqual(round.finish(trial.stage, items), receipt);

    const offers = f.list();
    const records = manifest(f, round.matchId);
    assert.equal(offers.length, eligible.size);
    assert.deepEqual(new Set(records.map(row => row.observed)), new Set(eligible.keys()));
    assert.deepEqual(new Set(offers.map(row => String(row.expressUniqueId))), new Set(records.map(row => row.ticket)));
    assert.equal(new Set(records.flatMap(row => [row.ticket, row.itemId])).size, records.length * 2);
    for (const row of records) {
      assert.ok(!eligible.has(row.ticket) && !eligible.has(row.itemId));
      const parcel = JSON.parse(row.payload);
      assert.equal(parcel.itemUniqueId, row.itemId);
      assert.deepEqual(parcelItemPayload(parcel), parcelItemPayload(eligible.get(row.observed)));
    }
    for (const offer of offers) assert.ok(offer.salePriceList[0].amount > 0);
    const fee = offers.reduce((total, offer) => total + offer.salePriceList[0].amount, 0);

    if (trial.count === 70) {
      const noSpace = f.app.generic.FAIL_EXPRESS_ITEM_DISTRIBUTION_FAILED;
      assert.equal(f.claim(offers).body.result, noSpace);
      assert.deepEqual(f.read(), prior);
      assert.deepEqual(f.list(), offers);
      f.remove(fillBag.at(-1));
      const oneFreeCell = f.read();
      const coin = offers.find(row => row.itemInfo.itemId.endsWith(':Id_Item_GoldCoins'));
      const cloak = offers.find(row => row.itemInfo.itemId.endsWith(':Id_Item_AdventurerCloak_1001'));
      assert.equal(f.claim([coin, cloak]).body.result, noSpace);
      assert.deepEqual(f.read(), oneFreeCell);
      assert.deepEqual(f.list(), offers);
      for (const row of fillStash) f.remove(row);
      round.release();
      f.reopen();
      assert.deepEqual(f.list(), offers);
    } else {
      round.release();
    }

    const claim = f.claim(offers);
    assert.equal(claim.body.result, f.app.generic.SUCCESS);
    assert.ok(claim.data);
    assert.deepEqual(f.list(), []);
    const afterClaim = f.read();
    const saved = new Map([...afterClaim.loadout.character.items, ...afterClaim.stash].map(row => [row.id, row.payload]));
    const storage = f.send('C2S_STORAGE_INFO_REQ').body.storageItems;
    const visible = new Map([...claim.data.CharacterItemList, ...storage].map(row => [String(row.itemUniqueId), row]));
    for (const row of manifest(f, round.matchId)) {
      assert.equal(row.claimed, row.itemId);
      const persisted = saved.get(row.claimed);
      assert.ok([2, 4].includes(persisted?.inventoryId));
      assert.deepEqual(parcelItemPayload(persisted), parcelItemPayload(eligible.get(row.observed)));
      const wire = visible.get(row.claimed);
      assert.equal(wire?.itemId.split(':').at(-1), persisted.itemId.split(':').at(-1));
      for (const property of ['inventoryId', 'slotId', 'itemCount', 'lootState']) {
        assert.equal(wire[property], persisted[property], property);
      }
    }
    assert.deepEqual(afterClaim.loadout.character.items.filter(row => row.payload.inventoryId === 3),
      prior.loadout.character.items.filter(row => row.payload.inventoryId === 3));
    assert.equal(f.goldBalance({items: [...afterClaim.loadout.character.items, ...afterClaim.stash]}), 10000 + 1250 - fee);
    assert.equal(f.claim(offers).body.result, f.app.generic.SUCCESS);
    assert.deepEqual(f.read(), afterClaim);

    let last = round;
    if (trial.count === 70) {
      const ordinary = await f.start('ordinary');
      assert.equal(ordinary.sourceGeneration, round.sourceGeneration + 1);
      assert.deepEqual(ordinary.prepared.items, afterClaim.loadout.character.items);
      assert.equal(ordinary.finish(1, ordinary.prepared.items).itemCount, ordinary.prepared.items.length);
      assert.deepEqual(f.list(), []);
      ordinary.release();
      last = ordinary;
    }
    const next = await f.start('rglike');
    assert.equal(next.sourceGeneration, last.sourceGeneration + 1);
    assert.equal(new Set([...initialIds, ...starterIds(next.prepared)]).size, 8);
    assert.equal(next.finish(15, next.prepared.items).itemCount, 0);
    assert.deepEqual(f.list(), []);
    assert.deepEqual(f.read().loadout.character.items, afterClaim.loadout.character.items);
    assert.deepEqual(f.read().stash, afterClaim.stash);
    next.release();
  });
}

test('rejected native capture, 71st row, and duplicate UID cannot produce parcels or consume the match', async t => {
  const f = createFixture(t, temporary.path);
  const beforeMatch = f.read();
  const round = await f.start('rglike');
  const items = fullCarry(f, round, trials.at(-1));
  const readTerminal = terminalEvidence(round, 15, items);
  assert.throws(() => readTerminal({complete: false, nativeStatus: 11}), /complete native post-entry inventory/i);
  assert.throws(() => readTerminal({escapeObservation: {accepted: 0}}), /native escape acceptance missing/i);

  assert.throws(() => round.finish(15, [...items, f.item(9007200510104000n, 'GoldCoins', 2, 0)]),
    /overlap|capacity|limit|too many/i);
  const duplicateUid = items.map((row, index) => index === 1
    ? {...row, id: items[0].id, payload: {...row.payload, itemUniqueId: items[0].id}}
    : row);
  assert.throws(() => round.finish(15, duplicateUid), /invalid room item|duplicate/i);
  assert.equal(round.state(), 'entered');
  assert.deepEqual(f.read(), beforeMatch);
  assert.deepEqual(f.list(), []);
  assert.deepEqual(manifest(f, round.matchId), []);

  assert.equal(round.finish(15, items).itemCount, 70);
  assert.equal(f.list().length, 70);
  round.release();
});
