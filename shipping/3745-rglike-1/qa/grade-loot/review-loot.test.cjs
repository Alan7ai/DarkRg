'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {audit, compareRows} = require('./review-loot.cjs');

const plan = {generation: 1, matchKey: 'ab'.repeat(16), inferno: {levels: {nativeDungeonGrade: 3023}}};
const resources = {ruins: [], crypt: [], inferno: [
    {source: 'monster', id: 'Spawner', grade: 3023},
    {source: 'chest', id: 'ID_LootDropGroup_Chest', grade: 3023},
    {source: 'ground', id: 'ID_LootDropGroup_Fixed', grade: 0},
    {source: 'drop', id: 'ID_LootDropGroup_Missing', grade: 3023}
]};
const catalog = {resources, settings: {ruins: {}, crypt: {}, inferno: {chest: 3023, drop: 3023, ground: 3023}},
    catalogHash: createHash('sha256').update(JSON.stringify(resources)).digest('hex')};
function row(grade, name, count = 1) {
    return {DungeonGrade: grade, 'LootDropId[1]': {AssetPathName: 'Drop'},
        'LootDropRateId[2]': {AssetPathName: name}, 'LootDropCount[3]': count};
}
const table = [{'LuckGrade': 1, 'DropRate[1]': 5}];
const assets = {groups: new Map([
    ['id_lootdropgroup_chest', [row(0, 'Base'), row(3023, 'High'), row(2023, 'Common')]],
    ['id_lootdropgroup_fixed', [row(0, 'Base')]]
]), rates: new Map([['high', table], ['common', table]])};

function sample(entries, sourceCatalog = catalog) {
    const inferno = Buffer.alloc(776);
    for (const [slot, count, grade] of entries) inferno.writeUInt32LE(count * 65536 + grade, slot * 4);
    return {round: 1, grades: {matchKey: plan.matchKey, generation: 1, catalog: sourceCatalog.catalogHash.slice(0, 8),
        observations: Buffer.alloc(1552).toString('base64'), infernoObservations: inferno.toString('base64')}};
}
const run = (...frames) => audit(plan, frames, catalog, assets);

test('whole-floor normal compares named and fallback loot to 2023 while preserving fixed calls', () => {
    const normal = structuredClone(catalog);
    for (const rule of normal.resources.inferno) if (rule.grade) rule.grade = 2023;
    for (const key of Object.keys(normal.settings.inferno)) normal.settings.inferno[key] = 2023;
    normal.catalogHash = createHash('sha256').update(JSON.stringify(normal.resources)).digest('hex');
    const review = grade => audit({...plan, dungeonDifficulty: 'normal', inferno: {levels: {nativeDungeonGrade: 2023}}},
        [sample([[1, 3, 2023], [2, 4, 0], [193, 2, grade]], normal)], normal, assets);
    const result = review(2023);
    assert.equal(result.status, 'all-observed-nonfixed-2023');
    assert.equal(result.bySource.chest.normal, 3);
    assert.equal(result.totals.normal, 5);
    assert.equal(result.totals.fixed, 4);
    assert.equal(review(3023).totals.other, 2);
});

test('mixed prop and loot catalogs retain archived slot numbers and exclude prop grades', () => {
    const next = structuredClone(catalog);
    next.resources.inferno.splice(1, 0,
        {source: 'chest', id: 'Id_Spawner_New_Props_ChestLarge', grade: 3023},
        {source: 'ground', id: 'Id_Spawner_New_Props_Ore_BrimstoneOre', grade: 3023},
        {source: 'destructible', id: 'Id_Spawner_New_Props_WoodenBarrel', grade: 3023});
    next.resources.inferno[4].id = 'Id_LootDropGroup_Chest';
    next.catalogHash = createHash('sha256').update(JSON.stringify(next.resources)).digest('hex');
    const oldFrame = sample([[1, 6, 3023], [2, 2, 2023], [193, 1, 3023]]);
    const newFrame = sample([[1, 11, 2023], [2, 13, 65535], [3, 7, 3023],
        [4, 6, 3023], [5, 2, 2023], [193, 1, 3023]], next);
    const result = audit(plan, [oldFrame, newFrame], next, assets, true);
    const legacy = run(oldFrame, newFrame);
    assert.equal(result.matchingSnapshots, 1);
    assert.equal(legacy.matchingSnapshots, 1);
    assert.equal(result.status, 'all-observed-nonfixed-3023');
    assert.equal(result.catalogGroups, 3);
    assert.deepEqual(result.totals, legacy.totals);
    assert.deepEqual(result.bySource, legacy.bySource);
    assert.deepEqual(result.observedGroupStaticRows, legacy.observedGroupStaticRows);
    assert.deepEqual(result.groups.map(g => g.calls), [0, 6, 2]);
    assert.doesNotMatch(JSON.stringify(result), /Id_Spawner/);
});

