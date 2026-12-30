'use strict';

const { createHash } = require('node:crypto');
const catalog = require('./catalog.json');

const armorSlots = new Set(['Head', 'Chest', 'Hands', 'Legs', 'Foot']);
const buildIds = Object.keys(catalog.builds);

function random(...parts) {
  return createHash('sha256').update(JSON.stringify(['rglike-gear-v2', ...parts])).digest();
}

function buildOrder(seed, firstStage) {
  const forced = Object.entries(catalog.stages[firstStage].firstOffer ?? {})
    .filter(([, ids]) => ids.length).map(([build]) => build);
  const pool = buildIds.filter(build => !forced.includes(build));
  return [...forced, ...pool.map(build => ({ build, weight: random(seed, firstStage, build).readUInt32BE(0) }))
    .sort((a, b) => a.weight - b.weight).map(entry => entry.build)];
}

function firstOffer(seed, finalStage) {
  const seenArmorSlots = new Set();
  let order;
  let result;
  for (let stage = 1; stage <= finalStage; stage++) {
    const index = (stage - 1) % buildIds.length;
    if (index === 0) order = buildOrder(seed, stage);
    const build = order[index];
    const entry = catalog.stages[stage];
    const options = entry.firstOffer?.[build] ?? entry.builds[build];
    const entropy = random(seed, stage, 0);
    let item = catalog.items[options[entropy.readUInt32BE(4) % options.length]];
    if (armorSlots.has(item.slot)) {
      if (seenArmorSlots.has(item.slot)) {
        const alternatives = options.map(id => catalog.items[id]).filter(candidate =>
          candidate.rarity === item.rarity && armorSlots.has(candidate.slot) && !seenArmorSlots.has(candidate.slot));
        if (alternatives.length) item = alternatives[entropy.readUInt32BE(8) % alternatives.length];
      }
      seenArmorSlots.add(item.slot);
    }
    result = { item, build };
  }
  return result;
}

function card(item, buildId) {
  return {
    ...structuredClone(item),
    id: item.itemId,
    label: item.nameZh,
    description: item.usageZh,
    buildId,
    buildLabel: catalog.builds[buildId].label,
  };
}

function drawGear({ seed, stage, count = 1 } = {}) {
  if (typeof seed !== 'string' && !Number.isSafeInteger(seed)) {
    throw new TypeError('Gear seed must be a string or safe integer');
  }
  if (!Number.isInteger(stage) || stage < 1 || stage > 15) {
    throw new RangeError('Gear stage must be between 1 and 15');
  }
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError('Gear count must be a nonnegative safe integer');
  }
  if (count === 0 || stage === 15) return [];
  const pools = catalog.stages[stage].builds;
  const first = firstOffer(seed, stage);
  const selectedFamilies = new Set([first.item.family]);
  const drawnBuilds = new Set([first.build]);
  const selected = [card(first.item, first.build)];
  for (let index = 1; index < count; index++) {
    const buildChoices = buildIds.map(build => ({
      build,
      options: pools[build].filter(id => !selectedFamilies.has(catalog.items[id].family)),
    })).filter(({ options }) => options.length);
    if (!buildChoices.length) break;
    let freshBuilds = buildChoices.filter(({ build }) => !drawnBuilds.has(build));
    if (!freshBuilds.length) {
      drawnBuilds.clear();
      freshBuilds = buildChoices;
    }
    const entropy = random(seed, stage, index);
    const { build, options } = freshBuilds[entropy.readUInt32BE(0) % freshBuilds.length];
    const item = catalog.items[options[entropy.readUInt32BE(4) % options.length]];
    selectedFamilies.add(item.family);
    drawnBuilds.add(build);
    selected.push(card(item, build));
  }
  return selected;
}

module.exports = { drawGear, starter: Object.freeze({ ...catalog.starter }) };
