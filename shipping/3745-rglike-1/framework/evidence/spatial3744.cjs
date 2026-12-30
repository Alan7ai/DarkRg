'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const grid = require('../core/grid.json');
const {Spatial} = require('../core/spatial.cjs');
const {report} = require('../../tools/qa3744/read-run.cjs');

const hallwayLevel = '/Game/DNDLocal/LowerFloor/L_CryptHallwayNav3742';
const fixedProbe = [-7530.359, -3935.708, -190];
const root = path.resolve(__dirname, '../../runtime/runs');
const midpoint = (a, b) => a.map((value, axis) => (value + b[axis]) / 2);
const distance = (a, b) => Math.hypot(...a.map((value, axis) => value - b[axis]));
const near = (a, b, label) => assert(distance(a, b) < 1e-6, label);

function auditMap(floor, spatial) {
    const {view, modules} = floor;
    assert.equal(view.tiles.length, modules.length);
    assert.equal(view.width, grid.width * 300);
    assert.equal(view.scale, 0.0835);
    assert.equal(view.zoom, 2);
    assert.equal(view.inset * 2 + grid.width * grid.cellCm * view.scale, view.width);
    const scale = view.scale;
    const size = grid.width * grid.cellCm;
    const origin = view.width / 2;
    const project = ([x, y]) => [origin + y * scale, origin - x * scale];
    const tiles = new Map(view.tiles.map(tile => [tile.instanceId, tile]));
    assert.equal(tiles.size, modules.length);
    for (const module of modules) {
        const tile = tiles.get(module.instanceId);
        assert(tile && tile.texture === module.mapImage, module.instanceId);
        assert.equal(tile.angle, (module.world.yaw % 360 + 360) % 360);
        const points = module.cells.map(([i, j]) => {
            const x = grid.origin[0] + grid.cellCm * (floor.floor === 'ruins' ? grid.width - 1 - j : i);
            const y = grid.origin[1] + grid.cellCm * (floor.floor === 'ruins' ? i : j);
            const world = [x, y, 0];
            assert.equal(spatial.at(world)?.instanceId, module.instanceId);
            near(spatial.map(world).slice(0, 2), project(world), 'overview position');
            near(spatial.mini([x + grid.cellCm, y], world), [150, 150 - 600 / grid.width], 'minimap north');
            near(spatial.mini([x, y + grid.cellCm], world), [150 + 600 / grid.width, 150], 'minimap east');
            return project(world);
        });
        const spans = tile.angle % 180 ? [...tile.size].reverse() : tile.size;
        for (const axis of [0, 1]) {
            const values = points.map(point => point[axis]);
            const low = Math.min(...values) - grid.cellCm * scale / 2;
            const high = Math.max(...values) + grid.cellCm * scale / 2;
            near([tile.center[axis] - spans[axis] / 2, tile.center[axis] + spans[axis] / 2],
                [low, high], 'rotated tile footprint ' + module.instanceId);
        }
    }
    const markers = new Map(view.markers.map(marker => [marker.id, marker]));
    const expected = modules.flatMap(module => [module.portal, ...module.exits].filter(Boolean));
    assert.equal(view.markers.length, expected.length);
    assert.equal(markers.size, expected.length);
    for (const marker of expected) {
        const actual = markers.get(marker.id);
        assert.equal(actual.owner, marker.instanceId);
        assert.equal(actual.kind, marker.color || marker.kind);
        if (marker.location) near(actual.position, project(marker.location), 'overview marker ' + marker.id);
        else assert.equal(actual.position, null, marker.id);
    }
    // The capture contains no HUD first-open event or cursor samples.
    return {tiles: tiles.size, markers: markers.size,
        markerLocationUnknown: expected.filter(marker => !marker.location).length,
        minimapWorldSpanCm: size / 2, firstOpen: null, pointerTracking: null};
}

