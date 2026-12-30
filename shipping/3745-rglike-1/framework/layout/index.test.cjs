'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {generate, createSeed, LayoutError} = require('./index.cjs');
const {getCatalog} = require('./catalog.cjs');

const bossIds = {
    ruins: ['Id_DungeonModule_Ruins_Barbican_01', 'Id_DungeonModule_Ruins_GreatHall_01_Destroyed'],
    crypt: ['Id_DungeonModule_Crypt_DarkRitualRoom_01']
};

function verifyFloor(plan, catalog, floor, seed) {
    assert.equal(plan.floor, floor);
    assert.equal(plan.seed, seed);
    assert.deepEqual(plan.grid, [5, 5]);
    assert.equal(plan.cellPitch, 3200);
    const modules = new Map(plan.modules.map(module => [module.instanceId, module]));
    const covered = new Map();
    assert.equal(modules.size, plan.modules.length);
    assert.equal(new Set(plan.modules.map(module => module.moduleId)).size, plan.modules.length);
    const bosses = plan.modules.filter(module => module.boss);
    assert.equal(bosses.length, 1);
    assert.ok(bossIds[floor].includes(bosses[0].moduleId));

    for (const module of modules.values()) {
        const template = catalog.get(module.moduleId);
        const [x, y] = module.anchor;
        assert.ok(template.rotations.includes(module.rotation));
        assert.deepEqual(module.layers, template.layers);
        assert.deepEqual(module.layerSha256, template.layerSha256);
        assert.deepEqual(module.world.location, floor === 'ruins'
            ? [3200 * (2 - y), 3200 * (x - 2), 0]
            : [3200 * (x - 2), 3200 * (y - 2), 0]);
        const radians = module.world.yaw * Math.PI / 180;
        assert.deepEqual(module.cells, template.footprint.map(([dx, dy]) => [
            x + Math.round(dx * Math.cos(radians) - dy * Math.sin(radians)),
            y + Math.round(dx * Math.sin(radians) + dy * Math.cos(radians))
        ]));
        for (const cell of module.cells) {
            assert.ok(cell.every(axis => Number.isInteger(axis) && axis >= 0 && axis < 5));
            assert.ok(!covered.has(cell.join(',')));
            covered.set(cell.join(','), module.instanceId);
            const axes = cell.filter(axis => axis === 0 || axis === 4).length;
            if (template.cornerOnly) assert.equal(axes, 2);
            if (template.edgeOnly) assert.ok(axes > 0);
            if (floor === 'ruins' && (template.edgeOnly || template.cornerOnly)) {
                const [wx, wy] = module.world.location;
                const outside = [wx === 6400, wy === -6400, wx === -6400, wy === 6400];
                assert.ok(outside[module.rotation], module.instanceId + ' local +X faces a neighbour');
                if (template.cornerOnly) assert.ok(outside[(module.rotation + 1) % 4],
                    module.instanceId + ' local -Y faces a neighbour');
            }
        }
        assert.equal(Boolean(module.portal), template.portalPoints.length !== 0);
        if (module.portal) {
            assert.equal(module.portal.instanceId, module.instanceId);
            assert.equal(module.portal.sourcePackage, module.layers[module.portal.layer]);
            assert.ok(template.portalPoints.some(point =>
                point.layer === module.portal.layer && point.actorNumber === module.portal.actorNumber));
            assert.equal(module.portal.route, plan.route[module.portal.color === 'red' ? 'down' : 'escape']);
        }
    }
    assert.equal(covered.size, 25);
    assert.equal(new Set(plan.modules.flatMap(module => module.portal?.id ?? [])).size,
        plan.modules.filter(module => module.portal).length);

    const links = new Map([...modules.keys()].map(id => [id, new Set()]));
    for (const seam of plan.seams) {
        assert.equal(covered.get(seam.cells[0].join(',')), seam.a);
        assert.equal(covered.get(seam.cells[1].join(',')), seam.b);
        assert.notEqual(seam.a, seam.b);
        assert.equal(seam.cells[0].reduce((distance, axis, i) => distance + Math.abs(axis - seam.cells[1][i]), 0), 1);
        assert.equal(seam.playerPassable, null);
        assert.equal(seam.groundMonsterPassable, null);
        if (!seam.points.length) continue;
        for (const point of seam.points) {
            assert.ok(seam.slots.a.includes(point.markers.a));
            assert.ok(seam.slots.b.includes(point.markers.b));
            assert.ok(Math.hypot(...point.a.map((axis, i) => axis - point.b[i])) <= (floor === 'crypt' ? 0.1 : 100));
            if (floor === 'crypt') {
                assert.ok(point.markers.a.actorNumber !== undefined || point.markers.b.actorNumber !== undefined);
                assert.ok(point.markers.a.facing.every((value, i) => value === -point.markers.b.facing[i]));
            }
        }
        links.get(seam.a).add(seam.b);
        links.get(seam.b).add(seam.a);
    }
    const spawnModule = modules.get(plan.spawn.instanceId);
    assert.ok(spawnModule && !spawnModule.boss);
    assert.ok(spawnModule.spawnPoints.includes(plan.spawn));
    assert.equal(plan.spawn.actorClass, 'DCPlayerStart');
    assert.equal(plan.spawn.sourcePackage, spawnModule.layers[plan.spawn.layer]);
    const reached = new Set([plan.spawn.instanceId]);
    for (const id of reached) {
        for (const peer of links.get(id)) reached.add(peer);
    }
    assert.equal(reached.size, modules.size);
    for (const kind of ['down', 'escape']) assert.ok(plan.exits.some(exit => exit.kind === kind));
    for (const exit of plan.exits) {
        assert.ok(reached.has(exit.instanceId));
        assert.equal(exit.route, plan.route[exit.kind]);
        assert.equal(exit.opensAfterSeconds, 60);
    }

    const colors = plan.modules.flatMap(module => module.portal?.color ?? []);
    const red = colors.filter(color => color === 'red').length;
    const blue = colors.filter(color => color === 'blue').length;
    const roomsWithoutPortal = plan.modules.length - colors.length;
    assert.equal(red + blue, colors.length);
    assert.ok(Math.abs(red - blue) <= 1);
    assert.deepEqual({red, blue, roomsWithoutPortal}, plan.diagnostics.generalPortalCounts);
    return {red, blue, roomsWithoutPortal};
}

