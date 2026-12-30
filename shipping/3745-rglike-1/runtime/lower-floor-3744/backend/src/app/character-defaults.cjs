'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { classPerkChoices } = require('../store/native-perk-catalog.cjs');
const { classSkillChoices } = require('../store/native-skill-catalog.cjs');
const rules = require('../store/inventory-rules.cjs');

const CLASS_PREFIX = 'DesignDataPlayerCharacter:';
const CATALOG_SHA256 = 'd6b26374e58415bac9860e3dca769dbe6be96a5a26cb13afd14e0c7c8e6fdb26';
const bytes = fs.readFileSync(path.resolve(__dirname, '../../config/new-character-defaults.v2.json'));
if (crypto.createHash('sha256').update(bytes).digest('hex') !== CATALOG_SHA256) throw new Error('Pinned new-character catalog hash mismatch');
const catalog = JSON.parse(bytes);
if (catalog.version !== 2 || catalog.policyVersion !== 'native-starter-candidate-v2') throw new Error('New-character catalog version mismatch');

function canonicalClass(value) {
  if (typeof value !== 'string') return null;
  const id = value.startsWith(CLASS_PREFIX) ? value : CLASS_PREFIX + value;
  return Object.hasOwn(catalog.supported, id) ? id : null;
}

function supportedClasses() {
  return Object.keys(catalog.supported).map(id => id.slice(CLASS_PREFIX.length));
}

function initializationPlan(value) {
  const id = canonicalClass(value);
  if (!id) throw Object.assign(new Error('Native new-character defaults are not supported for this class'), { code: 'UNSUPPORTED_DEFAULTS' });
  const plan = structuredClone(catalog.supported[id]);
  if (id !== plan.classId || plan.level !== 1 || !plan.items.length || plan.equips.length !== 6) throw new Error('Incomplete pinned starter configuration');
  const perks = classPerkChoices(id);
  const skills = classSkillChoices(id);
  if (!perks || !skills || plan.perkChoices.some(perk => !perks.includes(perk)) || plan.skillChoices.some(skill => !skills.includes(skill))) {
    throw new Error('Starter choices lack native class qualification');
  }

  const character = { class_id: id, items: plan.items.map((payload, index) => ({ id: String(index), payload })) };
  for (const item of character.items) {
    const { itemId, inventoryId, slotId, itemCount } = item.payload;
    if (!/^DesignDataItem:Id_[A-Za-z0-9_]+$/.test(itemId) || ![2, 3].includes(inventoryId) || !Number.isInteger(slotId) ||
        !Number.isInteger(itemCount) || itemCount < 1 || itemCount > rules.shape(itemId).maxCount) {
      throw new Error('Invalid pinned starter item');
    }
    rules.placement(character, item, inventoryId, slotId);
  }
  return { ...plan, musics: plan.musics ?? [], shapeShifts: plan.shapeShifts ?? [], catalogSHA256: CATALOG_SHA256, policyVersion: catalog.policyVersion };
}

module.exports = { CATALOG_SHA256, canonicalClass, supportedClasses, initializationPlan };
