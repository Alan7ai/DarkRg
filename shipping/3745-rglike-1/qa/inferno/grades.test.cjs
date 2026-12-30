'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {buildClientGrades} = require('../../framework/generation/client-grades.cjs');
const {SOURCE_NAMES,resolveGrades} = require('../../framework/generation/grades.cjs');
const {gradeReport} = require('../../framework/evidence/grades3744.cjs');
const index = require('../../framework/generation/spawner-grades.json');
const actorClasses = require('../../framework/generation/actor-classes-3745.json');
const oldClasses = require('../../framework/generation/actor-classes-3744.json');
const activePolicy = require('../../framework/generation/active-grades.json');

test('actual Inferno grade resources select 3023 in all eight source classes', () => {
    const catalog = buildClientGrades();
    assert.deepEqual(Object.fromEntries(Object.entries(catalog.resources).map(([floor,rows]) => [floor,rows.length])),
        {ruins:163,crypt:136,inferno:141});
    assert.deepEqual(catalog.settings.inferno,Object.fromEntries(SOURCE_NAMES.map(source => [source,3023])));
    assert.deepEqual(catalog.resources.inferno.filter(row => row.source === 'boss'),
        [{id:'Id_Spawner_Monster_DemonOverseer',source:'boss',grade:3023}]);
    const bossRows = index.resources.Id_Spawner_Monster_DemonOverseer.rows;
    assert.deepEqual(bossRows.filter(row => row.grades.includes(3023)).map(row => row.resources.MonsterId),
        ['Id_Monster_DemonOverseer_Elite']);
    assert.ok(catalog.resources.inferno.some(row => row.id === 'ID_LootDropGroup_DemonOverseer' &&
        row.source === 'drop' && row.grade === 3023));
    assert.equal(resolveGrades('inferno',{boss:2023}).sources.boss.resolved,2023);
    assert.throws(() => buildClientGrades({inferno:{boss:3022}}),/Unsupported native grade/);
});

test('167 monster IDs resolve to native actors and preserve previous classes', () => {
    const nativeIds = new Set(Object.values(index.resources).flatMap(asset => asset.rows)
        .flatMap(row => row.resources.MonsterId ?? []));
    assert.equal(nativeIds.size,167);
    assert.equal(Object.keys(actorClasses).length,167);
    assert.deepEqual(new Set(Object.keys(actorClasses)),nativeIds);
    for (const [id,path] of Object.entries(oldClasses)) assert.equal(actorClasses[id],path);
    for (const path of Object.values(actorClasses)) {
        assert.match(path,/^\/Game\/DungeonCrawler\/(?:Characters|Props)\/.+\/(BP_[A-Za-z0-9_]+)\.\1_C$/);
    }
    assert.equal(actorClasses.Id_Monster_DemonOverseer_Elite,
        '/Game/DungeonCrawler/Characters/Monster/DemonOverseer/BP_DemonOverseer_Elite.BP_DemonOverseer_Elite_C');
});

test('third-floor observation extension stays independent of legacy two-floor counters', () => {
    const catalog = {...buildClientGrades(),requests:activePolicy};
    const identity = {matchKey:'ab'.repeat(16),generation:23};
    const plan = {...identity,floors:{ruins:{},crypt:{},inferno:{}}};
    const base = Buffer.alloc(1552), third = Buffer.alloc(776);
    for (const [floor,n] of [['ruins',0],['crypt',194],['inferno',0]]) {
        const target = floor === 'inferno' ? third : base;
        const grade = catalog.settings[floor].boss;
        for (const source of SOURCE_NAMES) {
            const slot = catalog.resources[floor].findIndex(row => row.source === source && row.grade);
            target.writeUInt32LE((1<<16)|grade,(n+slot)*4);
        }
    }
    const sample = {grades:{...identity,catalog:catalog.catalogHash.slice(0,8),observations:base.toString('base64')}};
    assert.equal(gradeReport(identity,[sample],catalog).status,'observed');
    assert.equal(gradeReport(plan,[sample],catalog).status,'partial');
    assert.equal(gradeReport(plan,[sample],catalog).floors.inferno.sources.boss.actual,null);
    const observed = {...sample,grades:{...sample.grades,infernoObservations:third.toString('base64')}};
    const report = gradeReport(plan,[sample,observed],catalog,true);
    assert.equal(report.status,'observed');
    assert.deepEqual(report.floors.ruins.sources.boss.actual,{3021:1});
    assert.deepEqual(report.floors.crypt.sources.boss.actual,{3022:1});
    assert.deepEqual(report.floors.inferno.sources.boss.actual,{3023:1});
    assert.equal(gradeReport(plan,[sample,{grades:{...observed.grades,generation:24}}],catalog).status,'partial');
    assert.equal(gradeReport(plan,[{grades:{...sample.grades,infernoObservations:'bad'}}],catalog).status,'partial');
    third.writeUInt32LE((1<<16)|3022,catalog.resources.inferno.findIndex(r=>r.source==='boss')*4);
    const wrong = {grades:{...observed.grades,infernoObservations:third.toString('base64')}};
    assert.equal(gradeReport(plan,[wrong],catalog).status,'grade-mismatch');
});
