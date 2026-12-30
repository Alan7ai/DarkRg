'use strict';

const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {binding} = require('../store/match-inventory-capture.cjs');
const {decodeSlot} = require('../../../../../framework/layout/slot.cjs');

const REASON = 'native-level-transition-to-lobby';
const lobbyMap = String.raw`/Game/DungeonCrawler/Maps/Lobby_P`;
const lobbyMessages = [
  new RegExp(`^LogLoad: LoadMap: ${lobbyMap}$`),
  /^LogWorld: BeginTearingDown for \/Game\/DungeonCrawler\/Maps\/Dungeon\/Modules\/Tutorial\//,
  new RegExp(String.raw`^LogWorld: Bringing World ${lobbyMap}\.Lobby_P up for play\b`),
  new RegExp(String.raw`^LogLoad: Took \d+(?:\.\d+)? seconds to LoadMap\(${lobbyMap}\)$`),
];

function readPublication(directory, name) {
  const file = path.join(directory, name);
  if (!fs.lstatSync(file, {throwIfNoEntry: false})?.isFile())
    throw new Error('Published abandonment evidence is missing: ' + name);
  return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
}

function roundEvidenceDirectory(directory, matchId) {
  // The first controller generation keeps its evidence at the session root.
  // Later generations archive in their own directories.
  for (const candidate of [path.join(directory, `round-${matchId}`), directory]) {
    const file = path.join(candidate, 'entry-receipt.json');
    if (!fs.lstatSync(candidate, {throwIfNoEntry: false})?.isDirectory() ||
        !fs.lstatSync(file, {throwIfNoEntry: false})?.isFile()) continue;
    const receipt = readPublication(candidate, 'entry-receipt.json');
    if (receipt.id === matchId && receipt.state === 'entered') return candidate;
  }
  throw new Error('Controller entry receipt for the current round is missing');
}

function readTransition(directory, request) {
  const {matchKey, generation, planHash} = request;
  const slot = path.join(directory, 'abandon-transition.sav');
  const stat = fs.lstatSync(slot, {throwIfNoEntry: false});
  if (!stat?.isFile() || stat.size > 65536) throw new Error('Native LevelTransition save is missing or invalid');
  const slots = decodeSlot(fs.readFileSync(slot));
  const expected = ['DND3745.Abandon.1', matchKey, String(generation), planHash, 'level-transition'];
  if (slots.length !== expected.length || expected.some((value, i) => slots[i] !== value))
    throw new Error('Native LevelTransition belongs to another round');

  const {request: recorded, slotMtimeUtc, lobby} = readPublication(directory, 'abandon-evidence.json');
  if (!recorded || Object.keys(request).some(key => request[key] !== recorded[key]) ||
      !Array.isArray(lobby?.lines) || lobby.lines.length !== lobbyMessages.length || !/^\d{1,3}$/.test(String(lobby.frame)))
    throw new Error('Invalid local lobby evidence record');
  const times = lobby.lines.map((line, index) => {
    const fields = typeof line === 'string' && /^\[(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})\.(\d{2}):(\d{3})\]\[\s*(\d{1,3})\](.*)$/.exec(line.trimEnd());
    if (!fields || Number(fields[8]) !== Number(lobby.frame) || !lobbyMessages[index].test(fields[9]))
      throw new Error('Lobby did not finish loading from the active tutorial transition');
    return Date.parse(`${fields[1]}-${fields[2]}-${fields[3]}T${fields[4]}:${fields[5]}:${fields[6]}.${fields[7]}Z`);
  });
  const start = Date.parse(lobby.loadAt), end = Date.parse(lobby.completedAt), marker = Date.parse(slotMtimeUtc);
  if (start !== times[0] || end !== times.at(-1) || !Number.isFinite(marker) || marker < start || marker > end ||
      times.some((value, i) => !Number.isFinite(value) || (i > 0 && value < times[i - 1])))
    throw new Error('Lobby load chronology disagrees with the native LevelTransition');
  return {lobbyLoadedAt: lobby.completedAt, lobbyLoadStartedAt: lobby.loadAt, slotMtimeUtc};
}

function recordAbandon(liveInput, runBinding, body, store) {
  const {accountId, characterId, matchId, matchKey, generation, planHash, reason, transition,
    lobbyLoaded, managerDead, managerExtracted, firstLocalRole} = body;
  if (reason !== REASON || transition !== 'LevelTransition' || lobbyLoaded !== true ||
      managerDead !== false || managerExtracted !== false || firstLocalRole !== true ||
      !Number.isSafeInteger(generation) || generation < 1 || typeof matchId !== 'string' ||
      typeof planHash !== 'string' || !/^[a-f0-9]{64}$/.test(planHash) ||
      matchKey !== createHash('sha256').update(matchId).digest('hex').slice(0, 32))
    throw new Error('Invalid native abandonment evidence');

  const source = liveInput?.lastPrepared;
  if (!liveInput?.layoutInputEnabled || !source || source.matchId !== matchId || source.accountId !== accountId ||
      source.characterId !== characterId || source.sourceGeneration !== generation)
    throw new Error('Abandonment does not match the current published round');

  const directory = liveInput.directory;
  const consumed = readPublication(directory, 'source-consumed.json');
  if (consumed.SourceGeneration !== generation || consumed.Source?.status !== 100 ||
      consumed.Source.generation !== generation || consumed.Source.characterRevision !== source.characterRevision ||
      consumed.Source.equipmentRevision !== source.equipmentRevision ||
      JSON.stringify(binding(consumed.Binding)) !== JSON.stringify(runBinding))
    throw new Error('Abandonment does not match the consumed native source');

  const plan = readPublication(directory, `dungeon-plan-${generation}.json`);
  const check = readPublication(directory, `plan-check-${generation}.json`);
  if (plan.generation !== generation || plan.nonce !== String(liveInput.nonce) || plan.matchKey !== matchKey ||
      check.matchKey !== matchKey || check.planHash !== planHash || check.seed !== plan.seed)
    throw new Error('Abandonment does not match the published dungeon plan');

  // A controller observing a normal transition still yields to any evidence of
  // an accepted native final capture or player death for this same round.
  const roundDirectory = roundEvidenceDirectory(directory, matchId);
  if (['final-native.json', 'final-request.json', 'final-receipt.json', 'death-request.json', 'death-receipt.json']
    .some(name => fs.lstatSync(path.join(roundDirectory, name), {throwIfNoEntry: false})))
    throw new Error('Native death or final inventory evidence exists for this round');

  const details = {matchKey, generation, planHash, reason, transition,
    lobbyLoaded, managerDead, managerExtracted, firstLocalRole};
  const lobby = readTransition(roundDirectory, {accountId, characterId, matchId, ...details});
  const evidence = {...details, ...lobby};
  const applied = store.abandonMatch(accountId, characterId, matchId, runBinding, evidence);
  return {matchId, state: 'aborted', outcome: 'abandon', characterUnchanged: true,
    matchKey, generation, planHash, applied};
}

module.exports = {recordAbandon, REASON};
