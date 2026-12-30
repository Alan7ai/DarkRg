'use strict';

const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {test} = require('node:test');
const {buildClientGrades, checkSharedResources} = require('./client-grades.cjs');
const {SOURCE_NAMES} = require('./grades.cjs');

test('client grade export retains the save marker offsets and highest settings', () => {
    const cli = execFileSync(process.execPath, [require.resolve('./client-grades.cjs')], {encoding: 'utf8'});
    const {settings, resources, start, match, generation} = JSON.parse(cli);
    assert.deepEqual(JSON.parse(cli), buildClientGrades());
    assert.deepEqual({start, match, generation}, {start: 2085, match: 2103, generation: 2140});
    for (const [floor, grade] of [['ruins', 3021], ['crypt', 3022]]) {
        assert.deepEqual(settings[floor], Object.fromEntries(SOURCE_NAMES.map(source => [source, grade])));
        for (const source of SOURCE_NAMES) {
            const rows = resources[floor].filter(resource => resource.source === source);
            assert.ok(rows.some(row => row.grade === grade), `${floor}/${source}`);
        }
    }
});

test('client grade export separates source policies and keeps fixed and mixed spawners native', () => {
    const {settings, resources} = buildClientGrades({crypt: {
        monster: 2022, boss: 3022, loot: 2022, chest: 3022, treasure: 3022, destructible: 3022
    }});
    assert.deepEqual(settings.crypt, {
        monster: 2022, boss: 3022, drop: 2022, chest: 3022,
        ground: 2022, treasure: 3022, corpse: 2022, destructible: 3022
    });
    const row = id => resources.crypt.filter(resource => resource.id === id);
    assert.deepEqual(row('ID_LootDropGroup_Ground'), [{id: 'ID_LootDropGroup_Ground', source: 'ground', grade: 2022}]);
    assert.deepEqual(row('Id_LootDropGroup_MimicMedium'), [{id: 'Id_LootDropGroup_MimicMedium', source: 'drop', grade: 2022}]);
    assert.deepEqual(row('Id_LootDropGroup_WoodChestSmall'), [{id: 'Id_LootDropGroup_WoodChestSmall', source: 'chest', grade: 3022}]);
    assert.deepEqual(row('Id_Spawner_New_Monster_Mimic_Medium_MidLevel'), [
        {id: 'Id_Spawner_New_Monster_Mimic_Medium_MidLevel', source: 'monster', grade: 0}
    ]);
    assert.deepEqual(row('Id_Spawner_New_Props_ChestMedium'), []);
    assert.deepEqual(row('Id_Spawner_New_Monster_LivingArmor'), []);
    assert.throws(() => buildClientGrades({crypt: {boss: 3021}}), /Unsupported native grade 3021 for crypt\/boss/);
});

test('client grade export rejects incompatible shared native resource names', () => {
    const chest = {id: 'Id_LootDropGroup_Shared', source: 'chest', grade: 3022};
    const ground = {id: 'ID_LootDropGroup_Shared', source: 'ground', grade: 3022};
    assert.doesNotThrow(() => checkSharedResources('crypt', [chest, ground]));
    assert.throws(() => checkSharedResources('crypt', [chest, {...ground, grade: 2022}]),
        /Ambiguous native grade for crypt\/ID_LootDropGroup_Shared: chest selects 3022, ground selects 2022/);
});
