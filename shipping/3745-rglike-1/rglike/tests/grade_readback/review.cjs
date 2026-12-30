'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {gradeReport} = require('../../../framework/evidence/grades3744.cjs');
const {SOURCE_NAMES} = require('../../../framework/generation/grades.cjs');
const {format, readDeck} = require('../../core/plan.cjs');
const {targets, lootGroup, roguelikeCatalog} = require('./catalog.cjs');
const {buildClientGrades} = require('../../../framework/generation/client-grades.cjs');
const nightmare = require('../../ruins/nightmare.json').floors;
const mapHash = createHash('sha256').update(JSON.stringify(nightmare)).digest('hex');

const floors = Object.keys(targets);
const bytesPerFloor = 776;
const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const matchKeyFor = id => createHash('sha256').update(id).digest('hex').slice(0, 32);

function ordinary(file, stat, directory = false) {
    const compare = process.platform === 'win32' ? value => value.toLowerCase() : value => value;
    return !stat.isSymbolicLink() && (directory ? stat.isDirectory() : stat.isFile()) &&
        compare(fs.realpathSync.native(file)) === compare(file);
}

function read(directory, name) {
    const file = path.join(directory, name);
    const before = fs.lstatSync(file, {throwIfNoEntry: false});
    if (!before) return null;
    assert(ordinary(file, before) && before.size > 0 && before.size <= 16 * 1024 ** 2);
    const bytes = fs.readFileSync(file);
    const after = fs.lstatSync(file);
    assert(ordinary(file, after) && bytes.length === before.size && before.size === after.size &&
        before.mtimeMs === after.mtimeMs && before.ino === after.ino && before.dev === after.dev);
    return bytes;
}

function decodeFrame(value, length) {
    if (typeof value !== 'string') return null;
    const frame = Buffer.from(value, 'base64');
    return frame.length === length && frame.toString('base64') === value ? frame : null;
}

function cumulative(current, previous, namedSlots) {
    for (let slot = 0; slot < bytesPerFloor / 4; slot++) {
        const now = current.readUInt32LE(4 * slot);
        const before = previous?.readUInt32LE(4 * slot) ?? 0;
        if (slot >= namedSlots && slot < 192 && now) return false;
        if ((now >>> 16) < (before >>> 16)) return false;
        if (before && (now & 65535) !== (before & 65535) && (now & 65535) !== 65535) return false;
    }
    return true;
}

function countCalls(records, target) {
    const band = target >= 3021 ? 'high' : 'normal';
    const counts = {[band]: 0, deviation: 0, mixedOrInvalid: 0, nativeFixed: 0,
        deviatingResources: 0, saturatedResources: 0};
    for (const record of records) {
        if (record.calls === 65535) counts.saturatedResources++;
        if (record.grade === 0) counts.nativeFixed += record.calls;
        else if (record.actual === target) counts[band] += record.calls;
        else if (record.actual === null) counts.mixedOrInvalid += record.calls;
        else {
            counts.deviation += record.calls;
            counts.deviatingResources++;
        }
    }
    return counts;
}

function nightmareReport(bitmap, decoded, trusted) {
    const observed = [], unresolved = [];
    let index = 0;
    for (const floor of floors) {
        const records = new Map(decoded.floors[floor].resources.map(row => [row.id, row]));
        for (const id of nightmare[floor]) {
            const bit = index++;
            const marked = Boolean(bitmap?.[bit >> 3] & (1 << (bit % 8)));
            const record = records.get(id);
            if (!marked && !record) continue;
            const grade = targets[floor] + 1000;
            if (trusted && marked && record?.actual === grade && record.grade === grade) {
                observed.push({floor, id, bit, dedicatedGrade: grade + 4300});
            } else unresolved.push({floor, id, bit});
        }
    }
    assert.equal(index, 64);
    // A bit proves at least one invocation, never a count, spawn or kill.
    return {status: !observed.length ? 'unknown' : unresolved.length ? 'partial' : 'observed',
        observed, unresolved, scope: 'distinct-selector-invocations-only'};
}

