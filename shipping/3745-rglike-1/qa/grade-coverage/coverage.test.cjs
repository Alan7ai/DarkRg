'use strict';
// node --test candidates/3745/qa/grade-coverage/coverage.test.cjs
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const grades = require('./spawner-grades.json');
const classes = require('./actor-classes-3745.json');
const evidence = require('./evidence.json');
const delta = require('./changes.json');
const read = file => JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/, ''));
const generation = path.resolve(__dirname,'../../framework/generation');
const spawners = path.join(generation, 'spawner-grades.json');
const actorFile = path.join(generation, 'actor-classes-3745.json');
const floors = ['ruins','crypt','inferno'];
const names = row => Object.fromEntries(['MonsterId[3]','LootDropGroupId[2]','PropsId[4]']
    .map(key => [key.split('[')[0], row[key].AssetPathName.split('.').at(-1)]).filter(([,name]) => name));
const probe = JSON.parse(execFileSync('pwsh',['-NoProfile','-File',path.join(__dirname,'export.ps1')],
    {maxBuffer:12*1024*1024,windowsHide:true}));
const total = (items, predicate) => items.filter(predicate).length;
const expected = {
    ruins:[93,4181,4180,436,362,162], crypt:[180,7519,7507,877,600,149], inferno:[75,3374,3373,410,350,113]
};

test('all 348 levels agree on class-owned references, including renamed and extended exports', () => {
    assert.deepEqual(grades.errors, {});
    assert.equal(Object.keys(evidence.placements).length,348);
    for (const floor of floors) {
        const rooms = probe.rooms.filter(room=>room.floor===floor);
        const actors = rooms.flatMap(room=>room.actors);
        const floorIds = new Set();
        const monsters = actors.filter(a=>a.refs[0]?.id.includes('_Monster_'));
        const legacy = total(monsters,a=>a.name==='BP_GameSpawner_C' && a.refs[0].offset===42);
        for (const {module,layer,path,refs,actors} of rooms) {
            const actual = new Set();
            for(const actor of actors) {
                assert.equal(actor.owner,'PersistentLevel');
                if(!actor.refs.length) {
                    assert.match(actor.head,/^(01064E021503|0106060247021503)/);
                    continue;
                }
                assert.equal(actor.refs.length,1, path + ' export ' + actor.index);
                const [{id}] = actor.refs;
                actual.add(id);
                floorIds.add(id);
            }
            assert.deepEqual(actual,new Set(refs.map(ref=>ref.split('/').at(-1))),path);
            assert.deepEqual(actual,new Set(grades.placements[floor][module].layers[layer] || []), path);
            const assigned = total(actors,a=>a.refs.length);
            assert.deepEqual(evidence.placements[path],{assigned,unassigned:actors.length-assigned},path);
        }
        assert.deepEqual([rooms.length,actors.length,total(actors,a=>a.refs.length),monsters.length,legacy,floorIds.size],
                         expected[floor]);
    }
});

test('all native rows, including source rows without a monster, prop or loot ID, are accounted for', () => {
    assert.equal(Object.keys(grades.resources).length,242);
    assert.deepEqual(new Set(Object.keys(probe.resources)),new Set(Object.keys(grades.resources)));
    const ids = new Set();
    const empty = {};
    for (const [id,source] of Object.entries(probe.resources)) {
        const rows = [];
        const grade = grades.resources[id];
        source.forEach((row,ordinal)=>{
            const resources = names(row);
            if (resources.MonsterId) ids.add(resources.MonsterId);
            if (Object.keys(resources).length) rows.push({grades:row['DungeonGrades[1]'],resources});
            else empty['DungeonCrawler/Content/'+grade.asset.slice(6)+'.uasset#'+ordinal] = row;
        });
        assert.deepEqual(grade.rows,rows,id);
    }
    assert.deepEqual(evidence.emptyRows,empty);
    assert.equal(Object.keys(empty).length,14);
    assert.equal(ids.size,167);
    assert.deepEqual(ids,new Set(Object.keys(classes)));
    assert.equal(new Set(Object.values(classes)).size,162);
});

