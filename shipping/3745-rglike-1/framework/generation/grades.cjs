'use strict';

const assetIndex = require('./spawner-grades.json');
const lootIndex = require('./loot-grades.json');

const SOURCE_NAMES = Object.freeze(['monster', 'boss', 'drop', 'chest', 'ground', 'treasure', 'corpse', 'destructible']);
const profiles = require('../layout/sources.json');
// The first authored row is Solo Normal. Both modes use these exact bands,
// but the full campaign advances on two visits rather than on stage counts.
const normalBands = Object.freeze(Object.fromEntries(Object.entries(profiles)
    .map(([floor, profile]) => [floor, profile.grades[0]])));
const normalRequests = Object.freeze(Object.fromEntries(Object.entries(normalBands)
    .map(([floor, tier]) => [floor, Object.freeze({monster:tier, boss:tier, loot:tier})])));
const dungeonEvidence = 'research/evidence/map-generation-audit-20261107/Dungeon-assets.json';
const spawnerEvidence = 'framework/generation/spawner-grades.json';
const lootGrades = new Map(Object.entries(lootIndex.groups).map(([id, grades]) => [id.toLowerCase(), grades]));
const catalogs = new Map();

function lootSource(spawnerId, {MonsterId, PropsId}) {
    if (MonsterId) return /_NPC_/i.test(spawnerId) ? null : 'drop';
    if (PropsId) {
        if (/Hoard/i.test(PropsId)) return 'treasure';
        if (/(?:Chest|Coffin|Coffer)/i.test(PropsId)) return 'chest';
        if (/(?:Corpse|SkeletonBones)/i.test(PropsId)) return 'corpse';
        if (/StoneTomb/i.test(PropsId)) return 'chest';
        if (/(?:Barrel|Crate|Pot|AshTree|_Ore_)/i.test(PropsId)) return 'destructible';
        if (/(?:BlackRose|Lifeleaf|PhantomFlower)/i.test(PropsId)) return 'ground';
    } else if (/_LootDrop_/i.test(spawnerId)) return 'ground';
    return null;
}

// The same selector handles monsters and props. Only explicitly graded
// objects go through this additional path. Ordinary chests with a possible
// mimic and single-grade props retain the native default selection.
function placementSource(id, rows, bosses) {
    if (/_Monster_/i.test(id) && rows.some(r => r.resources.MonsterId)) {
        return bosses.has(id) ? 'boss' : 'monster';
    }
    if (id === 'Id_Spawner_New_Props_SpiderPot') return 'monster';
    if (/^Id_Spawner_New_Props_(?:ChestSpecial|GoldChest)$/.test(id)) return 'chest';
    if (/^Id_Spawner_New_Props_(?:Ore_|SkeletonWoodenBarrelRandom$)/.test(id)) return 'destructible';
    return null;
}

function catalogFor(floor) {
    if (!Object.hasOwn(profiles, floor) || !Object.hasOwn(assetIndex.placements,floor))
        throw new RangeError('Floor must have a registered grade profile and placed resources');
    if (catalogs.has(floor)) return catalogs.get(floor);
    const profile = profiles[floor];
    const bosses = new Set(profile.bosses.flatMap(id =>
        ['Id_Spawner_New_Monster_' + id, 'Id_Spawner_Monster_' + id]));
    const categories = Object.fromEntries(SOURCE_NAMES.map(source => [source, {spawners: new Map(), groups: new Map()}]));
    const placements = Object.values(assetIndex.placements[floor]);
    const ids = new Set(placements.flatMap(module => Object.values(module.layers).flat()));
    for (const id of ids) {
        const rows = assetIndex.resources[id].rows;
        // The spawner grade controls every row, including any prop alternatives.
        const source = placementSource(id, rows, bosses);
        if (source) {
            const grades = [...new Set(rows.flatMap(row => row.grades))];
            categories[source].spawners.set(id, {grades, fixed: grades.every(grade => grade === 0), groupIds: new Set()});
        }
        for (const {resources} of rows) {
            const groupId = resources.LootDropGroupId;
            if (!groupId) continue;
            // A chest spawner can carry both chest loot and a mimic's death drop.
            const source = lootSource(id, resources);
            if (!source) continue;
            const {groups, spawners} = categories[source];
            groups.set(groupId, lootGrades.get(groupId.toLowerCase()) ?? null);
            if (!spawners.has(id)) spawners.set(id, {groupIds: new Set()});
            spawners.get(id).groupIds.add(groupId);
        }
    }
    catalogs.set(floor, categories);
    return categories;
}

