'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

function samePath(left, right) {
    if (process.platform === 'win32') return left.toLowerCase() === right.toLowerCase();
    return left === right;
}

function directory(root, optional = false) {
    assert(typeof root === 'string' && path.isAbsolute(root), 'Evidence path must be absolute');
    const stat = fs.lstatSync(root, {throwIfNoEntry: false});
    if (!stat && optional) return null;
    assert(stat?.isDirectory() && samePath(fs.realpathSync.native(root), root), 'Evidence directory is missing or redirected');
    return root;
}

function sameFile(left, right) {
    return left.ino === right.ino && left.dev === right.dev && left.size === right.size &&
        left.mtimeMs === right.mtimeMs && left.ctimeMs === right.ctimeMs;
}

function bytes(root, name, maximum = 1024 * 1024, {tail = false} = {}) {
    assert(/^[A-Za-z0-9._-]+$/.test(name) && name !== '.' && name !== '..', 'Invalid evidence file name');
    const file = path.join(root, name);
    const before = fs.lstatSync(file, {throwIfNoEntry: false});
    if (!before) return null;
    assert(before.isFile() && samePath(fs.realpathSync.native(file), file), `Evidence file is redirected: ${name}`);
    assert(tail || before.size <= maximum, `Evidence file exceeds its size limit: ${name}`);
    const start = tail ? Math.max(0, before.size - maximum) : 0;
    const content = Buffer.alloc(before.size - start);
    const fd = fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0));
    try {
        assert(sameFile(before, fs.fstatSync(fd)), `Evidence file identity changed: ${name}`);
        const count = fs.readSync(fd, content, 0, content.length, start);
        const after = fs.lstatSync(file, {throwIfNoEntry: false});
        assert(count === content.length && after?.isFile() && sameFile(before, after) &&
            sameFile(before, fs.fstatSync(fd)), `Evidence file changed while reading: ${name}`);
    } finally {
        fs.closeSync(fd);
    }
    return {content, mtime: before.mtimeMs};
}

function json(root, name, maximum) {
    const file = bytes(root, name, maximum);
    if (!file) return null;
    let value;
    try {
        value = JSON.parse(file.content.toString('utf8').replace(/^\uFEFF/, ''));
    } catch {
        throw new Error(`Evidence is not valid JSON: ${name}`);
    }
    assert(value && typeof value === 'object' && !Array.isArray(value), `Evidence is not a record: ${name}`);
    return value;
}

function has(root, name) {
    return Boolean(bytes(root, name));
}

// Win32 records the process start at 100 ns precision. Date.parse alone
// loses four fractional digits and can accept a different process record.
function ticks(value) {
    const stamp = /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,7}))?(Z|[+-]\d\d:\d\d)$/.exec(value);
    assert(stamp, 'Invalid UTC process timestamp');
    const base = Date.parse(stamp[1] + stamp[3]);
    assert(Number.isFinite(base), 'Invalid process time');
    return BigInt(base) * 10000n + BigInt((stamp[2] || '').padEnd(7, '0'));
}

function ownedEvidence(config, runsRoot, binding) {
    assert(typeof config.firewallRun === 'string' && path.isAbsolute(config.firewallRun) &&
        samePath(path.dirname(config.firewallRun), runsRoot) &&
        /^FirewallStartup-[0-9-]+$/.test(path.basename(config.firewallRun)), 'Process evidence is outside the owned runtime');
    const owned = directory(config.firewallRun);
    const receipt = json(owned, 'owned-client-process.json');
    assert(receipt?.ProcessId === binding.clientPid && ticks(receipt.StartUtc) === ticks(binding.clientStartUtc) &&
        typeof receipt.SHA256 === 'string' && /^[0-9a-f]{64}$/i.test(receipt.SHA256),
    'Process evidence belongs to another process or has no build identity');
    return {owned, sha256: receipt.SHA256.toLowerCase()};
}

module.exports = {bytes, directory, json, has, ticks, ownedEvidence};
