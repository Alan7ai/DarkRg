'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {planStashSort} = require('../../runtime/lower-floor-3744/backend/src/store/stash-sort.cjs');
const {shape, storageKey} = require('../../runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');

function item(slotId, name, inventoryId = 4, extra = {}) {
  const id = String(9007199254740993n + BigInt(slotId));
  return {id, slot: storageKey(inventoryId, slotId), payload: {
    itemUniqueId: id, inventoryId, slotId, itemId: 'DesignDataItem:Id_Item_' + name,
    itemCount: 1, ...extra,
  }};
}

// Check the actual 12 by 20 grid independently of the planner's linear offsets.
function grid(rows) {
  const used = new Set();
  for (const {payload} of rows) {
    const slot = payload.slotId ?? 0;
    const {width, height} = shape(payload.itemId);
    assert.ok(Number.isInteger(slot) && slot >= 0);
    assert.ok(slot % 12 + width <= 12 && Math.floor(slot / 12) + height <= 20);
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const cell = slot + 12 * y + x;
        assert.ok(!used.has(cell), 'overlap at ' + cell);
        used.add(cell);
      }
    }
  }
  return used;
}

function sortAndCheck(rows, page = 4) {
  const before = structuredClone(rows);
  const changes = planStashSort(rows, page);
  assert.deepEqual(rows, before);
  assert.deepEqual(planStashSort([...rows].reverse(), page), changes);
  const updates = new Map(changes.map(({id, payload}) => [id, payload]));
  assert.equal(updates.size, changes.length, 'duplicate update');
  const after = rows.map(row => {
    if (!updates.has(row.id)) return row;
    const payload = updates.get(row.id);
    updates.delete(row.id);
    assert.ok(Number.isInteger(payload.slotId));
    assert.notEqual(payload.slotId, row.payload.slotId ?? 0, 'redundant update');
    assert.deepEqual(payload, {...row.payload, slotId: payload.slotId});
    return {id: row.id, slot: storageKey(page, payload.slotId), payload};
  });
  assert.equal(updates.size, 0, 'unknown item in plan');
  assert.equal(grid(after).size, grid(before).size);
  assert.deepEqual(planStashSort(after, page), [], 'second sort must be a no-op');
  return after;
}

test('empty page and omitted slot zero need no changes', () => {
  assert.deepEqual(planStashSort([], 4), []);
  const first = item(0, 'GoldCoins');
  delete first.payload.slotId;
  assert.deepEqual(planStashSort([first], 4), []);
});

test('same family orders rarity before count, then keeps original slot order for ties', () => {
  const rows = [
    item(1, 'Bandage_1001', 4, {itemCount: 3}),
    item(2, 'Bandage_4001'),
    item(5, 'Bandage_4001', 4, {itemCount: 2}),
    item(7, 'Bandage_4001'),
    item(239, 'Bandage_7001'),
  ];
  rows[4].payload.itemId = 'ItemData:Id_Item_Bandage_7001';
  assert.deepEqual(sortAndCheck(rows).map(r => r.payload.slotId), [4, 2, 1, 3, 0]);
});

test('mixed sizes free whole rows without rotating weapons or changing container contents', () => {
  const rows = [
    ...Array.from({length: 7}, (_, i) => item(204 + i, 'ArmingSword_1001')),
    ...[120, 122, 124].map(slot => item(slot, 'Bardiche_1001')),
    item(225, 'GoldCoinChest', 4, {itemContentsCount: 24644, lootState: 1}),
    item(235, 'GoldCoins', 4, {itemCount: 17}),
  ];
  // Starting with the seven short swords would push the last bardiche into row 8.
  const occupied = grid(sortAndCheck(rows));
  assert.equal(occupied.size, 58);
  assert.equal(Math.floor(Math.max(...occupied) / 12) + 1, 6);
});

