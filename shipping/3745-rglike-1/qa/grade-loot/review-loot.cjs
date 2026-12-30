'use strict';
// node candidates/3745/qa/grade-loot/review-loot.cjs latest [--detail]
// Archived cumulative selector counters only. Static group rows are not item rolls.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {gradeReport} = require('../../framework/evidence/grades3744.cjs');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const index = require('../../framework/generation/loot-grades.json');
const sources = ['drop', 'chest', 'ground', 'treasure', 'corpse', 'destructible'];
const runs = path.resolve(__dirname, '../../runtime/runs');
const session = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const sha = value => createHash('sha256').update(value).digest('hex');
const {wholeFloorPlan} = require('../../rglike/tests/grade_readback/review.cjs');
const {roguelikeCatalog} = require('../../rglike/tests/grade_readback/catalog.cjs');

function read(file, limit = 16) {
    const stat = fs.lstatSync(file);
    assert(stat.isFile() && stat.size > 0 && stat.size <= limit * 1024 ** 2 &&
        fs.realpathSync.native(file).toLowerCase() === file.toLowerCase());
    const data = fs.readFileSync(file), after = fs.lstatSync(file);
    assert(data.length === stat.size && stat.size === after.size && stat.ino === after.ino && stat.mtimeMs === after.mtimeMs);
    return data;
}

function loadAssets() {
    const bytes = read(path.resolve(__dirname, '../../../..', index.source), 128);
    assert(sha(bytes) === index.sha256);
    const groups = new Map(), rates = new Map();
    for (const {data} of JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, ''))) {
        if (data?.Type === 'DCLootDropGroupDataAsset')
            groups.set(data.Name.toLowerCase(), data.Properties.LootDropGroupItemArray);
        if (data?.Type === 'DCLootDropRateDataAsset')
            rates.set((data.Package + '.' + data.Name).toLowerCase(), data.Properties.LootDropRateItemArray);
    }
    return {groups, rates};
}

// Match multisets within one group. Identical names and identical numerical
// weights are separate comparisons. A shared table is not a grade mismatch.
function compareRows(items, rates) {
    if (!items?.length) return null;
    const select = grade => items.filter(r => (r.DungeonGrade ?? 0) === grade);
    const high = select(3023), normal = select(2023), zero = select(0);
    const names = new Map(), weights = new Map(), reusedTables = new Set();
    const add = (map, key) => map.set(key, (map.get(key) ?? 0) + 1);
    const take = (map, key) => {
        if (!map.get(key)) return 0;
        map.set(key, map.get(key) - 1);
        return 1;
    };
    function signature(row) {
        const loot = row['LootDropId[1]'].AssetPathName.toLowerCase();
        const rate = row['LootDropRateId[2]'].AssetPathName;
        const count = row['LootDropCount[3]'];
        const table = rates.get(rate.toLowerCase());
        const values = table?.map(r => [r.LuckGrade, r['DropRate[1]']]);
        return {rate, name: JSON.stringify([loot, count, rate.toLowerCase()]),
            weights: values?.length ? JSON.stringify([loot, count, values]) : null};
    }
    for (const row of normal) {
        const s = signature(row);
        add(names, s.name);
        if (s.weights) add(weights, s.weights);
    }
    const stats = {gradeZero: zero.length, normal: normal.length, high: high.length, sameRowAsNormal: 0,
        sameWeightsAsNormal: 0, missingRate: 0, otherGradeRateName: 0};
    for (const row of high) {
        const s = signature(row);
        stats.sameRowAsNormal += take(names, s.name);
        if (s.weights) stats.sameWeightsAsNormal += take(weights, s.weights);
        else stats.missingRate++;
        if (/_\d{4}$/.test(s.rate) && !s.rate.endsWith('_3023')) {
            stats.otherGradeRateName++;
            reusedTables.add(s.rate.split('.').at(-1));
        }
    }
    return {fixedOnly: zero.length === items.length, stats, reusedTables: [...reusedTables]};
}

