'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const {resolvePortalPoint} = require('../../framework/layout/portal-points.cjs');
const extra = require('../stair-points/extra.json');
const raw = require('./raw.json');

function local(floor, m, p) {
    if (floor !== 'crypt') return extra[m.moduleId][p.layer].rows.find(row => row[0] === p.exportIndex).slice(2);
    const actor = raw[m.moduleId][p.layer].actors.find(a => a.index === p.exportIndex);
    const [root] = actor.components;
    const bytes = Buffer.from(root.body, 'hex');
    return [0, 1, 2].map(i => Math.round(bytes.readDoubleLE((root.name === 'Root' ? 7 : 10) + i * 8) * 1000) / 1000 + 0);
}

function project([x, y, z], i) {
    return [3200 + [x, -y, -x, y][i], -6400 + [y, x, -y, -x][i], 500 + z];
}

test('all selected portal candidates stay inside the authored footprint at all four rotations', () => {
    let checked = 0;
    for (const floor of ['ruins', 'crypt', 'inferno']) {
        for (const m of getCatalog(floor).modules) {
            for (const p of m.portalPoints) {
                const xyz = local(floor, m, p);
                for (let i = 0; i < 4; i++) {
                    const world = {location: [3200, -6400, 500], yaw: 90 * i};
                    const room = {...m, instanceId: 'room', world};
                    const portal = {...p, instanceId: room.instanceId, sourcePackage: m.layers[p.layer],
                        localLocation: p.location, location: p.location && project(p.location, i)};
                    const point = resolvePortalPoint(room, portal);
                    const [x, y, z] = project(xyz, i);
                    assert.deepEqual(point, {x, y, z});
                    assert.ok(m.footprint.some(([u, v]) => {
                        const [cx, cy] = project([3200 * u, 3200 * v, 0], (i + Number(floor === 'ruins')) % 4);
                        return Math.abs(x - cx) <= 1600 && Math.abs(y - cy) <= 1600;
                    }), m.moduleId + '/' + p.exportIndex);
                    checked++;
                }
            }
        }
    }
    assert.equal(checked, 1838 * 4);
});

test('Cemetery_01 resolves the missing actor, and rejects a foreign portal, package or rotation', () => {
    const m = getCatalog('crypt').modules.find(room => room.moduleId === 'Id_DungeonModule_Cemetery_01');
    const room = {...m, instanceId: 'room', world: {location: [0, 0, 0], yaw: 0}};
    const portal = {...m.portalPoints.find(p => p.exportIndex === 82), instanceId: 'room', sourcePackage: m.layers.A};
    assert.equal(portal.location, null);
    assert.deepEqual(resolvePortalPoint(room, portal), {x: 1080, y: 880, z: 0});
    for (const patch of [{instanceId: 'other'}, {sourcePackage: 'wrong'}, {actorNumber: 0}, {exportIndex: -1}]) {
        assert.equal(resolvePortalPoint(room, {...portal, ...patch}), null);
    }
    assert.equal(resolvePortalPoint({...room, layerSha256: {A: 'wrong'}}, portal), null);
    assert.equal(resolvePortalPoint({...room, world: {...room.world, yaw: 45}}, portal), null);
});
