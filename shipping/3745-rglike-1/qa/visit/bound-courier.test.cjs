'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const test = require('node:test');
const candidate = path.resolve(__dirname, '../..');
const root = path.resolve(candidate, '../..');
const round = path.join(root, 'runtime/runs/InventoryRoundtrip-20261219-103714399',
  'round-337bbc15-9f4d-4cfa-a73c-af99819e8be8');
const plan = path.resolve(round, '../profile-at-exit/DNDRoundPlan3744.sav');
const log = path.join(root, 'runtime/runs/FirewallStartup-20261219-183721/game.log');
const {decodeSlot, encodeSlot} = require(path.join(candidate, 'framework/layout/slot.cjs'));
const {readEvents} = require(path.join(root, 'runtime/Read-CourierJournal3740.cjs'));
const reader = path.join(candidate, 'framework/server/Read-BoundCourierJournal3744.cjs');
const entry = path.join(round, 'entry-request.json');
const [, match, generation, digest] = decodeSlot(fs.readFileSync(plan));

function boundArchive(t, visit, changes = {}) {
  const target = fs.mkdtempSync(path.join(__dirname, '.bound-replay-'));
  t.after(() => {
    assert.equal(path.dirname(fs.realpathSync(target)), fs.realpathSync(__dirname));
    fs.rmSync(target, {recursive: true});
  });
  const original = path.join(round, `courier-visit-${visit}-journal.sav`);
  const lines = readEvents(fs.readFileSync(original));
  const fields = {PlanMatch: match, PlanGeneration: generation, PlanDigest: digest, PlanVisit: String(visit), ...changes};
  const modified = lines.flatMap(line => line.startsWith('@') ? [line, ...Object.entries(fields).map(pair => pair.join('='))] : [line]);
  const file = path.join(target, 'journal.sav');
  fs.writeFileSync(file, encodeSlot(modified));
  const originalTime = fs.statSync(original).mtime;
  fs.utimesSync(file, originalTime, originalTime);
  return file;
}

function submit(file, visit) {
  return spawnSync(process.execPath, [reader, file, entry, log, plan, generation, String(visit)], {encoding: 'utf8'});
}

test('bound real first-room archive retains original item UUID and does not use timestamp as its round identity', t => {
  const source = boundArchive(t, 1);
  const result = submit(source, 1);
  assert.equal(result.status, 0, result.stderr);
  const journal = JSON.parse(result.stdout);
  const expiration = journal.events.at(-1);
  assert.equal(expiration.kind, 'room-expired');
  assert.equal(expiration.receiver.slots.length, 1);
  assert.equal(expiration.receiver.slots[0].item.id, '30010008');
  assert.match(submit(source, 2).stderr, /different visit/);
});

test('a prior-round archive with a valid current timestamp cannot be relabeled by the controller', t => {
  const source = boundArchive(t, 1, {PlanMatch: 'a'.repeat(32)});
  assert.match(submit(source, 1).stderr, /different round/);
  const wrongGeneration = boundArchive(t, 1, {PlanGeneration: '3'});
  assert.match(submit(wrongGeneration, 1).stderr, /different round/);
  const wrongDigest = boundArchive(t, 1, {PlanDigest: 'b'.repeat(64)});
  assert.match(submit(wrongDigest, 1).stderr, /active round plan/);
});

test('the failed second room cannot be converted to a verified empty seal by binding metadata', t => {
  const source = boundArchive(t, 2);
  assert.match(submit(source, 2).stderr, /Courier grid was not verified at room-expired/);
});

test('an F attempt without a mounted panel can expire unopened, but an acknowledged open cannot', t => {
  // Work on a temporary fixture only. The archived failure is never edited.
  const source = boundArchive(t, 2);
  const lines = readEvents(fs.readFileSync(source));
  const firstOpen = lines.findIndex(line => line.startsWith('@room-open '));
  const nextEvent = lines.findIndex((line, i) => i > firstOpen && line.startsWith('@'));
  assert.ok(firstOpen > 0 && nextEvent > firstOpen);
  const arrive = lines.slice(0, firstOpen);
  const expiry = ['@room-expired ' + (Number(arrive[0].split(' ')[1]) + 30).toFixed(6), ...arrive.slice(1)];
  const time = fs.statSync(source).mtime;
  const simulate = open => {
    fs.writeFileSync(source, encodeSlot([...arrive, ...open, ...expiry]));
    fs.utimesSync(source, time, time);
    return submit(source, 2);
  };
  const unopened = simulate([]);
  assert.equal(unopened.status, 0, unopened.stderr);
  const journal = JSON.parse(unopened.stdout);
  assert.deepEqual(journal.events.map(row => row.kind), ['room-arrival', 'room-expired']);
  assert.equal(journal.interaction, undefined);
  assert.equal(journal.events.at(-1).receiver, undefined);
  const opened = simulate(lines.slice(firstOpen, nextEvent));
  assert.notEqual(opened.status, 0);
  assert.match(opened.stderr, /Opened courier inventory was not verified at expiration/);
});
