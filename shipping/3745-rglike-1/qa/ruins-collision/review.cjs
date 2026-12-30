'use strict';

// Read an archived round only. Distinguish the actual first position from
// the planner's fallback spawn. A nearby sweep candidate alone proves no bug.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');

function fields(line) {
    return Object.fromEntries(line.split(' | ').slice(1).map(pair => {
        const i = pair.indexOf('=');
        return [pair.slice(0, i), pair.slice(i + 1)];
    }));
}

function review(plan, identity, transit) {
    const rooms = plan.ruins.modules;
    const pitch = plan.ruins.cellPitch;
    const roomAt = text => {
        const hit = /^X=([\d.-]+) Y=([\d.-]+) Z=([\d.-]+)$/.exec(text);
        assert.ok(hit, 'invalid world position');
        const col = Math.floor(Number(hit[2])/pitch + plan.ruins.grid[0]/2);
        const row = Math.floor(-Number(hit[1])/pitch + plan.ruins.grid[1]/2);
        return rooms.find(r => r.cells.some(([x,y]) => col === x && row === y))?.instanceId ?? null;
    };
    const owners = new Map();
    const inward = [];
    for (const room of rooms) {
        for (const layer of Object.values(room.layers)) {
            const tail = path.posix.basename(layer);
            const name = `DCLayout_${plan.generation}_${tail}_${room.anchor.join('_')}_${room.rotation}`;
            owners.set(path.posix.join(path.posix.dirname(layer), name), room.instanceId);
        }
        const [x,y] = room.anchor;
        const [w,h] = plan.ruins.grid;
        const exterior = [y === 0, x === 0, y === h - 1, x === w - 1];
        const corner = room.nativeFlags.includes('bCornerOnly');
        if ((corner || room.nativeFlags.includes('bEdgeOnly')) && (!exterior[room.rotation] ||
            (corner && !exterior[(room.rotation + 1) % 4]))) inward.push(room.instanceId);
    }
    const observed = transit.filter(l => l.startsWith('Floor1Instance=')).map(l => l.slice(15));
    const expected = [...owners.keys(), '/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Cursed_Env'];
    const streams = observed.length ? {
        count: observed.length, duplicates: observed.length - new Set(observed).size,
        missing: expected.filter(key => !observed.includes(key)),
        extra: observed.filter(key => !expected.includes(key)),
    } : null;
    const contacts = [];
    let first = null;
    for (const line of identity) {
        if (!/^(ActorIdentityScan3744|RuinsContact3745) \| /.test(line)) continue;
        const event = fields(line);
        assert.equal(event.match, plan.matchKey);
        assert.equal(event.generation, String(plan.generation));
        if (event.phase !== '0') continue;
        if (line.startsWith('ActorIdentityScan3744')) {
            first ??= {seconds: event.worldSeconds, position: event.playerLocation, room: roomAt(event.playerLocation)};
            continue;
        }
        const {match, generation, phase, ...detail} = event;
        const source = owners.get(event.actor?.split('.')[0]) ?? null;
        const pawnRoom = roomAt(event.pawn);
        contacts.push({...detail, source, pawnRoom, otherRoom: source && pawnRoom ? source !== pawnRoom : null});
    }
    return {plannedSpawn: plan.ruins.spawn.instanceId, first, streams, inward, contacts};
}

if (require.main === module) {
    const [, , run, serial = '1'] = process.argv;
    assert.match(run, /^InventoryRoundtrip-\d{8}-\d{9}$/);
    assert.match(serial, /^[1-9]\d*$/);
    const base = path.join(__dirname, '../../runtime/runs', run);
    const read = file => fs.readFileSync(path.join(base, file));
    const plan = JSON.parse(read(`dungeon-plan-${serial}.json`));
    assert.match(plan.matchKey, /^[0-9a-f]{32}$/);
    assert.equal(String(plan.generation), serial);
    const observations = decodeSlot(read(`actor-identity-${serial}-${plan.matchKey}.sav`));
    const trace = 'crypt-transit-3744.sav';
    const events = fs.existsSync(path.join(base, trace)) ? decodeSlot(read(trace)) : [];
    console.log(JSON.stringify(review(plan, observations, events), null, 2));
}
module.exports = {review};
