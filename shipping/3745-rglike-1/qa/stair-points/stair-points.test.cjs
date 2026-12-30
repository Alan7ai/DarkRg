'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const {resolveStairPoint} = require('../../framework/layout/stair-points.cjs');
const {resolvePortalPoint} = require('../../framework/layout/portal-points.cjs');
const evidence = require('./placements.json');
const observations = require('./observations.json');
const portals = require('./extra.json');

const rotations = [[1,0], [0,1], [-1,0], [0,-1]];

function place(m, e, world) {
    const instanceId = 'fixture:' + m.moduleId;
    return [{...m, world, instanceId}, {...e, instanceId, sourcePackage: m.layers[e.layer]}];
}

for (const [floor, count] of [['ruins',12], ['crypt',17]]) {
    test(floor + ' fixed stairs use the owning RootScene in all four rotations', () => {
        let checked = 0;
        for (const m of getCatalog(floor).modules) for (const e of m.exits) {
            const matches = evidence.filter(r => r.path === m.layers[e.layer] && r.index === e.exportIndex);
            assert.equal(matches.length, 1);
            const [{hash, kind, root}] = matches;
            assert.equal(hash, m.layerSha256[e.layer]);
            assert.equal(kind, e.kind);
            assert.equal(root.owner, e.exportIndex);
            assert.equal(root.name, 'RootScene');
            assert.match(root.body, /^05(?:029A|0499)04070301/);
            const bytes = Buffer.from(root.body,'hex');
            const [x,y,z] = [7,15,23].map(offset => Math.round(bytes.readDoubleLE(offset)*1000)/1000);
            const inside = m.footprint.some(([u,v]) => {
                const [dx, dy] = floor === 'ruins' ? [-v,u] : [u,v];
                return Math.abs(x-3200*dx) <= 1600 && Math.abs(y-3200*dy) <= 1600;
            });
            assert.ok(inside, m.moduleId);
            for (const [i,[cos,sin]] of rotations.entries()) {
                const [room,exit] = place(m,e,{yaw:90*i,location:[-3200,6400,23]});
                const expected = {x:-3200 + (cos*x-sin*y), y:6400 + (sin*x+cos*y), z:23+z};
                assert.deepEqual(resolveStairPoint(room,exit),expected);
                assert.equal(resolveStairPoint(room,{...exit,exportIndex:exit.exportIndex+1}),null);
                assert.equal(resolveStairPoint(room,{...exit,instanceId:'other'}),null);
                assert.equal(resolveStairPoint(room,{...exit,sourcePackage:'other'}),null);
                assert.equal(resolveStairPoint({...room,layerSha256:{A:'other'}},exit),null);
            }
            checked++;
        }
        assert.equal(checked,count);
    });
}

// In the archived crypt-transit-3744.sav, CryptDownStairScheduled.actor
// is the world location of the stair. The overlap box has its own offset.
test(observations.id + ' matches all five recorded stair actor positions', () => {
    const {modules} = getCatalog('crypt');
    assert.equal(observations.records.length,5);
    assert.equal(new Set(observations.records.map(r => r.world.yaw)).size,4);
    for (const {moduleId,world,actor} of observations.records) {
        const m = modules.find(m => m.moduleId === moduleId);
        const e = m.exits.find(e => e.kind === 'down');
        const actual = resolveStairPoint(...place(m,e,world));
        assert.deepEqual([actual.x,actual.y,actual.z],actor,moduleId);
    }
});

for (const [floor,count] of [['ruins',482],['inferno',399]]) {
    test(floor + ' portal table matches independently collected owners', () => {
        let checked = 0;
        for (const m of getCatalog(floor).modules) for (const p of m.portalPoints) {
            const {sha256, rows} = portals[m.moduleId][p.layer];
            assert.equal(sha256, m.layerSha256[p.layer]);
            const [,,x,y,z] = rows.find(([idx,n]) => idx === p.exportIndex && n === p.actorNumber);
            const point = resolvePortalPoint(...place(m,p,{yaw:270,location:[3200,-6400,0]}));
            assert.deepEqual(point,{x:3200+y,y:-6400-x,z});
            checked++;
        }
        assert.equal(checked,count);
    });
}