test('last cumulative frame, actor exclusion, fixed groups, unknown IDs and unobserved coverage', () => {
    const a = sample([[1, 2, 3023]]);
    const b = sample([[0, 11, 2023], [1, 3, 3023], [2, 8, 2023], [192, 9, 2023], [193, 4, 3023]]);
    const result = run(a, b, b);
    assert.equal(result.status, 'all-observed-nonfixed-3023');
    assert.deepEqual(result.totals, {named: 3, fixed: 8, unclassified: 4, high: 7,
        other: 0, mixedOrInvalid: 0, saturatedSlots: 0});
    assert.equal(result.catalogGroups, 3);
    assert.equal(result.sampledGroups, 2);
    assert.deepEqual(result.fixedGroups, ['ID_LootDropGroup_Fixed']);
    assert.deepEqual(result.withoutAssetEvidence, ['ID_LootDropGroup_Missing']);
    assert.deepEqual(result.unobserved, result.withoutAssetEvidence);
    assert.equal(result.observedGroupStaticRows.high, 1);
    assert.equal(result.observedGroupStaticRows.gradeZero, 2);
});

test('missing, foreign, malformed and legacy frames give no evidence', () => {
    const a = sample([[1, 7, 3023]]);
    const frame = changes => ({...a, grades: {...a.grades, ...changes}});
    const result = run({...a, round: 3}, frame({catalog: 'x'}), frame({matchKey: 'y'}), frame({generation: 2}),
        frame({observations: 'broken'}), frame({infernoObservations: 'bad'}), frame({infernoObservations: undefined}));
    assert.equal(result.status, 'unknown');
    assert.equal(result.completeInfernoSnapshots, 0);
    assert.equal(result.malformedSnapshots, 2);
    assert.equal(result.matchingSnapshots, 3);
    assert.equal(result.fallback.actual, null);
    assert.equal(result.sampledGroups, 0);
});

test('zero, lower grade, mixed selector codes and saturated counts remain distinguishable', () => {
    const other = run(sample([[1, 2, 0], [193, 1, 2023]]));
    assert.equal(other.status, 'other-grade-observed');
    assert.equal(other.totals.other, 3);
    const mixed = run(sample([[1, 1, 3023]]), sample([[1, 3, 65535], [193, 65535, 3023]]));
    assert.equal(mixed.status, 'mixed-or-invalid');
    assert.equal(mixed.totals.mixedOrInvalid, 3);
    assert.equal(mixed.totals.saturatedSlots, 1);
});

test('reject counter resets, grade changes without sentinel, extra slots or wrong catalog digest', () => {
    const a = sample([[1, 3, 3023]]);
    assert.throws(() => run(a, sample([])), /decreased/);
    assert.throws(() => run(a, sample([[1, 4, 2023]])), /Inconsistent/);
    assert.throws(() => run(sample([[190, 1, 3023]])), /Unknown catalog/);
    assert.throws(() => audit(plan, [a], {...catalog, catalogHash: 'x'}, assets));
});

test('grade-zero rows are separate, identical rows use multiplicity, equal weights need equal counts', () => {
    const comparison = compareRows([row(0, 'Base'), row(2023, 'Common'), row(2023, 'Common', 2),
        row(3023, 'Common'), row(3023, 'Common'), row(3023, 'High', 2), row(3023, 'Utility_3021')],
        assets.rates);
    assert.equal(comparison.fixedOnly, false);
    assert.deepEqual(comparison.stats, {gradeZero: 1, normal: 2, high: 4,
        sameRowAsNormal: 1, sameWeightsAsNormal: 2, missingRate: 1, otherGradeRateName: 1});
    assert.deepEqual(comparison.reusedTables, ['Utility_3021']);
    assert.equal(compareRows([row(0, 'Base')], assets.rates).fixedOnly, true);
    assert.equal(compareRows(undefined, assets.rates), null);
});
