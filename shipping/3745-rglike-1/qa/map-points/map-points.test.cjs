'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {buildLayout, NATIVE_LAYOUT_3745} = require('../../framework/layout/publish.cjs');
const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');
const {publishPlan, eventsFor, exitMapEvents} = require('../../framework/core/bridge.cjs');
const {createPlan} = require('../../framework/core/session.cjs');
const {select} = require('../../framework/server/Archive-Round3745.cjs');
const {review, replay} = require('./review-map-points.cjs');
const vault = require('../vault-catalog/metadata.json');
const main = 'DNDRoundPlan3744.sav', lower = 'DNDInfernoPlan3745.sav', map = 'DNDExitMap3745.sav';

function fixture(n) {
    const input = Buffer.alloc(64 + 608 + 0x9000);
    input.writeBigUInt64LE(0x31303533444e444cn, 0);
    input.writeBigUInt64LE(123n, 8);
    input.writeUInt32LE(input.length, 16);
    input.writeUInt32LE(3053, 20);
    input.writeBigUInt64LE(BigInt(n), 24);
    input.fill(n, 48, 64);
    return buildLayout(input, undefined, NATIVE_LAYOUT_3745);
}

test('each selected marker is projected once on both surfaces, including multi-cell rooms', () => {
    let multi = 0;
    const yaws = new Set();
    for (let n = 1; n <= 36; n++) {
        const built = fixture(n);
        const plan = createPlan({published: built.plan});
        const key = built.plan.matchKey;
        const rows = exitMapEvents(plan, key, n);
        const identity = [key, String(n), plan.sha256];
        assert.deepEqual(rows.slice(0, 4), ['DNDEXITS3745.1', ...identity]);
        for (const window of ['crypt', 'inferno'])
            assert.deepEqual(eventsFor(plan, key, n, window).slice(1, 4), identity);
        const summary = review(plan, key, n, decodeSlot(encodeSlot(rows)));
        for (const [name, floor] of Object.entries(plan.floors)) {
            const {counts, gaps} = summary.floors[name];
            assert.deepEqual(gaps, []);
            const special = floor.modules.filter(m => m.moduleId === vault.module).length;
            assert.equal(counts.blue, floor.diagnostics.generalPortalCounts.blue + special);
            assert.equal(counts.red, floor.diagnostics.generalPortalCounts.red);
            for (const kind of ['down', 'escape'])
                assert.equal(counts[kind], floor.exits.filter(p => p.kind === kind).length);
            for (const room of floor.modules) {
                if (room.cells.length > 1 && room.portal) multi++;
                yaws.add(room.world.yaw);
            }
        }
        assert.equal(summary.floors.inferno.counts.red, 0);
    }
    assert(multi > 0);
    assert.deepEqual(yaws, new Set([0, 90, 180, 270]));
});

test('the original vault escape is blue at the rotated D-layer actor, independent of general portals', () => {
    assert.equal(vault.escape.actor, 28);
    assert.equal(vault.escape.props, 'Id_Props_EndlessPortalEscape');
    assert.deepEqual(vault.escape.modulePosition, [10, 0, -525]);
    const angles = new Set();
    for (let i = 1; i <= 36 && angles.size < 4; i++) {
        const built = fixture(i);
        const plan = createPlan({published: built.plan});
        const room = plan.floors.inferno.modules.find(m => m.moduleId === vault.module);
        assert.equal(room.portal, null);
        assert.equal(room.layerSha256.D, vault.source.sha256);
        assert.equal(room.layers.D, vault.source.root + vault.source.placement);
        const {location: [x, y], yaw} = room.world;
        const [dx, dy] = {0:[10,0], 90:[0,10], 180:[-10,0], 270:[0,-10]}[yaw];
        const events = exitMapEvents(plan, built.plan.matchKey, i);
        assert.equal(events.filter(row => row === ['inferno', 'blue', x + dx, y + dy].join('|')).length, 1);
        angles.add(yaw);
    }
    assert.equal(angles.size, 4);
});

test('all three slots publish before commit and roll back together on failure', t => {
    const root = fs.realpathSync.native(os.tmpdir());
    const dir = fs.mkdtempSync(path.join(root, 'dnd-exit-map-'));
    t.after(() => {
        assert.equal(path.dirname(fs.realpathSync.native(dir)), root);
        fs.rmSync(dir, {recursive: true});
    });
    const failure = () => { throw Error('test commit rejected'); };
    const first = fixture(1), second = fixture(2);
    assert.throws(() => publishPlan(first, dir, failure, dir), /test commit rejected/);
    assert.deepEqual(fs.readdirSync(dir).filter(name => name.endsWith('.sav')), []);
    publishPlan(first, dir, () => assert.equal(replay(dir).match, first.plan.matchKey), dir);
    const snapshot = () => [main, lower, map].map(name => fs.readFileSync(path.join(dir, name)));
    const before = snapshot();
    assert.throws(() => publishPlan(second, dir, () => {
        assert.equal(replay(dir).match, second.plan.matchKey);
        failure();
    }, dir), /test commit rejected/);
    assert.deepEqual(snapshot(), before);
    assert.equal(replay(dir).match, first.plan.matchKey);
    const truncated = Buffer.from('GVAS');
    fs.writeFileSync(path.join(dir, map), truncated);
    assert.throws(() => publishPlan(second, dir, failure, dir), /test commit rejected/);
    assert.deepEqual(snapshot(), [before[0], before[1], truncated]);
    publishPlan(second, dir, () => {}, dir);
    assert.equal(replay(dir).match, second.plan.matchKey);
    assert.throws(() => publishPlan(first, dir, () => {
        fs.writeFileSync(path.join(dir, map), encodeSlot(['other round']));
        failure();
    }, dir), /test commit rejected/);
    assert.deepEqual(decodeSlot(snapshot()[2]), ['other round']);
});

test('a missing or foreign map never contaminates the archived round', () => {
    const built = fixture(1);
    const plan = createPlan({published: built.plan});
    const key = built.plan.matchKey;
    const context = {key, generation: 1, digest: plan.sha256, start: 1, end: 3};
    const records = new Map([[main, eventsFor(plan, key, 1)], [lower, eventsFor(plan, key, 1, 'inferno')]]);
    const files = () => select(context, name => records.has(name) &&
        {mtime: 2, bytes: encodeSlot(records.get(name))}).map(([name]) => name);
    assert.deepEqual(files(), [main, lower]);
    const good = exitMapEvents(plan, key, 1);
    records.set(map, good);
    assert.deepEqual(files(), [main, lower, map]);
    for (const index of [0, 1, 2, 3]) {
        const bad = good.slice();
        bad[index] += '0';
        records.set(map, bad);
        assert.deepEqual(files(), [main, lower]);
    }
    assert.throws(() => exitMapEvents({...plan, seed: 'changed'}, key, 1), /payload has changed/);
});
