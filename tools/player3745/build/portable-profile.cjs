'use strict';

// The portable build uses a relative Data directory. Five of our older
// modules include that string inside a region covered by the role reader.
// Both signatures are pinned at review time. Never learn a signature from
// the installed game or fall back to accepting either variant at runtime.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const path = require('node:path');
const paths = require('./inputs/portable-profile-hashes.json');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

function portableProfile(source, bytesAt, project) {
    assert.equal(paths.length, 5);
    const expected = new Map(paths.map(row => [row.size, row]));
    assert.equal(expected.size, paths.length);
    const dir = Buffer.from(path.join(project, 'runtime', 'runs', 'FirewallStartup-') + '\0', 'utf16le');
    const relative = Buffer.from('..\\..\\..\\..\\Data\\runtime\\runs\\FirewallStartup-\0', 'utf16le');
    assert(relative.length <= dir.length);
    const field = Buffer.alloc(dir.length);
    relative.copy(field);
    const covered = new Set();
    const pattern = /(Hash\(Read\(h,image,(0x[0-9a-f]+),(\d+)\)\)!=")([0-9a-f]{64})"/g;
    const result = source.replace(pattern, (text, prefix, offset, size, prior) => {
        const row = expected.get(Number(size));
        if (!row || (prior !== row.development && prior !== row.portable)) return text;
        assert(!covered.has(row.size), 'Repeated profile record');
        const raw = bytesAt(offset, row.size);
        assert.equal(raw.length, row.size);
        assert.equal(hash(raw), row.portable, 'Unreviewed portable profile data');
        const start = raw.indexOf(field);
        assert(start >= 0 && raw.indexOf(field, start + 1) === -1, 'Expected one portable directory');
        const original = Buffer.from(raw);
        dir.copy(original, start);
        assert.equal(hash(original), row.development, 'Unexpected change outside the directory field');
        covered.add(row.size);
        return prefix + row.portable + '"';
    });
    assert.equal(covered.size, paths.length, 'Missing portable profile checks');
    return result;
}
module.exports = { portableProfile };
