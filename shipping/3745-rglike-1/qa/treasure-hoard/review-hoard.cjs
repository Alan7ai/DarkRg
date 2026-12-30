'use strict';
// Read only archived 3745 rounds. A GAS result cannot establish F prompt,
// successful looting, exact grade chosen at runtime, or inventory settlement.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {reviewRound} = require('../boss/review-boss.cjs');
const {reviewCounts} = require('./review-counts.cjs');
const {sources, rooms} = require('../boss/original-placements.json');
const paths = new Map(rooms.filter(r => r.hoard01_9).map(r => [r.floor, sources.moduleRoot + r.package]));
const stages = new Set(['observed-off', 'observed-neutral', 'initialized-off', 'initialization-unconfirmed',
    'already-on-before-kill', 'precondition-changed',
    'native-on', 'unknown-state', 'unbound', 'activation-requested', 'activated', 'unconfirmed',
    'missing-class', 'not-unique', 'missing-asc', 'placement-mismatch']);

function inspect(lines, match, generation, boss) {
    const observations = [];
    let rejected = 0, requests = 0, locked, requested, observedOff = false, disarmed = false;
    const floor = boss?.floor ?? 'inferno';
    const room = paths.get(floor);
    const killed = boss?.confirmedDeath?.time;
    for (const line of lines) {
        const [type, ...pairs] = line.split(' | ');
        if (type !== 'TreasureHoard3745') continue;
        const fields = Object.create(null);
        for (const pair of pairs) {
            const i = pair.indexOf('=');
            if (i < 1 || Object.hasOwn(fields, pair.slice(0, i))) break;
            fields[pair.slice(0, i)] = pair.slice(i+1);
        }
        if (fields.match !== match || fields.generation !== generation) continue;
        if (fields.room !== room && [...paths.values()].includes(fields.room)) continue;
        rejected++;
        const {stage, actor, origin, worldSeconds, count} = fields;
        if (!boss || !room || fields.phase !== '6' || fields.room !== room || !stages.has(stage) ||
            Object.keys(fields).length !== pairs.length || !/^\d+(?:\.\d+)?$/.test(worldSeconds) ||
            !/^\d{1,4}$/.test(count)) continue;
        const center = /^X=(-?\d+(?:\.\d+)?) Y=(-?\d+(?:\.\d+)?) Z=(-?\d+(?:\.\d+)?)$/.exec(origin);
        if (!center || !boss.center.every((v,i) => Number(center[i+1]) === v)) continue;
        const time = Number(worldSeconds);
        if (!Number.isFinite(time)) continue;
        const row = {time, stage, count:Number(count)};
        if (actor) {
            if (!/:PersistentLevel\.BP_Hoard01_N_C(?:_\d+)?$/.test(actor)) continue;
            for (const key of ['on', 'off', 'collision', 'hasOn', 'hasOff']) {
                if (/^(true|false)$/i.test(fields[key])) row[key] = fields[key].toLowerCase() === 'true';
            }
        }
        if (stage === 'observed-neutral' || stage === 'observed-off' || stage === 'initialized-off') {
            const neutral = stage === 'observed-neutral';
            if (!actor || (locked && actor !== locked) || disarmed || requested ||
                (stage === 'initialized-off' && !locked) || (neutral && locked) ||
                row.count !== 1 || row.on !== false || row.off !== !neutral ||
                (!locked && killed !== undefined && time > killed)) continue;
            locked = actor;
            observedOff = !neutral;
        }
        if (['already-on-before-kill', 'precondition-changed', 'native-on', 'unknown-state'].includes(stage))
            disarmed = true;
        if (stage === 'activation-requested') {
            requests++;
            if (!actor || actor !== locked || !(time >= killed) || requests !== 1 || disarmed ||
                row.count !== 1 || row.on !== false || typeof row.off !== 'boolean' ||
                (observedOff && !row.off)) continue;
            requested = actor;
        }
        if (stage === 'activated' && (!actor || actor !== requested || !row.on)) continue;
        observations.push(row);
        rejected--;
    }
    return {floor, generation:Number(generation), death:killed ?? 'unknown', observations, requests,
        rejected, prompt:'unverified', loot:'unverified'};
}

function check(file, directory = false) {
    const stat = fs.lstatSync(file);
    assert((directory ? stat.isDirectory() : stat.isFile()) &&
        fs.realpathSync.native(file).toLowerCase() === file.toLowerCase());
    return stat;
}

function review(name = 'latest') {
    const runs = path.resolve(__dirname, '../../runtime/runs');
    check(runs, true);
    const pattern = /^InventoryRoundtrip-\d{8}-\d{9}$/;
    if (name === 'latest') name = fs.readdirSync(runs).filter(n => pattern.test(n)).sort().at(-1);
    assert(pattern.test(name));
    const root = path.join(runs, name);
    check(root, true);
    const dirs = fs.readdirSync(root).filter(n => /^round-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(n));
    const rounds = [];
    for (const dir of [root, ...dirs.map(n => path.join(root,n))]) {
        check(dir, true);
        const read = name => {
            const file = path.join(dir,name);
            if (!fs.existsSync(file)) return null;
            const before = check(file);
            assert(before.size > 0 && before.size <= 8 * 1024 * 1024);
            const bytes = fs.readFileSync(file), after = check(file);
            assert(bytes.length === before.size && before.size === after.size &&
                before.mtimeMs === after.mtimeMs && before.ino === after.ino);
            return decodeSlot(bytes);
        };
        const plan = read('DNDRoundPlan3744.sav');
        if (!plan) continue;
        const [,match,generation] = plan;
        assert(/^[a-f0-9]{32}$/.test(match) && /^[1-9]\d{0,9}$/.test(generation));
        const lines = read('actor-identity-' + generation + '-' + match + '.sav') ?? [];
        const result = reviewRound(plan, read('DNDInfernoPlan3745.sav'), lines);
        rounds.push({generation:Number(generation), counts:reviewCounts(dir, lines, match, generation, result.rooms),
            rooms:result.rooms.filter(r => paths.has(r.floor))
            .map(r => inspect(lines, match, generation, r))});
    }
    return {session:name, rounds:rounds.sort((a,b) => a.generation - b.generation)};
}

if (require.main === module) {
    try { console.log(JSON.stringify(review(process.argv[2]), null, 2)); }
    catch { console.error('Cannot verify archived 3745 hoard records.'); process.exitCode = 1; }
}
module.exports = {inspect, review};