test('deployed catalogs match the independent export and retain every legacy placement', () => {
    assert.deepEqual(read(spawners), grades);
    assert.deepEqual(read(actorFile), classes);
    const baseline = new Set();
    for(const floor of floors) {
        const before = new Set(), after = new Set();
        const changed = [];
        for (const room of probe.rooms.filter(r=>r.floor===floor)) {
            const {module,layer} = room;
            const previous = new Set(room.actors.filter(a=>a.name==='BP_GameSpawner_C' && a.refs[0]?.offset===42)
                .map(a=>a.refs[0].id));
            const now = grades.placements[floor][module].layers[layer] || [];
            for (const id of previous) { before.add(id); baseline.add(id); }
            for (const id of now) after.add(id);
            const added = now.filter(id=>!previous.has(id));
            const removed = Array.from(previous).filter(id=>!now.includes(id));
            if(added.length||removed.length) changed.push({module,layer,added,removed});
        }
        assert.deepEqual(changed,delta[floor].layers);
        assert.deepEqual(new Set([...after].filter(id=>!before.has(id))),new Set(delta[floor].extra));
        assert.deepEqual(delta[floor].missing,[]);
        assert(delta[floor].layers.every(layer=>!layer.removed.length));
    }
    const priorClasses = new Set([...baseline].flatMap(id=>grades.resources[id].rows)
        .map(row=>row.resources.MonsterId).filter(Boolean));
    assert.deepEqual(new Set(Object.keys(classes).filter(id=>!priorClasses.has(id))),new Set(delta.classes));
    assert.deepEqual(new Set(Object.keys(grades.resources).filter(id=>!baseline.has(id))),new Set(delta.resources));
    assert.equal(delta.resources.length,22);
    assert.equal(delta.classes.length,5);
});

test('grade selection includes Beetles, Wraiths, Banshees and native fixed monsters without inventing rates', () => {
    const client=require(path.join(generation,'client-grades.cjs')).buildClientGrades();
    for (const [i,floor] of floors.entries()) {
        const top=3021+i;
        assert(Object.values(client.settings[floor]).every(grade=>grade===top));
        const ids = new Set(Object.values(grades.placements[floor]).flatMap(room=>Object.values(room.layers).flat()));
        const rules=client.resources[floor].filter(row=>['monster','boss'].includes(row.source));
        for(const id of ids) {
            const rows=grades.resources[id].rows;
            if (id!=='Id_Spawner_New_Props_SpiderPot' &&
                !(id.includes('_Monster_') && rows.some(r=>r.resources.MonsterId))) continue;
            const fixed=rows.every(r=>r.grades.every(g=>g===0));
            assert.deepEqual(rules.filter(rule=>rule.id===id).map(row=>row.grade),[fixed?0:top],id);
        }
    }
    for(const id of ['Id_Spawner_New_Monster_DeathBeetle','Id_Spawner_New_Monster_Wraith']) {
        const source=probe.resources[id].filter(row=>row['DungeonGrades[1]'].includes(3023));
        assert.deepEqual(source.map(row=>[names(row).MonsterId.split('_').at(-1),row['SpawnRate[5]']]),
            [['Elite',3000],['Nightmare',7000]]);
    }
    const goblin=probe.resources.Id_Spawner_Monster_LootGoblin;
    assert.deepEqual(goblin.map(row=>row['SpawnRate[5]']),[0,9800,0,9800]);
    assert.equal(client.resources.ruins.find(r=>r.id==='Id_Spawner_Monster_LootGoblin').grade,0);
    assert.equal(client.resources.ruins.find(r=>r.id==='Id_Spawner_New_Monster_Banshee').grade,3021);
    const statue=probe.resources.Id_Spawner_New_Monster_LivingStatue.filter(r=>r['DungeonGrades[1]'].includes(3023));
    assert.deepEqual(statue.map(r=>r['SpawnRate[5]']),[1700,6800,300,1200]);
    assert.equal(total(statue,r=>names(r).PropsId),2);
});
