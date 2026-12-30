'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {createAudit} = require('./index.cjs');
const base = path.resolve(__dirname, '../../../..');
const load = file => require(path.join(base, file));
const jeweler = load('backend/config/native-jeweler-affixes.v1.json');
const {rules, inspect} = createAudit(
  load('research/evidence/3094-native-all-item-catalog.json'),
  load('research/evidence/craft-stones-3712/backend/native-primary-assets.json'), jeweler);
const gear = file => load('candidates/3745-rglike-1/rglike/gear_pool/' + file);
const {rollGear} = gear('rolls/index.cjs');
const {makeRolledCard, readRolledCard} = gear('rolled_card.cjs');
const {primaryByItem, groups, pools} = gear('rolls/native-rolls.json');
const {items, stages} = gear('catalog.json');
const eligible = new Set(Object.values(stages).flatMap(stage => stage.rewardItems));
const prefix = 'DesignDataItemPropertyType:';
assert.equal(rules.size, 1877);
assert.equal([...rules.values()].filter(rule => rule.slots.length).length, 1294);
assert.equal(eligible.size, 532);
for (const [type, group] of Object.entries(groups)) {
  assert.equal(jeweler.properties[prefix + type].group, group, type);
}
for (const [name, pool] of Object.entries(pools)) {
  const active = Object.entries(jeweler.pools[name]).filter(([, row]) => row.rate > 0);
  assert.equal(pool.length, active.length);
  assert.deepEqual(Object.fromEntries(pool.map(([type, min, max, rate]) =>
    [prefix + type, {min, max, rate}])), Object.fromEntries(active.map(
      ([type, {min, max, rate}]) => [type, {min, max, rate}])), name);
}
for (const [itemId, item] of Object.entries(items)) {
  const rule = rules.get(itemId);
  assert.deepEqual(rule.rows, primaryByItem[itemId].map(([type, min, max]) =>
    [prefix + type, min, max]), itemId);
  assert.deepEqual(rule.slots, item.secondaryPropertyPaths.map(p => p.split('.').at(-1)));
  const props = rollGear({item, seed:'shared-audit', stage:1, card:1});
  assert.deepEqual(inspect({itemId, ...props}), [], itemId);
  const card = makeRolledCard(item, props);
  assert.deepEqual(readRolledCard(card), props);
  assert.throws(() => readRolledCard({...card, detail:card.detail + '!'}));
  if (rule.slots.length > 1) {
    const copy = structuredClone(props);
    copy.secondaryPropertyArray[1] = copy.secondaryPropertyArray[0];
    assert(inspect({itemId, ...copy}).includes('group-conflict'));
  }
  if (rule.slots.length) {
    assert(inspect({itemId, ...props, secondaryPropertyArray:[]}).includes('secondary-count'));
  }
  props.primaryPropertyArray[0].propertyValue = rule.rows[0][2] + 1;
  assert(inspect({itemId, ...props}).includes('primary-type-or-value'));
}
console.log({templates:rules.size, rewardCatalog:Object.keys(items).length,
  eligible:eligible.size, rewardPools:Object.keys(pools).length});

// Scan only the specified offline evidence. No character database access.
for (const version of process.argv.slice(2)) {
  assert(['3745','3745-rglike-1'].includes(version));
  const cwd = path.join(base, 'candidates', version, 'runtime/runs');
  const seen = new Set();
  let checked = 0;
  let flagged = 0;
  for (const file of fs.globSync('InventoryRoundtrip-2026122*/**/final-native.json', {cwd})) {
    const snapshot = JSON.parse(fs.readFileSync(path.join(cwd, file), 'utf8'));
    for (const {payload} of snapshot.items) {
      const errors = inspect(payload);
      if (errors === null) continue;
      seen.add(payload.itemUniqueId);
      checked++;
      if (errors.length) {
        flagged++;
        console.warn(file, payload.itemId, errors);
      }
    }
  }
  console.log({version, checked, unique:seen.size, flagged});
}
