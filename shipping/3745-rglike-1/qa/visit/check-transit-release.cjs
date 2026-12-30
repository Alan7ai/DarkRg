'use strict';
// Read-only review: node candidates/3745/qa/visit/check-transit-release.cjs
// Approval: append <reviewed launcher SHA256> <reviewed deployment SHA256>.
// 0 = approved, 1 = invalid/unsealed, 2 = consistent but awaiting review.
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');

const root = path.resolve(__dirname, '../..');
const backup = path.resolve(root, '../../research/evidence/3745-before-visit2-f1-20261219-2214/before');
const outer = 'runtime/lower-floor-3744/launcher-hashes.json';
const inner = 'runtime/lower-floor-3744/deployment-hashes.json';
const gate = 'runtime/Test-Range3744.ps1';
const client = 'runtime/lower-floor-3744/native/DungeonCrawler.exe';
const frozen = {
  'manifest.json': 'f00bca2f9b35ebf22fb9dca557d4d537c929ac22891523111d690bde7a96f5ca',
  [outer]: '63cf0b7d96fb33be03c14cca1b98f58070b124040a3c77ceb0deaccc3d07133b',
  [inner]: 'eed0f528f0c0c3a65e3ecc55ec69e278a4d508531b164d2fb9125e836b711dd7',
};
const shaPattern = /^[a-f0-9]{64}$/;
const report = { candidate: 3745, errors: [] };
const fail = message => report.errors.push(message);
const check = (valid, message) => { if (!valid) throw new Error(message); };

// Never use a command-line argument as a filename. Reject Windows aliases, ADS,
// traversal, junction redirects and hard links even for a reviewed manifest.
function safeName(name) {
  return typeof name === 'string' && name.split('/').every(part =>
    /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/.test(part) && !part.endsWith('.') &&
    !/^(?:aux|con|prn|nul|com[0-9]|lpt[0-9])(?:\.|$)/i.test(part));
}

function scan(base, name, retain = false) {
  check(safeName(name), 'Invalid relative filename');
  const file = path.join(base, name);
  const stat = fs.lstatSync(file);
  check(stat.isFile() && stat.nlink === 1 && fs.realpathSync.native(file).toLowerCase() === file.toLowerCase(),
    'Unexpected link or non-file: ' + name);
  const hash = createHash('sha256');
  const fd = fs.openSync(file, 'r');
  try {
    const opened = fs.fstatSync(fd);
    check(opened.dev === stat.dev && opened.ino === stat.ino && opened.nlink === 1, 'File replaced: ' + name);
    let bytes;
    if (retain) {
      check(opened.size < 4 * 1024 * 1024, 'Oversized manifest or gate: ' + name);
      bytes = fs.readFileSync(fd);
      hash.update(bytes);
    } else {
      let length;
      while ((length = fs.readSync(fd, buffer, 0, buffer.length, null))) hash.update(buffer.subarray(0, length));
    }
    const after = fs.fstatSync(fd);
    check(opened.size === after.size && opened.mtimeMs === after.mtimeMs, 'File changed during scan: ' + name);
    return { sha256: hash.digest('hex'), bytes };
  } finally {
    fs.closeSync(fd);
  }
}
const buffer = Buffer.allocUnsafe(1024 * 1024);

function parse(bytes, name) {
  let document;
  try { document = JSON.parse(bytes); } catch { throw new Error('Invalid JSON: ' + name); }
  const rows = name === outer ? document?.files : document;
  check(Array.isArray(rows) && rows.length > 0, 'Missing entries: ' + name);
  const files = new Map();
  const keys = new Set();
  for (const [i, row] of rows.entries()) {
    check(safeName(row?.path) && typeof row.sha256 === 'string' && shaPattern.test(row.sha256) &&
      Object.keys(row).length === 2, 'Invalid entry: ' + name + '[' + i + ']');
    const key = row.path.toLowerCase();
    check(!keys.has(key), 'Duplicate path: ' + row.path);
    keys.add(key);
    files.set(row.path, row.sha256);
  }
  return { document, files };
}

function baseline() {
  const index = scan(backup, 'manifest.json', true);
  check(index.sha256 === frozen['manifest.json'], 'Backup index digest mismatch');
  const saved = parse(index.bytes, 'manifest.json').files;
  check(saved.size === 407, 'Unexpected backup size');
  const lists = new Map();
  for (const [name, digest] of saved) {
    const retain = name === outer || name === inner;
    const file = scan(backup, name, retain);
    check(file.sha256 === digest && (!retain || digest === frozen[name]), 'Backup mismatch: ' + name);
    if (retain) lists.set(name, parse(file.bytes, name));
  }
  const launcher = lists.get(outer).files;
  const deployment = lists.get(inner).files;
  check(launcher.size === 292 && deployment.size === 106, 'Unexpected baseline counts');
  // The original executable is pinned in both lists but was not copied into before/.
  for (const [name, digest] of launcher) {
    check((name === client ? deployment : saved).get(name) === digest, 'Backup coverage mismatch: ' + name);
  }
  for (const [name, digest] of deployment) check(launcher.get(name) === digest, 'Baseline disagreement: ' + name);
  report.backupFiles = saved.size;
  return { lists, saved };
}

