'use strict';
// Read-only. Run with node candidates/3745/qa/visit/check-cleanup-release.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

const root = path.resolve(__dirname, '../..');
const evidence = path.resolve(root, '../../research/evidence/3745-start-crash-20261219-214119');
const indexHash = '4b5af6af84d28cee63ce45d532c9507ca1bd99b992c92a019c1d9d9775285aef';
const observerIndexHash = 'b76d0ababd0e6b753584dd389d56339844f2ab684521ea0fc0b904461e315992';
const runtime = 'runtime/lower-floor-3744/';
const outer = runtime + 'launcher-hashes.json';
const inner = runtime + 'deployment-hashes.json';
const gate = 'runtime/Test-Range3744.ps1';
const receipt = 'qa/deploy/shared-runtime-receipt.json';
const helper = 'tools/Build-TutorialInventoryEnvelope3744.cjs';
const observer = 'framework/server/candidate-controller-3744/Wait-StartedRound3744.ps1';
const deployed = 'runtime/candidate-controller-3744/Wait-StartedRound3744.ps1';
const materialization = 'qa/deploy/materialization-receipt.json';
const changed = ['framework/launch/Start-Floor3744.cjs', 'qa/deploy/adapt-shared-runtime.cjs', gate, inner, helper, observer];
const removed = ['backend/src/store/match-inventory-capture.cjs', 'backend/src/store/native-item-materialization.cjs'];
const pins = {
  [outer]: '63cf0b7d96fb33be03c14cca1b98f58070b124040a3c77ceb0deaccc3d07133b',
  [inner]: 'eed0f528f0c0c3a65e3ecc55ec69e278a4d508531b164d2fb9125e836b711dd7',
  [observer]: '3165d3ae1b4dddad51f8ed4f63c9ada0fbb3313178149149114f68276021fb6e',
};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const report = { candidate: 3745, errors: [] };

function ordinary(base, name) {
  const file = path.join(base, name);
  assert(fs.lstatSync(file).isFile() && fs.realpathSync.native(file).toLowerCase() === file.toLowerCase(),
    'Unexpected link or non-file: ' + file);
  return file;
}

function snapshot(folder, digest, count) {
  function frozen(name, expected) {
    const bytes = fs.readFileSync(ordinary(path.join(evidence, folder), name));
    assert.equal(sha(bytes), expected, 'Backup hash mismatch: ' + folder + '/' + name);
    return bytes;
  }
  const rows = JSON.parse(frozen('manifest.json', digest));
  const files = new Map(rows.map(row => [row.path, frozen(row.path, row.sha256)]));
  assert.equal(rows.length, count);
  assert.equal(files.size, count);
  return files;
}

