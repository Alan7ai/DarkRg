'use strict';

const catalog = require('./barbarian.json');

const CARD_IDENTIFIER = /^[a-z][a-z0-9-]*$/;
const NATIVE_PROPERTY = /^[A-Za-z][A-Za-z0-9]*$/;
const EFFECT_CLASS = /^\/Game\/[A-Za-z0-9_/]+\.[A-Za-z0-9_]+_C$/;
const STAGE_COUNT = 15;
const TRAIT_STAGE_COUNT = STAGE_COUNT - 1;
const TRAIT_CHOICES = 3;

function validateCatalog({version, builds, traits}) {
  if (version !== 1 || !Array.isArray(builds) || builds.length !== TRAIT_CHOICES || !Array.isArray(traits)) {
    throw new Error('Invalid barbarian trait catalog');
  }
  const buildIds = new Set();
  for (const build of builds) {
    if (typeof build.id !== 'string' || !CARD_IDENTIFIER.test(build.id) || buildIds.has(build.id) ||
        typeof build.label !== 'string' || !build.label.trim() || /[|\r\n]/.test(build.label)) {
      throw new Error(`Invalid trait build: ${build.id}`);
    }
    buildIds.add(build.id);
  }
  const traitIds = new Set();
  for (const trait of traits) {
    const {id, buildId, label, description, minStage, maxPicks, weight, effect} = trait;
    if (typeof id !== 'string' || !CARD_IDENTIFIER.test(id) || traitIds.has(id) || !buildIds.has(buildId) ||
        typeof label !== 'string' || !label.trim() || typeof description !== 'string' ||
        !description.trim() || /[|\r\n]/.test(label + description) ||
        !Number.isInteger(minStage) || minStage < 1 || minStage > TRAIT_STAGE_COUNT ||
        !Number.isInteger(maxPicks) || maxPicks < 1 || maxPicks > TRAIT_STAGE_COUNT ||
        !Number.isInteger(weight) || weight < 1 || weight > 100) {
      throw new Error(`Invalid trait: ${id}`);
    }
    if (effect?.kind !== 'attribute' || typeof effect.classPath !== 'string' ||
        !EFFECT_CLASS.test(effect.classPath) || typeof effect.attribute !== 'string' ||
        !NATIVE_PROPERTY.test(effect.attribute) || effect.magnitudeTag !== `Data.SetByCaller.${effect.attribute}` ||
        !Number.isFinite(effect.delta) || effect.delta <= 0) {
      throw new Error(`Invalid native effect for trait: ${id}`);
    }
    traitIds.add(id);
  }
  for (const buildId of buildIds) {
    const pool = traits.filter(trait => trait.buildId === buildId);
    for (let stage = 1; stage <= TRAIT_STAGE_COUNT; stage += 1) {
      const capacity = pool.reduce((sum, trait) => sum + (trait.minStage <= stage ? trait.maxPicks : 0), 0);
      if (capacity < stage) throw new Error(`Trait pool for ${buildId} can run out at stage ${stage}`);
    }
  }
}

function seededRandom(seed) {
  let state = 2166136261;
  for (const byte of Buffer.from(String(seed), 'utf8')) {
    state = Math.imul(state ^ byte, 16777619);
  }
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed);
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

function drawTraits({seed, stage, count = TRAIT_CHOICES}) {
  if (count !== TRAIT_CHOICES) {
    throw new RangeError(`Trait count must be ${TRAIT_CHOICES}`);
  }
  if ((typeof seed !== 'string' || !seed.length) && !Number.isSafeInteger(seed)) {
    throw new TypeError('Trait seed must be a nonempty string or safe integer');
  }
  if (!Number.isInteger(stage) || stage < 1 || stage > STAGE_COUNT) {
    throw new RangeError(`Trait stage must be between 1 and ${STAGE_COUNT}`);
  }
  if (stage > TRAIT_STAGE_COUNT) return [];
  const random = seededRandom(seed);
  const order = [...catalog.builds];
  for (let index = order.length - 1; index > 0; index -= 1) {
    const other = Math.floor(random() * (index + 1));
    [order[index], order[other]] = [order[other], order[index]];
  }
  const appearances = new Map();
  const previousByBuild = new Map();
  function deal(current, index) {
    return order.map((_, slot) => {
      const build = order[(index + slot) % order.length];
      const available = traitsByBuild.get(build.id).filter(trait =>
        trait.minStage <= current && (appearances.get(trait.id) ?? 0) < trait.maxPicks);
      const alternate = available.filter(trait => trait.id !== previousByBuild.get(build.id));
      const pool = alternate.length ? alternate : available;
      let position = Math.floor(random() * pool.reduce((sum, trait) => sum + trait.weight, 0));
      const trait = pool.find(candidate => {
        position -= candidate.weight;
        return position < 0;
      });
      if (!trait) throw new Error(`No eligible trait for ${build.id} at stage ${current}`);
      appearances.set(trait.id, (appearances.get(trait.id) ?? 0) + 1);
      previousByBuild.set(build.id, trait.id);
      return {
        id: trait.id,
        label: trait.label,
        description: trait.description,
        buildId: build.id,
        buildLabel: build.label,
        maxPicks: trait.maxPicks,
      };
    });
  }
  // Replay the earlier hands so dealing a stage directly uses the same draw
  // history and build rotation as progressing through the run.
  let hand;
  for (let current = 1; current <= stage; current += 1) {
    hand = deal(current, current - 1);
  }
  return hand;
}

function getTrait(id) {
  const trait = traitsById.get(id);
  return trait ? {...trait, effect: {...trait.effect}} : undefined;
}

validateCatalog(catalog);
const traitsById = new Map(catalog.traits.map(trait => [trait.id, trait]));
const traitsByBuild = new Map(catalog.builds.map(build => [
  build.id, catalog.traits.filter(trait => trait.buildId === build.id),
]));

module.exports = {drawTraits, getTrait, validateCatalog};