function diff(before, now) {
  const changed = [], added = [], removed = [];
  for (const [name, digest] of now) {
    if (!before.has(name)) added.push(name);
    else if (before.get(name) !== digest) changed.push(name);
  }
  for (const name of before.keys()) if (!now.has(name)) removed.push(name);
  return { changed, added, removed };
}

// New entries may only extend the source trees and cooked chunk set used by
// this candidate. No database, user profile, run folder or arbitrary JSON path.
function allowedAddition(name) {
  return name === 'runtime/lower-floor-3744/backend/config/native-class-preparations.v1.json' ||
    name === 'framework/server/candidate-controller-3744/Read-Abandon3745.cjs' ||
    /^framework\/ue\/[\w-]+\.py$/.test(name) ||
    /^framework\/(?:actors|native)\/[\w-]+\.(?:hpp|cpp|py)$/.test(name) ||
    /^framework\/(?:core|launch|layout|generation|server)\/[\w-]+\.cjs$/.test(name) ||
    /^runtime\/lower-floor-3744\/backend\/src\/(?:[\w-]+\/)?[\w-]+\.cjs$/.test(name) ||
    /^research\/lower-floor-3744\/Saved\/Package3744\/runtime\/readback\/chunks\/[0-9a-f]{24}$/.test(name);
}

function verify() {
  const pins = process.argv.slice(2).map(arg => arg.toLowerCase());
  check(!pins.length || (pins.length === 2 && pins.every(pin => shaPattern.test(pin))),
    'Usage: node check-transit-release.cjs [<launcher SHA256> <deployment SHA256>]');
  report.mode = pins.length ? 'verify' : 'review';
  const { lists, saved } = baseline();
  const current = new Map();
  const actual = new Map();
  for (const [i, name] of [outer, inner].entries()) {
    const file = scan(root, name, true);
    actual.set(name, file.sha256);
    const previous = lists.get(name);
    const { files, document } = parse(file.bytes, name);
    current.set(name, files);
    const section = name === outer ? 'launcher' : 'deployment';
    report[section] = { beforeCount: previous.files.size, beforeSha256: frozen[name], count: files.size,
      sha256: file.sha256, ...diff(previous.files, files) };
    if (pins.length && pins[i] !== file.sha256) fail('Reviewed digest mismatch: ' + name);
    if (name === outer) {
      if (file.sha256 === frozen[name]) fail('Launcher still uses the pre-transit release');
      if (!isDeepStrictEqual(document, { ...previous.document, files: document.files })) fail('Launcher metadata changed');
    }
    const sorted = [...files.keys()].sort().map(path => ({ path, sha256: files.get(path) }));
    const canonical = name === outer ? { ...previous.document, files: sorted } : sorted;
    if (!file.bytes.equals(Buffer.from(JSON.stringify(canonical, null, 2) + '\n'))) fail('Noncanonical manifest: ' + name);
  }

  const launcher = current.get(outer);
  const deployment = current.get(inner);
  for (const name of [inner, gate, client]) if (!launcher.has(name)) fail('Launcher missing ' + name);
  if (!deployment.has(client)) fail('Deployment missing ' + client);
  for (const [name, digest] of deployment) {
    if (launcher.get(name) !== digest) fail('Deployment and launcher disagree: ' + name);
  }

  const prior = lists.get(outer).files;
  report.mismatches = [];
  report.changedOnDisk = [];
  for (const name of new Set([...launcher.keys(), ...deployment.keys(), gate])) {
    if (name === outer || (!prior.has(name) && !saved.has(name) && !allowedAddition(name))) {
      fail('Unapproved path, not opened: ' + name);
      continue;
    }
    if (!actual.has(name)) {
      try {
        const file = scan(root, name, name === gate);
        actual.set(name, file.sha256);
        if (name === gate) {
          const anchors = [...file.bytes.toString('utf8').matchAll(/^\s*3744\s*\{\s*'([0-9a-f]{64})'\s*\}\s*$/gm)];
          report.rangeMatches = anchors.length === 1 && anchors[0][1] === actual.get(inner);
          if (!report.rangeMatches) fail('Range gate does not pin the current deployment');
        }
      } catch (error) {
        fail('Cannot verify ' + name + ' (' + (error.code || error.message) + ')');
        continue;
      }
    }
    const sha256 = actual.get(name);
    if (prior.has(name) && prior.get(name) !== sha256) report.changedOnDisk.push(name);
    for (const [list, files] of [['launcher', launcher], ['deployment', deployment]]) {
      if (files.has(name) && files.get(name) !== sha256) {
        report.mismatches.push({ list, path: name, listed: files.get(name), actual: sha256 });
      }
    }
  }
  report.uniqueFiles = actual.size;
  if (report.mismatches.length) fail('Manifest does not match files on disk');
  for (const name of [outer, inner]) {
    if (scan(root, name).sha256 !== actual.get(name)) fail('Manifest changed during verification: ' + name);
  }
}

try { verify(); } catch (error) { fail(error.message); }
const status = report.errors.length ? 'invalid-or-unsealed' : report.mode === 'verify' ? 'approved' : 'review-required';
console.log(JSON.stringify({ ok: status === 'approved', status, ...report }, null, 2));
process.exitCode = report.errors.length ? 1 : status === 'approved' ? 0 : 2;