for (const floor of ['ruins', 'crypt']) {
    test(floor + ' replays the same immutable plan', () => {
        const seed = '复现 / 2026-12-12';
        const first = generate(floor, seed);
        assert.deepEqual(first, generate(floor, seed));
        assert.deepEqual(first, JSON.parse(JSON.stringify(first)));
        assert.throws(() => { first.modules[0].world.location[0]++; }, TypeError);
    });

    test(floor + ' generated maps meet the spatial and portal contract across 32 seeds', () => {
        const catalog = new Map(getCatalog(floor).modules.map(module => [module.moduleId, module]));
        const selections = new Set();
        const oddSides = new Set();
        const rotations = new Set();
        let sawRoomWithoutPortal = false;
        let sawUnpairedSlot = false;
        let sawMulticellRoom = false;
        for (let index = 0; index < 32; index++) {
            const seed = String(index);
            const plan = generate(floor, seed);
            const {red, blue, roomsWithoutPortal} = verifyFloor(plan, catalog, floor, seed);
            selections.add(plan.modules.map(module => module.moduleId).sort().join(','));
            plan.modules.forEach(module => rotations.add(module.rotation));
            if (red !== blue) oddSides.add(Math.sign(red - blue));
            sawRoomWithoutPortal ||= roomsWithoutPortal > 0;
            sawUnpairedSlot ||= plan.seams.some(s => s.slots.a.length + s.slots.b.length > 2*s.points.length);
            sawMulticellRoom ||= plan.modules.some(module => module.cells.length === (floor === 'crypt' ? 4 : 2));
        }
        assert.ok(selections.size > 1);
        assert.equal(rotations.size, 4);
        assert.equal(oddSides.size, 2);
        assert.ok(sawRoomWithoutPortal);
        // A corrected pair can now open one half of a previously sealed edge.
        // An unmatched slot still has to remain a wall on either floor.
        assert.ok(sawUnpairedSlot);
        assert.ok(sawMulticellRoom);
    });
}

