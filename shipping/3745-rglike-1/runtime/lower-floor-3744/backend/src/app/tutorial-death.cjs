'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {binding} = require('../store/match-inventory-capture.cjs');

function readPublication(directory, name) {
  const file = path.join(directory, name);
  const stat = fs.lstatSync(file, {throwIfNoEntry: false});
  if (!stat?.isFile()) throw new Error('Published death evidence is missing: ' + name);
  return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
}

// Published only after the abort transaction. The game thread compares all
// four fields with the old entry and also requires a new, distinct layout.
function publishDeath(directory, nonce, generation, matchKey) {
  const data = Buffer.alloc(40);
  data.write('DNDDEAD1', 0, 'ascii');
  data.writeBigUInt64LE(BigInt(nonce), 8);
  data.writeBigUInt64LE(BigInt(generation), 16);
  Buffer.from(matchKey, 'hex').copy(data, 24);
  const target = path.join(directory, 'death-ready.bin');
  const temporary = target + '.' + crypto.randomUUID() + '.tmp';
  fs.writeFileSync(temporary, data, {flag:'wx'});
  try { fs.renameSync(temporary, target); }
  catch (error) { fs.unlinkSync(temporary); throw error; }
}

function recordDeath(liveInput, runBinding, body, app, refresh, match) {
  const {accountId, characterId, matchId, matchKey, generation, planHash, oldHealth, newHealth, reason} = body;
  if (reason !== 'player-health-zero' || !Number.isFinite(oldHealth) || oldHealth <= 0 ||
      !Number.isFinite(newHealth) || newHealth > 0 || !Number.isSafeInteger(generation) || generation < 1 ||
      typeof planHash !== 'string' || !/^[a-f0-9]{64}$/.test(planHash) ||
      matchKey !== crypto.createHash('sha256').update(matchId).digest('hex').slice(0, 32))
    throw new Error('Invalid player death evidence');

  app.store.getCharacter(accountId, characterId);
  const source = liveInput?.lastPrepared;
  if (!liveInput?.layoutInputEnabled || !source || source.matchId !== matchId || source.accountId !== accountId ||
      source.characterId !== characterId || source.sourceGeneration !== generation)
    throw new Error('Death does not match the current published round');

  const evidence = {matchKey, generation, planHash, oldHealth, newHealth, reason};
  const saved = JSON.parse(match.snapshot).inventoryDeath;
  if (match.state === 'aborted') {
    if (!saved || Object.keys(evidence).some(key => evidence[key] !== saved[key]))
      throw new Error('Death conflicts with the aborted match');
  } else {
    if (match.state !== 'entered') throw new Error('Only an entered round can record a player death');
    const directory = liveInput.directory;
    const consumed = readPublication(directory, 'source-consumed.json');
    if (consumed.SourceGeneration !== generation || consumed.Source?.status !== 100 ||
        consumed.Source.generation !== generation || consumed.Source.characterRevision !== source.characterRevision ||
        consumed.Source.equipmentRevision !== source.equipmentRevision ||
        JSON.stringify(binding(consumed.Binding)) !== JSON.stringify(runBinding))
      throw new Error('Death does not match the consumed native source');

    const plan = readPublication(directory, `dungeon-plan-${generation}.json`);
    const check = readPublication(directory, `plan-check-${generation}.json`);
    if (plan.generation !== generation || plan.nonce !== String(liveInput.nonce) || plan.matchKey !== matchKey ||
        check.matchKey !== matchKey || check.planHash !== planHash || check.seed !== plan.seed)
      throw new Error('Death does not match the published dungeon plan');
    app.store.abortMatch(accountId, matchId, evidence);
  }
  publishDeath(liveInput.directory, liveInput.nonce, generation, matchKey);
  const refreshed = refresh(accountId, characterId);
  return {matchId, state: 'aborted', outcome: 'death', characterUnchanged: true,
    matchKey, generation, planHash, applied: match.state === 'entered', refreshed};
}

module.exports = {recordDeath};
