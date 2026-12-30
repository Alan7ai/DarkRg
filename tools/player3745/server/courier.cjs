'use strict';

const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createHash, randomUUID} = require('node:crypto');
const {checkBinding} = require('../framework/server/Read-BoundCourierJournal3744.cjs');
const {publishSeal} = require('../framework/server/Publish-CourierSeal3744.cjs');
const {decodeSlot} = require('../framework/layout/slot.cjs');
const {readEvents, stages, envelope} = require('../runtime/Read-CourierJournal3740.cjs');
const {readExport} = require('../runtime/Read-CourierExport3740.cjs');
const {inventoryFields} = require('../runtime/courier-inventory-text.cjs');

const slots = ['DNDCourierJournal3740.sav', 'DNDCourierJournal3744Visit2.sav'];
const incomplete = 'No complete courier property export for this room deadline';
const json = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const hash = data => createHash('sha256').update(data).digest('hex').toUpperCase();

function record(file) {
  const stat = fs.lstatSync(file, {throwIfNoEntry: false});
  if (!stat) return null;
  assert(stat.isFile(), 'Expected an ordinary courier record');
  return {file, time: stat.mtimeMs, size: stat.size, stamp: file + ':' + stat.mtimeMs + ':' + stat.size};
}

function snapshot(source) {
  assert(source.size >= 4 && source.size <= 4 * 1024 * 1024, 'Invalid courier SaveGame size');
  const data = fs.readFileSync(source.file);
  assert(data.length === source.size && record(source.file)?.stamp === source.stamp,
    'Courier SaveGame was changing during archive');
  return data;
}

function atomic(file, data, time) {
  const temp = file + '.' + randomUUID() + '.new';
  try {
    fs.writeFileSync(temp, data, {flag: 'wx'});
    if (time !== undefined) fs.utimesSync(temp, time / 1000, time / 1000);
    fs.renameSync(temp, file);
  } finally {
    fs.rmSync(temp, {force: true});
  }
}

// Match the entire raw history. Some stages disappear when folded into the POST.
function extendsJournal(lines, prior) {
  return lines.length >= prior.length &&
    (lines.length === prior.length || lines[prior.length].startsWith('@')) &&
    prior.every((line, i) => lines[i] === line);
}

function observe({entry, generation, visit, plan, gameLog, current, retained, mode}) {
  function inspect(source) {
    if (source.time < Date.parse(entry.capture.capturedAt))
      throw Object.assign(new Error('Stale courier SaveGame'), {foreignRound: true});
    const lines = readEvents(source.data);
    const events = stages(lines);
    const planDigest = checkBinding(events, entry, generation, String(visit), () => {
      try { return decodeSlot(fs.readFileSync(plan)); }
      catch (error) { throw Object.assign(error, {retry: true}); }
    });
    return {lines, events, planDigest, time: source.time};
  }
  let prior, live;
  if (retained) {
    try { prior = inspect(retained); }
    catch (error) { throw Object.assign(error, {retry: true}); }
  }
  if (current) {
    try { live = inspect(current); }
    catch (error) {
      if (!error.foreignRound && !(prior && error.foreignVisit)) throw error;
      if (!prior) return {action: 'foreign'};
    }
  }
  const fallback = !live || (prior && extendsJournal(prior.lines, live.lines));
  if (fallback) {
    if (mode === 'confirmed') return {action: 'unchanged'};
    if (mode === 'blocked' && (!live || live.lines.length !== prior.lines.length))
      throw new Error('Courier conflict requires the current complete journal');
  } else if (prior && !extendsJournal(live.lines, prior.lines)) {
    throw new Error('Conflicting courier journal replay');
  }
  const {events, planDigest, time} = fallback ? prior : live;
  const expiry = events.find(event => event.kind === 'room-expired');
  if (expiry?.fields.get('CargoLogExport') === 'ue-properties-v1' && events.at(-1).kind !== 'room-abort') {
    const fields = expiry.fields;
    const deadline = time - (events.at(-1).seconds - expiry.seconds) * 1000;
    let report;
    try { report = readExport(gameLog, fields.get('CargoBox'), fields.get('PlayerBag'), deadline); }
    catch (error) {
      if (error.code === 'ENOENT' || error.message === incomplete)
        return {action: 'wait-export', retainSource: !fallback};
      throw error;
    }
    const decoded = inventoryFields(report);
    for (const key of ['CargoIds', 'CargoSlots', 'CargoCounts', 'CargoRows', 'PlayerIds']) {
      assert(Array.isArray(decoded[key]), 'Incomplete courier export: ' + key);
      fields.set(key, JSON.stringify(decoded[key]));
    }
  }
  return {action: fallback ? 'retry' : 'submit', planDigest, journal: envelope(entry, events, time)};
}

function validateReceipt(journal, receipt) {
  const last = journal.events.at(-1);
  assert(receipt.matchId === journal.matchId && receipt.characterId === journal.characterId &&
    receipt.roomVisit === journal.roomVisit && receipt.revision === journal.events.length - 1,
    'Courier receipt belongs to a different room visit');
  assert(receipt.sealed === ['room-expired', 'room-abort'].includes(last.kind) &&
    receipt.aborted === (last.kind === 'room-abort'), 'Courier receipt does not confirm this journal stage');
  if (!receipt.sealed) return;
  const box = last.receiver;
  assert(Array.isArray(receipt.courier), 'Missing courier receipt contents');
  if (receipt.aborted || !box) {
    assert(!receipt.courier.length && (receipt.aborted || (!journal.interaction && !receipt.nativeInventoryKey)),
      'Unexpected courier inventory for an aborted or unopened visit');
  } else {
    assert(receipt.pendingInventory === false && receipt.receiverKey === box.key &&
      receipt.nativeInventoryKey === box.inventoryKey &&
      JSON.stringify(receipt.courier) === JSON.stringify(box.slots),
      'Courier receipt does not match the submitted inventory');
  }
}