function auditSeams(floor, spatial) {
    let overlap = 0;
    let sameRoomAcrossCell = 0;
    for (const seam of floor.seams) {
        const [start, end] = seam.cells.map(cell => spatial.center(cell));
        const unit = end.map((value, axis) => (value - start[axis]) / grid.cellCm);
        for (const point of seam.points) {
            const center = midpoint(point.a, point.b);
            const actorAt = offset => center.map((value, axis) => value + offset * unit[axis]);
            assert.equal(spatial.at(actorAt(-200))?.instanceId, seam.a, 'door approach owner A');
            assert.equal(spatial.at(actorAt(200))?.instanceId, seam.b, 'door approach owner B');
            assert(spatial.active(actorAt(-400), actorAt(400)), 'within adjacent-room 8 m radius');
            assert(!spatial.active(actorAt(-400), actorAt(401)), 'beyond adjacent-room 8 m radius');
            overlap++;
        }
    }
    for (const module of floor.modules) {
        for (const [i, j] of module.cells) {
            for (const neighbor of [[i + 1, j], [i, j + 1]]) {
                if (!module.cells.some(([x, y]) => x === neighbor[0] && y === neighbor[1])) continue;
                const [start, end] = [[i, j], neighbor].map(cell => spatial.center(cell));
                const center = midpoint(start, end);
                const at = offset => center.map((value, axis) => value + offset * (end[axis] - start[axis]) / grid.cellCm);
                assert(spatial.active(at(-800), at(800)), 'within same-room 16 m radius across cell');
                assert(!spatial.active(at(-800), at(801)), 'beyond same-room 16 m radius across cell');
                const actor = at(800);
                actor[2]++;
                assert(!spatial.active(at(-800), actor), 'height counts in same-room distance');
                sameRoomAcrossCell++;
            }
        }
    }
    return {pairedApproachGeometry: overlap, sameRoomAcrossCell};
}

function auditHallway(floor, spatial) {
    const rooms = floor.modules.filter(module => module.layers.A.endsWith('/Hallways_A'));
    assert.equal(floor.links.length, rooms.length);
    return rooms.map(room => {
        const link = floor.links.find(candidate => candidate.owner === room.instanceId);
        assert(link && link.twoWay && link.level === hallwayLevel);
        assert.deepEqual(link.world, room.world);
        const [x, y, z] = room.world.location;
        const angle = room.world.yaw * Math.PI / 180;
        const project = ([u, v, w]) => [x + u * Math.cos(angle) - v * Math.sin(angle),
            y + u * Math.sin(angle) + v * Math.cos(angle), z + w];
        const endpoints = [[-832.718, -706.031, -390], [-1428, -765.385, 10]].map(project);
        assert.equal(link.endpoints.length, endpoints.length);
        for (const [index, point] of endpoints.entries()) {
            near(link.endpoints[index], point, 'Hallways stair endpoint ' + index);
            assert.equal(spatial.at(point)?.instanceId, room.instanceId);
        }
        return {owner: room.instanceId, yaw: room.world.yaw, endpoints: link.endpoints,
            distanceFromFixedProbeCm: Math.round(distance(midpoint(...endpoints), fixedProbe)),
            groundAgentStairTraversal: null};
    });
}

function auditFloor(floor) {
    const spatial = new Spatial(floor);
    return {map: auditMap(floor, spatial), seams: auditSeams(floor, spatial),
        hallwayLinks: auditHallway(floor, spatial)};
}

function classifyDoor(slot) {
    return {id: slot.id, at: slot.endpoints, location: slot.xyz, paired: slot.paired || null,
        lastRay: slot.rays.at(-1) ?? null, lastNavProbe: slot.lastNav ?? null,
        playerTraversal: null, groundAgentTraversal: null};
}

function auditRun(runId = 'latest', detail = false) {
    const observations = report(runId, true);
    const dir = path.join(root, observations.runId);
    return {runId: observations.runId, profile: observations.profile, notes: observations.notes,
        rounds: observations.rounds.map(round => {
            const n = round.generation;
            const scene = JSON.parse(fs.readFileSync(path.join(dir, `scene-plan-${n}.json`), 'utf8').replace(/^\uFEFF/, ''));
            assert.equal(scene.seed, round.seed);
            const floors = Object.fromEntries(['ruins', 'crypt'].map(floor => {
                const evidence = round[floor];
                const result = {...auditFloor(scene.floors[floor]), doors: {...evidence.summary,
                    playerTraversal: null, groundAgentTraversal: null}};
                if (detail) result.observedSlots = evidence.slots.filter(slot => slot.observed).map(classifyDoor);
                return [floor, result];
            }));
            return {generation: n, warnings: round.warnings, floors};
        })};
}

if (require.main === module) {
    const args = process.argv.slice(2);
    console.log(JSON.stringify(auditRun(args.find(arg => arg !== '--detail'), args.includes('--detail')), null, 2));
}
module.exports = {auditFloor, auditRun, classifyDoor};