test('archived Ruins retain closed edges without contaminating new placements', () => {
    const fresh = generate('ruins', '0');
    const old = generate('ruins', '0', {archivedRuins: true});
    assert.ok(old.seams.some(seam => !seam.points.length));
    assert.notDeepEqual(old.modules.map(m => m.world), fresh.modules.map(m => m.world));
    assert.deepEqual(generate('ruins', '0'), fresh);
});

test('rejects a catalog without an authored Boss room and bounds unsatisfiable searches', () => {
    const catalog = getCatalog('crypt');
    const withoutBoss = {...catalog, modules: catalog.modules.filter(module => !module.boss)};
    assert.throws(() => generate('crypt', 'missing-boss', {catalog: withoutBoss}), error =>
        error instanceof LayoutError && error.code === 'MISSING_CATALOG_REQUIREMENTS' &&
        error.diagnostics.missing.includes('Boss room'));

    const tooSmall = {...catalog, modules: catalog.modules.filter(module => module.boss ||
        ['Id_DungeonModule_AdmirerRoom', 'Id_DungeonModule_FourWayConnect'].includes(module.moduleId))};
    assert.throws(() => generate('crypt', 'not-enough-rooms', {catalog: tooSmall, maxAttempts: 2}), error =>
        error instanceof LayoutError && error.code === 'LAYOUT_UNAVAILABLE' &&
        error.diagnostics.failedAttempts.length === 2 &&
        error.diagnostics.failedAttempts.every(attempt => attempt.code === 'NO_LAYOUT'));
    assert.throws(() => generate('crypt', 'search-budget', {maxAttempts: 2, maxSearchNodes: 1}), error =>
        error instanceof LayoutError && error.diagnostics.failedAttempts.length === 2 &&
        error.diagnostics.failedAttempts.every(attempt => attempt.code === 'SEARCH_BUDGET'));
});

test('accepts independent string seeds and rejects unsupported inputs', () => {
    assert.match(createSeed(), /^[a-f0-9]{32}$/);
    assert.throws(() => generate('inferno', 'seed'), RangeError);
    assert.throws(() => generate('ruins', ''), TypeError);
    assert.throws(() => generate('ruins', 123), TypeError);
});

test('all 39 archived Crypt pairs have real endpoints, including the four historical missing names', () => {
    const {doorName}=require('../core/bridge.cjs');
    const records = require('./crypt-markers.json');
    const accepted = require('../../research/lower-floor-3742/crypt-floor.json');
    const catalog = new Map(getCatalog('crypt').modules.map(module => [module.layers.A, module]));
    const placements = new Map(accepted.modules.map(placement => [placement.name, placement]));
    const quarterTurns = [[1, 0], [0, 1], [-1, 0], [0, -1]];
    assert.equal(accepted.seams.length, 39);
    let shifted=0, missing=0;
    for (const seam of accepted.seams) {
        seam.modules.forEach((name, side) => {
            const placement = placements.get(name);
            const template = catalog.get(placement.layers[0]);
            const [cos, sin] = quarterTurns[placement.yaw / 90];
            const matches=template.connectors.filter(marker => {
                const [x, y, z] = marker.location;
                const world = [cos * x - sin * y, sin * x + cos * y, z]
                    .map((axis, index) => axis + placement.loadLocation[index]);
                return world.every((axis, i) => axis === seam.location[i]);
            });
            assert.equal(matches.length,1);
            const [marker]=matches;
            const actors=records[template.moduleId].A.actors;
            const owner=actors.find(a=>a.index===marker.exportIndex);
            assert.equal(owner.kind,'Id_Spawner_New_Props_CryptModuleConnector');
            assert.equal(doorName(marker),owner.name+(owner.number?'_'+(owner.number-1):''));
            const suffix=seam.spawnerNumbers[side];
            if(suffix===null) {
                assert.equal(template.moduleId,'Id_DungeonModule_FourWayConnect');
                assert.equal(template.connectors.length,8);
                missing++;
            } else {
                // Reproduce the old name independently. Using it in production
                // would select the preceding export for the same location.
                assert.equal(actors.find(a=>a.index===marker.exportIndex-1).number-1,suffix);
                assert.notEqual(marker.actorNumber-1,suffix);
                shifted++;
            }
        });
    }
    assert.deepEqual([shifted,missing],[74,4]);
});