function makeCourier({firewallRun, round, saveDir, prepared, post, replace}) {
  const {matchId, characterId, accountId, sourceGeneration} = prepared;
  const bound = value => value?.matchId === matchId && value.characterId === characterId && value.accountId === accountId;
  const gameLog = path.join(firewallRun, 'game.log');
  const plan = path.join(saveDir, 'DNDRoundPlan3744.sav');
  const states = new Map();

  async function poll(visit, entry, final) {
    const prefix = 'courier-visit-' + visit;
    const local = suffix => path.join(round, prefix + '-' + suffix);
    const archive = local('journal.sav');
    const pending = local('pending.sav');
    const saved = record(pending) || record(archive);
    const shared = record(path.join(saveDir, slots[visit - 1]));
    const live = shared && shared.time >= Date.parse(entry.capture.capturedAt) ? shared : null;
    const source = live || saved;
    let state = states.get(visit);
    if (!state) {
      const status = record(local('status.json'));
      if (!status && !source) return true;
      const prior = status && json(status.file);
      if (status) assert(prior?.MatchId === matchId && prior.RoomVisit === visit, 'Foreign courier status');
      state = {blocked: prior?.Blocked === true, error: prior?.Error, failures: 0, retryAt: 0};
      states.set(visit, state);
    }
    const ready = () => state.ignored || Boolean(state.receipt?.sealed && !state.receipt.aborted && !state.error);
    if (!source || (!final && state.stamp === source.stamp && (!state.error || Date.now() < state.retryAt)))
      return ready();

    try {
      const data = snapshot(source);
      const digest = hash(data);
      if (state.stamp === source.stamp && !state.error && state.hash === digest) return ready();
      state.stamp = source.stamp;
      state.ignored = false;
      const mode = state.blocked ? 'blocked' :
        state.receipt && !state.error && saved?.file === archive ? 'confirmed' : 'observe';
      const retained = saved && {...saved, data: live ? snapshot(saved) : data};
      let result;
      try {
        result = observe({entry, generation: String(sourceGeneration), visit, plan, gameLog,
          current: live && {...live, data}, retained, mode});
      } catch (error) {
        if (live && !error.retry) {
          state.blocked = true;
          atomic(local('rejected.sav'), data, source.time);
        }
        throw error;
      }
      if (result.action === 'foreign' || result.action === 'unchanged') {
        if (result.action === 'foreign') {
          assert(!state.error && !state.receipt && !saved, 'Missing current courier journal after an earlier observation');
          state.ignored = true;
        }
        state.hash = digest;
        return ready();
      }
      if (result.action === 'wait-export') {
        if (result.retainSource) {
          atomic(pending, data, source.time);
          state.blocked = false;
        }
        throw new Error(incomplete);
      }
      const {journal, planDigest} = result;
      assert(bound(journal), 'Courier journal could not be matched to the bound round');
      // Keep the last acknowledgement intact until the new one and its seal are durable.
      if (result.action === 'submit' && live) atomic(pending, data, source.time);
      else assert(result.action === 'retry' && saved, 'Missing bound courier retry source');
      state.blocked = false;
      journal.roomVisit = visit;
      const receipt = await post('room-journal', journal);
      validateReceipt(journal, receipt);
      replace(prefix + '-receipt.json', receipt);
      if (receipt.sealed) publishSeal(saveDir, {
        expected: {matchId, characterId, sourceGeneration, planDigest},
        receipt, visit, revision: journal.events.length - 1
      });
      if (result.action === 'submit' || saved.file === pending) fs.renameSync(pending, archive);
      replace(prefix + '-status.json', {MatchId: matchId, RoomVisit: visit, Sealed: receipt.sealed,
        JournalSHA256: result.action === 'submit' ? digest : hash(retained.data), Error: null});
      Object.assign(state, {hash: digest, receipt, error: null, failures: 0});
    } catch (error) {
      state.ignored = false;
      state.error = error.message || String(error) || 'Courier update failed';
      state.failures = Math.min(5, state.failures + 1);
      state.retryAt = Date.now() + Math.min(30, 2 ** state.failures) * 1000;
      replace(prefix + '-status.json', {Utc: new Date().toISOString(), MatchId: matchId, RoomVisit: visit,
        Sealed: state.receipt?.sealed ?? null, Blocked: state.blocked, Error: state.error});
    }
    return ready();
  }

  return async function update(beforeExtraction = false) {
    const request = record(path.join(round, 'entry-request.json')) || record(path.join(round, 'entry-resume-request.json'));
    if (!request) return !beforeExtraction;
    const entry = json(request.file);
    assert(bound(entry) && Number.isFinite(Date.parse(entry.capture?.capturedAt)), 'Invalid courier entry envelope');
    let ready = true;
    for (const visit of [1, 2]) {
      try { if (!await poll(visit, entry, beforeExtraction)) ready = false; }
      catch (error) {
        ready = false;
        console.warn('Courier visit ' + visit + ' could not access its records:', error.message);
      }
    }
    return !beforeExtraction || ready;
  };
}

module.exports = {makeCourier};
