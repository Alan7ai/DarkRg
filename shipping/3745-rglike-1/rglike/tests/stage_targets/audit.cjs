'use strict';

const assert = require('node:assert/strict');
const {floors} = require('../../rooms/rooms.json');
const {placements, resources} = require('../../../framework/generation/spawner-grades.json');
const {placements: coverage, emptyRows} = require('../../../qa/grade-coverage/evidence.json');
const actorClasses = require('../../../qa/grade-coverage/actor-classes-3745.json');
const {buildClientGrades} = require('../../../framework/generation/client-grades.cjs');

const packageFile = packagePath => packagePath.replace(/^\/Game\//, 'DungeonCrawler/Content/') + '.umap';
const assetPrefix = 'DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/';

function monsterRows(id, grade) {
    return resources[id].rows.filter(row => row.grades.includes(grade) && row.resources.MonsterId);
}

function surveyRoom(floor, room, ruinsRules, ruinsGrade) {
    const placement = placements[floor][room.id];
    assert(placement, 'Missing native placement for ' + room.id);
    const ids = [...new Set(Object.values(placement.layers).flat())];
    const candidates = ids.filter(id => resources[id] && monsterRows(id, room.grade).length);
    assert.deepEqual(candidates.slice().sort(), room.encounter.monsterSpawners.slice().sort());
    const markersByLayer = Object.fromEntries(Object.entries(room.layers).map(([layer, packagePath]) => {
        const record = coverage[packageFile(packagePath)];
        assert(record, 'Missing marker coverage for ' + packagePath);
        return [layer, record];
    }));
    const markerSet = predicate => ids.filter(id => predicate(id, resources[id]?.rows || []));
    const bosses = (room.encounter.bosses || []).map(({spawner}) => {
        const rows = monsterRows(spawner, room.grade);
        const classes = [...new Set(rows.map(row => actorClasses[row.resources.MonsterId]))];
        assert(classes.length && classes.every(path => path?.startsWith('/Game/DungeonCrawler/Characters/Monster/')),
            'Boss Blueprint outside the observer scope: ' + spawner);
        return {spawner, classes, explicitRuinsRule: ruinsRules.get(spawner) ?? null,
            fallbackMonsterIds: monsterRows(spawner, ruinsGrade).map(row => row.resources.MonsterId),
            hasEmptyRow: Object.keys(emptyRows).some(key => key.startsWith(assetPrefix + spawner + '.uasset#'))};
    });
    return {
        id: room.id, label: room.label, grade: room.grade, markersByLayer,
        eligibleResourceKinds: candidates.length,
        nightmareResourceKinds: candidates.filter(id => monsterRows(id, room.grade)
            .some(row => /_Nightmare$/.test(row.resources.MonsterId))).length,
        emptyOrMixedMonsterResources: candidates.filter(id => resources[id].rows.some(row => !row.resources.MonsterId)
            || Object.keys(emptyRows).some(key => key.startsWith(assetPrefix + id + '.uasset#'))),
        nativeFixedMonsterResources: markerSet((id, rows) => rows.some(row => row.resources.MonsterId)
            && rows.every(row => !row.grades.length)),
        delayedOrInteractiveResources: markerSet(id => /FakeDeath|Mimic|SpiderPot|Coffin_\d+_R/.test(id)),
        npcResources: markerSet(id => /_NPC_/.test(id)),
        bossCandidates: bosses,
    };
}

function survey() {
    const client = buildClientGrades();
    const ruinsRules = new Map(client.resources.ruins.map(row => [row.id, row.grade]));
    const ruinsGrade = client.settings.ruins.monster;
    const result = Object.fromEntries(Object.entries(floors).map(([floor, {normal, boss}]) => {
        assert.equal(normal.length, 12);
        const rooms = [...normal, ...boss].map(room => surveyRoom(floor, room, ruinsRules, ruinsGrade));
        return [floor, rooms];
    }));
    assert.equal(new Set(Object.values(result).flat().map(room => room.id)).size, 40);
    return {baselinePolicies: client.settings, rooms: result};
}

if (require.main === module) {
    process.stdout.write(JSON.stringify(survey(), null, 2) + '\n');
}

module.exports = {survey};
