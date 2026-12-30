'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const bytes = fs.readFileSync(path.resolve(__dirname, '../../config/native-class-preparations.v1.json'));
const digest = crypto.createHash('sha256').update(bytes).digest('hex');
if (digest !== '0eb37f166eadda5ba312d90b7563dbb93afb9830a4f8cf0ed116f105fb5a5fbd') {
  throw new Error('Native class preparation catalog hash mismatch');
}

const catalog = JSON.parse(bytes);
if (catalog.version !== 1) throw new Error('Native class preparation catalog version mismatch');

function classPreparationChoices(classId, key) {
  const choices = catalog.classes[classId];
  return choices && Object.hasOwn(choices, key) ? [...choices[key]] : [];
}

function canPrepareClassAbility(classId, key, assetId) {
  return classPreparationChoices(classId, key).includes(assetId);
}

module.exports = {classPreparationChoices, canPrepareClassAbility};
