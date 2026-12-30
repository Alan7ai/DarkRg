'use strict';

const assert = require('node:assert/strict');
const {buildDeck, deckEvents, readDeck, format, width} = require('../../core/plan.cjs');
const catalog = require('../../traits/barbarian.json');
const gear = require('../../gear_pool/catalog.json');
const {drawItemHand, isAllowedItem} = require('../../gear_pool/offers.cjs');
const {templates: consumables} = require('../../gear_pool/consumables.cjs');
const {drawTraits} = require('../../traits/catalog.cjs');
const {prepareGear} = require('../../ue_gear/prepare.cjs');
const {floors} = require('../../rooms/rooms.json');
const {STARTER_ITEM_ID} = require('../../entry/barbarian-entry.cjs');

const armorSlots = new Set(['Head', 'Chest', 'Hands', 'Legs', 'Foot', 'Back']);
const qualities = [
  ['Common', 'Uncommon'], ['Common', 'Uncommon'], ['Common', 'Uncommon'], ['Uncommon'], ['Uncommon'],
  ['Uncommon', 'Rare'], ['Rare'], ['Rare'], ['Rare', 'Epic'], ['Epic'], ['Epic'],
  ['Epic', 'Legend'], ['Legend', 'Unique'], ['Unique'],
];
const seeds = Number(process.argv[2] ?? 4096);
assert(Number.isInteger(seeds) && seeds >= 1 && seeds <= 20000);
const identity = {matchKey: '1'.repeat(32), generation: 1, planDigest: 'a'.repeat(64)};
const byId = new Map(catalog.traits.map(trait => [trait.id, trait]));
const bossFloors = new Map([[5, 'ruins'], [10, 'crypt'], [15, 'inferno']]);
const bossArenas = Object.fromEntries([...bossFloors.keys()].map(stage => [stage, {}]));
const bossRoomIds = new Map([...bossFloors].map(([stage, floor]) =>
  [stage, new Set(floors[floor].boss.map(room => room.id))]));
assert.deepEqual([...bossRoomIds.values()].map(rooms => rooms.size), [2, 1, 1]);
const percentAttributes = new Set([
  'ArmorPenetration', 'MaxHealthMod', 'ItemArmorRatingMod', 'ActionSpeed', 'CooldownReductionMod',
]);

function displayDelta(trait) {
  const display = /\+(\d+(?:\.\d+)?)(%)?$/.exec(trait.description);
  assert(display, trait.id);
  const fraction = percentAttributes.has(trait.effect.attribute);
  assert.equal(Boolean(display[2]), fraction, trait.id);
  assert.equal(Number(display[1]) / (fraction ? 100 : 1), trait.effect.delta, trait.id);
  return Number(display[1]);
}

const deltas = new Map(catalog.traits.map(trait => [trait.id, displayDelta(trait)]));

function bump(count, key) {
  count[key] = (count[key] ?? 0) + 1;
}

function verify(deck) {
  assert.equal(deck.stages.length, 15);
  const appearances = {};
  const positions = [{}, {}, {}];
  for (const stage of deck.stages) {
    const allowed = bossRoomIds.get(stage.index);
    const terminal = stage.index === 15;
    assert.equal(stage.kind, terminal ? 'boss' : allowed ? 'choice' : 'normal');
    assert.equal(stage.rooms.length, terminal ? 1 : 3);
    assert.equal(new Set(stage.rooms.map(room => room.id)).size, stage.rooms.length);
    if (allowed) {
      const room = stage.rooms.at(-1);
      assert(allowed.has(room.id), 'Unexpected boss arena at stage ' + stage.index);
      bump(bossArenas[stage.index], room.id);
    }
    if (terminal) {
      const [room] = stage.rooms;
      assert(!room.boon && !room.boonLabel && !room.boonText);
    } else {
      const normals = new Set(floors[stage.floor].normal.map(room => room.id));
      assert(stage.rooms.slice(0, allowed ? 2 : 3).every(room => normals.has(room.id)));
      const builds = stage.rooms.map((room, slot) => {
        const trait = byId.get(room.boon);
        assert(trait && trait.minStage <= stage.index);
        bump(appearances, trait.id);
        assert(appearances[trait.id] <= trait.maxPicks);
        assert.equal(room.boonLabel, trait.label);
        assert.equal(room.boonText, trait.description);
        bump(positions[slot], trait.buildId);
        return trait.buildId;
      });
      assert.equal(new Set(builds).size, 3);
    }
    if (stage.index === 15) {
      assert.deepEqual(stage.rewards, []);
      assert.deepEqual(stage.rerolls, []);
      continue;
    }
    assert.equal(stage.rewards.length, 3);
    assert.equal(stage.rerolls.length, 15);
    const items = [...stage.rewards, ...stage.rerolls];
    assert.equal(new Set(items.map(item => item.id)).size, 18);
    assert(items.every(item => item.kind === 'gear' && isAllowedItem('gear', item.id)));
    const equipment = items.map(item => gear.items[item.id]);
    assert.equal(new Set(equipment.map(item => item.family)).size, 18);
    assert(equipment.every(item => qualities[stage.index - 1].includes(item.rarity)));
  }
  for (const slots of positions) assert.deepEqual(Object.values(slots).sort(), [4, 5, 5]);
}