function audit(plan, timeline, catalog, assets, detail = false) {
    const target = plan.dungeonDifficulty === 'normal' ? 2023 : 3023;
    const band = target === 2023 ? 'normal' : 'high';
    assert(sha(JSON.stringify(catalog.resources)) === catalog.catalogHash);
    const matches = timeline.filter(t => t.round === plan.generation && t.grades?.generation === plan.generation &&
        t.grades.matchKey === plan.matchKey && t.grades.catalog === catalog.catalogHash.slice(0, 8));
    const valid = (text, length) => typeof text === 'string' && Buffer.from(text, 'base64').length === length &&
        Buffer.from(text, 'base64').toString('base64') === text;
    const complete = matches.filter(t => valid(t.grades.observations, 1552) && valid(t.grades.infernoObservations, 776));
    const counters = complete.map(t => Buffer.from(t.grades.infernoObservations, 'base64'));
    const rules = catalog.resources.inferno;
    assert(rules.length <= 192 && new Set(rules.map(r => r.id.toLowerCase())).size === rules.length);
    for (let i = 0; i < counters.length; i++) {
        for (let slot = 0; slot < 194; slot++) {
            const word = counters[i].readUInt32LE(4 * slot);
            const before = i ? counters[i - 1].readUInt32LE(4 * slot) : 0;
            assert((word >>> 16) >= (before >>> 16), 'Cumulative count decreased');
            if (slot >= rules.length && slot < 192) assert(!word, 'Unknown catalog slot');
            if (before) assert((word & 65535) === (before & 65535) || (word & 65535) === 65535,
                'Inconsistent cumulative grade');
        }
    }
    // The shared decoder takes the latest cumulative frame. Never sum consecutive snapshots.
    const last = gradeReport(plan, complete, catalog, true).floors?.inferno;
    const observations = new Map(last?.resources.map(r => [r.id, r]));
    // Newer catalogs share source labels between prop spawners and loot groups.
    // Filter only after decoding the full archived slot order, never reindex it.
    const lootRules = rules.filter(r => /^id_lootdropgroup_\w+$/i.test(r.id));
    const bySource = {}, groups = [], observedRows = {}, reusedTables = {}, unobserved = [];
    const totals = {named: 0, fixed: 0, unclassified: 0, [band]: 0, other: 0, mixedOrInvalid: 0, saturatedSlots: 0};
    function count(record) {
        if (!record?.calls) return;
        if (record.calls === 65535) totals.saturatedSlots++;
        if (record.actual === null) totals.mixedOrInvalid += record.calls;
        else if (record.actual === target) totals[band] += record.calls;
        else totals.other += record.calls;
    }
    for (const source of sources) {
        const summary = bySource[source] = {configured: catalog.settings.inferno[source],
            groups: 0, observedGroups: 0, calls: 0, [band]: 0, fixedCalls: 0};
        for (const rule of lootRules.filter(r => r.source === source)) {
            const record = observations.get(rule.id);
            const comparison = compareRows(assets.groups.get(rule.id.toLowerCase()), assets.rates);
            const calls = record?.calls ?? 0, actual = record?.actual ?? null;
            const fixed = rule.grade === 0;
            summary.groups++;
            if (!calls) unobserved.push(rule.id);
            else {
                summary.observedGroups++;
                summary.calls += calls;
                if (fixed) {
                    summary.fixedCalls += calls;
                    totals.fixed += calls;
                } else {
                    totals.named += calls;
                    count(record);
                    if (actual === target) summary[band] += calls;
                }
                for (const [key, n] of Object.entries(comparison?.stats ?? {}))
                    observedRows[key] = (observedRows[key] ?? 0) + n;
                for (const name of comparison?.reusedTables ?? []) (reusedTables[name] ??= []).push(rule.id);
            }
            groups.push({...rule, calls, actual, comparison});
        }
    }
    const fallback = last?.unclassified.loot ?? {calls: 0, actual: null};
    totals.unclassified = fallback.calls;
    count(fallback);
    const sampled = totals.named + totals.unclassified;
    return {
        generation: plan.generation, target, planGrade: plan.inferno.levels.nativeDungeonGrade,
        matchingSnapshots: matches.length, completeInfernoSnapshots: complete.length,
        malformedSnapshots: matches.filter(r => r.grades.infernoObservations != null).length - complete.length,
        status: totals.other ? 'other-grade-observed' : totals.mixedOrInvalid ? 'mixed-or-invalid' :
            sampled ? 'all-observed-nonfixed-' + target : 'unknown',
        totals, fallback, bySource, catalogGroups: groups.length, sampledGroups: groups.length - unobserved.length,
        unobserved, fixedGroups: groups.filter(r => !r.grade).map(r => r.id),
        withoutAssetEvidence: groups.filter(r => !r.comparison || (r.grade ? !r.comparison.stats[band] :
            !r.comparison.fixedOnly)).map(r => r.id),
        nonTargetRules: groups.filter(r => r.grade && r.grade !== target).map(r => r.id),
        observedGroupStaticRows: observedRows, reusedTables,
        scope: 'Selector arguments only. Grade-zero and shared rows are static counts, once per sampled group. ' +
            'Unclassified calls have no group ID. Actual rows rolled, item rarity and unseen calls are unknown.',
        ...(detail ? {groups} : {})
    };
}

function review(name = 'latest', detail = false, round = undefined) {
    if (name === 'latest') name = fs.readdirSync(runs).filter(n => session.test(n)).sort().at(-1);
    assert(session.test(name));
    const sessionDir = path.join(runs, name);
    if (round !== undefined) assert(/^round-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(round));
    const directory = round ? path.join(sessionDir, round) : sessionDir;
    const get = file => read(path.join(directory, file));
    const publication = file => read(path.join(sessionDir, file));
    const slot = decodeSlot(get('DNDInfernoPlan3745.sav'));
    const base = decodeSlot(get('DNDRoundPlan3744.sav'));
    assert(slot[0] === 'DND3745.I' && base[0] === 'DND3744.3' && /^[1-9]\d{0,9}$/.test(slot[2]) &&
        /^[a-f0-9]{32}$/.test(slot[1]) && slot.slice(1, 29).every((v, i) => base[i + 1] === v));
    const plan = JSON.parse(publication('dungeon-plan-' + slot[2] + '.json'));
    assert(plan.matchKey === slot[1] && plan.generation === +slot[2]);
    const {sha256, ...scene} = JSON.parse(publication('scene-plan-' + slot[2] + '.json'));
    assert(sha256 === slot[3] && sha(JSON.stringify(scene)) === sha256);
    const catalog = JSON.parse(get('grade-catalog.json'));
    const normal = wholeFloorPlan(directory, base);
    assert(Boolean(normal) === (plan.dungeonDifficulty === 'normal'));
    if (normal) assert.equal(catalog.catalogHash, roguelikeCatalog().catalogHash);
    for (const key of sources) assert(scene.floors.inferno.levels.sources[key].resolved === catalog.settings.inferno[key]);
    const timeline = get('registry-timeline.jsonl').toString().trim().split(/\r?\n/).map(s => JSON.parse(s));
    return {session: name, ...audit(plan, timeline, catalog, loadAssets(), detail)};
}

module.exports = {compareRows, audit, review};
if (require.main === module) {
    const args = process.argv.slice(2);
    const [name, round] = args.filter(s => s !== '--detail');
    console.log(JSON.stringify(review(name, args.includes('--detail'), round), null, 2));
}
