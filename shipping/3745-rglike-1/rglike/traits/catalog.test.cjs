'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const rawCatalog = require('./barbarian.json');
const {drawTraits, getTrait, validateCatalog} = require('./catalog.cjs');

test('each of the first fourteen stages offers all builds once within the trait caps', () => {
  const deckSignatures = new Set();
  for (let seed = 0; seed < 128; seed += 1) {
    const seedValue = `试局-${seed}`;
    const totals = new Map();
    const positions = rawCatalog.builds.map(() => new Map());
    const ids = [];
    for (let stage = 1; stage <= 15; stage += 1) {
      const input = {seed: seedValue, stage, count: 3};
      const hand = drawTraits(input);
      if (stage === 15) {
        assert.deepEqual(hand, []);
        continue;
      }
      assert.equal(hand.length, 3);
      assert.equal(new Set(hand.map(card => card.id)).size, 3);
      assert.equal(new Set(hand.map(card => card.buildId)).size, 3);
      assert.deepEqual(drawTraits(input), hand);
      for (const [slot, card] of hand.entries()) {
        const trait = getTrait(card.id);
        assert.ok(trait.minStage <= stage);
        assert.equal(trait.buildId, card.buildId);
        assert.match(card.label + card.description, /[\u3400-\u9fff]/u);
        totals.set(card.id, (totals.get(card.id) ?? 0) + 1);
        const position = positions[slot];
        position.set(card.buildId, (position.get(card.buildId) ?? 0) + 1);
        assert.ok(totals.get(card.id) <= trait.maxPicks);
        ids.push(card.id);
      }
    }
    for (const position of positions) assert.deepEqual([...position.values()], [5, 5, 4]);
    assert.equal(ids.length, 42);
    deckSignatures.add(ids.join('|'));
  }
  assert.equal(deckSignatures.size, 128);
});

test('dealing any stage first and changing returned data do not affect the deck', () => {
  const input = {seed: 'repeatable', stage: 12};
  const baseline = drawTraits(input);
  const cards = drawTraits({...input, count: 3});
  assert.deepEqual(cards, baseline);
  assert.deepEqual(drawTraits({...input, stage: 15}), []);
  cards[0].id = 'corruption';
  const trait = getTrait(baseline[0].id);
  trait.effect.kind = 'corruption';
  assert.deepEqual(drawTraits(input), baseline);
  assert.notEqual(getTrait(baseline[0].id).effect.kind, 'corruption');
  assert.equal(getTrait('unknown'), undefined);
});

test('rejects out-of-range stage, duplicate IDs and insufficient capacity', () => {
  assert.throws(() => drawTraits({seed: 0, stage: 16}), RangeError);
  assert.throws(() => drawTraits({seed: 0, stage: 0}), RangeError);
  assert.throws(() => drawTraits({seed: [], stage: 1}), TypeError);
  for (const count of [2, 4]) assert.throws(() => drawTraits({seed: 0, stage: 1, count}), RangeError);
  const duplicate = structuredClone(rawCatalog);
  duplicate.traits.push(duplicate.traits[0]);
  assert.throws(() => validateCatalog(duplicate), /Invalid trait/);
  const insufficient = structuredClone(rawCatalog);
  insufficient.traits = insufficient.traits.filter(card => card.buildId !== 'pressure');
  assert.throws(() => validateCatalog(insufficient), /run out at stage 1/);
});

test('catalog capacity must cover all fourteen trait stages', () => {
  const catalog = structuredClone(rawCatalog);
  catalog.traits = catalog.builds.map(build => ({
    ...catalog.traits.find(trait => trait.buildId === build.id && trait.minStage === 1),
    maxPicks: 14,
  }));
  assert.doesNotThrow(() => validateCatalog(catalog));
  catalog.traits[0].maxPicks--;
  assert.throws(() => validateCatalog(catalog), /run out at stage 14/);
  catalog.traits[0].maxPicks = 15;
  assert.throws(() => validateCatalog(catalog), /Invalid trait/);
});