function reviewTimeline(plan, timeline, catalog) {
    const scope = 'archived-selector-counters';
    const tier = plan.tier === undefined ? 1 : plan.tier;
    if (![1,2,3].includes(tier) || (plan.dungeonDifficulty === 'normal' && tier !== 1))
        return {scope, status: 'unknown-mode', floors: null};
    const expected = tier === 1 ? roguelikeCatalog() : buildClientGrades();
    if (catalog?.catalogHash !== expected.catalogHash ||
        JSON.stringify(catalog.resources) !== JSON.stringify(expected.resources) ||
        !floors.every(floor => SOURCE_NAMES.every(source =>
            catalog.settings?.[floor]?.[source] === expected.settings[floor][source]))) {
        return {scope, status: 'catalog-mismatch', floors: null};
    }
    const samples = {matched: 0, inferno: 0, foreignRound: 0, foreignCatalog: 0, withoutGrades: 0, malformed: 0};
    const previous = {};
    let bitmap, disputed = false;
    const valid = [];
    for (const row of timeline) {
        if (!row?.grades) { samples.withoutGrades++; continue; }
        const {grades} = row;
        if (typeof row.matchId !== 'string' || !uuid.test(row.matchId) || matchKeyFor(row.matchId) !== plan.matchKey ||
            row.round !== plan.generation || grades.matchKey !== plan.matchKey || grades.generation !== plan.generation) {
            samples.foreignRound++;
            continue;
        }
        if (grades.catalog !== catalog.catalogHash.slice(0, 8)) {
            samples.foreignCatalog++;
            continue;
        }
        if (grades.rglTierConflict3745 || (tier > 1 ? grades.rglTier3745 !== tier :
            ![undefined, 0, 1].includes(grades.rglTier3745))) {
            disputed = true;
            samples.malformed++;
            continue;
        }
        const base = decodeFrame(grades.observations, 2 * bytesPerFloor);
        const third = decodeFrame(grades.infernoObservations, bytesPerFloor);
        if (!base || (grades.infernoObservations != null && !third)) { samples.malformed++; continue; }
        const parts = {ruins: base.subarray(0, bytesPerFloor), crypt: base.subarray(bytesPerFloor)};
        if (third) parts.inferno = third;
        if (!Object.entries(parts).every(([floor, frame]) =>
            cumulative(frame, previous[floor], catalog.resources[floor].length))) {
            samples.malformed++;
            continue;
        }
        if (tier === 3) {
            const next = decodeFrame(grades.nightmare3745, 8);
            if (!next || grades.nightmareMap3745 !== mapHash ||
                bitmap?.some((byte, i) => (next[i] & byte) !== byte)) disputed = true;
            else bitmap = next;
        }
        Object.assign(previous, parts);
        samples.matched++;
        if (third) samples.inferno++;
        valid.push(row);
    }
    if (!valid.length) {
        const status = samples.malformed ? 'invalid-samples' : samples.foreignCatalog ? 'catalog-mismatch' : 'no-matching-sample';
        return {scope, status, samples, floors: null};
    }
    const decoded = gradeReport({...plan, order: floors}, valid, catalog, true);
    assert.equal(decoded.samples, valid.length);
    const reports = {};
    let deviation = false, mixed = false;
    let partial = samples.foreignCatalog > 0 || samples.malformed > 0;
    for (const floor of floors) {
        if (!previous[floor]) { reports[floor] = null; partial = true; continue; }
        const record = decoded.floors[floor];
        const target = targets[floor] + (tier > 1 ? 1000 : 0);
        const sources = {};
        for (const source of SOURCE_NAMES) {
            const records = record.resources.filter(entry => entry.source === source);
            const counts = countCalls(records, target);
            // In T3 a matched spawn counter retains the high-roller band
            // even when the dedicated selector grade was used.
            const measured = tier === 3 && source === 'monster' ? 'catalogBands' : 'actual';
            const summary = sources[source] = {target, ...counts, [measured]: record.sources[source].actual};
            if (!['monster', 'boss'].includes(source)) {
                summary.lootGroups = countCalls(records.filter(entry => lootGroup(entry.id)), target);
            }
            deviation ||= counts.deviation > 0;
            mixed ||= counts.mixedOrInvalid > 0;
            partial ||= !(summary.lootGroups ?? summary)[tier > 1 ? 'high' : 'normal'];
        }
        partial ||= Object.values(record.unclassified).some(entry => entry.calls > 0);
        if (plan.dungeonDifficulty === 'normal' || tier > 1) {
            for (const entry of Object.values(record.unclassified)) {
                if (!entry.calls) continue;
                mixed ||= entry.actual === null;
                deviation ||= entry.actual !== null && entry.actual !== target;
            }
        }
        reports[floor] = {target, sources, unclassified: record.unclassified};
    }
    const special = tier === 3 ? nightmareReport(bitmap, decoded,
        !disputed && !samples.malformed && !samples.foreignCatalog) : null;
    partial ||= disputed || (special && special.status !== 'observed');
    const status = deviation ? 'deviation' : mixed ? 'mixed-or-invalid' : partial ? 'partial' : 'observed';
    return {scope, status, samples, floors: reports, ...(special ? {nightmare: special} : {})};
}

