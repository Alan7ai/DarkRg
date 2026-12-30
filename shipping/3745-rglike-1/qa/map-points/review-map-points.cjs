'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {Spatial, transform} = require('../../framework/core/spatial.cjs');
const vault = require('../vault-catalog/metadata.json');
const {exitMapEvents} = require('../../framework/core/bridge.cjs');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {resolvePortalPoint} = require('../../framework/layout/portal-points.cjs');
const {resolveStairPoint} = require('../../framework/layout/stair-points.cjs');

function review(plan, match, generation, archived) {
    const events = exitMapEvents(plan, match, generation);
    if (archived) assert.deepEqual(archived, events, 'Wrong match, generation, plan or point rows');
    const result = {match, generation, digest: plan.sha256,
        source: archived ? 'archived' : 'offline-replay', floors: {}};
    let index = 4;
    for (const [name, floor] of Object.entries(plan.floors)) {
        const view = new Spatial(floor);
        const counts = {blue: 0, red: 0, escape: 0, down: 0};
        const seen = new Set();
        const gaps = [];
        // Pick player positions just across a real room boundary. A player
        // crossing it must not rotate, snap or reassign any marker.
        const seam = floor.seams.find(s => s.a !== s.b && s.points.length);
        assert(seam);
        const [a, b] = seam.cells.map(cell => view.center(cell));
        const eitherSide = [a, b].map(c => [0, 1].map(i =>
            (a[i] + b[i]) / 2 + Math.sign(c[i] - (a[i] + b[i]) / 2)));
        assert.notEqual(view.at([...eitherSide[0], 0]), view.at([...eitherSide[1], 0]));
        for (const room of floor.modules) {
            for (const marker of [room.portal, ...room.exits].filter(Boolean)) {
                assert(!seen.has(marker.id), marker.id);
                seen.add(marker.id);
                const portal = marker === room.portal;
                const kind = portal ? marker.color : marker.kind;
                const point = (portal ? resolvePortalPoint : resolveStairPoint)(room, marker);
                if (!point) { gaps.push(marker.id); continue; }
                const row = events[index++].split('|');
                assert.equal(row.length, 4);
                assert.deepEqual(row.slice(0, 2), [name, kind]);
                const [x, y] = row.slice(2).map(Number);
                assert([x, y].every(n => Number.isInteger(n) && Math.abs(n) <= 8000), marker.id);
                assert(Math.abs(x - point.x) <= .5 && Math.abs(y - point.y) <= .5, marker.id);
                const [u, v] = view.map([x, y]);
                assert.deepEqual([u, v], [750 + y * .0835, 750 - x * .0835]);
                for (const [px, py] of eitherSide) {
                    const [mx, my] = view.mini([x, y], [px, py], 300);
                    const scale = 600 / (16000 * .0835);
                    assert(Math.abs(mx - (150 + (u - 750 - py * .0835) * scale)) < 1e-6);
                    assert(Math.abs(my - (150 + (v - 750 + px * .0835) * scale)) < 1e-6);
                }
                counts[kind]++;
            }
            if (name === 'inferno' && room.moduleId === vault.module &&
                room.layerSha256.D === vault.source.sha256) {
                const [x, y] = transform(room, vault.escape.modulePosition);
                assert.equal(events[index++], [name, 'blue', Math.round(x), Math.round(y)].join('|'));
                counts.blue++;
            }
        }
        result.floors[name] = {rooms: floor.modules.length, counts, gaps};
    }
    assert.equal(index, events.length, 'Unexpected duplicate map points');
    return result;
}

function replay(directory) {
    const read = file => fs.readFileSync(path.join(directory, file));
    const primary = decodeSlot(read('DNDRoundPlan3744.sav'));
    const third = decodeSlot(read('DNDInfernoPlan3745.sav'));
    assert.equal(primary[0], 'DND3744.3');
    assert.equal(third[0], 'DND3745.I');
    assert.deepEqual(primary.slice(1, 4), third.slice(1, 4));
    const [, match, generation, digest] = primary;
    assert(/^[1-9]\d*$/.test(generation));
    const plan = JSON.parse(read('scene-plan-' + generation + '.json'));
    assert.equal(plan.sha256, digest);
    const name = 'DNDExitMap3745.sav';
    return review(plan, match, generation, fs.existsSync(path.join(directory, name)) ? decodeSlot(read(name)) : null);
}

if (require.main === module) {
    const runs = path.resolve(__dirname, '../../runtime/runs');
    const id = process.argv[2] || 'latest';
    const session = id === 'latest' ? fs.readdirSync(runs).filter(s => /^InventoryRoundtrip-\d+-\d+$/.test(s) &&
        fs.existsSync(path.join(runs, s, 'DNDInfernoPlan3745.sav'))).sort().at(-1) : id;
    assert(session, 'Supply a session containing both archived floor plans');
    console.log(JSON.stringify({session, ...replay(path.resolve(runs, session))}, null, 2));
}
module.exports = {review, replay};