function sourceSupport(floor, source) {
    const catalog = catalogFor(floor)[source];
    const resources = [
        ...[...catalog.spawners].filter(([, entry]) => entry.grades)
            .map(([id, {grades, fixed}]) => ({id, grades, fixed})),
        ...[...catalog.groups].map(([id, grades]) => ({id, grades, fixed: grades?.length === 1 && grades[0] === 0}))
    ];
    const scalable = resources.filter(resource => !resource.fixed);
    return {
        available: scalable.length ? profiles[floor].grades.filter(grade =>
            scalable.every(resource => resource.grades?.includes(grade))) : [],
        resources: resources.map(resource => resource.id).sort(),
        nativeFixed: resources.filter(resource => resource.fixed).map(resource => resource.id).sort()
    };
}

function validRequest(requested) {
    return requested === 'highest' || (Number.isSafeInteger(requested) && requested >= 0);
}

function select(available, requested) {
    return requested === 'highest' ? available.at(-1) ?? null : available.includes(requested) ? requested : null;
}

function resolveGrades(floor, overrides = {}) {
    catalogFor(floor);
    if (overrides === null || typeof overrides !== 'object' || Array.isArray(overrides)) {
        throw new TypeError('Grade overrides must be an object');
    }
    for (const [key, value] of Object.entries(overrides)) {
        if (!(SOURCE_NAMES.includes(key) || key === 'loot') || !validRequest(value)) {
            throw new RangeError('Invalid grade override for ' + key);
        }
    }
    const sources = Object.fromEntries(SOURCE_NAMES.map(source => {
        const rule = sourceSupport(floor, source);
        const canInheritLoot = source !== 'monster' && source !== 'boss';
        const defaultRequested = canInheritLoot && Object.hasOwn(overrides, 'loot') ? overrides.loot : 'highest';
        const requested = Object.hasOwn(overrides, source) ? overrides[source] : defaultRequested;
        const resolved = select(rule.available, requested);
        const status = resolved !== null ? 'resolved' : requested === 'highest' ? 'unknown' : 'unsupported';
        return [source, {
            requested, resolved, observed: null, status, available: rule.available,
            evidence: {catalog: dungeonEvidence, spawners: spawnerEvidence,
                loot: ['monster', 'boss'].includes(source) ? null : lootIndex.source,
                resources: rule.resources, nativeFixed: rule.nativeFixed}
        }];
    }));
    return {floor, sources};
}

function resolveResource(floor, source, policy, resource) {
    const {requested} = policy;
    if (!resource) return {requested, resolved: null, status: requested === 'highest' ? 'unknown' : 'unsupported'};
    const category = catalogFor(floor)[source];
    const spawner = category.spawners.get(resource);
    const group = category.groups.get(resource);
    if (spawner?.fixed || (group?.length === 1 && group[0] === 0)) {
        return {requested, resolved: null, status: 'native-fixed'};
    }
    const groups = spawner?.groupIds && Array.from(spawner.groupIds, id => category.groups.get(id));
    const options = spawner?.grades ? [spawner.grades] : group ? [group] : groups;
    const available = options?.length ? profiles[floor].grades.filter(grade =>
        options.every(list => list?.includes(grade))) : [];
    const exact = select(available, requested);
    return {requested, resolved: exact, status: exact !== null ? 'resolved' : requested === 'highest' ? 'unknown' : 'unsupported'};
}

module.exports = {resolveGrades, resolveResource, SOURCE_NAMES, normalBands, normalRequests};
