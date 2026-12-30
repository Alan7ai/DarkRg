'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');

const CLASS = '/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord.BP_CryptTransitRecord_C';
const SLOT = 'DNDRoundPlan3744.sav';
const PROFILE = path.join(root, 'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
const RESEARCH = path.join(root, 'research/lower-floor-3744');
const INT_MAX = 0x7fffffff;
const MAGIC = Buffer.from('GVAS');
const wideDecoder = new TextDecoder('utf-16le', {fatal: true, ignoreBOM: true});

function invalid(detail) {
    return new Error('Invalid Crypt transit GVAS: ' + detail);
}

class Reader {
    constructor(buffer) {
        this.buffer = buffer;
        this.offset = 0;
    }

    take(size) {
        if (size < 0 || size > this.remaining) throw invalid('truncated field');
        const start = this.offset;
        this.offset += size;
        return this.buffer.subarray(start, this.offset);
    }

    get remaining() {
        return this.buffer.length - this.offset;
    }

    int() {
        return this.take(4).readInt32LE();
    }

    byte() {
        return this.take(1)[0];
    }

    string() {
        const length = this.int();
        if (length === 0) return '';
        const width = length < 0 ? 2 : 1;
        const bytes = this.take(Math.abs(length) * width);
        if (bytes.subarray(-width).some(byte => byte !== 0)) throw invalid('unterminated FString');
        const text = bytes.subarray(0, -width);
        if (width === 1) {
            if (text.some(byte => byte > 127)) throw invalid('non-ASCII narrow FString');
            return text.toString('ascii');
        }
        try {
            return wideDecoder.decode(text);
        } catch {
            throw invalid('malformed UTF-16 FString');
        }
    }
}

function parseSlot(buffer) {
    if (!Buffer.isBuffer(buffer)) throw new TypeError('Expected a GVAS Buffer');
    const reader = new Reader(buffer);
    if (!reader.take(4).equals(MAGIC) || reader.int() !== 3) throw invalid('unsupported save version');
    reader.take(8); // Package file versions.
    const engine = reader.take(10);
    if (engine.readUInt16LE() !== 5 || engine.readUInt16LE(2) !== 8) throw invalid('expected Unreal Engine 5.8');
    reader.string(); // Engine branch.
    if (reader.int() !== 3) throw invalid('unsupported custom version format');
    const versions = reader.int();
    if (versions < 0) throw invalid('negative custom version count');
    reader.take(20 * versions);

    if (reader.string() !== CLASS || reader.byte() !== 0) throw invalid('unexpected SaveGame class or flags');
    if (reader.string().toLowerCase() !== 'events' || reader.string() !== 'ArrayProperty' ||
        reader.int() !== 1 || reader.string() !== 'StrProperty' || reader.int() !== 0) {
        throw invalid('expected Events array of strings');
    }

    const sizeOffset = reader.offset;
    const size = reader.int();
    if (size < 4) throw invalid('invalid Events payload size');
    const flags = reader.byte();
    if (flags & ~0x0b) throw invalid('unsupported Events tag flags');
    if ((flags & 1) && reader.int() !== 0) throw invalid('unexpected Events property index');
    if (flags & 2) reader.take(16); // Optional property GUID.

    const payloadOffset = reader.offset;
    const payload = reader.take(size);
    const trailerOffset = reader.offset;
    if (reader.string() !== 'None' || reader.int() !== 0 || reader.remaining !== 0) {
        throw invalid('unexpected SaveGame trailer');
    }
    return {sizeOffset, payloadOffset, payload, trailerOffset};
}

function decodeSlot(buffer) {
    const payload = new Reader(parseSlot(buffer).payload);
    const count = payload.int();
    if (count < 0 || count > Math.floor(payload.remaining / 4)) throw invalid('invalid Events array count');
    const events = [];
    for (let index = 0; index < count; index++) events.push(payload.string());
    if (payload.remaining) throw invalid('trailing bytes in Events array');
    return events;
}

function encodeString(value) {
    if (typeof value !== 'string' || !value.isWellFormed() || value.includes('\0')) {
        throw new TypeError('Events must be well-formed strings without embedded NULs');
    }
    if (!value.length) return Buffer.alloc(4);
    const wide = /[^\u0001-\u007f]/u.test(value);
    const length = value.length + 1;
    if (length > INT_MAX) throw new RangeError('Events string is too long');
    const out = Buffer.alloc(4 + length * (wide ? 2 : 1));
    out.writeInt32LE(wide ? -length : length);
    out.write(value, 4, wide ? 'utf16le' : 'ascii');
    return out;
}

let template;
function getTemplate() {
    if (template) return template;
    const source = fs.readFileSync(path.join(__dirname, 'empty-plan.gvas'));
    const hash = crypto.createHash('sha256').update(source).digest('hex');
    if (hash !== 'bf9fe1dbd99eaab7adfef2c406cc04a234032650a22af306989a2384c4af3b8e')
        throw invalid('schema template digest differs from its baseline');
    const {sizeOffset, payloadOffset, trailerOffset} = parseSlot(source);
    template = {
        sizeOffset,
        header: Buffer.from(source.subarray(0, payloadOffset)),
        trailer: Buffer.from(source.subarray(trailerOffset))
    };
    return template;
}

function encodeSlot(events) {
    if (!Array.isArray(events) || events.length > INT_MAX) throw new TypeError('Expected an array of Events strings');
    const {sizeOffset, header, trailer} = getTemplate();
    const strings = Array.from(events, encodeString);
    const length = strings.reduce((size, bytes) => size + bytes.length, 4);
    if (length > INT_MAX) throw new RangeError('Events payload is too large');
    const prefix = Buffer.from(header);
    prefix.writeInt32LE(length, sizeOffset);
    const count = Buffer.alloc(4);
    count.writeInt32LE(strings.length);
    return Buffer.concat([prefix, count, ...strings, trailer]);
}

function samePath(first, second) {
    return process.platform === 'win32' ? first.toLowerCase() === second.toLowerCase() : first === second;
}

function strictlyInside(directory, parent) {
    const relative = path.relative(parent, directory);
    return relative !== '' && relative !== '..' && !relative.startsWith('..' + path.sep) && !path.isAbsolute(relative);
}

function verifyDirectory(directory) {
    const temporaryRoot = fs.realpathSync.native(os.tmpdir());
    if (!samePath(directory, PROFILE) && !samePath(directory, RESEARCH) &&
        !strictlyInside(directory, RESEARCH) && !strictlyInside(directory, temporaryRoot)) {
        throw new Error('Round-plan slot directory is outside the permitted 3744 locations');
    }
    const entry = fs.lstatSync(directory);
    if (!entry.isDirectory() || entry.isSymbolicLink() || !samePath(fs.realpathSync.native(directory), directory)) {
        throw new Error('Round-plan slot requires an ordinary directory without a reparse path');
    }
}

function verifyDestination(file) {
    let entry;
    try {
        entry = fs.lstatSync(file);
    } catch (error) {
        if (error.code === 'ENOENT') return;
        throw error;
    }
    if (!entry.isFile() || entry.isSymbolicLink() || !samePath(fs.realpathSync.native(file), file)) {
        throw new Error('Round-plan slot requires a regular file without a reparse path');
    }
}

function slotPath(profileSaveGamesDir, target) {
    if(![SLOT,'DNDInfernoPlan3745.sav','DNDExitMap3745.sav','DNDRglPlan3745.sav','DNDRglGear3745.sav',
        'DNDRglExitAck3745.sav'].includes(target))throw new Error('Unrecognized floor slot');
    const directory = path.resolve(profileSaveGamesDir);
    verifyDirectory(directory);
    const destination = path.join(directory, target);
    verifyDestination(destination);
    return destination;
}

function replaceSlot(destination, data) {
    const directory = path.dirname(destination);
    const temporary = path.join(directory, '.round-plan-' + crypto.randomUUID() + '.tmp');
    const fd = fs.openSync(temporary, 'wx');
    try {
        try {
            fs.writeFileSync(fd, data);
        } finally {
            fs.closeSync(fd);
        }
        verifyDirectory(directory);
        verifyDestination(destination);
        fs.renameSync(temporary, destination);
    } catch (error) {
        fs.unlinkSync(temporary);
        throw error;
    }
    return destination;
}

function publishSlot(profileSaveGamesDir, events, target = SLOT) {
    return replaceSlot(slotPath(profileSaveGamesDir, target), encodeSlot(events));
}

function stageSlot(directory, events, target) {
    const file = slotPath(directory, target);
    const previous = fs.existsSync(file) ? fs.readFileSync(file) : null;
    // The map can be rebuilt from the current plan even after a truncated
    // write. Preserve the original bytes for rollback in all cases.
    if (previous && target !== 'DNDExitMap3745.sav') decodeSlot(previous);
    const bytes = encodeSlot(events);
    replaceSlot(file, bytes);
    return function rollback() {
        slotPath(directory, target);
        if (!fs.existsSync(file) || !fs.readFileSync(file).equals(bytes)) return;
        if (previous) replaceSlot(file, previous);
        else fs.unlinkSync(file);
    };
}

module.exports = {encodeSlot, decodeSlot, publishSlot, stageSlot};
