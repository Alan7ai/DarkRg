'use strict';

const { createHash } = require('node:crypto');
const catalog = require('./catalog.json');
const { consumableLabel } = require('./consumables.cjs');
const { rarities } = require('./plan.cjs');
const { rollGear } = require('./rolls/index.cjs');
const { makeRolledCard } = require('./rolled_card.cjs');

// Archived v3 decks can still contain pre-update white cloaks. Keep them
// readable without making them eligible in a new hand or any replacement.
const rewardGearIds = new Set([...(catalog.legacyRewardItems ?? []),
  ...Object.values(catalog.stages).flatMap(({ builds, rewardItems }) =>
    [...Object.values(builds).flat(), ...rewardItems])]);
const slots = 3;
const maxRerolls = 5;
const gearOffers = Object.fromEntries(Object.entries(catalog.stages)
  .filter(([, { rewardItems }]) => rewardItems.length)
  .map(([stage, { rewardItems }]) => {
    const items = rewardItems.map(id => catalog.items[id]);
    // The green tail offers native types without a white template. Mixed stages
    // otherwise retain the previous average share of each quality.
    const weights = Number(stage) <= 2 ? [9, 1] : Number(stage) === 3 ? [1, 5] : [1, 2];
    const tiers = Object.values(rarities).map(({ tag }) =>
      items.filter(item => item.rarity === tag)).filter(options => options.length);
    return [stage, tiers.map((options, index) => ({ weight: weights[index], options }))];
  }));

// Each rarity from Rare to Unique has the same 93 eligible families.
const byRarity = new Map(Object.values(gearOffers).flat().map(({ options }) =>
  [options[0].rarity, options]));
// Divide 14 stages equally among k rarities. In units of 1/k stage,
// each stage spans k units and each rarity spans exactly 14 units.
// Initial slots and replacements use identical integer overlap weights.
function progression(firstRarity) {
  const stages = {};
  const k = 7 - firstRarity + 1;
  for (let stage = 1; stage <= 14; stage++) {
    const pools = [];
    const start = (stage - 1) * k;
    for (let i = 0; i < k; i++) {
      const overlap = Math.min(start + k, (i + 1) * 14) - Math.max(start, i * 14);
      if (overlap > 0) {
        pools.push({ weight: overlap, options: byRarity.get(rarities[firstRarity + i].tag) });
      }
    }
    stages[stage] = pools;
  }
  return stages;
}
const difficultyOffers = { 1: gearOffers, 2: progression(4), 3: progression(5) };
function rewardPools(tier, stage) {
  if (![1, 2, 3].includes(tier)) throw new RangeError('Invalid RGL tier');
  return difficultyOffers[tier][stage] ?? [];
}
function isStageReward(tier, stage, id) {
  return rewardPools(tier, stage).some(({ options }) => options.includes(catalog.items[id]));
}

function itemLabel(kind, id) {
  if (kind === 'gear' && rewardGearIds.has(id)) return catalog.items[id].nameZh;
  if (kind === 'consumable') return consumableLabel(id);
  return null;
}

function isAllowedItem(kind, id) {
  return itemLabel(kind, id) !== null;
}

function drawItemHand({ seed, stage, tier = 1 } = {}) {
  if (typeof seed !== 'string' && !Number.isSafeInteger(seed)) {
    throw new TypeError('Item seed must be a string or safe integer');
  }
  if (!Number.isInteger(stage) || stage < 1 || stage > 15) {
    throw new RangeError('Item stage must be between 1 and 15');
  }
  const pools = rewardPools(tier, stage);
  if (stage === 15) return { rewards: [], rerolls: [] };

  const selectedFamilies = new Set();
  // Each consecutive row of three is the next replacement for each slot.
  const hand = Array.from({ length: slots * (1 + maxRerolls) }, (_, position) => {
    const available = pools.map(({ weight, options }) => ({
      weight, options: options.filter(item => !selectedFamilies.has(item.family)),
    })).filter(({ options }) => options.length);
    const totalWeight = available.reduce((total, { weight }) => total + weight, 0);
    if (!totalWeight) throw new Error(`No unused gear at stage ${stage} for card ${position + 1}`);

    const entropy = createHash('sha256')
      .update(JSON.stringify(['rglike-item-offers-v3', seed, stage, position])).digest();
    let roll = entropy.readUInt32BE(0) % totalWeight;
    const { options } = available.find(({ weight }) => (roll -= weight) < 0);
    const chosen = options[entropy.readUInt32BE(4) % options.length];
    selectedFamilies.add(chosen.family);
    const properties = rollGear({ item: chosen, seed: JSON.stringify(seed), stage, card: position + 1 });
    return makeRolledCard(chosen, properties);
  });
  return { rewards: hand.slice(0, slots), rerolls: hand.slice(slots) };
}

module.exports = { drawItemHand, isAllowedItem, isStageReward, itemLabel };