async function verify() {
  const saved = snapshot('before', indexHash, 9);
  const priorObserver = snapshot('before-observer', observerIndexHash, 7);
  report.backupFiles = saved.size;
  report.observerBackupFiles = priorObserver.size;
  for (const name of [observer, deployed, materialization]) saved.set(name, priorObserver.get(name));
  // Only pinned snapshots supply paths. Hash shared files once across all lists.
  const current = new Map();
  const actual = new Map();
  for (const [name, bytes] of saved) {
    const now = fs.readFileSync(ordinary(root, name));
    current.set(name, now);
    actual.set(name, sha(now));
    if (pins[name]) assert.equal(actual.get(name), pins[name], 'Release hash mismatch: ' + name);
    if (![...changed, outer, receipt, deployed, materialization].includes(name)) {
      assert(bytes.equals(now), 'Unexpected change: ' + name);
    }
  }

  async function inspect(file, count, updates, drops = [], baseline = saved) {
    const expected = JSON.parse(baseline.get(file));
    const original = expected.files ?? expected;
    const kept = original.filter(row => !drops.includes(row.path));
    assert.equal(original.length, count + drops.length, file);
    assert.equal(new Set(kept.map(row => row.path)).size, count, file);
    if (expected.files) expected.files = kept;
    const changes = [];
    for (const row of kept) {
      const name = row.path;
      if (!actual.has(name)) {
        const hash = createHash('sha256');
        for await (const chunk of fs.createReadStream(ordinary(root, name))) hash.update(chunk);
        actual.set(name, hash.digest('hex'));
      }
      if (row.sha256 === actual.get(name)) continue;
      assert(updates.includes(name), file + ': unexpected change to ' + name);
      changes.push(name);
      row.sha256 = actual.get(name);
    }
    assert.deepEqual(changes.sort(), [...updates].sort(), file + ': required change missing');
    assert(current.get(file).equals(Buffer.from(JSON.stringify(expected, null, 2) + '\n')),
      file + ': unexpected content, order or metadata');
    return { beforeCount: original.length, beforeSha256: sha(baseline.get(file)), count,
      sha256: actual.get(file), changed: changes, removed: drops };
  }

  report.deployment = await inspect(inner, 106, [helper, observer]);
  const anchor = "3744 { '" + report.deployment.beforeSha256 + "' }";
  const before = saved.get(gate).toString('utf8');
  assert.equal(before.split(anchor).length, 2, gate + ': missing or duplicate 3744 anchor');
  report.rangeMatches = current.get(gate).equals(Buffer.from(before.replace(anchor, "3744 { '" + pins[inner] + "' }")));
  assert(report.rangeMatches, gate + ': expected only the 3744 deployment hash to change');
  report.receipt = await inspect(receipt, 5, [helper]);
  report.launcher = await inspect(outer, 292, changed, removed);

  // The observer build must preserve the already verified cleanup changes byte for byte.
  await inspect(inner, 106, [observer], [], priorObserver);
  await inspect(outer, 292, [observer, inner, gate], [], priorObserver);
  const expected = JSON.parse(saved.get(materialization));
  const oldHash = sha(saved.get(observer));
  assert.equal(sha(saved.get(deployed)), oldHash, 'Original observer copies differ');
  assert.equal(expected.controllerHashes[observer], oldHash, 'Original observer receipt mismatch');
  assert(current.get(observer).equals(current.get(deployed)), 'Current observer copies differ');
  expected.controllerHashes[observer] = actual.get(observer);
  assert(current.get(materialization).equals(Buffer.from(JSON.stringify(expected, null, 2) + '\n')),
    materialization + ': expected only the observer controller hash to change');
  report.observer = { beforeSha256: oldHash, sha256: actual.get(observer), copies: [observer, deployed],
    receipt: materialization, receiptSha256: actual.get(materialization) };

  const prior = new Map(JSON.parse(saved.get(outer)).files.map(row => [row.path, row.sha256]));
  report.retainedRootCopies = [];
  for (const name of removed) {
    assert.equal(actual.get(runtime + name), prior.get(name), 'Instance module mismatch: ' + name);
    if (fs.lstatSync(path.join(root, name), { throwIfNoEntry: false })) {
      assert.equal(sha(fs.readFileSync(ordinary(root, name))), prior.get(name), 'Root copy changed: ' + name);
      report.retainedRootCopies.push(name);
    }
  }
  const catalog = runtime + 'backend/config/native-item-materialization.v3.json';
  assert.equal(actual.get(catalog), '8a1bea85a22115b0b9cc4870d634df07fe46b38fe1a0974f25d16f96c8e77183', catalog);
  assert(current.get(helper).includes("require('../" + runtime + removed[0] + "')"), 'Missing instance capture import');
  report.instanceDependencies = [...removed.map(name => runtime + name), catalog];
  report.uniqueFiles = actual.size;
}

verify().catch(error => report.errors.push(error.message)).finally(() => {
  const ok = report.errors.length === 0;
  console.log(JSON.stringify({ ok, ...report }, null, 2));
  if (!ok) process.exitCode = 1;
});
