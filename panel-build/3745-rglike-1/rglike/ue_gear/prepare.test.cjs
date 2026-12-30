'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const test = require('node:test');
const {prepareGear, cardsPerStage, rewardLootFields} = require('./prepare.cjs');
const {drawItemHand} = require('../gear_pool/offers.cjs');
const {makeRolledCard, readRolledCard} = require('../gear_pool/rolled_card.cjs');
const {rollGear} = require('../gear_pool/rolls/index.cjs');
const {candidatesFor} = require('../gear_pool/consumables.cjs');
const {items: catalog} = require('../gear_pool/catalog.json');
const {floors} = require('../rooms/rooms.json');
const {drawTraits} = require('../traits/catalog.cjs');
const {buildDeck, deckEvents, format, gearEvents, maxRewardWireBytes, readDeck, stageNonce} = require('../core/plan.cjs');
const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');
const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');

const codec = new Codec(loadSchema(path.resolve(__dirname, '../../../3745/research/evidence/descriptors')));
const reserve = (stage, card) => String(920000000000000000n + BigInt((stage - 1) * 18 + card));
const wireType = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

function fixture() {
  const deck = {magic: format.magic, matchKey: '1'.repeat(32), generation: 2, planDigest: '2'.repeat(64)};
  deck.stages = Array.from({length: 15}, (_, position) => {
    const index = position + 1;
    const hand = drawItemHand({seed: 'prepare-fixture', stage: index});
    return {index, nonce: stageNonce(deck, index), ...hand};
  });
  return deck;
}

test('each of 252 initial and refresh cards encodes one exact native resource and reserved UID', () => {
  const deck = fixture();
  const rows = prepareGear(deck, codec, reserve);
  assert.equal(rows.length, 252);
  assert.equal(new Set(rows.map(row => row.uid)).size, 252);
  assert.deepEqual(rows, prepareGear(deck, codec, reserve));
  for (const [position, row] of rows.entries()) {
    const {index, nonce, rewards, rerolls} = deck.stages[Math.floor(position / 18)];
    const card = position % 18 + 1;
    assert.equal(row.stage, index);
    assert.equal(row.stageNonce, nonce);
    assert.equal(row.card, card);
    assert.equal(row.uid, reserve(index, card));
    const choice = [...rewards, ...rerolls][card - 1];
    assert.equal(choice.kind, 'gear');
    assert.equal(row.itemId, choice.id);
    const message = codec.decode(wireType, Buffer.from(row.wire44Hex, 'hex'));
    const stats = readRolledCard(choice);
    if (!stats.secondaryPropertyArray.length) delete stats.secondaryPropertyArray;
    if (!stats.primaryPropertyArray.length) delete stats.primaryPropertyArray;
    assert.deepEqual(message, {result: 1, characterDataBase: {CharacterItemList: [{
      itemId: row.itemId, inventoryId: 2, slotId: 0, itemCount: 1, itemUniqueId: BigInt(row.uid),
      lootState: 2, tradable: 1, originType: 0, ...stats,
    }]}});
  }
});

function maximumHelmetDeck() {
  const identity = {matchKey: '1'.repeat(32), generation: 2, planDigest: '2'.repeat(64)};
  const seed = 'prepare-maximum-helmets';
  const stage = format.stages - 1;
  const initial = 2;
  const final = cardsPerStage - 1;
  const helmets = ['BarbutaHelm', 'Gjermundbu'].map((family, index) => {
    const item = catalog[`DesignDataItem:Id_Item_${family}_7001`];
    const card = index === 0 ? initial : final;
    const roll = rollGear({item, seed: JSON.stringify(seed), stage, card});
    return {card, roll, offer: makeRolledCard(item, roll)};
  });
  const deck = buildDeck({seed, identity}, {floors, drawTraits, drawItemHand(options) {
    const hand = drawItemHand(options);
    if (options.stage !== stage) return hand;
    const ordinary = [...hand.rewards, ...hand.rerolls].filter(card =>
      helmets.every(helmet => helmet.offer.id !== card.id))[Symbol.iterator]();
    const cards = Array.from({length: cardsPerStage}, (_, index) =>
      helmets.find(helmet => helmet.card === index + 1)?.offer ?? ordinary.next().value);
    return {rewards: cards.slice(0, format.slots), rerolls: cards.slice(format.slots)};
  }});
  return {identity, deck, stage, helmets};
}

