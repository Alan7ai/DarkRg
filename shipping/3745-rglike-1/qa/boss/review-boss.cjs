'use strict';
// node candidates/3745/qa/boss/review-boss.cjs latest  (or InventoryRoundtrip-YYYYMMDD-hhmmssfff)
// Only read archived round plans and actor observations. Never echo arbitrary log fields.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const grid = require('../../framework/core/grid.json');
const {center: worldCenter, three} = require('../../framework/layout/campaign.cjs');
const placements = require('./original-placements.json');
const runs = path.resolve(__dirname, '../../runtime/runs');
const session = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const doorStages = new Set(['already-ready', 'condition-restored', 'condition-missing']);
const diagnostics = new Set(['first-seen-dead', 'missing-ability-system', 'missing-boss-tag']);
const sceneStages = new Set(['scene-requested', 'scene-playing', 'scene-preserved']);
const missingScene = new Set(['scene-unavailable', 'scene-ambiguous']);
const catalog = placements.rooms.map(room => ({
    ...room, d: placements.sources.moduleRoot + room.package,
    classes: room.bosses.flatMap(b => ['Common', 'Elite'].map(grade =>
        'BP_' + b.spawner.split('_Monster_')[1] + '_' + grade + '_C')),
    gates: room.doors.map(d => 'BP_' + d.spawner.split('_Props_')[1] + '_C')
}));

function planRoom(rows, floor) {
    const start = floor === 'ruins' ? 4 : 29;
    const cells = rows.slice(start, start + 25).map(row => row.split('|'));
    assert(cells.every(c => c.length === 22 && /^[01]$/.test(c[12])));
    const bosses = cells.filter(c => c[12] === '1');
    assert.equal(bosses.length, 1);
    const cell = bosses[0], i = cells.indexOf(cell);
    const room = catalog.find(r => r.floor === floor && r.d === cell[2]);
    const [id, x, y, module, ...extra] = cell[0].split(':');
    assert(room && id === floor && module === room.module && !extra.length && /^[0-4]$/.test(x) && /^[0-4]$/.test(y));
    const center = cell.slice(4, 7).map(Number);
    assert(cell.slice(4, 7).every(s => /^-?\d+$/.test(s)));
    const spec = three.floors[floor];
    assert.deepEqual(center, worldCenter([Number(x), Number(y)], spec.grid, spec.pitch, spec.gridYaw));
    assert.deepEqual(center, [grid.origin[0] + i % grid.width * grid.cellCm,
        grid.origin[1] + Math.floor(i / grid.width) * grid.cellCm, grid.origin[2]]);
    return {room, center};
}

function vector(s) {
    const parts = /^X=(-?\d+(?:\.\d+)?) Y=(-?\d+(?:\.\d+)?) Z=(-?\d+(?:\.\d+)?)$/.exec(s);
    if (!parts) return null;
    const v = parts.slice(1).map(Number);
    return v.every(Number.isFinite) ? v : null;
}

function parse(line) {
    const [kind, ...pairs] = line.split(' | ');
    const fields = Object.create(null);
    for (const pair of pairs) {
        const i = pair.indexOf('='), key = pair.slice(0, i);
        if (i < 1 || key in fields) return null;
        fields[key] = pair.slice(i + 1);
    }
    return {kind, fields};
}

function actorClass(actor, room) {
    const match = /^(.+)\.([\w]+):PersistentLevel\.(BP_\w+_C)(?:_\d+)?$/.exec(actor);
    if (!match) return null;
    const [, level, map, cls] = match;
    // Some actors are spawned in the persistent world. Their position or the
    // manager's checked room + origin is required by the caller in either case.
    if (level.startsWith(placements.sources.moduleRoot)) {
        if (level.replace(/_LevelInstance_\d+$/, '') !== room.d || map !== path.posix.basename(room.d)) return null;
    } else if (!level.startsWith('/Game/') || level.includes('_LevelInstance_') ||
        path.posix.basename(level) !== map) return null;
    return cls;
}

