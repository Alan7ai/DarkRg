'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../../../..');
const sourcePath = path.join(root, 'research/evidence/248-native-creation-catalog.json');
const config = path.join(__dirname, '../../runtime/lower-floor-3744/backend/config');
const target = path.join(config, 'new-character-defaults.v2.json');
const sourceBytes = fs.readFileSync(sourcePath);
const sourceSHA256 = '7a28806fa7cb0e1fab85e9757a4decd02e041c7e60ee5e3b908be2ffa8fc1e43';
assert.equal(crypto.createHash('sha256').update(sourceBytes).digest('hex'), sourceSHA256);
const source = JSON.parse(sourceBytes);
const classes = ['Barbarian', 'Bard', 'Cleric', 'Druid', 'Fighter', 'Ranger', 'Rogue', 'Sorcerer', 'Warlock', 'Wizard'];
const armorSlots = { Head: 1, Chest: 2, Hands: 3, Legs: 4, Foot: 5 };
const utilitySlots = new Set([8, 9, 14, 15, 16, 17]);
const equipmentStatus = 'inferred_native_tag_enum_and_captured_equipment_contract';
const arrowId = 'DesignDataItem:Id_Item_Arrow_2001';
const rangerExtra = 'DesignDataBaseItem:Id_PlayerCharacterBaseItem_RangerBaseItemEx';
const abilitySlots = [1, 5, 10, 15];

function fields(rows) {
  return Object.fromEntries(rows.map(({ name, value }) => [name, value]));
}

function equipment(group) {
  const assigned = new Map();
  return group.items.map(item => {
    assert.notEqual(item.metadata.prefix.status, 'partial_failed', item.itemId);
    const { SlotType, HandType } = fields(item.metadata.prefix.rows);
    const position = SlotType?.match(/^Type\.Item\.Slot\.(\w+)$/)?.[1];
    const twoHanded = HandType === 'Type.Item.Hand.TwoHanded';
    let slot = item.baseItemSlot;
    if (slot) {
      assert(position === 'Utility' && utilitySlots.has(slot), item.itemId);
    } else if (Object.hasOwn(armorSlots, position)) {
      slot = armorSlots[position];
    } else {
      const candidates = position === 'Primary' ? [10, 12] : position === 'Secondary' ? [11, 13] : [];
      assert(twoHanded || HandType === 'Type.Item.Hand.OneHanded', item.itemId);
      slot = candidates.find(candidate => {
        const otherHand = candidate % 2 ? candidate - 1 : candidate + 1;
        return !assigned.has(candidate) && (!assigned.has(otherHand) || (!twoHanded && !assigned.get(otherHand)));
      });
    }
    assert(slot && !assigned.has(slot), `No compatible starter slot for ${item.itemId}`);
    assigned.set(slot, twoHanded);
    return { itemId: item.itemId, itemCount: item.count, inventoryId: 3, slotId: slot, nativeBaseSlot: item.baseItemSlot,
      source: item.metadata.source, slotMappingStatus: equipmentStatus };
  });
}

function rangerAmmo(group) {
  assert.equal(group.reference, rangerExtra);
  assert.equal(group.items.length, 1);
  const [ammo] = group.items;
  assert.equal(ammo.itemId, arrowId);
  assert.equal(ammo.baseItemSlot, 0);
  assert.equal(ammo.count, 60);
  const shape = JSON.parse(fs.readFileSync(path.join(config, 'native-inventory-shapes.v5.json'))).items[arrowId];
  assert.deepEqual([shape.width, shape.height, shape.maxCount, shape.slotType], [1, 3, 30, null]);
  return [0, 1].map(slotId => ({ itemId: arrowId, itemCount: shape.maxCount, inventoryId: 2, slotId,
    nativeBaseSlot: 0, source: ammo.metadata.source, slotMappingStatus: 'inferred_ranger_extra_in_backpack' }));
}

function memorySlots(ids = [], idKey, memoryCount) {
  assert.equal(ids.length, memoryCount * 5, idKey);
  assert.equal(new Set(ids).size, ids.length, idKey);
  // The radial indexes physical slots. Memory priority is a separate sequence.
  return ids.map((id, i) => ({ slotIndex: i, sequenceIndex: i, [idKey]: id }));
}

function starter(row, name) {
  assert.equal(row.status, 'extracted');
  assert.equal(row.roleSource.classification, 'native_human_player_candidate');
  assert.equal(row.baseItems.length, name === 'Ranger' ? 2 : 1);
  const values = fields(row.roleSource.decoded.rows);
  assert.equal(values.Skills.length, 2, name);
  assert(values.Perks.length > 0, name);
  const [base, extra] = row.baseItems;
  const items = equipment(base);
  if (extra) items.push(...rangerAmmo(extra));
  const spells = memorySlots(values.Spells, 'spellId', values.Skills.filter(id => /_(SpellMemory|Sorcery)[12]$/.test(id)).length);
  const musics = memorySlots(values.Musics, 'musicId', values.Skills.filter(id => /_MusicMemory[12]$/.test(id)).length);
  const shapeShifts = memorySlots(values.ShapeShifts, 'shapeShiftId', values.Skills.filter(id => /_ShapeShiftMemory[12]$/.test(id)).length);
  const inferred = ['first native Perk initially equipped', 'native Skill order to slots 5/6', 'None item native tags to Equipment inventory3 slot'];
  if (spells.length || musics.length || shapeShifts.length) inferred.push('native memory item order to protocol selector slots');
  if (extra) inferred.push('extra native ammo group split to backpack stacks');
  return {
    classId: `DesignDataPlayerCharacter:Id_PlayerCharacter_${name}`,
    level: 1,
    source: { rolePath: row.roleSource.path, roleSHA256: row.roleSource.packageSHA256, baseItems: row.baseItems.map(g => g.source) },
    items,
    perkChoices: values.Perks,
    skillChoices: values.Skills,
    spells,
    ...(musics.length && { musics }),
    ...(shapeShifts.length && { shapeShifts }),
    equips: [
      ...abilitySlots.map((level, i) => ({ index: i + 1, type: 1, isAvailableSlot: Number(i === 0), requiredLevel: level,
        ...(i === 0 && { equipId: values.Perks[0] }) })),
      ...values.Skills.map((equipId, i) => ({ index: i + 5, type: 2, isAvailableSlot: 1, requiredLevel: 1, equipId }))
    ],
    inferred
  };
}

const supported = {};
for (const row of source.records) {
  const name = path.basename(row.roleSource.path, '.uasset').replace(/^Id_PlayerCharacter_/, '');
  assert(classes.includes(name), name);
  const plan = starter(row, name);
  assert(!Object.hasOwn(supported, plan.classId), plan.classId);
  supported[plan.classId] = plan;
}
assert.deepEqual(Object.keys(supported), classes.map(name => `DesignDataPlayerCharacter:Id_PlayerCharacter_${name}`));
const result = JSON.stringify({ version: 2, policyVersion: 'native-starter-candidate-v2',
  state: 'candidate_requires_real_new_character_acceptance', sourceRawCatalogSHA256: sourceSHA256,
  supported, unsupported: {}, limitations: [
    'No existing-character backfill',
    'Starter source snapshot is immutable; current equip state separate',
    'New class kit in-world behavior and memory selector order await real new-character acceptance'
  ] }, null, 2) + '\n';

if (process.argv.includes('--write')) fs.writeFileSync(target, result);
else assert.equal(fs.readFileSync(target, 'utf8'), result, 'Starter catalog differs from generated output');
console.log(`Validated ${classes.length} class kits. SHA256 ${crypto.createHash('sha256').update(result).digest('hex')}`);