test('stage-14 initial and final-refresh 6+5 stat helmets survive GVAS, R1 and native one-item encoding', () => {
  const {identity, deck, stage, helmets} = maximumHelmetDeck();
  const persisted = readDeck(decodeSlot(encodeSlot(deckEvents(deck))));
  assert.deepEqual(persisted, deck);
  const stagePlan = persisted.stages[stage - 1];
  const cards = [...stagePlan.rewards, ...stagePlan.rerolls];
  const items = prepareGear(persisted, codec, reserve);
  const reservations = gearEvents(persisted, {...identity, version: format.version, deckDigest: persisted.deckDigest, items});
  const recovered = decodeSlot(encodeSlot(reservations));
  assert.deepEqual(recovered, reservations);
  assert.deepEqual(recovered.slice(0, 6), [`DND3745.RglGear.Plan.${format.version}`, identity.matchKey,
    String(identity.generation), identity.planDigest, deck.deckDigest, String(items.length)]);

  function reservedCard(ordinal) {
    const start = 6 + ((stage - 1) * cardsPerStage + ordinal - 1) * 6;
    const [stageNumber, nonce, cardNumber, uid, id, hex] = recovered.slice(start, start + 6);
    assert.deepEqual([stageNumber, nonce, cardNumber, uid, id],
      [String(stage), stagePlan.nonce, String(ordinal), reserve(stage, ordinal), cards[ordinal - 1].id]);
    const wire = Buffer.from(hex, 'hex');
    const decoded = codec.decode(wireType, wire);
    assert.equal(decoded.result, 1);
    assert.equal(decoded.characterDataBase.CharacterItemList.length, 1);
    return {offer: cards[ordinal - 1], wireLength: wire.length, native: decoded.characterDataBase.CharacterItemList[0]};
  }

  for (const {card, roll, offer} of helmets) {
    const restored = reservedCard(card);
    assert.deepEqual(restored.offer, offer);
    assert.match(restored.offer.build, /^R1:/);
    assert.deepEqual(readRolledCard(restored.offer), roll);
    const [, base, affixes] = restored.offer.detail.split('\u3000');
    assert.deepEqual([base.split('\n').length, affixes.split('\n').length], [6, 5]);
    assert.match(base, /移速 −10/);
    assert.ok(restored.wireLength > 512 && restored.wireLength <= maxRewardWireBytes, restored.wireLength);
    assert.deepEqual(restored.native, {itemId: offer.id, itemUniqueId: BigInt(reserve(stage, card)),
      inventoryId: 2, slotId: 0, itemCount: 1, ...rewardLootFields, ...roll});
  }

  // Only the middle slot advances through its five reserved ordinals.
  const visible = refresh => [0, refresh, 0].map((used, slot) => reservedCard(slot + 1 + used * format.slots));
  const initial = visible(0);
  const middle = [];
  for (let used = 0; used < format.rewardBanks; used++) {
    const current = visible(used);
    assert.deepEqual([current[0], current[2]], [initial[0], initial[2]]);
    middle.push(current[1].native.itemUniqueId);
  }
  assert.equal(new Set(middle).size, format.rewardBanks);
  assert.equal(visible(format.rewardBanks - 1)[1].offer.id, helmets[1].offer.id);
});

