'use strict';
// The timeline samples cumulative counters and the last read, not a log of awards.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {sources, rooms: catalog} = require('../boss/original-placements.json');
const floors = [null, 'ruins', 'crypt', 'inferno'];
const counters = ['localRequests', 'initial3', 'initial5', 'initial6', 'initial9',
    'initialOther', 'remainingReads', 'zeroReads'];

function decodeCounts(value) {
    if (typeof value !== 'string' || value.length !== 24) return null;
    const bytes = Buffer.from(value, 'base64');
    if (bytes.length !== 16 || bytes.toString('base64') !== value) return null;
    const totals = Object.fromEntries(counters.map((key,i) => [key, bytes[i]]));
    if (totals.zeroReads > totals.remainingReads) return null;
    const number = bytes.readUInt32LE(8), high = bytes.readUInt32LE(12);
    const sequence = high >>> 20, raw = (high >>> 10) & 255;
    if (!sequence) return number || high ? null : {totals, read: null};
    const floor = floors[(high >>> 18) & 3];
    if (!floor || !totals.remainingReads || (raw > 9 && raw < 254) ||
        (raw <= 9 && !(high & (1 << raw))) ||
        (totals.remainingReads < 255 && sequence > totals.remainingReads)) return null;
    const seen = Array.from({length:10}, (_,i) => i).filter(i => high & (1 << i));
    const remaining = raw === 255 ? -1 : raw === 254 ? 'abnormal' : raw;
    return {totals, read:{floor, suffix:number ? number - 1 : null, sequence, seen, remaining}};
}

// Resolve the boss pile only within its planned room, floor and round. Multiple
// instances or an unnumbered actor do not give a unique join to the timeline.
function bossPiles(lines, match, generation, rooms) {
    const planned = new Map();
    for (const room of rooms) {
        if (!catalog.some(r => r.hoard01_9 && room.floor === r.floor && room.package === r.package)) continue;
        planned.set(sources.moduleRoot + room.package, {...room, actors:new Set()});
    }
    for (const line of lines) {
        const [kind, ...pairs] = line.split(' | ');
        if (kind !== 'TreasureHoard3745') continue;
        const f = Object.create(null);
        for (const pair of pairs) {
            const i = pair.indexOf('=');
            if (i < 1 || Object.hasOwn(f, pair.slice(0,i))) break;
            f[pair.slice(0,i)] = pair.slice(i+1);
        }
        const room = planned.get(f.room);
        if (!room || Object.keys(f).length !== pairs.length || f.match !== match ||
            f.generation !== String(generation) || f.phase !== '6' || f.count !== '1' ||
            !/^(observed-neutral|observed-off|initialized-off|native-on|activation-requested|activated|already-on-before-kill)$/.test(f.stage)) continue;
        const origin = /^X=(-?\d+(?:\.\d+)?) Y=(-?\d+(?:\.\d+)?) Z=(-?\d+(?:\.\d+)?)$/.exec(f.origin);
        if (!origin || !room.center.every((v,i) => v === Number(origin[i+1]))) continue;
        if (/:PersistentLevel\.BP_Hoard01_N_C(?:_(?:0|[1-9]\d{0,9}))?$/.test(f.actor)) room.actors.add(f.actor);
    }
    const piles = {};
    for (const {actors, floor} of planned.values()) {
        const suffix = actors.size === 1 && /_C_(\d+)$/.exec([...actors][0]);
        piles[floor] = suffix && +suffix[1] < 0xffffffff ? +suffix[1] : null;
    }
    return piles;
}

function summarizeCounts(rows, lines, match, generation, rooms) {
    const bossSuffixes = bossPiles(lines, match, generation, rooms);
    const actors = new Map();
    let totals = null, samples = 0, rejected = 0, last = null, missed = 0;
    for (const row of rows) {
        const g = row?.grades;
        if (g?.matchKey !== match || g.generation !== Number(generation) || !Object.hasOwn(g,'hoard3745')) continue;
        const snapshot = decodeCounts(g.hoard3745);
        if (!snapshot || (totals && counters.some(k => snapshot.totals[k] < totals[k]))) {
            rejected++;
            continue;
        }
        const read = snapshot.read;
        if (last && (!read || read.sequence < last.sequence ||
            (read.sequence === last.sequence && JSON.stringify(read) !== JSON.stringify(last)))) {
            rejected++;
            continue;
        }
        samples++;
        totals = snapshot.totals;
        if (!read || read.sequence === last?.sequence) continue;
        const {floor, suffix, sequence, remaining, seen} = read;
        missed += sequence - (last?.sequence ?? 0) - 1;
        last = read;
        const key = floor + '/' + (suffix ?? 'unknown-' + sequence);
        if (!actors.has(key)) {
            const role = suffix === null ? 'unverified' : floor === 'ruins' ? 'other' :
                bossSuffixes[floor] == null ? 'unverified' : bossSuffixes[floor] === suffix ? 'boss' : 'other';
            actors.set(key, {floor, suffix, role, seen:[], readings:[]});
        }
        const actor = actors.get(key);
        actor.seen = [...new Set([...actor.seen, ...seen])].sort((a,b) => a-b);
        actor.readings.push({sequence, remaining});
    }
    return {status:!totals || !Object.values(totals).some(Boolean) ? 'unverified' : rejected ? 'partial' : 'observed',
        samples, rejected, totals, saturated:counters.filter(k => totals?.[k] === 255),
        missed, bossSuffixes, actors:[...actors.values()], loot:'unverified'};
}

function reviewCounts(dir, lines, match, generation, rooms) {
    const file = path.join(dir,'registry-timeline.jsonl');
    const rows = [];
    const before = fs.lstatSync(file, {throwIfNoEntry:false});
    if (before) {
        assert(before.isFile() && before.size <= 16 * 1024 * 1024 &&
            fs.realpathSync.native(file).toLowerCase() === file.toLowerCase());
        const bytes = fs.readFileSync(file), after = fs.lstatSync(file);
        assert(bytes.length === before.size && after.size === before.size &&
            before.mtimeMs === after.mtimeMs && before.ino === after.ino);
        for (const line of bytes.toString().split(/\r?\n/)) {
            if (line.trim()) rows.push(JSON.parse(line));
        }
    }
    return summarizeCounts(rows, lines, match, generation, rooms);
}

module.exports = {decodeCounts, summarizeCounts, reviewCounts};
