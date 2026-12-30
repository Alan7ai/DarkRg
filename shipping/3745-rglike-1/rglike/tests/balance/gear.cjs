'use strict';

const assert = require('node:assert/strict');
const { drawGear, starter } = require('../../gear_pool/catalog.cjs');
const { drawItemHand } = require('../../gear_pool/offers.cjs');
const catalog = require('../../gear_pool/catalog.json');
const primary = require('../../../../../research/evidence/craft-stones-3712/backend/native-primary-assets.json');
const original = require('../../../../../research/evidence/3094-native-all-item-catalog.json');
const inventory = require('../../../../3745/runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');

const samples = process.argv[2] === undefined ? 4096 : Number(process.argv[2]);
assert(Number.isSafeInteger(samples) && samples >= 128 && samples <= 100000,
  'Supply a synthetic seed count between 128 and 100000');
const initial = catalog.items[starter.itemId];
const slotIds = { Primary: 12, Secondary: 13, Head: 1, Chest: 2, Hands: 3, Legs: 4, Foot: 5, Back: 22, Necklace: 19, Ring: 20 };
const rarities = ['Poor', 'Common', 'Uncommon', 'Rare', 'Epic', 'Legend', 'Unique'];
const groups = { Primary: 'main', Secondary: 'offhand', Head: 'armor', Chest: 'armor',
  Hands: 'armor', Legs: 'armor', Foot: 'armor', Back: 'armor', Ring: 'accessory', Necklace: 'accessory' };
const propertyRows = new Map(primary.records.map(({decoded}) =>
  [decoded.Package + '.' + decoded.Name, decoded.Properties.ItemPropertyItemArray]));
const itemRows = new Map(original.records.map(({id, decoded}) => [id, decoded.Properties]));

function properties(item) {
  const rows = propertyRows.get(item.primaryPropertyPath);
  assert(rows?.length, 'Unknown primary properties for ' + item.itemId);
  return Object.fromEntries(rows.map(row => [
    row.PropertyTypeId.AssetPathName.split('.').at(-1).replace('Id_ItemPropertyType_Effect_', ''),
    [row['MinValue[1]'], row['MaxValue[2]']],
  ]));
}

function weakerBase(candidate, starterGear) {
  const stats = properties(candidate);
  const originalStats = properties(starterGear);
  return stats.PhysicalWeaponDamage?.[1] < originalStats.PhysicalWeaponDamage[0];
}

function noPositiveNativeAttribute(item) {
  return Object.values(properties(item)).every(([, maximum]) => maximum <= 0);
}

const character = { class_id: catalog.classId, items: [
  { id: 'opening-grey-axe', payload: { itemId: initial.itemId, inventoryId: 3, slotId: 10 } },
] };
const findings = {
  templates: Object.keys(catalog.items).length,
  groups: {},
  ammo: [],
  failedPlacement: [],
  withoutPositivePrimary: [],
  explicitHeadType: [],
  primaryWeakerThanStartingAxe: [],
};
const increment = (counts, key) => { counts[key] = (counts[key] ?? 0) + 1; };
for (const item of Object.values(catalog.items)) {
  const group = groups[item.slot];
  assert(group, 'Unknown equipment slot ' + item.slot);
  increment(findings.groups, group);
  if (/Arrow|Bolts|Ammo/.test(item.family)) findings.ammo.push(item.itemId);
  const itemData = itemRows.get(item.itemId);
  assert(itemData['ItemType[5]'] === {main: 1, offhand: 1, armor: 2, accessory: 4}[group]);
  const fixture = { id: 'synthetic-reward', payload: { itemId: item.itemId } };
  try {
    inventory.placement(character, fixture, 2, 0);
    inventory.placement(character, fixture, 3, slotIds[item.slot]);
  } catch (error) {
    findings.failedPlacement.push({ itemId: item.itemId, reason: error.message });
  }
  if (noPositiveNativeAttribute(item)) findings.withoutPositivePrimary.push(item.itemId);
  const headType = itemData['HeadType[50]'];
  if (headType !== undefined) findings.explicitHeadType.push({ itemId: item.itemId, headType });
  if (group === 'main' && weakerBase(item, initial)) findings.primaryWeakerThanStartingAxe.push(item.itemId);
}
const roundShield = { id: 'white-round-shield', payload: { itemId: 'DesignDataItem:Id_Item_RoundShield_2001' } };
assert.throws(() => inventory.placement(character, roundShield, 3, 11), /conflicts with paired hand/);
inventory.placement(character, roundShield, 3, 13);

