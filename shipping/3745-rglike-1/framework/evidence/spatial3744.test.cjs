'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const {createPlan} = require('../core/session.cjs');
const {archivedRun,loadSpatialAudit} = require('../../qa/historical-fixtures.cjs');
const {auditFloor, auditRun, classifyDoor} = loadSpatialAudit();

const latestArchive = archivedRun();

test('archived round distinguishes map and connector geometry from traversal', () => {
    const run = auditRun(latestArchive, true);
    assert.equal(run.profile, 'archived');
    assert.equal(run.rounds.length, 1);
    const {ruins, crypt} = run.rounds[0].floors;
    assert.deepEqual([ruins.map.tiles, crypt.map.tiles], [24, 22]);
    assert.deepEqual([ruins.seams.pairedApproachGeometry, crypt.seams.pairedApproachGeometry], [68, 70]);
    assert.deepEqual([ruins.seams.sameRoomAcrossCell, crypt.seams.sameRoomAcrossCell], [1, 4]);
    assert.deepEqual([crypt.doors.paired, crypt.doors.clearRays, crypt.doors.navigationClear, crypt.doors.noSamples],
        [58, 7, 4, 12]);
    assert(crypt.observedSlots.some(door => door.lastNavProbe === 'bidirectional-path-doorway-ray-clear'));
    assert.equal(crypt.doors.groundAgentTraversal, null);
    assert.equal(crypt.doors.playerTraversal, null);
    assert.equal(crypt.map.firstOpen, null);
    assert.equal(crypt.map.pointerTracking, null);
    assert.deepEqual(crypt.hallwayLinks, []);
});

test('both layouts check minimap, rotated footprints and stair links across all four Hallways rotations', () => {
    const rotations = new Set();
    for (const seed of ['1', '6', '9', '21']) {
        const {floors} = createPlan({seed});
        for (const floor of Object.values(floors)) {
            const result = auditFloor(floor);
            assert.equal(result.map.minimapWorldSpanCm, 8000);
            assert(result.seams.pairedApproachGeometry > 0);
            for (const link of result.hallwayLinks) {
                rotations.add(link.yaw);
                assert.equal(link.endpoints[1][2] - link.endpoints[0][2], 400);
                assert.equal(link.groundAgentStairTraversal, null);
            }
        }
    }
    assert.deepEqual([...rotations].sort((a, b) => a - b), [0, 90, 180, 270]);
});

test('geometry catches a saved tile rotation mismatch and a stair endpoint shifted off the asset', () => {
    const {floors} = structuredClone(createPlan({seed: '1'}));
    const tile = floors.ruins.view.tiles[0];
    tile.angle = (tile.angle + 90) % 360;
    assert.throws(() => auditFloor(floors.ruins), {code: 'ERR_ASSERTION'});
    floors.crypt.links[0].endpoints[0][0] += 100;
    assert.throws(() => auditFloor(floors.crypt), /Hallways stair endpoint/);
});

test('a complete navigation query is retained separately from the latest ray and unknown traversal', () => {
    const door = classifyDoor({id: 1, endpoints: [[1, 1], [2, 1]], xyz: [0, 0, 0], paired: true,
        rays: ['clear', 'wall'], lastNav: 'bidirectional-path-doorway-ray-clear'});
    assert.equal(door.lastRay, 'wall');
    assert.equal(door.lastNavProbe, 'bidirectional-path-doorway-ray-clear');
    assert.equal(door.playerTraversal, null);
    assert.equal(door.groundAgentTraversal, null);
});
