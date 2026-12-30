'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot, encodeSlot} = require('../layout/slot.cjs');

const profile = path.resolve(__dirname, '../../runtime/lower-floor-3744/client-profile/Saved/SaveGames');
const samePath = (left, right) => path.relative(left, right) === '';
const ordinary = (file, directory = false) => {
  const entry = fs.lstatSync(file);
  assert((directory ? entry.isDirectory() : entry.isFile()) && samePath(file, fs.realpathSync.native(file)),
    'Courier seal requires an ordinary path');
};

function acceptedDirectory(file) {
  const directory = path.resolve(file);
  const parts = path.relative(__dirname, directory).split(path.sep);
  const fixture = parts.length === 2 && /^\.(?:courier|watch)-integration-[\w-]+$/.test(parts[0]);
  assert(samePath(directory, profile) || fixture, 'Courier seal must stay in the 3744 SaveGames directory');
  ordinary(directory, true);
  return directory;
}

function publishSeal(directory, {expected, receipt, visit, revision}) {
  directory = acceptedDirectory(directory);
  assert([1, 2].includes(visit) && receipt.roomVisit === visit && receipt.matchId === expected.matchId &&
    receipt.characterId === expected.characterId && receipt.sealed === true &&
    typeof receipt.aborted === 'boolean' && receipt.revision === revision &&
    Number.isSafeInteger(receipt.sealedAt) && receipt.sealedAt > 0,
  'Courier seal receipt does not identify the committed visit');
  assert(/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(expected.matchId),
    'Invalid courier match identifier');
  const matchKey = crypto.createHash('sha256').update(expected.matchId).digest('hex').slice(0, 32);
  const generation = String(expected.sourceGeneration);
  assert(/^[1-9][0-9]*$/.test(generation), 'Missing courier match plan generation');

  const planSlot = path.join(directory, 'DNDRoundPlan3744.sav');
  const readPlan = () => {
    ordinary(directory, true);
    ordinary(planSlot);
    const [version, match, serial, digest] = decodeSlot(fs.readFileSync(planSlot));
    assert(/^DND3744\.[1-9][0-9]*$/.test(version) && match === matchKey && serial === generation &&
      /^[a-f0-9]{64}$/.test(digest) && digest === expected.planDigest,
      'Courier seal does not match the active 3744 round plan');
    return digest;
  };

  const digest = readPlan();
  const data = encodeSlot(['DNDSEAL3744.1', matchKey, generation, digest, String(visit)]);
  const destination = path.join(directory, 'DNDCourierSeal3744Visit' + visit + '.sav');
  if (fs.existsSync(destination)) ordinary(destination);
  if (receipt.aborted) {
    if (fs.existsSync(destination) && fs.readFileSync(destination).equals(data) && readPlan() === digest) {
      fs.unlinkSync(destination);
    }
    return false;
  }
  if (fs.existsSync(destination) && fs.readFileSync(destination).equals(data)) return true;

  const temporary = path.join(directory, '.courier-seal-' + crypto.randomUUID() + '.tmp');
  const descriptor = fs.openSync(temporary, 'wx');
  try {
    try {
      fs.writeFileSync(descriptor, data);
    } finally {
      fs.closeSync(descriptor);
    }
    assert.equal(readPlan(), digest, 'The active courier plan changed during seal publication');
    if (fs.existsSync(destination)) ordinary(destination);
    fs.renameSync(temporary, destination);
  } finally {
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
  }
  return true;
}

if (require.main === module) {
  try {
    assert.equal(process.argv.length, 3, 'Expected the 3744 SaveGames directory');
    const request = JSON.parse(fs.readFileSync(0, 'utf8'));
    publishSeal(process.argv[2], request);
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

module.exports = {publishSeal};
