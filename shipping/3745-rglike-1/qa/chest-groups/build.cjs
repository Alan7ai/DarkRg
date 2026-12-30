'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const grade = require('../grade-rows/grade-rows.json');
const target = path.join(__dirname,'groups.json');
const isChest = kind=>/^Id_Spawner_.*(?:Chest|Coffer)/.test(kind);
const bytes = a=>Buffer.from(a.body,'hex');
const rounded = x=>Math.round(x*1000)/1000 || 0;
const vec = (a,offset)=>[0,8,16].map(d=>{
    const v=bytes(a).readDoubleLE(offset+d);
    assert.ok(Number.isFinite(v) && Math.abs(v)<100000);
    return rounded(v);
});
const zero = [0,0,0];
const group = 'BP_GameSpawnerGroup';
const linker = 'BP_GameObjectLinker';
const subgroup = 'BP_SubGroup';
const spawner = 'BP_GameSpawner';
// Reviewed parent export, followed by every immediate child export and its imported spawner.
// Distances only validate this list. A new nearby pair must be reviewed separately.
const reviewed = new Map([
    ['Ruins_GreatHall_01_Destroyed/110','BP_GameSpawnerGroup_C_1 33:BP_GameSpawner_C_19:Props_ChestMedium 37:BP_GameSpawner_C_22:Monster_SkeletonFootmanFromFakeDeath'],
    ['Ruins_Keep/114','BP_GameObjectLinker_C_1 25:BP_GameSpawner_C_19:Props_OrnateChestLargeRandom 27:BP_GameSpawner_C_20:Props_ChestMedium'],
    ['Ruins_UndergroundAltar_01/115','BP_GameSpawnerGroup_C_2 27:BP_GameSpawner_C_0:Props_ChestLarge 37:BP_GameSpawner_C_18:Props_OrnateChestLargeRandom'],
    ['Ruins_Square_02/58','BP_GameSpawnerGroup_C_1 20:BP_WoodChestMedium_HR_C_1:LootDrop_Trinkets 40:BP_WoodChestMedium_HR_C_28:Props_ChestMedium'],
    ['Ruins_Square_02/59','BP_GameSpawnerGroup_C_3 31:BP_WoodChestMedium_HR_C_2:LootDrop_Trinkets 38:BP_WoodChestMedium_HR_C_26:Props_ChestMedium'],
    ['AdmirerRoom/44','BP_SingleGameSpawnerGroup_C_1 4:BP_GameSpawner14_12:Props_ChestMedium 16:BP_GameSpawner14_6:Props_Statue02 17:BP_GameSpawner14_7:Props_Statue03'],
    ['Crypt_MadCorridors/215','BP_GameSpawnerGroup_C_33 164:BP_GameSpawner_C_10:Props_ChestSpecial 202:BP_GameSpawner_C_7:Props_Hoard01_6'],
    ['LowPyramid/52','BP_GameSpawnerGroup_C_0 26:BP_GameSpawner_C_1:Props_Statue03 44:BP_GameSpawner_C_3:Props_ChestLarge'],
    ['LowPyramid/53','BP_GameSpawnerGroup_C_1 41:BP_GameSpawner_C_25:Props_ChestLarge 49:BP_GameSpawner_C_7:Props_Statue04']
]);
function classify({module,parent,candidates}) {
    const spreadCm=rounded(Math.max(...candidates.flatMap(a=>candidates.map(b=>Math.hypot(...a.xyz.map((v,i)=>v-b.xyz[i]))))));
    let classification;
    const key=module.replace(/^Id_DungeonModule_/,'')+'/'+parent?.index;
    if (!parent) {
        assert.equal(candidates.length,1);
        classification='standalone';
    }
    else if (parent.class===linker) classification='linked';
    else if (candidates.some(c=>c.children)) classification='nested';
    else if (candidates.length===1) classification='single';
    else if (reviewed.has(key)) {
        assert.equal(parent.class,group);
        assert.ok(candidates.every(c=>c.class===spawner && c.parentOffset===12));
        const members=candidates.map(c=>c.index+':'+c.name+':'+c.kind.replace(/^Id_Spawner_New_/,''));
        assert.equal(parent.name+' '+members.join(' '),reviewed.get(key));
        assert.ok(spreadCm<100,key);
        classification=candidates.every(c=>c.isChest)?'shared':'mixed';
    } else {
        assert.ok(spreadCm>=150,key);
        classification='distant';
    }
    return {classification,spreadCm};
}
function attachment(c) {
    if (c.name==='SceneComponent' && c.body.startsWith('680214')) {
        if(c.body.startsWith('68021403'))return 10;
        if(c.body.startsWith('6802140203020103'))return 14;
        return 12;
    }
    if (c.name==='StaticMeshComponent0' && /^7F002802030[35]/.test(c.body))return 6;
    if (['DefaultSceneRoot','RootScene'].includes(c.name) && c.body.startsWith('0102030'))
        return c.body.startsWith('010203020102')?11:9;
    if (c.name==='PedestalMesh' && c.body.startsWith('7F00280203049904070301'))return 11;
    if (c.name==='SceneComp' && c.body.startsWith('01020303'))return 4;
    if (c.name==='LightComponent0' && c.body.startsWith('0802AD0411020304130301'))return 19;
    if (c.name==='LightComponent0' && c.body.startsWith('010205020202AD0411020304130301'))return 28;
    if (c.name==='StaticMeshComponent0' && c.body.startsWith('04027F000E0214020307'))return 20;
    if (c.name==='StaticMeshComponent0' && c.body.startsWith('04027F000E02140203061203'))return 22;
    return null;
}
function actor(a,c,xyz) {
    return {name:a.number?a.name+'_'+(a.number-1):a.name,number:a.number,index:a.index,
        class:a.class,component:c.index,xyz};
}
function read({info,actors,imports}) {
    const byIndex=new Map(actors.map(a=>[a.index,a]));
    const chests=actors.filter(a=>isChest(a.kind));
    assert.deepEqual([...new Set(chests.map(a=>a.kind))].sort(),imports.map(p=>p.split('/').at(-1)).sort());
    for(const a of actors) {
        // Two known fragments have no spawner import, e.g. empty editor markers.
        if(a.class===spawner && !a.kind)assert.match(a.body,/^(01064E021503|0106060247021503)/);
        const label=bytes(a).toString('latin1').match(/GameSpawner_(Id_Spawner_\w+|Restored_\w+)/)?.[1]?.replace(/^Restored_/,'Id_Spawner_New_Props_');
        if(isChest(label) || isChest(a.kind))assert.equal(a.kind,label,info.path+' '+a.index);
    }
    const children=new Map(),components=new Map(),entries=new Map();
    for(const c of actors) {
        const a=byIndex.get(+c.outer);
        const offset=attachment(c);
        if(!offset && !(c.name==='SceneComponent' && isChest(a?.kind)))continue;
        const root=offset && byIndex.get(bytes(c).readUInt32LE(offset)-1);
        const parent=root && byIndex.get(+root.outer);
        if(!isChest(a?.kind) && ![group,subgroup,linker].includes(parent?.class))continue;
        if(offset)assert.ok(parent && a,info.path);
        if(parent) {
            if(!children.has(parent.index))children.set(parent.index,[]);
            children.get(parent.index).push(a);
            components.set(parent.index,root);
        }
        assert.ok(!entries.has(a.index),a.name);
        entries.set(a.index,{c,offset,parent});
    }
    function candidate(a) {
        const {c,offset}=entries.get(a.index);
        if(c.name==='SceneComponent')assert.match(c.body,/^6802(180[35]|1903|1403|1402030[35]|14020403|140203020103)2B03FFFF6045/);
        const xyz=/^6802(1903|1403|14020403)/.test(c.body)?zero:vec(c,offset?offset+4:10);
        const result={...actor(a,c,xyz),parentOffset:offset,kind:a.kind,isChest:isChest(a.kind)};
        if(a.class===spawner) {
            assert.ok(a.kind,info.path+' '+a.index);
            result.kindOffset=a.field;
            // Cross-check the actor's reference back to its component. Some
            // fragments store an extra field between the two references.
            const gap=a.field===47?5:(a.field===44 || a.body.startsWith('01060602020443021503'))?8:4;
            assert.equal(bytes(a).readUInt32LE(a.field+gap),c.index+1,info.path+' '+a.index);
        } else if([group,subgroup,linker].includes(a.class))result.children=branches(a);
        return result;
    }
    function branches(p) {
        return (children.get(p.index)??[]).map(candidate).sort((a,b)=>a.index-b.index);
    }
    const rows=new Map();
    for(const a of chests) {
        let top=a;
        while(entries.get(top.index)?.parent)top=entries.get(top.index).parent;
        if(rows.has(top.index))continue;
        let parent=null;
        if(top!==a) {
            const root=components.get(top.index);
            assert.ok([group,linker].includes(top.class));
            assert.match(root.body,/^05(029A|0499)04070301/);
            assert.match(top.body,/^000(23[AC]|43B)021503/);
            assert.equal(bytes(top).readUInt32LE(6),root.index+1);
            parent={...actor(top,root,vec(root,7)),rotation:root.body.startsWith('050499')?vec(root,31):zero,
                label:bytes(top).toString('latin1').match(/(?:BP_)?(?:Single)?Game(?:SpawnerGroup|ObjectLinker)\w*/)?.[0]??null};
        }
        const row={...info,parent,candidates:parent?branches(top):[candidate(a)]};
        rows.set(top.index,{...row,...classify(row)});
    }
    return [...rows.values()];
}
function verify(groups) {
    const seen=new Set(),counts={},floors={},fields={},selected=new Set();
    const catalogs=new Map(['ruins','crypt','inferno'].map(f=>[f,new Map(getCatalog(f).modules.map(m=>[m.moduleId,m]))]));
    for(const row of groups) {
        const room=catalogs.get(row.floor).get(row.module);
        assert.equal(room.layers[row.layer],row.path);
        assert.equal(room.layerSha256[row.layer].toLowerCase(),row.hash.toLowerCase());
        assert.deepEqual(classify(row),{classification:row.classification,spreadCm:row.spreadCm});
        if(['shared','mixed'].includes(row.classification))selected.add(row.module.replace(/^Id_DungeonModule_/,'')+'/'+row.parent.index);
        counts[row.classification]=(counts[row.classification]??0)+1;
        let found=0;
        function check(c,parent) {
            const key=row.path+'|'+c.name;
            assert.ok(!seen.has(key),key);
            seen.add(key);
            assert.equal(c.isChest,isChest(c.kind));
            if(c.number)assert.equal(c.number,Number(c.name.split('_').at(-1))+1);
            assert.equal(!!parent,!!c.parentOffset);
            if(c.isChest) {
                assert.equal(c.class,spawner);
                assert.ok(grade.resources[c.kind]?.rows.length);
                floors[row.floor]=(floors[row.floor]??0)+1;
                fields[c.kindOffset]=(fields[c.kindOffset]??0)+1;
                found++;
            }
            for(const child of c.children??[])check(child,c);
        }
        for(const c of row.candidates)check(c,row.parent);
        assert.ok(found);
    }
    assert.deepEqual(floors,{ruins:467,crypt:660,inferno:453});
    assert.deepEqual(fields,{20:13,42:1552,44:4,45:9,52:2});
    assert.equal(new Set(groups.map(r=>r.path)).size,115);
    assert.deepEqual(counts,{standalone:1487,linked:9,nested:3,mixed:7,distant:18,shared:2,single:2});
    assert.deepEqual(selected,new Set(reviewed.keys()));
    assert.equal(seen.size,1677);
    console.log(counts,floors,fields,seen.size);
}
if(process.argv.includes('--write') || process.argv.includes('--assets')) {
    const raw=execFileSync('pwsh',['-NoProfile','-File',path.join(__dirname,'collect.ps1')],{maxBuffer:32*1024*1024});
    const groups=JSON.parse(raw).flatMap(read);
    verify(groups);
    if(process.argv.includes('--write'))fs.writeFileSync(target,JSON.stringify(groups,null,2)+'\n');
    else assert.deepEqual(groups,JSON.parse(fs.readFileSync(target)));
} else verify(JSON.parse(fs.readFileSync(target)));
