'use strict';

// Read-only audit of archived game tables and 3745 rules. No game or store session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const {sourceFile} = require('../../framework/generation/build-loot-index.cjs');
const index = require('../../framework/generation/loot-grades.json');
const profile = require('../../framework/layout/sources.json');
const catalog = require('../../runtime/lower-floor-3744/native/grade-catalog.json');
const {shape} = require('../../runtime/lower-floor-3744/backend/src/store/inventory-rules.cjs');
const itemCatalog = require('../../../../research/evidence/3094-native-all-item-catalog.json');
const spawners = require('../grade-rows/grade-rows.json').resources;
const replay = require('../evidence/grades-20261220/loot-replay.json');
const bytes = fs.readFileSync(sourceFile());
assert.equal(createHash('sha256').update(bytes).digest('hex'), index.sha256);
const assets = JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, '')).map(r => r.data);
const key = name => name.toLowerCase();
const lookup = new Map(assets.map(a => [key(a.Name), a]));
assert.equal(assets.length, lookup.size);
const asset = name => lookup.get(key(name));
const id = ref => ref.AssetPathName.split('.').at(-1);
const groups = assets.filter(a => a.Type === 'DCLootDropGroupDataAsset');
const rows = groups.flatMap(g => g.Properties.LootDropGroupItemArray.map(r => ({
    group: g.Name, grade: r.DungeonGrade ?? 0, pool: id(r['LootDropId[1]']),
    rate: id(r['LootDropRateId[2]']), count: r['LootDropCount[3]']
})));
function owners(field, name) {
    const refs = rows.filter(r => key(r[field]) === key(name));
    const unique = k => [...new Set(refs.map(r => r[k]))];
    return {rows: refs.length, groups: unique('group').sort(), grades: unique('grade').sort((a,b) => a-b)};
}
function detail(group, grade, pool) {
    const hits = rows.filter(r => r.group === group && r.grade === grade && r.pool === pool);
    assert.equal(hits.length, 1);
    const [r] = hits;
    const choices = asset(pool).Properties.LootDropItemArray.map(t => ({
        grade: t['LuckGrade[2]'], item: id(t.ItemId), count: t['ItemCount[1]']
    }));
    const weights = asset(r.rate).Properties.LootDropRateItemArray
        .filter(t => t['DropRate[1]'] > 0).map(t => [t.LuckGrade, t['DropRate[1]']]);
    return {...r, choices, weights, poolRefs: owners('pool', pool), rateRefs: owners('rate', r.rate)};
}
function deployed(floor, monster) {
    const source = 'Id_Spawner_New_Monster_' + monster;
    const grade = name => catalog.resources[floor].find(t => key(t.id) === key(name)).grade;
    const spawn = grade(source);
    const variants = spawners[source].rows.filter(t => t.grades.includes(spawn) && t.monster)
        .map(t => ({monster:t.monster, spawnWeight:t.rate, group:t.loot, drop:grade(t.loot)}));
    assert(variants.length && variants.every(v => v.drop === profile[floor].grades[1]));
    return {floor, source, spawn, variants};
}
const ghost = 'Id_LootDropGroup_GhostKing';
const sword = 'Id_LootDropGroup_SkeletonSwordman';
const hard = 'ID_LootDropGroup_SkeletonSwordman_Hard';
const routes = [deployed('crypt','GhostKing'), ...Object.keys(profile).map(f => deployed(f,'SkeletonSwordman'))];
const essence = detail(ghost,3022,'ID_Lootdrop_QuestItem_GhostlyEssence');
const brokenSword = detail(sword,3022,'ID_Lootdrop_QuestItem_RustyBrokenSword');
const baseline = [essence, brokenSword].flatMap(({group,pool}) => [0,2022].map(grade => {
    const {rate,weights,count} = detail(group,grade,pool);
    assert.deepEqual(weights, group === ghost ? [[0,9000],[2,1000]] : [[0,7000],[2,3000]]);
    return {group,grade,pool,rate,weights,count};
}));
assert.deepEqual(essence.weights, [[0,8500],[2,1500]]);
assert.deepEqual(brokenSword.weights, [[0,7000],[2,3000]]);
const ghostRoutes = [], swordRoutes = [];
for (const [source, entry] of Object.entries(spawners)) for (const t of entry.rows) {
    if (!t.grades.includes(3022)) continue;
    const route = {source, monster:t.monster, group:t.loot};
    if (t.loot === ghost) ghostRoutes.push(route);
    if (t.loot === sword || t.loot === hard) swordRoutes.push(route);
}
assert.deepEqual(ghostRoutes, [{source:routes[0].source,monster:'Id_Monster_GhostKing_Elite',group:ghost}]);
function verifyItem(example) {
    const item = example.choices[1].item;
    assert.deepEqual(example.choices,[{grade:0,item:'',count:1},{grade:2,item,count:1}]);
    assert.equal(example.count,1);
    const record = itemCatalog.records.find(t => t.id === 'DesignDataItem:' + item);
    const props = record.decoded.Properties;
    assert.equal(props['CanDrop[22]'],true);
    const {width,height,maxCount,sourceSHA256} = shape(record.id);
    assert.equal(sourceSHA256,record.sha256);
    assert.deepEqual(shape('ItemData:'+item),shape(record.id));
    assert.deepEqual([width,height,maxCount],[props['InventoryWidth[33]'],props['InventoryHeight[34]'],props['MaxCount[14]']]);
    return {item,rarity:props['RarityType[13]'].TagName,width,height,maxCount};
}
const registered = [verifyItem(essence),verifyItem(brokenSword)];

