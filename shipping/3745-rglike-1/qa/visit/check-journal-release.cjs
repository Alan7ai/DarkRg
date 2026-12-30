'use strict';
// Run with node candidates/3745/qa/visit/check-journal-release.cjs
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

const root = path.resolve(__dirname, '../..');
const backup = path.resolve(root, '../../research/evidence/3745-before-journal-967095f6');
const index = 'before.json';
const inner = 'runtime/lower-floor-3744/deployment-hashes.json';
const outer = 'runtime/lower-floor-3744/launcher-hashes.json';
const gate = 'runtime/Test-Range3744.ps1';
const pinned = {
  [index]: 'bc8623cec9ebe4845a197aab3785da84c15bbfe37445ab65cb114a404496827d',
  [inner]: '6067ed22c2020d34b8d0c46a2542d45137ca0644eef9f20e988000e3c6314335',
  [outer]: '6c1f7c35f898c2a3fae58de4316a13dcca4f7cb9579e92aa4c256032ac228832',
};
const journal = [
  'framework/server/Watch-CourierJournal3744.ps1',
  'framework/server/Read-BoundCourierJournal3744.cjs',
  'framework/server/Publish-CourierSeal3744.cjs',
];
const archive = 'framework/server/Archive-Round3745.cjs';
const report = { candidate: 3745, errors: [] };
const fail = message => report.errors.push(message);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

// Only paths from the pinned backup are opened. Never follow paths from a new manifest.
function ordinary(base, relative) {
  const file = path.join(base, relative);
  if (fs.realpathSync.native(file).toLowerCase() !== file.toLowerCase() ||
      !fs.lstatSync(file).isFile()) throw new Error('Unexpected file or link: ' + file);
  return file;
}

function loadBackup() {
  const saved = new Map();
  function read(relative, expected) {
    const bytes = fs.readFileSync(ordinary(backup, relative));
    const digest = sha(bytes);
    if (digest !== expected || (pinned[relative] && digest !== pinned[relative])) {
      throw new Error(`Backup hash mismatch: ${relative} (${digest})`);
    }
    saved.set(relative, bytes);
    return bytes;
  }
  const rows = JSON.parse(read(index, pinned[index]));
  for (const row of rows) read(row.path, row.sha256);
  report.backupFiles = rows.length;
  return saved;
}

async function verify() {
  const saved = loadBackup();
  const actual = new Map();
  const current = new Map();
  for (const file of [inner, outer, gate]) {
    const bytes = fs.readFileSync(ordinary(root, file));
    current.set(file, bytes);
    actual.set(file, sha(bytes));
  }

  async function inspect(file, count, requiredChanges) {
    const original = JSON.parse(saved.get(file));
    const rows = file === inner ? original : original.files;
    const bytes = current.get(file);
    let parsed;
    try { parsed = JSON.parse(bytes); }
    catch (error) { throw new Error(file + ': ' + error.message); }
    const entries = file === inner ? parsed : parsed?.files;
    if (!Array.isArray(entries)) throw new Error(file + ': missing file list');
    if (entries.length !== count) fail(`${file}: expected ${count} rows, found ${entries.length}`);

    const changed = [];
    for (const [i, row] of rows.entries()) {
      const name = row.path;
      const entry = entries[i];
      if (entry?.path !== name) {
        fail(`${file}[${i}]: expected ${name}, found ${entry?.path}`);
      }
      if (!actual.has(name)) {
        const hash = createHash('sha256');
        for await (const chunk of fs.createReadStream(ordinary(root, name))) hash.update(chunk);
        actual.set(name, hash.digest('hex'));
      }
      const digest = actual.get(name);
      if (entry?.sha256 !== digest) {
        fail(`${file}[${i}] ${name}: listed ${entry?.sha256}, actual ${digest}`);
      }
      if (digest !== row.sha256) {
        changed.push(name);
        if (requiredChanges.includes(name)) row.sha256 = digest;
        else fail(`${file}: unapproved change to ${name}`);
      }
    }
    for (const name of requiredChanges) {
      if (!changed.includes(name)) fail(`${file}: required change missing for ${name}`);
    }
    // Reconstruct the only valid byte sequence, including overlay order and metadata.
    if (!bytes.equals(Buffer.from(JSON.stringify(original, null, 2) + '\n'))) {
      fail(file + ': manifest differs from the frozen layout with approved hashes updated');
    }
    return { count: entries.length, sha256: actual.get(file), changed };
  }

  report.deployment = await inspect(inner, 106, journal);
  const oldLine = `                3744 { '${pinned[inner]}' }`;
  const lines = saved.get(gate).toString('utf8').split('\n');
  if (lines.filter(line => line === oldLine).length !== 1) throw new Error(gate + ': missing or duplicate anchor');
  lines[lines.indexOf(oldLine)] = oldLine.replace(pinned[inner], actual.get(inner));
  report.rangeMatches = actual.get(inner) !== pinned[inner] &&
    current.get(gate).equals(Buffer.from(lines.join('\n')));
  if (actual.get(inner) === pinned[inner]) fail(gate + ': deployment hash still points to original manifest');
  else if (!report.rangeMatches) fail(gate + ': expected only the 3744 deployment hash replaced by ' + actual.get(inner));
  report.launcher = await inspect(outer, 294, [...journal, archive, inner, gate]);
  report.uniqueFiles = actual.size - 1; // The outer manifest does not list itself.
}

verify().catch(error => fail(error.message)).finally(() => {
  const ok = report.errors.length === 0;
  console.log(JSON.stringify({ ok, ...report }, null, 2));
  if (!ok) process.exitCode = 1;
});
