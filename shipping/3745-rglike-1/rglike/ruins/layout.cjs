'use strict';

const assert = require('node:assert/strict');
const catalog = require('../../research/evidence/ruins-5x5-20261108/generator/catalog.json');
const grid = require('../../framework/core/grid.json');

const MAGIC = 'DLRGL001';
const BATH = 'Id_DungeonModule_Ruins_Bath';
const SOURCE_BYTES = 64 + 608 + 0x9000;
const LAYOUT_BYTES = 256;

function encodeRglLayout(nativeSource, opening) {
    assert.equal(opening?.roundMode, 'rglike', 'Roguelike opening required');
    assert(Buffer.isBuffer(nativeSource) && nativeSource.length === SOURCE_BYTES);
    assert.equal(nativeSource.toString('ascii', 0, 8), 'LDND3501');
    assert.equal(nativeSource.readUInt32LE(16), SOURCE_BYTES);
    assert.equal(nativeSource.readUInt32LE(20), 3053);
    const nonce = nativeSource.readBigUInt64LE(8);
    const generation = nativeSource.readBigUInt64LE(24);
    const match = nativeSource.subarray(48, 64);
    assert(nonce > 0n && generation > 0n && generation <= 0x7fffffffn && match.some(Boolean));
    assert.equal(opening.generation, Number(generation), 'Opening generation does not match native source');
    assert.equal(opening.matchKey, match.toString('hex'), 'Opening match does not match native source');
    assert(typeof opening.seed === 'string' && /^(0|[1-9][0-9]{0,19})$/.test(opening.seed));
    const seed = BigInt(opening.seed);
    assert(seed <= 0xffffffffffffffffn);

    const bath = catalog.modules.findIndex(module => module.moduleId === BATH);
    assert.equal(catalog.moduleType, 5);
    assert(bath >= 0 && bath < 32);
    assert.deepEqual(catalog.modules[bath].size, [1, 1]);
    assert.deepEqual([grid.width, grid.height], [5, 5]);
    assert.deepEqual(grid.origin, [-2 * grid.cellCm, -2 * grid.cellCm, 0]);

    const layout = Buffer.alloc(LAYOUT_BYTES);
    layout.write(MAGIC, 0, 8, 'ascii');
    layout.writeBigUInt64LE(nonce, 8);
    layout.writeBigUInt64LE(generation, 16);
    match.copy(layout, 24);
    layout.writeBigUInt64LE(seed, 40);
    layout.writeUInt32LE(1, 48);
    layout.set([bath, 2, 2], 56);
    return layout;
}

function verifyRglLayout(bytes, nativeSource, opening) {
    assert(Buffer.isBuffer(bytes) && bytes.equals(encodeRglLayout(nativeSource, opening)),
        'Published Roguelike opening does not match the bound Bath layout');
    return bytes;
}

module.exports = {encodeRglLayout, verifyRglLayout};