// Whole-floor rounds and Roguelike share the normal selector table. Only
// the gate and its numbered publication identify which game was played.
function wholeFloorPlan(directory, gate) {
    const [mode, matchKey, serial, digest] = gate;
    assert(mode === 'DND3744.3' && /^[1-9]\d{0,9}$/.test(serial) && /^[a-f0-9]{32}$/.test(matchKey));
    const subround = /^round-(.*)$/.exec(path.basename(directory));
    const session = subround ? path.dirname(directory) : directory;
    if (subround) assert(uuid.test(subround[1]) && matchKeyFor(subround[1]) === matchKey);
    const get = (name, ext = 'json') => read(session, name + '-' + serial + '.' + ext);
    const json = name => JSON.parse(get(name)?.toString('utf8').replace(/^\uFEFF/, '') ?? 'null');
    const prepared = json('prepared-source'), plan = json('dungeon-plan');
    const layout = get('layout-source', 'bin');
    const marker = layout?.length === 256 && layout.readUInt32LE(52) === targets.ruins;
    if (!marker && prepared?.dungeonDifficulty !== 'normal' && plan?.dungeonDifficulty !== 'normal') return null;
    assert(prepared?.dungeonDifficulty === 'normal' && prepared.roundMode === undefined &&
        prepared.sourceGeneration === +serial && prepared.binding.runId === path.basename(session) &&
        uuid.test(prepared.matchId) && matchKeyFor(prepared.matchId) === matchKey);
    assert(plan?.dungeonDifficulty === 'normal' && plan.matchKey === matchKey && plan.generation === +serial);
    assert(marker && layout.toString('ascii', 0, 8) === 'DLAYOUT2' &&
        layout.readBigUInt64LE(16) === BigInt(serial) && layout.toString('hex', 24, 40) === matchKey);
    const check = json('plan-check');
    assert(check?.matchKey === matchKey && check.planHash === digest);
    return plan;
}

function reviewArchive(input) {
    const directory = path.resolve(input);
    assert(ordinary(directory, fs.lstatSync(directory), true));
    const scope = 'archived-selector-counters';
    const absent = name => ({scope, status: 'archive-incomplete', missing: name, floors: null});
    const gate = read(directory, 'DNDRoundPlan3744.sav');
    if (!gate) return absent('DNDRoundPlan3744.sav');
    const events = decodeSlot(gate);
    const [mode, matchKey, generation, planDigest] = events;
    if (mode === 'DND3744.3') {
        const plan = wholeFloorPlan(directory, events);
        if (!plan) return {scope, status: 'ordinary-round', floors: null};
        return {mode: 'whole-floor', dungeonDifficulty: 'normal', generation: plan.generation,
            ...readCounters(directory, plan, absent)};
    }
    if (mode !== format.mode) return {scope, status: 'unknown-mode', floors: null};
    assert(/^[a-f0-9]{32}$/.test(matchKey) && /^[1-9]\d{0,9}$/.test(generation) && /^[a-f0-9]{64}$/.test(planDigest));
    const subround = /^round-(.*)$/.exec(path.basename(directory));
    if (subround) assert(uuid.test(subround[1]) && matchKey === matchKeyFor(subround[1]));
    const deckName = `${format.name}.sav`;
    const deckFile = read(directory, deckName);
    if (!deckFile) return absent(deckName);
    const deck = readDeck(decodeSlot(deckFile));
    assert(deck.matchKey === matchKey && deck.generation === Number(generation) && deck.planDigest === planDigest);
    assert(deck.stages.every((stage, i) => stage.floor === floors[Math.floor(i / 5)]));
    return {mode: 'rglike', tier: deck.tier, generation: deck.generation, ...readCounters(directory, deck, absent)};
}

function readCounters(directory, deck, absent) {
    const catalog = read(directory, 'grade-catalog.json');
    if (!catalog) return absent('grade-catalog.json');
    const timeline = read(directory, 'registry-timeline.jsonl');
    if (!timeline) return absent('registry-timeline.jsonl');
    const utf8 = bytes => bytes.toString('utf8').replace(/^\uFEFF/, '');
    const records = utf8(timeline).trim().split(/\r?\n/).map(row => JSON.parse(row));
    return reviewTimeline(deck, records, JSON.parse(utf8(catalog)));
}

if (require.main === module) {
    try {
        assert.equal(process.argv.length, 3);
        const report = reviewArchive(process.argv[2]);
        console.log(JSON.stringify(report, null, 2));
        if (['deviation', 'mixed-or-invalid', 'unknown-mode', 'catalog-mismatch', 'invalid-samples'].includes(report.status)) {
            process.exitCode = 1;
        }
    } catch {
        console.error('Cannot review the selected archive. Usage: node review.cjs <one round archive directory>');
        process.exitCode = 1;
    }
}

module.exports = {reviewArchive, reviewTimeline, wholeFloorPlan};