test('a full 6+5 roll rejects altered display text, missing saved values and dropped native arrays', () => {
  const {deck, stage, helmets: [{offer}]} = maximumHelmetDeck();
  const rewards = deck.stages[stage - 1].rewards;
  rewards[1] = {...offer, detail: offer.detail.replace('移速 −10', '移速 +10')};
  assert.throws(() => prepareGear(deck, codec, reserve), /Equipment preview and offered item do not agree/);
  rewards[1] = {...offer};
  delete rewards[1].build;
  assert.throws(() => prepareGear(deck, codec, reserve), /Missing pre-rolled equipment stats/);
  for (const [index, group] of ['primary', 'secondary'].entries()) {
    const rows = JSON.parse(offer.build.slice('R1:'.length));
    rows[index].pop();
    rewards[1] = {...offer, build: 'R1:' + JSON.stringify(rows)};
    assert.throws(() => prepareGear(deck, codec, reserve), new RegExp(`Invalid native ${group} property count`));
  }
  const rows = JSON.parse(offer.build.slice('R1:'.length));
  rows[1][0].pop();
  rewards[1] = {...offer, build: 'R1:' + JSON.stringify(rows)};
  assert.throws(() => prepareGear(deck, codec, reserve), /Invalid saved equipment stat/);
  rewards[1] = offer;
  for (const key of ['primaryPropertyArray', 'secondaryPropertyArray']) {
    const lossyCodec = {
      encode(type, message) {
        const [item] = message.characterDataBase.CharacterItemList;
        if (item.itemUniqueId === reserve(stage, 2)) delete item[key];
        return codec.encode(type, message);
      },
      decode: codec.decode.bind(codec),
    };
    assert.throws(() => prepareGear(deck, lossyCodec, reserve),
      new RegExp(`Reward attribute wire mismatch at stage ${stage}, card 2: ${key}`));
  }
});

test('materialization rejects malformed reward banks, invalid assets, and duplicate identities', () => {
  assert.throws(() => prepareGear(fixture(), codec, () => reserve(1, 1)), /unique reserved reward ID/);
  assert.throws(() => prepareGear(fixture(), codec, () => '2147483647'), /unique reserved reward ID/);
  assert.throws(() => prepareGear(fixture(), codec, () => '9223372036854775808'), /unique reserved reward ID/);
  let plan = fixture();
  plan.stages[0].nonce = plan.stages[1].nonce;
  assert.throws(() => prepareGear(plan, codec, reserve), /Invalid reward stage 1/);
  plan = fixture();
  plan.stages[0].rerolls[1] = {...plan.stages[0].rerolls[1], id: '__proto__'};
  assert.throws(() => prepareGear(plan, codec, reserve), /Unknown native reward item/);
  plan = fixture();
  plan.stages[0].rewards[1] = candidatesFor([2])[0].card;
  assert.throws(() => prepareGear(plan, codec, reserve), /Unknown native reward item/);
  plan = fixture();
  plan.stages[0].rerolls[1] = {...plan.stages[0].rewards[1]};
  assert.throws(() => prepareGear(plan, codec, reserve), /Duplicate reward item at stage 1/);
  plan = fixture();
  plan.stages[14].rerolls = plan.stages[0].rerolls;
  assert.throws(() => prepareGear(plan, codec, reserve), /Invalid reward stage 15/);
  plan = fixture();
  delete plan.stages[0].rerolls[1];
  assert.throws(() => prepareGear(plan, codec, reserve), /Unknown native reward item/);
  plan = fixture();
  plan.magic = 'DNDRGL3745.2';
  assert.throws(() => prepareGear(plan, codec, reserve), /Missing verified reward plan/);
  plan = fixture();
  plan.stages.pop();
  assert.throws(() => prepareGear(plan, codec, reserve), /Missing verified reward plan/);
});

test('higher difficulties reserve their exact gear and reject off-tier refreshes', () => {
  const identity = {matchKey: '1'.repeat(32), generation: 2, planDigest: '2'.repeat(64)};
  for (const tier of [2, 3]) {
    const deck = buildDeck({seed: 'tier-reservation', tier, identity});
    const persisted = readDeck(decodeSlot(encodeSlot(deckEvents(deck))));
    const rows = prepareGear(persisted, codec, reserve);
    assert.equal(rows.length, 252);
    assert.ok(rows.slice(0, 18).every(row => catalog[row.itemId].rarity === (tier === 2 ? 'Rare' : 'Epic')));
    assert.ok(rows.slice(-18).every(row => catalog[row.itemId].rarity === 'Unique'));
    persisted.stages[0].rerolls[14] = drawItemHand({seed: 1, stage: 1}).rerolls[14];
    assert.throws(() => prepareGear(persisted, codec, reserve), /Unknown native reward item at stage 1/);
    persisted.stages[0].tier = 1;
    assert.throws(() => prepareGear(persisted, codec, reserve), /Invalid reward stage 1/);
  }
});
