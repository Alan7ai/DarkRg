'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const project = path.resolve(__dirname, '../..');
const relativeFile = 'src/app/tutorial-live-input.cjs';
const candidate = path.join(project, 'runtime/lower-floor-3744/backend');
const baseline = path.join(project, 'runtime/lower-floor-3743/backend', relativeFile);
const previous3744SHA256 = '0d9f4a2b1ccbc806cbe138386b397464259e439c43324d719d4e396a08e1c856';

function samePath(a, b) {
    return process.platform === 'win32' ? a.toLowerCase() === b.toLowerCase() : a === b;
}

function applyToBackend(destination) {
    assert(samePath(path.resolve(destination), candidate), 'Expected this project’s 3744 backend directory');
    const file = path.join(candidate, relativeFile);
    assert(samePath(fs.realpathSync.native(file), file) && fs.lstatSync(file).isFile(),
        'Candidate live-input entry must be a regular file without a reparse path');
    const existing = fs.readFileSync(file);
    const replacement = fs.readFileSync(path.join(__dirname, 'tutorial-live-input-3744.cjs'));
    if (existing.equals(replacement)) return file;
    const currentHash = crypto.createHash('sha256').update(existing).digest('hex');
    assert(existing.equals(fs.readFileSync(baseline)) || currentHash === previous3744SHA256,
        'Unexpected baseline at the 3744 live-input entry');

    const temporary = path.join(path.dirname(file), '.live-input-' + crypto.randomUUID() + '.tmp');
    const descriptor = fs.openSync(temporary, 'wx');
    try {
        try {
            fs.writeFileSync(descriptor, replacement);
        } finally {
            fs.closeSync(descriptor);
        }
        fs.renameSync(temporary, file);
    } catch (error) {
        fs.unlinkSync(temporary);
        throw error;
    }
    return file;
}

if (require.main === module) {
    assert(process.argv.length === 3, 'Usage: node framework/layout/install-backend.cjs <3744-backend-directory>');
    console.log(applyToBackend(process.argv[2]));
}

module.exports = {applyToBackend};
