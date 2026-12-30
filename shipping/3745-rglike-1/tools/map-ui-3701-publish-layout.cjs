'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {generateLayout} = require('./ruins-layout-generator/index.cjs');
const catalog = require('../research/evidence/ruins-5x5-20261108/generator/catalog.json');

const moduleIndex = new Map(catalog.modules.map((asset, index) => [asset.moduleId, index]));
const nativeMagic = 0x31303533444e444cn;
const layoutMagic = 0x3154554f59414c44n;
const capacity = 25;
const headerBytes = 56;
const size = headerBytes + capacity * 8;

function buildLayout(nativeInput, replay) {
    assert(Buffer.isBuffer(nativeInput) && nativeInput.length === 64 + 608 + 0x9000);
    assert.equal(nativeInput.readBigUInt64LE(0), nativeMagic);
    assert.equal(nativeInput.readUInt32LE(16), nativeInput.length);
    assert.equal(nativeInput.readUInt32LE(20), 3053);
    const nonce = nativeInput.readBigUInt64LE(8);
    const generation = nativeInput.readBigUInt64LE(24);
    const match = nativeInput.subarray(48, 64);
    assert(nonce > 0n && generation > 0n && generation <= 0x7fffffffn && match.some(byte => byte));
    let seed;
    let plan;
    if (replay !== undefined) {
        assert(replay && typeof replay.seed === 'string' && /^(0|[1-9][0-9]{0,19})$/.test(replay.seed) &&
            typeof replay.shapeSha256 === 'string' && /^[a-f0-9]{64}$/.test(replay.shapeSha256),
            'Layout replay requires a decimal seed and SHA256');
        seed = BigInt(replay.seed);
        assert(seed <= 0xffffffffffffffffn, 'Layout replay seed exceeds uint64');
        plan = generateLayout({grid: [5, 5], seed, catalog});
    } else {
        // Equipment revisions preserve the seed. New matches use the nonce and match ID.
        const matchSeed = crypto.createHash('sha256').update('DND Ruins Layout 3701 v1')
            .update(nativeInput.subarray(8, 16)).update(match).digest();
        for (let attempt = 0; attempt < 3; ++attempt) {
            seed = attempt === 0 ? matchSeed.readBigUInt64LE(0) :
                crypto.createHash('sha256').update(matchSeed).update(Buffer.from([attempt])).digest().readBigUInt64LE(0);
            try {
                plan = generateLayout({grid: [5, 5], seed, catalog});
                break;
            } catch (error) {
                if (attempt === 2 || !(error instanceof RangeError) ||
                    error.message !== 'Layout search node budget exhausted') throw error;
            }
        }
    }
    assert([24, 25].includes(plan.blocks.length));
    const out = Buffer.alloc(size);
    out.writeBigUInt64LE(layoutMagic, 0);
    out.writeBigUInt64LE(nonce, 8);
    out.writeBigUInt64LE(generation, 16);
    match.copy(out, 24);
    out.writeBigUInt64LE(seed, 40);
    out.writeUInt32LE(plan.blocks.length, 48);
    plan.blocks.forEach((block, i) => {
        const index = moduleIndex.get(block.moduleId);
        const asset = catalog.modules[index];
        const [x, y] = block.anchor;
        const layer = ['A', 'D'].indexOf(block.portalLayer);
        assert(index >= 0 && index < 256 && Number.isInteger(x) && x >= 0 && x < 5 &&
            Number.isInteger(y) && y >= 0 && y < 5 && Number.isInteger(block.rotation) &&
            block.rotation >= 0 && block.rotation < 4 && layer >= 0 &&
            asset.portalActorNumbersByLayer[block.portalLayer].includes(block.portalActorNumber) &&
            block.portalActorNumber > 0 && block.portalActorNumber <= 65535);
        const at = headerBytes + i * 8;
        out[at] = index;
        out[at + 1] = x;
        out[at + 2] = y;
        out[at + 3] = block.rotation;
        out[at + 4] = layer;
        out.writeUInt16LE(block.portalActorNumber, at + 6);
    });
    if (replay !== undefined) {
        const shapeSha256 = crypto.createHash('sha256').update(out.subarray(40)).digest('hex');
        assert.equal(shapeSha256, replay.shapeSha256, 'Layout replay differs from recorded shape');
    }
    return {out, plan, generation};
}

function publishLayout(directory, nativeInput, replay) {
    const runs = path.resolve(__dirname, '../runtime/runs');
    const current = path.resolve(directory);
    assert.equal(path.dirname(current), runs, 'Layout publication must be a bound run directory');
    assert.equal(fs.realpathSync.native(current).toLowerCase(), current.toLowerCase(),
        'Layout publication through a reparse path is refused');
    const {out, generation} = buildLayout(nativeInput, replay);
    const destination = path.join(current, `layout-source-${generation}.bin`);
    try {
        fs.writeFileSync(destination, out, {flag: 'wx'});
    } catch (error) {
        if (error.code !== 'EEXIST' || !fs.readFileSync(destination).equals(out)) throw error;
    }
}

module.exports = {buildLayout, publishLayout};


