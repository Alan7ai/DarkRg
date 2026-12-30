'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {STASH_WIDTH:width, STASH_HEIGHT:height, cells, shape, storageKey, reject} = require('./inventory-rules.cjs');

// The client requests one inventory and expects the server to assign slots.
// Use the sealed V2 item definitions used by this build. Only keep sort keys.
function readTypes() {
  const source = path.resolve(__dirname, '../../../../../research/evidence/3094-native-all-item-catalog.json');
  const rarity = ['Poor','Common','Uncommon','Rare','Epic','Legend','Unique','Artifact'];
  const types = new Map();
  for (const {id, decoded} of JSON.parse(fs.readFileSync(source, 'utf8')).records) {
    const p = decoded.Properties;
    types.set(id, {
      category:p['ItemType[5]'], slot:p['SlotType[6]']?.TagName ?? '',
      family:p['IdTag[1]']?.TagName ?? id,
      rarity:rarity.indexOf(p['RarityType[13]']?.TagName?.split('.').at(-1))
    });
  }
  return types;
}
const types = readTypes();
const compare = (a,b) => a < b ? -1 : a > b ? 1 : 0;

function byType(a,b) {
  return a.type.category - b.type.category || compare(a.type.slot,b.type.slot) ||
    compare(a.type.family,b.type.family) || b.type.rarity - a.type.rarity ||
    compare(a.template,b.template) || b.count - a.count || a.start - b.start;
}

function checkLayout(entries, page) {
  const used = new Set();
  for (const item of entries) {
    for (const cell of cells(item.target, item, page)) {
      if (used.has(cell)) reject('Overlapping stash items');
      used.add(cell);
    }
  }
}

// At most 240 cells. Scan left-to-right without rotating an item. Prefer
// category order unless placing tall pieces first frees more complete rows.
function pack(entries) {
  const occupied = new Uint8Array(width * height);
  const placed = [];
  let rows = 0;
  for (const item of entries) {
    let target;
    for (let slot = 0; slot < occupied.length; slot++) {
      if (occupied[slot] || slot % width + item.width > width) continue;
      if (Math.floor(slot / width) + item.height > height) break;
      if (item.offsets.some(offset => occupied[slot+offset])) continue;
      target = slot;
      break;
    }
    if (target === undefined) return null;
    for (const offset of item.offsets) occupied[target+offset] = 1;
    rows = Math.max(rows, Math.floor(target / width) + item.height);
    placed.push({...item, target});
  }
  return {placed, rows};
}

function planStashSort(items, page) {
  const entries = items.map(({id, slot, payload}) => {
    const start = payload.slotId ?? 0;
    if (payload.inventoryId !== page || slot !== storageKey(page,start) ||
        String(payload.itemUniqueId ?? id) !== id) reject('Inconsistent stash item');
    const meta = shape(payload.itemId);
    const template = payload.itemId.replace(/^ItemData:/, 'DesignDataItem:');
    const type = types.get(template) ?? {category:99,slot:meta.slotType ?? '',family:template,rarity:-1};
    return {id, payload, start, target:start, type, template, count:payload.itemCount ?? 1,
      width:meta.width, height:meta.height, offsets:cells(0,meta,page)};
  });
  checkLayout(entries, page);
  entries.sort(byType);
  const grouped = pack(entries);
  const dense = pack([...entries].sort((a,b) => b.height-a.height || b.width-a.width || byType(a,b)));
  let placed = (grouped && (!dense || grouped.rows <= dense.rows) ? grouped : dense)?.placed;
  if (!placed) {
    // A valid tightly interlocked grid can defeat first-fit. Its existing
    // rectangles are a guaranteed fit: reorder only equal footprints there.
    const slots = new Map();
    for (const item of entries) {
      const key = item.width + 'x' + item.height;
      if (!slots.has(key)) slots.set(key, []);
      slots.get(key).push(item.start);
    }
    for (const values of slots.values()) values.sort((a,b) => b-a);
    placed = entries.map(item => ({...item, target:slots.get(item.width+'x'+item.height).pop()}));
  }
  checkLayout(placed, page);
  return placed.filter(item => item.start !== item.target)
    .map(({id,payload,target}) => ({id, payload:{...payload,slotId:target}}));
}

module.exports = {planStashSort};
