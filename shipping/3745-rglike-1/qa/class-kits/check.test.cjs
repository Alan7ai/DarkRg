'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const test = require('node:test');

const backend = '../../runtime/lower-floor-3744/backend';
const { canonicalClass, supportedClasses, initializationPlan } = require(backend + '/src/app/character-defaults.cjs');
const { Codec } = require(backend + '/src/protocol/codec.cjs');
const { loadSchema } = require(backend + '/src/protocol/schema.cjs');
const catalog = require(backend + '/config/new-character-defaults.v2.json');
const prior = require('../../../../research/evidence/3745-class-kits-before/new-character-defaults.v2.json');
const codec = new Codec(loadSchema(path.join(__dirname, '../../../../research/evidence/descriptors')));
const baseId = name => `Id_PlayerCharacter_${name}`;
const kit = name => initializationPlan(baseId(name));

test('ten native class kits retain the prior three configurations and validate on load', () => {
  const counts = { Barbarian: 10, Bard: 11, Cleric: 12, Druid: 10, Fighter: 11, Ranger: 15, Rogue: 12, Sorcerer: 10, Warlock: 11, Wizard: 12 };
  assert.deepEqual(supportedClasses(), Object.keys(counts).map(baseId));
  for (const [id, plan] of Object.entries(prior.supported)) assert.deepEqual(catalog.supported[id], plan);
  for (const [name, count] of Object.entries(counts)) {
    const plan = kit(name);
    assert.equal(plan.classId, canonicalClass(baseId(name)));
    assert.equal(plan.items.length, count);
    assert.equal(plan.level, 1);
    assert.equal(plan.equips.length, 6);
    assert.equal(plan.equips.filter(slot => slot.type === 2 && slot.equipId).length, 2);
  }
  for (const name of ['GrandMaster', 'Tutorial', 'Unknown']) assert.equal(canonicalClass(baseId(name)), null);
});

test('alternate weapons and Ranger ammunition fit their native inventory domains', () => {
  const expected = [
    ['Cleric', [[10, 'FlangedMace'], [11, 'Buckler'], [12, 'Spellbook']]],
    ['Ranger', [[10, 'RecurveBow'], [13, 'ShortSword']]],
    ['Warlock', [[10, 'Falchion'], [11, 'CrystalBall']]],
    ['Wizard', [[10, 'WizardStaff'], [12, 'Spellbook']]]
  ];
  for (const [name, weapons] of expected) {
    const equipment = kit(name).items.filter(item => item.inventoryId === 3 && item.slotId >= 10 && item.slotId <= 13);
    assert.deepEqual(equipment.map(item => [item.slotId, item.itemId]),
      weapons.map(([slot, item]) => [slot, `DesignDataItem:Id_Item_${item}_1001`]));
  }
  const ammo = kit('Ranger').items.filter(item => item.inventoryId === 2);
  assert.deepEqual(ammo.map(({ itemId, itemCount, slotId }) => [itemId, itemCount, slotId]), [
    ['DesignDataItem:Id_Item_Arrow_2001', 30, 0], ['DesignDataItem:Id_Item_Arrow_2001', 30, 1]
  ]);
});

test('memory list payloads round-trip through the native descriptor', () => {
  const abilities = {
    spells: { type: 'SPELL', counts: { Cleric: 5, Druid: 5, Sorcerer: 10, Warlock: 5, Wizard: 5 } },
    musics: { type: 'MUSIC', counts: { Bard: 5 } },
    shapeShifts: { type: 'SHAPESHIFT', counts: { Druid: 5 } }
  };
  for (const [key, { type, counts }] of Object.entries(abilities)) {
    const name = `DC.Packet.SS2C_CLASS_${type}_LIST_RES`;
    for (const id of supportedClasses()) {
      const rows = initializationPlan(id)[key];
      assert.equal(rows.length, counts[id.slice('Id_PlayerCharacter_'.length)] ?? 0);
      assert.equal(new Set(rows.map(row => row.slotIndex)).size, rows.length);
      assert.equal(new Set(rows.map(row => row.sequenceIndex)).size, rows.length);
      assert.deepEqual(codec.decode(name, codec.encode(name, { [key]: rows })), rows.length ? { [key]: rows } : {});
    }
  }
});
