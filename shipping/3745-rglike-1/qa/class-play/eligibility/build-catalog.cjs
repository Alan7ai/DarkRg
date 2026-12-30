'use strict';

const fs = require('node:fs');
const crypto = require('node:crypto');
const original = require('../../../../../research/evidence/248-native-creation-catalog.json');

const [input, target] = process.argv.slice(2);
if (!input || !target) throw new Error('Pass the qualification report and an unused catalog output path.');
const bytes = fs.readFileSync(input);
const report = JSON.parse(bytes);
const keys = {Spell:'spells', Music:'musics', ShapeShift:'shapeShifts'};
const classes = Object.fromEntries(original.records
  .filter(row => row.roleSource.classification === 'native_human_player_candidate')
  .map(row => ['DesignDataPlayerCharacter:' + row.roleSource.path.split('/').at(-1).replace(/\.uasset$/, ''), {}]));
const assets = {};
for (const row of report) {
  if (row.status !== 'decoded' || /GrandMaster|Tutorial|Test/.test(row.id)) continue;
  const forPlayer = row.classes.filter(classId => Object.hasOwn(classes, classId));
  if (!forPlayer.length) continue;
  if (Object.hasOwn(assets, row.id)) throw new Error('Repeated native qualification ' + row.id);
  assets[row.id] = {sha256:row.sha256, path:row.path, classes:forPlayer};
  for (const classId of forPlayer) (classes[classId][keys[row.kind]] ??= []).push(row.id);
}
for (const row of original.records) {
  const classId = 'DesignDataPlayerCharacter:' + row.roleSource.path.split('/').at(-1).replace(/\.uasset$/, '');
  if (!Object.hasOwn(classes, classId)) continue;
  for (const field of row.roleSource.decoded.rows) {
    const key = keys[field.name.slice(0, -1)];
    if (!key || !Array.isArray(field.value)) continue;
    for (const id of field.value) {
      if (!classes[classId][key]?.includes(id)) throw new Error(`Unqualified native starter ${classId} ${id}`);
    }
  }
}
const output = {version:1, sourceReportSHA256:crypto.createHash('sha256').update(bytes).digest('hex'), classes, assets};
fs.writeFileSync(target, JSON.stringify(output, null, 2) + '\n', {flag:'wx'});
console.log(Object.keys(assets).length + ' native player preparations');
