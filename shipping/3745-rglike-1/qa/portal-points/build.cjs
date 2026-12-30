'use strict';

// Regenerate raw.json from the project root:
// pwsh -NoProfile -File framework/layout/collect-crypt.ps1 -OutputPath candidates/3745/qa/portal-points/raw.json
// pwsh -NoProfile -File candidates/3745/qa/stair-points/collect-portals.ps1
// node candidates/3745/qa/stair-points/verify-portals.cjs
// node candidates/3745/qa/portal-points/build.cjs --write
// Without --write, verify the checked-in table against the captured transforms.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const raw = require('./raw.json');
const target = require.resolve('../../framework/layout/portal-points.cjs');

function decode(actor) {
    assert.equal(actor.components.length, 1);
    const [{name, body}] = actor.components;
    const bytes = Buffer.from(body, 'hex');
    let offset;
    if (name === 'Root' && /^05(?:029A|0499)04070301/.test(body)) offset = 7;
    if (name === 'SceneComponent' && /^6802180[35]2B03FFFF6045/.test(body)) offset = 10;
    assert.ok(offset && bytes.length >= offset + 24, 'Unexpected root transform ' + body);
    const position = [0, 8, 16].map(n => Math.round(bytes.readDoubleLE(offset + n) * 1000) / 1000 + 0);
    assert.ok(position.every(Number.isFinite));
    return position;
}

const records = {};
let count = 0, missing = 0, changed = 0;
for (const m of getCatalog('crypt').modules) {
    for (const p of m.portalPoints) {
        const capture = raw[m.moduleId][p.layer];
        assert.equal(capture.sha256, m.layerSha256[p.layer].toUpperCase());
        assert.equal(capture.path, m.layers[p.layer]);
        const actor = capture.actors.find(a => a.index === p.exportIndex);
        assert.equal(actor.name, p.actorClass);
        assert.equal(actor.number, p.actorNumber);
        assert.equal(actor.kind, p.kind);
        const xyz = decode(actor);
        assert.ok(m.footprint.some(cell => cell.every((v, i) => Math.abs(3200 * v - xyz[i]) <= 1600)));
        const layers = records[m.moduleId] ??= {};
        const level = layers[p.layer] ??= {sha256: capture.sha256, rows: []};
        level.rows.push([actor.index, actor.number, ...xyz]);
        ++count;
        if (!p.location) ++missing;
        else if (xyz.some((v, i) => p.location[i] !== v)) ++changed;
    }
}
assert.deepEqual([count, missing, changed], [957, 16, 941]);
const extra = require('../stair-points/extra.json');
for (const floor of ['ruins', 'inferno']) {
    let verified = 0, corrected = 0;
    for (const m of getCatalog(floor).modules) {
        if (!m.portalPoints.length) continue;
        assert.ok(!records[m.moduleId]);
        const layers = records[m.moduleId] = extra[m.moduleId];
        for (const p of m.portalPoints) {
            const level = layers[p.layer];
            assert.equal(level.sha256, m.layerSha256[p.layer]);
            const match = level.rows.filter(([a,n]) => a === p.exportIndex && n === p.actorNumber);
            assert.equal(match.length, 1);
            const xyz = match[0].slice(2);
            assert.equal(xyz.length, 3);
            assert.ok(xyz.every(Number.isFinite));
            if (xyz.some((v, i) => v !== p.location[i])) ++corrected;
            ++verified;
        }
    }
    assert.deepEqual([verified, corrected], floor === 'ruins' ? [482, 482] : [399, 0]);
    console.log({floor, verified, corrected});
}
const source = fs.readFileSync(target, 'utf8');
const lines = Object.entries(records).map(([id, layers]) => '    ' + JSON.stringify(id) + ': ' + JSON.stringify(layers));
const updated = source.replace(/const placements = \{[\s\S]*?\n\};/, 'const placements = {\n' + lines.join(',\n') + '\n};');
if (process.argv.includes('--write')) fs.writeFileSync(target, updated);
else assert.equal(source, updated, 'Portal ownership table is stale');
console.log({crypt: count, missing, changed, modules: lines.length});
