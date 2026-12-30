'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {existsSync, readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {sourceFile} = require('../../framework/generation/build-loot-index.cjs');
const {buildClientGrades} = require('../../framework/generation/client-grades.cjs');
const spawners = require('../../framework/generation/spawner-grades.json');
const index = require('../../framework/generation/loot-grades.json');
const profiles = require('../../framework/layout/sources.json');
const read = file => JSON.parse(readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const normalize = id => id.toLowerCase();

function unique(records, key) {
    const result = new Map();
    for (const record of records) {
        const id = normalize(key(record));
        assert(!result.has(id), 'Duplicate FName ' + id);
        result.set(id, record);
    }
    return result;
}

function verifyGrade(grades, expected, rule, id) {
    const fixed = grades.length === 1 && grades[0] === 0;
    assert(fixed || grades.includes(expected), id + ' missing grade ' + expected);
    assert(rule, id + ' missing from client catalog');
    assert.equal(rule.grade, fixed ? 0 : expected, id);
    return rule.grade;
}

function verifyReference(row, field, type, assets) {
    const path = row[field].AssetPathName;
    const asset = assets.get(normalize(path.split('.').at(-1)));
    assert.equal(asset?.Type, type, path);
    assert.equal(normalize(asset.Package + '.' + asset.Name), normalize(path));
    return asset;
}

// grade-coverage/coverage.test.cjs separately verifies the per-export bindings.
function placementCoverage(floor, placements) {
    const {placements: counts} = require('../grade-coverage/evidence.json');
    const packages = Object.entries(counts).filter(([path]) => normalize(path).includes('/modules/' + floor + '/'));
    assert.equal(packages.length, 3 * Object.keys(placements).length, floor + ' A/D/S packages');
    if (floor === 'inferno') {
        const markers = require('../../framework/layout/inferno-markers.json');
        for (const [room, entry] of Object.entries(placements)) {
            for (const layer of ['A', 'D', 'S']) {
                const data = markers[room][layer];
                const key = data.path.replace(/^\/Game\//, 'DungeonCrawler/Content/') + '.umap';
                const placed = new Set(entry.layers[layer]);
                assert(counts[key].assigned >= placed.size, key);
                for (const actor of data.actors) {
                    if (actor.kind) assert(placed.has(actor.kind), key + ' ' + actor.kind);
                }
            }
        }
    }
    const sum = field => packages.reduce((n, [,v]) => n + v[field], 0);
    const unbound = sum('unassigned');
    return {instances: sum('assigned') + unbound, unbound};
}

function audit({deployed = false} = {}) {
    const source = sourceFile();
    const bytes = readFileSync(source);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), index.sha256);
    const assets = unique(JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, '')).map(r => r.data), a => a.Name);
    const nativeGroups = [...assets.values()].filter(a => a.Type === 'DCLootDropGroupDataAsset');
    assert.equal(nativeGroups.length, Object.keys(index.groups).length);
    for (const asset of nativeGroups) {
        const grades = asset.Properties.LootDropGroupItemArray.map(row => row.DungeonGrade ?? 0);
        assert.deepEqual([...new Set(grades)].sort((a,b) => a-b), index.groups[asset.Name], asset.Name);
    }
    const dungeons = read(resolve(source, '../../map-generation-audit-20261107/Dungeon-assets.json'));
    const extracted = resolve(__dirname, '../grade-coverage/spawner-grades.json');
    if (existsSync(extracted)) assert.deepEqual(spawners, read(extracted));
    const catalog = buildClientGrades();
    if (deployed) {
        const installed = read(resolve(__dirname, '../../runtime/lower-floor-3744/native/grade-catalog.json'));
        for (const [key,value] of Object.entries(catalog)) assert.deepEqual(installed[key], value, key);
    }
    const report = {rawGroups: nativeGroups.length, hash: catalog.catalogHash, deployed, floors: {}};
    for (const [floor, placements] of Object.entries(spawners.placements)) {
        const level = floor[0].toUpperCase() + floor.slice(1);
        const [normal, high] = ['N','HR'].map(mode => {
            const name = 'Id_Dungeon_Random' + level + '_' + mode + '_Solo';
            return dungeons.find(r => r.data.Name === name).data.Properties['DefaultDungeonGrade[3]'];
        });
        assert.deepEqual(profiles[floor].grades, [normal, high]);
        if (floor === 'inferno') assert.equal(Object.keys(placements).length, 25);
        const sampleCoverage = placementCoverage(floor, placements);
        const rules = unique(catalog.resources[floor], row => row.id);
        // GradeResource3744.hpp reserves slot 192 onward and uses a 64-unit name buffer.
        assert(rules.size <= 192, floor + ' rule count');
        for (const name of rules.keys()) assert(name.length <= 63, 'Truncated resource name ' + name);
        const ids = new Set(Object.values(placements).flatMap(r => Object.values(r.layers).flat()));
        const groups = new Set(), itemTables = new Set(), rateTables = new Set();
        const fixedSpawners = [], fixedGroups = [], sharedRows = [], namedRates = {};
        const spawnerRules = [...rules.values()].filter(r => /^Id_Spawner_/i.test(r.id));
        const groupRules = [...rules.values()].filter(r => /^Id_LootDropGroup_/i.test(r.id));
        assert.equal(spawnerRules.length + groupRules.length, rules.size, floor + ' unexpected rule type');
        const spawnersBySource = {}, groupsBySource = {}, defaultSpawners = [];
        let rows = 0, zeroCounts = 0;
        for (const id of ids) {
            const options = spawners.resources[id].rows;
            for (const {resources} of options) {
                if (resources.LootDropGroupId) groups.add(resources.LootDropGroupId);
            }
            const rule = rules.get(normalize(id));
            const grades = [...new Set(options.flatMap(r => r.grades))];
            if (rule) {
                spawnersBySource[rule.source] = (spawnersBySource[rule.source] || 0) + 1;
                if (verifyGrade(grades.length ? grades : [0], high, rule, id) === 0) fixedSpawners.push(id);
            } else if (grades.includes(high)) {
                assert.match(id, /_NPC_/i, 'Graded non-NPC missing a client rule: ' + id);
                defaultSpawners.push(id);
            }
        }
        const placed = new Set([...ids].map(normalize));
        for (const rule of spawnerRules) assert(placed.has(normalize(rule.id)), rule.id + ' not placed');
        assert.deepEqual(new Set(groupRules.map(r => normalize(r.id))), new Set([...groups].map(normalize)), floor);
        for (const id of groups) {
            const asset = assets.get(normalize(id));
            assert.equal(asset?.Type, 'DCLootDropGroupDataAsset', id);
            const rule = rules.get(normalize(id));
            const selected = verifyGrade(index.groups[asset.Name], high, rule, id);
            groupsBySource[rule.source] = (groupsBySource[rule.source] || 0) + 1;
            if (!selected) fixedGroups.push(id);
            const select = grade => asset.Properties.LootDropGroupItemArray.filter(r => (r.DungeonGrade ?? 0) === grade);
            const picked = select(selected);
            const fields = list => list.map(({DungeonGrade, ...rest}) => rest);
            if (JSON.stringify(fields(picked)) === JSON.stringify(fields(select(normal)))) sharedRows.push(id);
            for (const row of picked) {
                rows++;
                if (row['LootDropCount[3]'] === 0) zeroCounts++;
                const drop = verifyReference(row, 'LootDropId[1]', 'DCLootDropDataAsset', assets);
                const rate = verifyReference(row, 'LootDropRateId[2]', 'DCLootDropRateDataAsset', assets);
                assert(drop.Properties.LootDropItemArray.length, drop.Name);
                const weights = rate.Properties.LootDropRateItemArray;
                assert(weights.length, rate.Name);
                itemTables.add(drop.Name);
                rateTables.add(rate.Name);
                if (floor === 'inferno' && /_(Hoard|SuperHoard|DemonOverseer)$/i.test(id)) {
                    (namedRates[id] ??= []).push({drop: drop.Name, rate: rate.Name, count: row['LootDropCount[3]'],
                        positiveWeights: weights.filter(w => w['DropRate[1]'] > 0).map(w => [w.LuckGrade, w['DropRate[1]']])});
                }
            }
        }
        report.floors[floor] = {normal, high, rooms: Object.keys(placements).length, sampleCoverage,
            spawners: ids.size, spawnerRules: spawnerRules.length, spawnersBySource, defaultSpawners,
            groups: groups.size, groupRules: groupRules.length, groupsBySource, rules: rules.size, fixedSpawners, fixedGroups,
            rows, zeroCounts, itemTables: itemTables.size, rateTables: rateTables.size, sharedRows, namedRates};
    }
    return report;
}

if (require.main === module) {
    const result = audit({deployed: process.argv.includes('--deployed')});
    console.log(JSON.stringify(result, null, 2));
}
module.exports = {audit, unique, verifyGrade};
