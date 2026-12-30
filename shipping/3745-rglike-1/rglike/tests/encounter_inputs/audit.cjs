'use strict';

const assert = require('node:assert/strict');
const {floors} = require('../../rooms/rooms.json');
const {roguelikeGrades} = require('../../ruins/grade-policy.cjs');
const {placements, resources, errors} = require('../../../framework/generation/spawner-grades.json');
const {placements: layerTotals, emptyRows} = require('../../../qa/grade-coverage/evidence.json');
const classes = require('../../../qa/grade-coverage/actor-classes-3745.json');
const gradeRows = require('../../../qa/grade-rows/grade-rows.json');
const exportedLayers = require('../../../qa/chest-audit-inferno/layers.json');
const cryptChest = require('../../../qa/chest-audit-crypt/audit.json');
const ruinsChest = require('../../../qa/chest-audit-ruins/evidence.json');
const shrines = require('../../../qa/shrine-groups/groups.json');
const past = require('../../../qa/evidence/round-193306227/replay/actors.json')[0];

const archive = new Map(exportedLayers.map(record => [record.info.path, record]));
const gradeTable = roguelikeGrades();
const empty = Object.groupBy(Object.entries(emptyRows), ([key]) => key.match(/\/([^/]+)\.uasset#\d+$/)[1]);
const monsterPath = '/Game/DungeonCrawler/Characters/Monster/';
const monsterClassNames = new Set(Object.values(classes).filter(path => path.startsWith(monsterPath))
    .map(path => path.split('.').at(-1)));
const groupTypes = new Set(['BP_GameSpawnerGroup_C', 'BP_SingleGameSpawnerGroup_C']);
const exportsName = actor => actor.number ? actor.name + '_' + (actor.number - 1) : actor.name;
const shortRoom = id => id.replace(/^Id_DungeonModule_/, '');
const packageFile = path => 'DungeonCrawler/Content/' + path.slice(6) + '.umap';
const hasGrade = (grades, grade) => grades.includes(grade) || grades.length === 0;
const sum = values => values.reduce((total, value) => total + value, 0);
const thresholds = ([low, high]) => [Math.ceil(low * 0.7), Math.ceil(high * 0.7)];

function classify(id, grade) {
    const rows = resources[id].rows.filter(row => hasGrade(row.grades, grade));
    const rawRows = gradeRows.resources[id]?.rows.filter(row => hasGrade(row.grades, grade)) || [];
    const possible = rows.map(row => row.resources.MonsterId).filter(Boolean);
    assert(possible.every(monster => classes[monster]), 'Missing actor class for ' + id);
    const enemies = possible.map(monster => classes[monster]).filter(path => path.startsWith(monsterPath));
    const tags = [
        [/FakeDeath/, 'fakeDeath'],
        [/Mimic/, 'mimic'],
        [/_Props_SpiderPot$/, 'spiderPot'],
        [/Coffin/, 'coffin'],
        [/LivingArmor|LivingStatue/, 'livingObject'],
        [/LootGoblin|MidnightStag/, 'rare'],
        [/AltarOfSacrifice/, 'revivalAltar'],
        [/(?:Risky|Cursed)Statue/, 'cursedShrine'],
        [/Trap|(?:Wall|Statue)Lever|ModuleConnector|RustyIronDoor/, 'geometryMarkers'],
    ].filter(([pattern]) => pattern.test(id)).map(([, label]) => label);
    if (enemies.some(path => /Mimic/.test(path)) && !tags.includes('mimic')) tags.push('mimic');
    if (possible.length > enemies.length) tags.push('excludedClass');
    if (enemies.length && rows.every(row => !row.grades.length)) tags.push('fixed');
    const weighted = rawRows.filter(row => classes[row.monster]?.startsWith(monsterPath) && row.rate > 0);
    if (enemies.length && rawRows.length && !weighted.length) tags.push('zeroEnemyWeight');
    if (weighted.some(row => row.limit || row.excluded?.length)) tags.push('limitedEnemyRow');
    const emptyRow = (empty[id] || []).some(([, row]) => hasGrade(row['DungeonGrades[1]'], grade));
    const optional = rows.length !== enemies.length || emptyRow || tags.includes('rare');
    const triggered = tags.some(tag => ['fakeDeath', 'mimic', 'spiderPot', 'coffin', 'livingObject'].includes(tag));
    return {tags, target: enemies.length > 0, direct: enemies.length > 0 && !optional && !triggered};
}

// Align source imports with PersistentLevel export counts from the original
// grade coverage. An unexpected record cannot silently turn into a count.
const referenceOffsets = new Map(Object.entries({
    '01060602030243021503': 42, '01060602030201024102': 44, '01060602030243020102': 44,
    '01060602030203023F02': 44, '01060602030211023102': 44, '01060602030284023E02': 45,
    '01068102040203024302': 45, '01060602030283043E02': 45, '01060602020443021503': 46,
    '01060602030284021002': 47, '01068102040203020102': 47, '01060202030203024302': 52,
    '01068104030203024302': 53,
}));

function exactMarkers(record, ids, counts) {
    const actors = new Map();
    for (const actor of record.actors) {
        const offset = actor.body.startsWith('01060A0243021503') ? 20 : referenceOffsets.get(actor.body.slice(0, 20));
        if (offset === undefined) continue;
        const hit = actor.hits.find(hit => hit.at === offset && ids.includes(hit.kind));
        if (hit) actors.set(actor.index, hit.kind);
    }
    assert.equal(actors.size, counts.assigned, record.info.path);
    assert.deepEqual([...new Set(actors.values())].sort(), ids.slice().sort(), record.info.path);
    return actors;
}

function partialMarkers(floor, room, layer, ids) {
    const known = new Map();
    const add = (index, id) => {
        if (!ids.includes(id)) return;
        assert(!known.has(index) || known.get(index) === id, room.id + '/' + index);
        known.set(index, id);
    };
    const suffix = shortRoom(room.id);
    if (floor === 'crypt') {
        for (const row of cryptChest.actors.filter(row => row.module === suffix && row.layer === layer)) {
            add(row.id, row.kind);
        }
    }
    if (floor === 'ruins') {
        for (const row of ruinsChest.chestMarkers.filter(row =>
            row.room === suffix.replace(/^Ruins_/, '') && row.layer === layer)) {
            const matches = ids.filter(id => id.replace(/^Id_Spawner_New_(Props_|Monster_)?/, '') === row.kind);
            if (matches.length === 1) add(row.index, matches[0]);
        }
    }
    for (const boss of room.encounter.bosses || []) {
        if (boss.layer === layer) add(boss.exportIndex, boss.spawner);
    }
    for (const group of shrines.filter(group => group.floor === floor && group.module === room.id && group.layer === layer)) {
        assert.equal(group.path, room.layers[layer]);
        assert.equal(group.hash, room.layerSha256[layer]);
        for (const marker of group.candidates) add(marker.index, marker.kind);
    }
    return known;
}

function placementBounds(ids, known, counts, predicate) {
    const knownIds = new Set(known.values());
    const minimum = id => Math.max(1, [...known.values()].filter(value => value === id).length);
    const matched = ids.filter(predicate);
    assert(known.size + ids.filter(id => !knownIds.has(id)).length <= counts.assigned);
    if (!matched.length) return [0, 0];
    return [sum(matched.map(minimum)), counts.assigned - sum(ids.filter(id => !predicate(id)).map(minimum))];
}

function groupRanges(record, markers, byId) {
    // Existing ordinary mode independently verifies these parent links and
    // the serialized draw count via qa/population/check.py.
    const byIndex = new Map(record.actors.map(actor => [actor.index, actor]));
    const children = new Map();
    const attached = new Set();
    const number = (actor, offset) => Buffer.from(actor.body, 'hex').readUInt32LE(offset);
    const isGroup = actor => groupTypes.has(actor?.name) || actor?.name === 'BP_SubGroup_C';
    for (const component of record.actors) {
        const {name, body} = component;
        let offset;
        if (name === 'SceneComponent' && body.startsWith('68021402')) offset = 12;
        if (name === 'StaticMeshComponent0' && body.startsWith('7F002802')) offset = 6;
        if (name === 'DefaultSceneRoot' && body.startsWith('0102030')) offset = 9;
        if (offset === undefined) continue;
        const parentComponent = byIndex.get(number(component, offset) - 1);
        const parent = byIndex.get(+parentComponent?.outer);
        if (!isGroup(parent)) continue;
        const child = byIndex.get(+component.outer);
        assert(child, record.info.path);
        if (!children.has(parent.index)) children.set(parent.index, []);
        children.get(parent.index).push(child);
        attached.add(child.index);
    }
    const leaves = actor => isGroup(actor) ? (children.get(actor.index) || []).flatMap(leaves) : [actor];
    const result = [];
    for (const parent of record.actors) {
        if (attached.has(parent.index) || !groupTypes.has(parent.name)) continue;
        const branches = (children.get(parent.index) || []).map(leaves);
        if (!branches.some(branch => branch.some(actor => Buffer.from(actor.body, 'hex').includes('Monster_')))) continue;
        const targets = (predicate) => branches
            .map(branch => branch.filter(actor => predicate(byId[markers.get(actor.index)])).length);
        const potential = targets(type => type?.target);
        assert.match(parent.body, /^(00023C021503|00043B021503)/, record.info.path);
        const draw = parent.body.startsWith('0004') ? number(parent, 10) : 1;
        assert(draw > 0 && draw < branches.length, record.info.path);
        const dropped = scores => {
            const sorted = scores.slice().sort((a, b) => a - b);
            return [sum(sorted.slice(0, -draw)), sum(sorted.slice(draw))];
        };
        result.push({group: exportsName(parent), draw, branches: branches.map(branch => branch.map(actor =>
            [exportsName(actor), markers.get(actor.index)])), droppedPotential: dropped(potential),
            droppedDirect: dropped(targets(type => type?.direct))});
    }
    return result;
}

function roomReport(floor, room) {
    const sources = placements[floor][room.id];
    assert.equal(gradeTable.settings[floor].monster, room.grade);
    const allIds = [...new Set(Object.values(sources.layers).flat())];
    const byId = Object.fromEntries(allIds.map(id => [id, classify(id, room.grade)]));
    const layers = Object.entries(room.layers).map(([layer, path]) => {
        const total = layerTotals[packageFile(path)];
        assert(total, path);
        const ids = sources.layers[layer] || [];
        const record = archive.get(path);
        if (record) assert.equal(record.info.hash, room.layerSha256[layer]);
        const markers = record ? exactMarkers(record, ids, total) : partialMarkers(floor, room, layer, ids);
        const bounds = predicate => placementBounds(ids, markers, total, predicate);
        return {layer, assigned: total.assigned, unassigned: total.unassigned, exact: !!record || total.assigned === 0,
            direct: bounds(id => byId[id].direct), potential: bounds(id => byId[id].target),
            tags: Object.fromEntries([...new Set(ids.flatMap(id => byId[id].tags))].map(tag =>
                [tag, bounds(id => byId[id].tags.includes(tag))])),
            groups: record && layer === 'D' ? groupRanges(record, markers, byId) : []};
    });
    const across = field => [sum(layers.map(layer => layer[field][0])), sum(layers.map(layer => layer[field][1]))];
    const direct = across('direct');
    const potential = across('potential');
    const groups = layers.flatMap(layer => layer.groups);
    const afterDraw = (numbers, field) => [numbers[0] - sum(groups.map(group => group[field][1])),
        numbers[1] - sum(groups.map(group => group[field][0]))];
    const old = past.rounds.flatMap(round => round.floors[floor]?.actors || [])
        .filter(actor => actor.module === room.id && monsterClassNames.has(actor.cls) && !/_Summoned_/i.test(actor.cls));
    const tags = Object.fromEntries([...new Set(layers.flatMap(layer => Object.keys(layer.tags)))].map(tag =>
        [tag, [0, 1].map(index => sum(layers.map(layer => layer.tags[tag]?.[index] || 0)))]));
    return {
        id: room.id, floor, kind: room.encounter.kind, label: room.label, grade: room.grade, direct, potential,
        directWithOrdinaryGroups: afterDraw(direct, 'droppedDirect'),
        potentialWithOrdinaryGroups: afterDraw(potential, 'droppedPotential'),
        directScenario70Percent: thresholds(direct), tags,
        expectedBosses: room.encounter.expectedBosses || 0, bossMarkers: room.encounter.bosses?.length || 0,
        previousOrdinaryObservation: old.length ? {count: old.length, classes: [...new Set(old.map(actor => actor.cls))]} : null,
        layers,
    };
}

assert.deepEqual(errors, {});
const results = Object.entries(floors).flatMap(([floor, {normal, boss}]) =>
    [...normal, ...boss].map(room => roomReport(floor, room)));
assert.equal(results.length, 40);
assert.equal(results.filter(room => room.kind === 'normal').length, 36);
assert(results.filter(room => room.kind === 'normal').every(room => room.direct[0] >= 2));
assert(results.filter(room => room.floor === 'inferno').every(room => room.layers.every(layer => layer.exact)));
assert.equal(results.filter(room => room.layers.some(layer => layer.groups.length)).length, 6);
assert.equal(sum(results.flatMap(room => room.layers).map(layer => layer.groups.length)), 9);
const inspectedRates = [
    ['Id_Spawner_New_Props_ChestSmall', 2021],
    ['Id_Spawner_New_Monster_LivingStatue', 2023],
    ['Id_Spawner_New_Props_SpiderPot', 2023],
    ['Id_Spawner_Monster_LootGoblin', 2021],
    ['Id_Spawner_New_Monster_MidnightStag', 2021],
].map(([id, grade]) => ({
    id, grade, rows: gradeRows.resources[id].rows
        .filter(row => hasGrade(row.grades, grade))
        .map(({monster, props, rate}) => ({monster, props, rate})),
}));
process.stdout.write(JSON.stringify({ordinarySession: past.session, inspectedRates, rooms: results}, null, 2) + '\n');
