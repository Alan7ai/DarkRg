'use strict';

// Standalone geometry regression. Use the native room whitelist and the
// candidate search without loading a game, character, account or running service.
const assert = require('node:assert/strict');
const {prepare} = require('../../framework/layout/index.cjs');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const native = require('../../research/evidence/ruins-5x5-20261108/generator/catalog.json');
const allowed = new Set(native.modules.map(m => m.moduleId));
const catalog = getCatalog('ruins');
const modules = catalog.modules.filter(m => allowed.has(m.moduleId));
assert.equal(modules.length, 26);
const run = prepare('ruins', {catalog: {...catalog, modules}});
const total = Number(process.argv[2] ?? '4096');
assert.ok(Number.isSafeInteger(total) && total > 0);
const stats = {total, attempts: {}, restrictedRooms: 0, closedEdges: 0, bridgeRotations: {}};
for (let i = 0; i < total; ++i) {
    const plan = run(String(i));
    stats.attempts[plan.attempt] = (stats.attempts[plan.attempt] ?? 0) + 1;
    stats.closedEdges += plan.seams.filter(s => !s.points.length).length;
    assert.equal(new Set(plan.modules.flatMap(m => m.cells.map(c => c.join(',')))).size, 25);
    for (const room of plan.modules) {
        const corner = room.nativeFlags.includes('bCornerOnly');
        if (!corner && !room.nativeFlags.includes('bEdgeOnly')) continue;
        stats.restrictedRooms++;
        const [x, y] = room.world.location;
        const radians = room.world.yaw * Math.PI / 180;
        const dx = Math.round(Math.cos(radians)), dy = Math.round(Math.sin(radians));
        assert.equal(x * dx + y * dy, 6400, i + ': ' + room.instanceId);
        if (corner) assert.equal(x * dy - y * dx, 6400, i + ': ' + room.instanceId);
        if (/_(BanditCamp|Grave)$/.test(room.moduleId)) {
            const counts = stats.bridgeRotations[room.moduleId] ??= [0, 0, 0, 0];
            counts[room.rotation]++;
        }
    }
}
console.log(JSON.stringify(stats, null, 2));
