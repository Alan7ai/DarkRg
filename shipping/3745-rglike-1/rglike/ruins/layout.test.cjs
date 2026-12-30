'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const {encodeRglLayout, verifyRglLayout} = require('./layout.cjs');
const catalog = require('../../research/evidence/ruins-5x5-20261108/generator/catalog.json');

const opening = {
    roundMode: 'rglike',
    matchKey: '0123456789abcdeffedcba9876543210',
    generation: 7,
    seed: '18446744073709551615',
};

function source() {
    const input = Buffer.alloc(64 + 608 + 0x9000);
    input.write('LDND3501');
    input.writeBigUInt64LE(917n, 8);
    input.writeUInt32LE(input.length, 16);
    input.writeUInt32LE(3053, 20);
    input.writeBigUInt64LE(BigInt(opening.generation), 24);
    input.write(opening.matchKey, 48, 16, 'hex');
    return input;
}

test('binds one center Bath to the source with no ordinary portal', () => {
    const input = source();
    const bath = catalog.modules.findIndex(module => module.moduleId === 'Id_DungeonModule_Ruins_Bath');
    const layout = encodeRglLayout(input, opening);
    assert.equal(layout.length, 256);
    assert.equal(layout.toString('ascii', 0, 8), 'DLRGL001');
    assert.equal(layout.readBigUInt64LE(8), 917n);
    assert.equal(layout.readBigUInt64LE(16), 7n);
    assert.equal(layout.toString('hex', 24, 40), opening.matchKey);
    assert.equal(layout.readBigUInt64LE(40), BigInt(opening.seed));
    assert.equal(layout.readUInt32LE(48), 1);
    assert.deepEqual([...layout.subarray(56, 64)], [bath, 2, 2, 0, 0, 0, 0, 0]);
    assert(layout.subarray(64).every(byte => byte === 0));
    assert.equal(verifyRglLayout(layout, input, opening), layout);
});

test('rejects ordinary requests, stale identity and unrecognized source format', () => {
    const input = source();
    assert.throws(() => encodeRglLayout(input, {...opening, roundMode: undefined}));
    assert.throws(() => encodeRglLayout(input, {...opening, generation: opening.generation + 1}));
    assert.throws(() => encodeRglLayout(input, {...opening, matchKey: 'ab'.repeat(16)}));
    assert.throws(() => encodeRglLayout(input, {...opening, seed: '18446744073709551616'}));
    input.writeUInt32LE(3745, 20);
    assert.throws(() => encodeRglLayout(input, opening));
});

test('rejects ordinary magic, a second room, a portal and trailing rows', () => {
    const input = source();
    const valid = encodeRglLayout(input, opening);
    for (const offset of [0, 8, 16, 24, 40, 48, 52, 56, 57, 61, 63, 64, 255]) {
        const altered = Buffer.from(valid);
        altered[offset] ^= 1;
        assert.throws(() => verifyRglLayout(altered, input, opening), `offset ${offset}`);
    }
});
