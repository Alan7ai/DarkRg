'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {root, archive, run} = require('../evidence/baselines.cjs');
const {encodeSlot, decodeSlot, publishSlot} = require('./slot.cjs');
const {historicalFile} = require('../../qa/historical-fixtures.cjs');

const fixture = historicalFile(path.join(archive, run, 'crypt-transit-3743.sav'));
const historicalReader = historicalFile('research/lower-floor-3728/verify_round.py');
const portablePython = process.env.DND_LAYOUT_PYTHON || 'python';
const python = process.env.DND_LAYOUT_PYTHON || (fs.existsSync(portablePython) ? portablePython : 'python');

function legacyRead(buffer) {
    const code = 'import json,runpy,sys; sys.dont_write_bytecode=True; reader=runpy.run_path(sys.argv[1])["read_events"]; print(json.dumps(reader(sys.stdin.buffer.read())))';
    return JSON.parse(execFileSync(python, ['-c', code, historicalReader], {input: buffer, maxBuffer: 1024 * 1024}));
}

test('the historical reader and new codec agree on the original archived GVAS', () => {
    const saved = fs.readFileSync(fixture);
    const expected = legacyRead(saved);
    assert.equal(expected.length, 1409);
    assert.deepEqual(decodeSlot(saved), expected);
    assert.deepEqual(legacyRead(encodeSlot(expected)), expected);
});

test('new GVAS contains only the supplied events and supports narrow and wide FStrings', () => {
    const events = ['DND3744', 'Crypt|0|0', '', '地牢😀', '\uFEFFprefix', 'line one\nline two', 'é'];
    const saved = encodeSlot(events);
    assert.deepEqual(decodeSlot(saved), events);
    assert.deepEqual(legacyRead(saved), events);
    const blank = encodeSlot([]);
    assert.deepEqual(decodeSlot(blank), []);
    assert.deepEqual(legacyRead(blank), []);
    assert.ok(blank.length < 2200);
    assert.throws(() => encodeSlot([null]), /well-formed strings/);
    assert.throws(() => encodeSlot(['event\u0000tail']), /embedded NULs/);
    assert.throws(() => encodeSlot(['\uD800']), /well-formed strings/);
});

test('decoding checks the class, property tag, payload boundaries and trailer', () => {
    const good = encodeSlot(['value']);
    const bytes = (pattern, replacement) => {
        const bad = Buffer.from(good);
        bad.write(replacement, good.indexOf(pattern), 'ascii');
        return bad;
    };
    assert.throws(() => decodeSlot(bytes('BP_CryptTransitRecord', 'X')), /unexpected SaveGame class/);
    assert.throws(() => decodeSlot(bytes('StrProperty', 'Int')), /array of strings/);
    assert.throws(() => decodeSlot(bytes('None', 'Done')), /unexpected SaveGame trailer/);
    assert.throws(() => decodeSlot(good.subarray(0, -3)), /truncated field/);
    assert.throws(() => decodeSlot(Buffer.concat([good, Buffer.alloc(1)])), /unexpected SaveGame trailer/);
    const wrongCount = Buffer.from(good);
    const payloadOffset = good.indexOf('value') - 8;
    wrongCount.writeInt32LE(-1, payloadOffset);
    assert.throws(() => decodeSlot(wrongCount), /invalid Events array count/);
});

test('publication atomically replaces only the named slot and refuses reparse paths', t => {
    const temporaryRoot = fs.realpathSync.native(os.tmpdir());
    const working = fs.mkdtempSync(path.join(temporaryRoot, 'dnd-slot-test-'));
    t.after(() => {
        assert.equal(path.dirname(fs.realpathSync.native(working)), temporaryRoot);
        fs.rmSync(working, {recursive: true});
    });
    const directory = path.join(working, 'SaveGames');
    fs.mkdirSync(directory);
    const original = path.join(directory, 'DNDCryptTransit3743.sav');
    fs.writeFileSync(original, 'untouched');
    const destination = publishSlot(directory, ['initial']);
    assert.equal(destination, path.join(directory, 'DNDRoundPlan3744.sav'));
    const rename = fs.renameSync;
    let observed = false;
    t.mock.method(fs, 'renameSync', (from, to) => {
        if (to === destination) {
            assert.deepEqual(decodeSlot(fs.readFileSync(to)), ['initial']);
            assert.deepEqual(decodeSlot(fs.readFileSync(from)), ['new']);
            observed = true;
        }
        return rename(from, to);
    });
    assert.equal(publishSlot(directory, ['new']), destination);
    assert.ok(observed);
    assert.deepEqual(decodeSlot(fs.readFileSync(destination)), ['new']);
    assert.equal(fs.readFileSync(original, 'utf8'), 'untouched');
    assert.deepEqual(fs.readdirSync(directory).sort(), ['DNDCryptTransit3743.sav', 'DNDRoundPlan3744.sav']);
    assert.throws(() => publishSlot(path.join(root, 'runtime/lower-floor-3743/client-profile/Saved/SaveGames'), []),
        /outside the permitted/);
    const alias = path.join(working, 'Alias');
    fs.symlinkSync(directory, alias, 'junction');
    assert.throws(() => publishSlot(alias, []), /reparse path/);
    fs.unlinkSync(destination);
    fs.symlinkSync(working, destination, 'junction');
    assert.throws(() => publishSlot(directory, []), /reparse path/);
});