// Hypothetical single, extra roll. The array and identifiers live in memory only.
const mock = 'Id_Item_StudyGhostSeal';
assert(!itemCatalog.records.some(t => t.decoded.Name === mock));
for (const prefix of ['DesignDataItem:', 'ItemData:'])
    assert.throws(() => shape(prefix+mock),/Native item footprint unavailable/);
const extra = {group:ghost,grade:3022,count:1,pool:'StudyOnlySealPool',rate:'StudyOnlySealRate'};
extra.choices = [{grade:0,item:'',count:1},{grade:2,item:mock,count:1}];
extra.weights = [[0,9500],[2,500]];
assert(!asset(extra.pool) && !asset(extra.rate));
assert.equal(owners('pool',extra.pool).rows + owners('rate',extra.rate).rows,0);
const select = (set,grade) => {
    const exact = set.filter(t => t.grade === grade);
    return exact.length ? exact : set.filter(t => t.grade === 0);
};
let checked = 0;
const changed = [];
for (const g of groups) {
    const current = rows.filter(r => r.group === g.Name);
    const draft = g.Name === ghost ? [...current,extra] : current;
    for (const n of new Set([...current.map(t => t.grade),0,2021,2022,2023,3021,3022,3023,-1])) {
        const old = select(current,n), next = select(draft,n);
        checked++;
        if (next.includes(extra)) changed.push({group:g.Name,grade:n,before:old.length,after:next.length});
        assert.deepEqual(next.filter(t => t !== extra),old);
    }
}
assert.deepEqual(changed,[{group:ghost,grade:3022,before:9,after:10}]);
// Enumerate equal-weight tickets. No emulation of engine random numbers, Luck, or validity checks.
function tickets(weights) {
    for (const [,w] of weights) assert(Number.isSafeInteger(w) && w >= 0);
    const total = weights.reduce((sum,[,w]) => sum+w,0);
    assert.equal(total,10000);
    let hits = 0;
    for (let ticket = 0; ticket < total; ticket++) {
        let upper = 0;
        const [grade] = weights.find(([,weight]) => ticket < (upper += weight));
        if (grade === 2) hits++;
    }
    return {total,hits};
}
const odds = {ghost:tickets(essence.weights),sword:tickets(brokenSword.weights),study:tickets(extra.weights)};
odds.disabled = tickets([[0,10000],[2,0]]);
odds.full = tickets([[0,0],[2,10000]]);
assert.equal(odds.disabled.hits,0);
assert.equal(odds.full.hits,10000);
assert.equal(odds.study.hits,500);
const observed = replay.groups.filter(r => [sword,hard].includes(r.id)).map(({id,calls,actual})=>({id,calls,actual}));
assert.equal(observed.length,2);
assert(observed.every(r => r.actual === 3023 && r.calls > 0));
const report = {
    scope:'Offline original resources, deployed grade rules, archived selector calls and in-memory draft only',
    source:index.source,sha256:index.sha256,assets:assets.length,groups:groups.length,spawners:Object.keys(spawners).length,
    routes, ghostRoutes, swordRoutes, registered, baseline, essence, brokenSword,
    ghostRows:rows.filter(t => t.group === ghost && t.grade === 3022),
    archived:{session:replay.session,observed},
    draft:{extra,checked,changed,odds,registration:'absent; both shape lookups rejected as expected'}
};
process.stdout.write(JSON.stringify(report,null,2)+'\n');