function reviewRoom({room, center}, records) {
    const out = {
        floor: room.floor, module: room.module, package: room.package, center,
        candidateClasses: room.classes, observations: [], diagnostics: [], observedAlive: [], confirmedDeath: 'unknown',
        expectedDoors: room.doors.length, doorConditions: [], unlocked: 'unknown',
        scene: [], playback: room.sequence ? 'unknown' : 'not-applicable', rejectedNotes: 0
    };
    const actors = new Map(), doors = new Map();
    const ordinal = (map, key) => {
        if (!map.has(key)) map.set(key, map.size + 1);
        return map.get(key);
    };
    let bound = null;
    for (const {kind, fields: f} of records) {
        const note = kind === 'BossReward3745';
        if (note && f.room !== room.d) continue;
        if (note) out.rejectedNotes++;
        const time = Number(f.worldSeconds);
        if (f.phase !== (room.floor === 'ruins' ? '0' : '6') ||
            !/^\d+(?:\.\d+)?$/.test(f.worldSeconds) || !Number.isFinite(time)) continue;
        const cls = actorClass(f.actor, room);
        if (!note) {
            if (kind !== 'ActorEquipment3744' || f.state !== 'summary' ||
                cls !== f.class || !room.classes.includes(cls)) continue;
            const location = vector(f.location);
            if (!location || [0, 1].some(i => Math.abs(center[i] - location[i]) >= grid.cellCm / 2)) continue;
            out.observations.push({time, boss: ordinal(actors, f.actor), class: cls, location});
            continue;
        }
        const origin = vector(f.origin);
        if (!origin || !origin.every((v, i) => v === center[i])) continue;
        const stage = f.stage;
        if (diagnostics.has(stage) && room.classes.includes(cls)) {
            out.diagnostics.push({time, boss: ordinal(actors, f.actor), class: cls, stage});
        } else if (stage === 'observed-alive' && room.classes.includes(cls) && out.confirmedDeath === 'unknown') {
            bound = {actor: f.actor, time};
            out.observedAlive.push({time, boss: ordinal(actors, f.actor), class: cls});
        } else if (stage === 'confirmed-death' && bound && bound.actor === f.actor && time >= bound.time) {
            out.confirmedDeath = {time, boss: ordinal(actors, f.actor), class: cls};
            bound = null;
        } else if (out.confirmedDeath === 'unknown' || time < out.confirmedDeath.time) {
            continue;
        } else if (doorStages.has(stage) && room.gates.includes(cls)) {
            // BossKilled satisfies a prerequisite. The native interaction can still be locked.
            out.doorConditions.push({time, door: ordinal(doors, f.actor), class: cls, stage});
        } else if (room.sequence && (missingScene.has(stage) ||
            (sceneStages.has(stage) && cls === 'BP_LevelSequenceActor_C'))) {
            out.scene.push({time, stage});
            if (stage === 'scene-playing') out.playback = 'playing-at-check';
        } else continue;
        out.rejectedNotes--;
    }
    return out;
}

function reviewRound(plan, inferno, identity) {
    const [version, match, generation, digest] = plan;
    assert(version === 'DND3744.3' && /^[a-f0-9]{32}$/.test(match) && /^[1-9]\d{0,9}$/.test(generation) &&
        /^[a-f0-9]{64}$/.test(digest) && plan.length >= 54);
    const planned = [planRoom(plan, 'ruins'), planRoom(plan, 'crypt')];
    if (inferno) {
        assert(inferno[0] === 'DND3745.I' && inferno.length >= 54 && plan.slice(1, 29).every((v, i) => v === inferno[i + 1]));
        planned.push(planRoom(inferno, 'inferno'));
    }
    const records = (identity ?? []).map(parse).filter(r =>
        r && r.fields.match === match && r.fields.generation === generation);
    return {generation: Number(generation), identityRows: records.length, infernoPlan: !!inferno,
        rewardNotes: records.filter(r => r.kind === 'BossReward3745').length,
        rooms: planned.map(p => reviewRoom(p, records))};
}

function check(file, directory = false) {
    const stat = fs.lstatSync(file);
    assert((directory ? stat.isDirectory() : stat.isFile()) &&
        fs.realpathSync.native(file).toLowerCase() === file.toLowerCase());
    return stat;
}

function readRound(dir) {
    check(dir, true);
    const read = name => {
        const file = path.join(dir, name);
        if (!fs.existsSync(file)) return null;
        const before = check(file);
        assert(before.size > 0 && before.size <= 8 * 1024 * 1024);
        const bytes = fs.readFileSync(file), after = check(file);
        assert(bytes.length === before.size && before.size === after.size &&
            before.mtimeMs === after.mtimeMs && before.ino === after.ino);
        return decodeSlot(bytes);
    };
    const plan = read('DNDRoundPlan3744.sav');
    if (!plan) return null;
    assert(/^[a-f0-9]{32}$/.test(plan[1]) && /^[1-9]\d{0,9}$/.test(plan[2]));
    return reviewRound(plan, read('DNDInfernoPlan3745.sav'), read('actor-identity-' + plan[2] + '-' + plan[1] + '.sav'));
}

function review(name = 'latest') {
    check(runs, true);
    if (name === 'latest') name = fs.readdirSync(runs).filter(n => session.test(n)).sort().at(-1);
    assert(session.test(name));
    const dir = path.join(runs, name);
    check(dir, true);
    const subdirs = fs.readdirSync(dir).filter(n => /^round-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(n));
    const rounds = [dir, ...subdirs.map(n => path.join(dir, n))].map(readRound).filter(Boolean);
    return {session: name, rounds: rounds.sort((a, b) => a.generation - b.generation)};
}

if (require.main === module) {
    try { console.log(JSON.stringify(review(process.argv[2]), null, 2)); }
    catch {
        console.error('Cannot verify archived 3745 boss records. Use latest or an exact InventoryRoundtrip directory name.');
        process.exitCode = 1;
    }
}
module.exports = {reviewRound, review};
