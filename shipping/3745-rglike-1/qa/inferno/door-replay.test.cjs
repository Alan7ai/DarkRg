'use strict';

// Read only the archived layout, both plan windows and the transition log.
// This historical failure must remain detectable even after the UE fix.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {input} = require('../../../../tools/dungeon-lab/fixtures.cjs');
const {buildLayout, NATIVE_LAYOUT_3745} = require('../../framework/layout/publish.cjs');
const {createPlan} = require('../../framework/core/session.cjs');
const {eventsFor} = require('../../framework/core/bridge.cjs');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');

const dir = path.resolve(__dirname, '../../runtime/runs/InventoryRoundtrip-20261219-140231174');
const read = name => fs.readFileSync(path.join(dir, name));
const plan = JSON.parse(read('dungeon-plan-1.json'));
const slots = {crypt:'DNDRoundPlan3744.sav', inferno:'DNDInfernoPlan3745.sav'};

test('0a10d427 replays the three floors and both archived windows byte for byte', () => {
    assert.equal(plan.matchKey, '0a10d427972b752206fd4f27c20ce67c');
    const source = input(0);
    source.writeBigUInt64LE(BigInt(plan.nonce), 8);
    Buffer.from(plan.matchKey,'hex').copy(source, 48);
    const built = buildLayout(source, {
        seed: plan.seed, shapeSha256: plan.compatibility.nativeShapeSha256,
    }, NATIVE_LAYOUT_3745);
    assert.deepEqual(JSON.parse(JSON.stringify(built.plan)), plan);
    assert.ok(built.out.equals(read('layout-source-1.bin')));
    const scene = createPlan({published:built.plan});
    // The catalog grew after this run. Pin both plans and require that the
    // only differences are additional grade evidence and its digest.
    const archived = JSON.parse(read('scene-plan-1.json'));
    const replay = JSON.parse(JSON.stringify(scene));
    assert.equal(archived.sha256, '031354031a26b4b618966080e3694accc1cee37905171303a6417c5f0ff7757a');
    assert.equal(replay.sha256, '9b973604443143fdcd8430774661e84a86c815f64db996b4032eccfed4f01d2a');
    for (const [floor, data] of Object.entries(archived.floors)) {
        for (const [kind, previous] of Object.entries(data.levels.sources)) {
            const evidence = replay.floors[floor].levels.sources[kind].evidence;
            for (const key of ['resources','nativeFixed']) {
                if (!Array.isArray(previous.evidence[key])) continue;
                const kept = evidence[key].filter(id => previous.evidence[key].includes(id));
                assert.deepEqual(kept, previous.evidence[key], [floor,kind,key].join('/'));
                evidence[key] = kept;
            }
        }
    }
    replay.sha256 = archived.sha256;
    assert.deepEqual(replay, archived);
    for (const [floor, file] of Object.entries(slots)) {
        const rows = eventsFor(scene,plan.matchKey,plan.generation,floor);
        const priorRows = eventsFor(archived, plan.matchKey, plan.generation, floor);
        assert.ok(encodeSlot(priorRows).equals(read(file)), file);
        const expected = [...priorRows];
        expected[3] = scene.sha256;
        assert.deepEqual(rows, expected, file);
        assert.ok(encodeSlot(rows).equals(encodeSlot(expected)), file);
    }
    assert.deepEqual(['ruins','crypt','inferno'].map(floor =>
        plan[floor].seams.reduce((sum, seam) => sum + seam.points.length, 0)), [72,70,76]);
});