function makeOfferCounters() {
  return { group: {}, rarity: {}, build: {}, bySlot: {}, unusableWithOwnedMain: 0, rawWeaponDamageBelowStarter: 0,
    earlyHelmet: 0, exactRepeat: 0, sameFamilyLowerRarity: 0, returnedSameBase: 0 };
}

function catalogDraws() {
  const stages = Array.from({ length: 14 }, makeOfferCounters);
  const total = makeOfferCounters();
  const runs = {
    firstMainStage: {}, noOneHandedOffered: 0, shieldWithNoEarlierOneHanded: 0,
    shieldWithoutEarlierOneHandedByStage5: 0, shieldOfferedByStage5: 0,
    noRareOrAboveMainBeforeStage10: 0, lowerRarityAfterSecondBoss: 0,
    openingFamily: {}, secondBossFamily: {}, armorSlotCoverage: {},
  };
  const starterDamageMax = properties(initial).PhysicalWeaponDamage[1];
  for (let index = 0; index < samples; index++) {
    const seed = 'gear-review-v1-' + index;
    const seenIds = new Set();
    const seenFamilies = new Map();
    const armorSlots = new Set();
    const builds = {};
    let hasOneHanded = false;
    let firstMainStage = 'none';
    let rareMainStage = Infinity;
    let earlyShield = false;
    let blockedShield = false;
    let earlyBlockedShield = false;
    let secondBossRarity;
    let lowerRarityAfterBoss = false;
    let openingDamageMax;
    for (let stage = 1; stage <= 14; stage++) {
      const [item] = drawGear({ seed, stage });
      const { itemId, family, slot, hand, rarity, buildId } = item;
      const group = groups[slot];
      const rank = rarities.indexOf(rarity);
      const previous = seenFamilies.get(family);
      const utilities = properties(item);
      const pairedShieldBlocked = group === 'offhand' && !hasOneHanded;
      assert(group && rank >= 0 && utilities);
      assert.notEqual(group, 'offhand', 'Pre-dealt equipment has no live hand-pair state');
      increment(builds, buildId);
      if (group === 'armor') armorSlots.add(slot);
      if (stage === 1) {
        assert.equal(group, 'main');
        assert.equal(rarity, 'Common');
        assert(utilities.PhysicalWeaponDamage[0] > starterDamageMax);
        openingDamageMax = utilities.PhysicalWeaponDamage[1];
        increment(runs.openingFamily, family);
      }
      if (stage === 10) {
        assert.equal(group, 'main');
        assert.equal(rarity, 'Epic');
        assert(utilities.PhysicalWeaponDamage[0] > openingDamageMax);
        increment(runs.secondBossFamily, family);
      }
      for (const counts of [stages[stage - 1], total]) {
        increment(counts.group, group);
        increment(counts.rarity, rarity);
        increment(counts.build, buildId);
        increment(counts.bySlot, slot);
        counts.unusableWithOwnedMain += Number(pairedShieldBlocked);
        counts.rawWeaponDamageBelowStarter += Number(group === 'main' && weakerBase(item, initial));
        counts.earlyHelmet += Number(stage <= 5 && slot === 'Head');
        counts.exactRepeat += Number(seenIds.has(itemId));
        counts.sameFamilyLowerRarity += Number(previous !== undefined && rank < previous.rank);
        counts.returnedSameBase += Number(previous?.base === JSON.stringify(utilities));
      }
      if (group === 'main' && firstMainStage === 'none') firstMainStage = String(stage);
      if (group === 'main' && rank >= 3) rareMainStage = Math.min(rareMainStage, stage);
      if (group === 'main' && hand === 'OneHanded') hasOneHanded = true;
      blockedShield ||= pairedShieldBlocked;
      earlyShield ||= stage <= 5 && group === 'offhand';
      earlyBlockedShield ||= stage <= 5 && pairedShieldBlocked;
      if (stage === 10) secondBossRarity = rank;
      if (stage === 11 || stage === 12) lowerRarityAfterBoss ||= rank < secondBossRarity;
      seenIds.add(itemId);
      if (!previous || previous.rank <= rank) seenFamilies.set(family, { rank, base: JSON.stringify(utilities) });
    }
    assert.equal(Object.keys(builds).length, 3);
    assert(Object.values(builds).every(offers => offers === 4 || offers === 5));
    increment(runs.armorSlotCoverage, armorSlots.size);
    increment(runs.firstMainStage, firstMainStage);
    runs.noOneHandedOffered += Number(!hasOneHanded);
    runs.shieldWithNoEarlierOneHanded += Number(blockedShield);
    runs.shieldWithoutEarlierOneHandedByStage5 += Number(earlyBlockedShield);
    runs.shieldOfferedByStage5 += Number(earlyShield);
    runs.noRareOrAboveMainBeforeStage10 += Number(rareMainStage >= 10);
    runs.lowerRarityAfterSecondBoss += Number(lowerRarityAfterBoss);
  }
  return { total, stages, runs };
}

