'use strict';

const assert = require('node:assert/strict');
const {buildClientGrades} = require('../../../framework/generation/client-grades.cjs');
const {resolveGrades, SOURCE_NAMES} = require('../../../framework/generation/grades.cjs');
const {placements, resources} = require('../../../framework/generation/spawner-grades.json');
const actorClasses = require('../../../framework/generation/actor-classes-3745.json');
const {floors} = require('../../rooms/rooms.json');

const targets = Object.freeze({ruins: 2021, crypt: 2022, inferno: 2023});
const lootGroup = id => /^id_lootdropgroup_/i.test(id);
const requests = Object.fromEntries(Object.entries(targets).map(([floor, grade]) =>
    [floor, {monster: grade, boss: grade, loot: grade}]));
const roguelikeCatalog = () => ({...buildClientGrades(requests), requests});

function validateCatalog() {
    const catalog = roguelikeCatalog();
    const ordinary = buildClientGrades();
    assert.notEqual(catalog.catalogHash, ordinary.catalogHash);
    const summary = {};
    for (const [floor, normalGrade] of Object.entries(targets)) {
        const {sources} = resolveGrades(floor, requests[floor]);
        const rules = catalog.resources[floor];
        assert(rules.length <= 192, 'Catalog exceeds its named selector slots');
        assert.equal(new Set(rules.map(rule => rule.id.toLowerCase())).size, rules.length);
        const {normal, boss} = floors[floor];
        assert(normal.length >= 12 && boss.length > 0, `${floor} cannot deal every stage`);
        const used = new Set();
        const roomCounts = {normal: normal.length, boss: boss.length, bossSpawners: 0};
        for (const room of [...normal, ...boss]) {
            assert.equal(room.floor, floor);
            const placed = new Set(Object.values(placements[floor][room.id].layers).flat());
            for (const id of placed) {
                used.add(id);
                for (const row of resources[id].rows) {
                    if (row.resources.LootDropGroupId) used.add(row.resources.LootDropGroupId);
                }
            }
            if (room.encounter.kind === 'boss') {
                assert(room.encounter.bosses.length > 0, `${room.id} has no boss markers`);
                for (const {spawner, layer} of room.encounter.bosses) {
                    assert(placements[floor][room.id].layers[layer]?.includes(spawner) &&
                        rules.some(rule => rule.id === spawner && rule.source === 'boss' && rule.grade === normalGrade) &&
                        hasHostileRow(spawner, normalGrade), `${room.id}/${spawner} has no ordinary boss row`);
                    roomCounts.bossSpawners++;
                }
            } else {
                assert(rules.some(rule => rule.source === 'monster' && placed.has(rule.id) &&
                    hasHostileRow(rule.id, rule.grade)), `${room.id} has no compatible hostile row`);
            }
        }
        const counts = {};
        for (const source of SOURCE_NAMES) {
            const policy = sources[source];
            assert.equal(policy.status, 'resolved');
            assert.equal(catalog.settings[floor][source], normalGrade);
            assert.equal(ordinary.settings[floor][source], normalGrade + 1000);
            const sourceRules = rules.filter(rule => rule.source === source);
            const fixed = sourceRules.filter(rule => rule.grade === 0).map(rule => rule.id);
            assert.deepEqual(fixed, policy.evidence.nativeFixed.slice().sort());
            assert.deepEqual(sourceRules.map(rule => rule.id), policy.evidence.resources);
            assert.deepEqual(sourceRules.map(({id, grade}) => ({id, grade: grade ? grade + 1000 : 0})),
                ordinary.resources[floor].filter(rule => rule.source === source).map(({id, grade}) => ({id, grade})));
            const placed = sourceRules.filter(rule => used.has(rule.id));
            const placedNormal = placed.filter(rule => rule.grade === normalGrade).length;
            const placedLootGroups = placed.filter(rule => rule.grade === normalGrade && lootGroup(rule.id)).length;
            assert(sourceRules.every(rule => rule.grade === 0 || rule.grade === normalGrade));
            assert(placedNormal > 0 && (['monster', 'boss'].includes(source) || placedLootGroups > 0),
                `${floor}/${source} has no ordinary resource in offered rooms`);
            counts[source] = {normal: sourceRules.length - fixed.length, fixed: fixed.length, placedNormal,
                placedFixed: placed.length - placedNormal, placedLootGroups};
        }
        summary[floor] = {grade: normalGrade, rooms: roomCounts, rules: counts};
    }
    return {scope: 'offline-grade-catalog-and-offered-rooms', catalog: catalog.catalogHash,
        ordinaryCatalog: ordinary.catalogHash, floors: summary};
}

function hasHostileRow(id, grade) {
    return resources[id].rows.some(row => row.grades.includes(grade) &&
        actorClasses[row.resources.MonsterId]?.startsWith('/Game/DungeonCrawler/Characters/Monster/'));
}

if (require.main === module) console.log(JSON.stringify(validateCatalog(), null, 2));

module.exports = {targets, lootGroup, roguelikeCatalog, validateCatalog};