test('interlocked full page reorders matching footprints when neither first-fit order fits', () => {
  // Two columns of 3x4 shields next to three columns of 2x5 weapons.
  // Both first-fit orders consume ten full rows with weapons, leaving room for only 8 shields.
  const axes = Array.from({length: 12}, (_, i) =>
    item(60 * Math.floor(i / 3) + 6 + (i % 3) * 2, i === 11 ? 'Bardiche_8001' : 'Bardiche_1001'));
  const shields = Array.from({length: 10}, (_, i) =>
    item(48 * Math.floor(i / 2) + (i % 2) * 3, i === 9 ? 'Pavise_8001' : 'Pavise_1001'));
  const after = sortAndCheck([...axes, ...shields]);
  assert.equal(grid(after).size, 240);
  assert.equal(after[11].payload.slotId, 6);
  assert.equal(after.at(-1).payload.slotId, 0);
});

test('240 individual stacks can all exchange slots without merging or splitting', () => {
  const rows = Array.from({length: 240}, (_, i) => item(i, 'GoldCoins', 4, {itemCount: i % 2 ? 25 : 1}));
  const sorted = sortAndCheck(rows).sort((a, b) => a.payload.slotId - b.payload.slotId);
  for (const [index, row] of sorted.entries()) {
    assert.equal(row.payload.itemCount, index < 120 ? 25 : 1);
    assert.notEqual(row.id, rows[index].id);
  }
});

// Seeded tiling uses all native footprint sizes. Reserve slot 239 for the
// almost-full case so a multi-cell item cannot cover the last empty square.
function tiledPage(seed, page, limit) {
  const names = [
    'Bandage_1001', 'CastillonDagger_1001', 'ArmingSword_1001', 'Longbow_1001', 'Spear_1001',
    'CeremonialDagger_1001', 'AdventurerBoots_1001', 'AdventurerCloak_1001', 'BattleAxe_1001',
    'Bardiche_1001', 'BarrelHoop', 'GoldCoinChest', 'BrokenWoodenBarrelFragment', 'Pavise_1001',
  ];
  const rows = [];
  const used = new Set();
  for (let slot = 0; slot < limit; slot++) {
    if (used.has(slot)) continue;
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    for (let i = 0; i < names.length; i++) {
      const row = item(slot, names[(seed + i) % names.length], page);
      const {width, height} = shape(row.payload.itemId);
      if (slot % 12 + width > 12 || slot + (height - 1) * 12 + width > limit) continue;
      const footprint = grid([row]);
      if ([...footprint].some(cell => used.has(cell))) continue;
      for (const cell of footprint) used.add(cell);
      rows.push(row);
      break;
    }
  }
  assert.equal(used.size, limit);
  return rows;
}

for (const limit of [239, 240]) {
  test('seeded mixed layouts preserve all ' + limit + ' occupied cells on pages 4 through 13', () => {
    for (let page = 4; page <= 13; page++) {
      sortAndCheck(tiledPage(3745 + page, page, limit), page);
    }
  });
}

test('reject inconsistent rows, unknown footprints, overlaps and crossing either edge', () => {
  const coin = item(0, 'GoldCoins');
  const cases = [
    [[item(0, 'GoldCoins', 5)], /Inconsistent stash item/],
    [[{...coin, slot: storageKey(4, 1)}], /Inconsistent stash item/],
    [[{...coin, id: '123'}], /Inconsistent stash item/],
    [[item(1, 'MissingTemplate')], /footprint unavailable/],
    [[item(0, 'Pavise_1001'), item(38, 'GoldCoins')], /Overlapping/],
    [[item(-1, 'GoldCoins')], /out of bounds/],
    [[item(240, 'GoldCoins')], /out of bounds/],
    [[item(11, 'AdventurerBoots_1001')], /crosses stash edge/],
    [[item(192, 'Bardiche_1001')], /crosses stash edge/],
  ];
  for (const [rows, message] of cases) {
    const before = structuredClone(rows);
    assert.throws(() => planStashSort(rows, 4), {code: 'INVENTORY_MOVE_REJECTED', message});
    assert.deepEqual(rows, before);
  }
});