test('all 76 Inferno pairs coincide after applying the archived room transforms to the local A markers', () => {
    const rows = decodeSlot(read(slots.inferno));
    const catalog = new Map(getCatalog('inferno').modules.map(room => [room.moduleId,room]));
    const points = new Map();
    for (const [index, row] of rows.slice(29,54).entries()) {
        const cell = row.split('|');
        const room = plan.inferno.modules[index];
        assert.equal(+cell[17], index);
        assert.equal(cell[0], room.instanceId);
        const local = catalog.get(room.moduleId);
        assert.equal(cell[1], local.layers.A);
        const [x,y,z,yaw] = cell.slice(4,8).map(Number);
        assert.deepEqual([x,y,z], [(index%5-2)*3200, (Math.floor(index/5)-2)*3200, 0]);
        for (const marker of local.connectors) {
            const [a,b,h] = marker.location;
            const [dx,dy] = [[a,b],[-b,a],[-a,-b],[b,-a]][yaw/90];
            const pos = [x+dx,y+dy,z+h].join('|');
            const name = marker.actorClass + (marker.actorNumber ? '_'+(marker.actorNumber-1) : '');
            if (!points.has(pos)) points.set(pos,[]);
            points.get(pos).push([index,name]);
        }
    }
    const observed = new Set();
    for (const row of rows.slice(55)) {
        const [a,b,first,second,...xyz] = row.split('|');
        const pos = xyz.join('|');
        assert.notEqual(a,b);
        assert.deepEqual(points.get(pos),[[+a,first],[+b,second]].sort((u,v) => u[0]-v[0]));
        observed.add(pos);
    }
    assert.equal(observed.size, +rows[54]);
    assert.equal(observed.size, 76);
    assert.equal([...points.values()].filter(p => p.length===2).length, 76);
});

// CryptDoorCrossing is a horizontal trace, not a recorded player crossing.
// Both floors reuse the Crypt event names and start their door indices at zero.
function inspectArrival(floor, events) {
    const rows = decodeSlot(read(slots[floor]));
    const cells = rows.slice(29,54).map(row => row.split('|'));
    const spawn = cells.find(cell => cell[15] !== '-');
    const nearby = spawn[21].split(',').map(n => +cells[+n-25][17]);
    const doors = rows.slice(55).map(row => row.split('|'));
    const local = doors.flatMap(([a,b],id) => nearby.includes(+a) && nearby.includes(+b) ? [id] : []);
    const paired = new Set(), hits = [];
    for (const event of events) {
        const pair = /^CryptDoorPaired=(\d+) X=([^ ]+) Y=([^ ]+) Z=(.+)$/.exec(event);
        if (pair) {
            const id = +pair[1];
            assert.deepEqual(pair.slice(2).map(Number), doors[id].slice(4).map(Number));
            paired.add(id);
        }
        const trace = /^CryptDoorCrossing=(\d+) \| (.+)$/.exec(event);
        if (!trace) continue;
        const id = +trace[1];
        assert.ok(paired.has(id), 'wall hit must follow the pairing event');
        const owner = doors[id].slice(0,2).find(n =>
            trace[2].startsWith(plan[floor].modules[+n].layers.A + '_LevelInstance_'));
        assert.ok(owner, trace[2]);
        assert.match(trace[2], /:PersistentLevel\.BP_InfernoModuleConnector_C_\d+WallFrameFront$/);
        hits.push([id,+owner]);
    }
    assert.deepEqual(paired,new Set(local));
    return {hits, spawnDoors: local.filter(id => doors[id].slice(0,2).includes(spawn[17]))};
}

test('all four DeathPlatforms exits reported paired before WallFrameFront hits, including both owners of door 13', () => {
    const events = decodeSlot(read('crypt-transit-3744.sav'));
    const crypt = events.findIndex(x => x.startsWith('@crypt-arrive '));
    const inferno = events.findIndex(x => x.startsWith('@inferno-arrive '));
    assert.ok(crypt >= 0 && inferno > crypt);
    assert.deepEqual(inspectArrival('crypt',events.slice(crypt,inferno)).hits, []);
    const result = inspectArrival('inferno',events.slice(inferno));
    assert.deepEqual(result.spawnDoors,[8,9,12,13]);
    assert.deepEqual(result.hits,[[8,3],[13,3],[13,8],[9,3],[12,4]]);
    assert.deepEqual(new Set(result.hits.map(([id]) => id)),new Set(result.spawnDoors));
});