function roundtrip(deck) {
  const events = deckEvents(deck);
  assert.equal(width, 148);
  assert.equal(events.length, 2226);
  const firstRoom = format.header.length + 14 * width + format.stage.length;
  const terminalPadding = events.slice(firstRoom + format.room.length);
  assert(terminalPadding.every(field => field === ''), 'Unused terminal room and reward slots must be empty');
  const decoded = readDeck(events);
  assert.deepEqual(decoded.stages, deck.stages);
  return decoded;
}

function simulate(deck, build) {
  let pickTotal = 0;
  const picks = {};
  for (const stage of deck.stages) {
    if (stage.kind === 'boss') {
      assert.equal(pickTotal, 14);
      continue;
    }
    const room = stage.rooms.find(card => byId.get(card.boon).buildId === build);
    const id = room.boon;
    bump(picks, id);
    assert(picks[id] <= byId.get(id).maxPicks);
    pickTotal++;
  }
  return picks;
}

const effects = Object.fromEntries(catalog.traits.map(trait => [trait.id, {}]));
const armorBeforeFirstBoss = {initial: 0, withRerolls: 0};

const starter = gear.items[STARTER_ITEM_ID];
assert.equal(gear.starter.itemId, STARTER_ITEM_ID);
assert.equal(starter.rarity, 'Poor');
assert.equal(starter.hand, 'TwoHanded');
const legacyCard = consumables.find(item => item.family === 'Bandage' && item.tier === 2).card;
const mixedDeck = buildDeck({seed: 'tampered-reward', identity});
mixedDeck.stages[0].rewards[0] = legacyCard;
assert.throws(() => prepareGear(mixedDeck, {encode: () => assert.fail('Invalid card reached encoding')},
  () => assert.fail('Invalid card reached reservation')), /Unknown native reward item/);
assert.throws(() => buildDeck({seed: 'tampered-reward', identity}, {
  floors,
  drawTraits,
  drawItemHand(options) {
    const hand = drawItemHand(options);
    if (options.stage === 1) hand.rerolls[0] = legacyCard;
    return hand;
  },
}), /New reward hands require equipment/);

for (let index = 0; index < seeds; index++) {
  const deck = buildDeck({seed: 'builds-integrity-v3-' + index, identity});
  verify(index % 128 === 0 ? roundtrip(deck) : deck);
  for (const {id} of catalog.builds) {
    const picks = simulate(deck, id);
    for (const trait of catalog.traits.filter(trait => trait.buildId === id)) {
      bump(effects[trait.id], (picks[trait.id] ?? 0) * deltas.get(trait.id));
    }
  }
  const early = deck.stages.slice(1, 4);
  const hasArmor = card => armorSlots.has(gear.items[card.id]?.slot);
  armorBeforeFirstBoss.initial += Number(early.some(stage => stage.rewards.some(hasArmor)));
  armorBeforeFirstBoss.withRerolls += Number(early.some(stage => [...stage.rewards, ...stage.rerolls].some(hasArmor)));
}

if (seeds >= 512) {
  const expected = seeds / 2;
  const sixStandardDeviations = 3 * Math.sqrt(seeds);
  for (const roomId of bossRoomIds.get(5)) {
    const count = bossArenas[5][roomId] ?? 0;
    assert(Math.abs(count - expected) <= sixStandardDeviations, 'Unexpected first-boss arena weight');
  }
}

console.log(JSON.stringify({seeds, rewardRounds: 14, bossArenas, armorBeforeFirstBoss, effects}, null, 2));