function rewardOffers() {
  const stages = Array.from({length: 14}, () => ({
    initial: makeOfferCounters(),
    refresh: Array.from({length: 5}, makeOfferCounters),
  }));
  const unsuitable = new Set([
    ...findings.ammo,
    ...findings.failedPlacement.map(({itemId}) => itemId),
    ...findings.withoutPositivePrimary,
  ]);
  for (let index = 0; index < samples; index++) {
    const seed = 'gear-review-v1-' + index;
    const seenIds = new Set();
    const seenFamilies = new Map();
    for (const [step, counts] of stages.entries()) {
      const stage = step + 1;
      const {rewards, rerolls} = drawItemHand({seed, stage});
      assert.equal(rerolls.length, 15);
      const hands = [rewards, ...counts.refresh.map((_, round) => rerolls.slice(round * 3, (round + 1) * 3))];
      for (const [round, bank] of [counts.initial, ...counts.refresh].entries()) {
        const hand = hands[round];
        assert.equal(hand.length, 3);
        for (const {kind, id, build} of hand) {
          assert.equal(kind, 'gear');
          assert(!unsuitable.has(id), 'Ineligible equipment reward ' + id);
          const item = catalog.items[id];
          const {family, slot, rarity} = item;
          const group = groups[slot];
          assert(group, 'Unknown equipment slot ' + slot);
          const rank = rarities.indexOf(rarity);
          const previous = seenFamilies.get(family);
          const base = JSON.stringify(properties(item));
          increment(bank.group, group);
          increment(bank.rarity, rarity);
          increment(bank.build, build);
          increment(bank.bySlot, slot);
          bank.rawWeaponDamageBelowStarter += Number(group === 'main' && weakerBase(item, initial));
          bank.earlyHelmet += Number(stage <= 5 && slot === 'Head');
          bank.exactRepeat += Number(seenIds.has(id));
          bank.sameFamilyLowerRarity += Number(previous !== undefined && rank < previous.rank);
          bank.returnedSameBase += Number(previous?.base === base);
          seenIds.add(id);
          if (!previous || previous.rank <= rank) seenFamilies.set(family, {rank, base});
        }
      }
    }
  }
  return stages;
}

const exampleIds = [
  'BattleAxe_1001', 'BattleAxe_2001', 'Bardiche_2001', 'WarMaul_2001',
  'BattleAxe_5001', 'DoubleAxe_5001', 'Bardiche_5001', 'WarMaul_5001',
  'DoubleAxe_2001', 'FellingAxe_2001', 'VikingSword_2001',
  'HorsemansAxe_2001', 'RoundShield_2001', 'GrandBrigandine_2001', 'HeavyBoots_2001',
  'LightfootBoots_2001', 'RingOfCourage_3001', 'RingOfQuickness_3001', 'RingOfVitality_3001',
];
const examples = Object.fromEntries(exampleIds.map(id => {
  const item = catalog.items['DesignDataItem:Id_Item_' + id];
  return [id, { name: item.nameZh, rarity: item.rarity, primary: properties(item) }];
}));
assert.deepEqual(drawGear({ seed: 'gear-review-v1-0', stage: 15 }), []);
assert.deepEqual(drawItemHand({seed: 'gear-review-v1-0', stage: 15}), {rewards: [], rerolls: []});
console.log(JSON.stringify({samples, offersPerRun: 252, findings, examples, live: rewardOffers(),
  catalogDraws: catalogDraws()}, null, 2));
