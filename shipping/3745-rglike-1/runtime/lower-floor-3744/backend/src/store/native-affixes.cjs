'use strict';

// A read-only check for newly generated items. Never use this to reject a save,
// a crafted/enhanced item, or a settlement. Native inventory order may differ.
function createAudit(items, primary, jeweler) {
  const name = ref => ref.AssetPathName.split('.').at(-1);
  const prefix = 'DesignDataItemPropertyType:';
  const assets = new Map(primary.records.map(({id, decoded}) => [id,
    decoded.Properties.ItemPropertyItemArray.map(row => [
      prefix + name(row.PropertyTypeId), row['MinValue[1]'], row['MaxValue[2]']
    ])]));
  const rules = new Map();
  for (const {id, decoded: {Properties: data}} of items.records) {
    const ref = data['PrimaryProperty[42]'];
    const slots = (data['SecondaryProperties[43]'] ?? []).map(name);
    if (!ref && !slots.length) continue;
    const rows = ref ? assets.get(name(ref)) : [];
    if (!rows || slots.some(slot => !jeweler.pools[slot]) ||
        JSON.stringify(slots) !== JSON.stringify(jeweler.items[id]?.slots ?? [])) {
      throw new Error('Inconsistent resource references for ' + id);
    }
    rules.set(id, {rows, slots});
  }

  function inspect(payload) {
    const id = payload.itemId.replace(/^ItemData:/, 'DesignDataItem:');
    const rule = rules.get(id);
    if (!rule) return null;
    const errors = [];
    const groups = new Set();
    const group = type => jeweler.properties[type]?.group;
    const check = (row, min, max) => Number.isSafeInteger(row.propertyValue) &&
      row.propertyValue >= min && row.propertyValue <= max;
    const p = payload.primaryPropertyArray ?? [];
    const s = payload.secondaryPropertyArray ?? [];
    if (!Array.isArray(p) || !Array.isArray(s)) return ['malformed'];
    if (p.length !== rule.rows.length) errors.push('primary-count');
    const pending = rule.rows.slice();
    for (const row of p) {
      const i = pending.findIndex(([type, min, max]) =>
        type === row?.propertyTypeId && check(row, min, max));
      if (i < 0) errors.push('primary-type-or-value');
      else groups.add(group(pending.splice(i, 1)[0][0]));
    }
    if (s.length !== rule.slots.length) errors.push('secondary-count');
    for (const [i, row] of s.entries()) {
      const type = row?.propertyTypeId;
      const limits = jeweler.pools[rule.slots[i]]?.[type];
      if (!(limits?.rate > 0) || !check(row, limits.min, limits.max)) {
        errors.push('secondary-type-or-value');
      }
      if (groups.has(group(type))) errors.push('group-conflict');
      groups.add(group(type));
    }
    return errors;
  }
  return {rules, inspect};
}

// Only used when matching a native entry against its own saved item, and
// only if that saved item omitted its primary list. Never roll properties.
function installNativeAttributes(catalog) {
  const bytes = require('node:fs').readFileSync(require('node:path').join(__dirname, 'native-attributes.json'));
  if (require('node:crypto').createHash('sha256').update(bytes).digest('hex') !==
      '669dd336e5328efc4db7086ab224ded3de8f8832e9faa217307db82d0d196324') {
    throw Error('Native property descriptors differ from validated item resources');
  }
  const data = JSON.parse(bytes);
  if (data.version !== 1 || Object.keys(data.items).length !== 2465) throw Error('Native property descriptor version');
  const groups = data.groups.map(rows => rows.map(([t,min,max]) => {
    const propertyTypeId = data.types[t];
    if (typeof propertyTypeId !== 'string' || !Number.isSafeInteger(min) || !Number.isSafeInteger(max) || min > max) {
      throw Error('Invalid native property descriptor');
    }
    return {propertyTypeId, min, max};
  }));
  for (const [name, idx] of Object.entries(data.items)) {
    const id = 'DesignDataItem:' + name, nativeId = 'ItemData:' + name, primaryProperties = groups[idx];
    if (!Number.isSafeInteger(idx) || !primaryProperties || !name.startsWith('Id_Item_')) throw Error('Native property key ' + id);
    if (Object.hasOwn(catalog, id)) {
      const old = catalog[id];
      if (old.nativeId !== nativeId || old.primaryProperties.length !== primaryProperties.length ||
          !primaryProperties.every(({propertyTypeId, min, max}) => old.primaryProperties.some(p =>
            p.propertyTypeId === propertyTypeId && p.min === min && p.max === max))) {
        throw Error('Unexpected conflict with native descriptor ' + id);
      }
    } else {
      catalog[id] = {nativeId, primaryProperties};
    }
  }
}

module.exports = {createAudit, installNativeAttributes};
