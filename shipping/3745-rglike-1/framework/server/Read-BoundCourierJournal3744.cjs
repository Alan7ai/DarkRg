'use strict';

const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../layout/slot.cjs');

const readerPath = path.resolve(__dirname, '../../runtime/Read-CourierJournal3740.cjs');

function checkBinding(events, entry, generation, visit, readPlan) {
  const names = ['PlanMatch', 'PlanGeneration', 'PlanDigest', 'PlanVisit'];
  const values = names.map(name => events[0]?.fields.get(name));
  if (!/^[a-f0-9]{32}$/.test(values[0]) || !/^[1-9][0-9]*$/.test(values[1]) ||
      !/^[a-f0-9]{64}$/.test(values[2]) || !/^[12]$/.test(values[3]) ||
      events.some(event => names.some((name, index) => event.fields.get(name) !== values[index]))) {
    throw new Error('Courier journal is missing a consistent round binding');
  }
  const match = createHash('sha256').update(entry.matchId).digest('hex').slice(0, 32);
  if (values[0] !== match || values[1] !== generation)
    throw Object.assign(new Error('Courier journal belongs to a different round'), {foreignRound: true});
  const [version, planMatch, serial, digest] = readPlan();
  if (!/^DND3744\.[1-9][0-9]*$/.test(version) || planMatch !== match || serial !== generation || digest !== values[2]) {
    throw Object.assign(new Error('Courier journal does not match the active round plan'), {retry: true});
  }
  if (values[3] !== visit)
    throw Object.assign(new Error('Courier journal belongs to a different visit'), {foreignVisit: true});
  return digest;
}

// Compare complete raw stages. The inventory reader folds open events into
// interaction and can omit incomplete frames, so its revision is insufficient.
function extendsJournal(lines, earlier) {
  return lines.length >= earlier.length &&
    (lines.length === earlier.length || lines[earlier.length].startsWith('@')) &&
    earlier.every((row, index) => row === lines[index]);
}

function readBound(source, entryFile, gameLog, planFile, generation, visit, mode, retained) {
  if (!/^[1-9][0-9]*$/.test(generation) || !/^[12]$/.test(visit)) throw new Error('Missing expected courier visit binding');
  const entry = JSON.parse(fs.readFileSync(entryFile, 'utf8').replace(/^\uFEFF/, ''));
  const {readEvents, stages} = require(readerPath);
  function inspect(file) {
    const stat = fs.statSync(file);
    if (stat.mtimeMs < Date.parse(entry.capture.capturedAt))
      throw Object.assign(new Error('Courier SaveGame predates the active match'), {foreignRound: true});
    if (stat.size < 4 || stat.size > 4 * 1024 * 1024) throw new Error('Invalid courier SaveGame size');
    const lines = readEvents(fs.readFileSync(file));
    const planDigest = checkBinding(stages(lines), entry, generation, visit, () => {
      try { return decodeSlot(fs.readFileSync(planFile)); }
      catch (error) { throw Object.assign(error, {retry: true}); }
    });
    return {lines, planDigest, stat};
  }

  // The retained file is private to this round and visit. Never ignore a
  // failure to validate it, even if the shared slot now belongs to an old run.
  let prior, current;
  if (retained) {
    try { prior = inspect(retained); }
    catch (error) { throw Object.assign(error, {retry: true}); }
  }
  try {
    current = source === retained ? prior : inspect(source);
  } catch (error) {
    if (!mode || !(error.foreignRound || (prior && error.foreignVisit))) throw error;
    if (!prior) return {action: 'foreign'};
  }
  const fallback = !current || (prior && extendsJournal(prior.lines, current.lines));
  if (fallback) {
    if (mode === 'confirmed') return {action: 'unchanged'};
    if (mode === 'blocked' && (source === retained || !current || current.lines.length !== prior.lines.length))
      throw new Error('Courier conflict requires the current complete journal');
    source = retained;
    current = prior;
  } else if (prior && !extendsJournal(current.lines, prior.lines)) {
    throw new Error('Conflicting courier journal replay');
  }
  const {stat, planDigest} = current;
  const result = spawnSync(process.execPath, [readerPath, source, entryFile, gameLog], {encoding: 'utf8', maxBuffer: 8 * 1024 * 1024});
  if (result.error) throw result.error;
  const after = fs.statSync(source);
  if (after.mtimeMs !== stat.mtimeMs || after.size !== stat.size) throw new Error('Courier SaveGame changed during bound read');
  if (result.status !== 0) {
    const message = result.stderr.trim();
    // The bound save can precede the last complete line of the inventory
    // export. Retain it for another full read, never submit a partial grid.
    if (mode && message === 'No complete courier property export for this room deadline')
      return {action: 'wait-export', retainSource: !fallback};
    throw new Error(message);
  }
  const journal = JSON.parse(result.stdout);
  return mode ? {action: fallback ? 'retry' : 'submit', planDigest, journal} : journal;
}

if (require.main === module) {
  try {
    process.stdout.write(JSON.stringify(readBound(...process.argv.slice(2))));
  } catch (error) {
    process.stderr.write(error.message + '\n');
    process.exitCode = error.retry ? 3 : 1;
  }
}

module.exports = {checkBinding};
