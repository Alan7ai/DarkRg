'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const grade = require('../grade-rows/grade-rows.json');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const target = path.join(__dirname, 'groups.json');
const shrine = /^Id_Spawner_New_Props_(?:Statue0[1-4]|CursedStatue0[12])$/;
const bytes = a => Buffer.from(a.body, 'hex');
function vec(a,i) {
    return [0,8,16].map(d=>{
        const v=bytes(a).readDoubleLE(i+d);
        assert.ok(Number.isFinite(v));
        return Math.round(v*1000)/1000 || 0;
    });
}
function classify(parent,candidates) {
    const statues=candidates.filter(x=>x.isShrine);
    assert.ok(statues.length);
    const spread=Math.max(...statues.flatMap(a=>statues.map(b=>Math.hypot(...a.xyz.map((x,i)=>x-b.xyz[i])))));
    let classification;
    if (!parent) {
        assert.equal(candidates.length,1);
        classification='standalone';
    } else if (statues.length<candidates.length) classification='mixed';
    else if (parent.label?.includes('_Or_')) {
        assert.equal(statues.length,2);
        const names=statues.map(x=>x.kind.split('Props_')[1]).sort();
        assert.deepEqual(names,parent.label.replace('GameSpawnerGroup_','').split('_Or_').sort());
        assert.ok(spread<126);
        classification='shared';
    } else {
        // Observed ranges for these exact layers only. Refuse unreviewed distances.
        assert.ok([3,4].includes(statues.length));
        assert.ok(spread<33 || spread>2800);
        classification=spread<33?'shared':'distant';
    }
    return {classification,shrineSpreadCm:Math.round(spread*1000)/1000};
}
const actor = (a, c, xyz) => ({
    name: a.number ? a.name+'_'+(a.number-1) : a.name,
    number: a.number, index: a.index, component: c.index, xyz,
});
function read(room) {
    const {info, imports, actors} = room;
    const byIndex = new Map(actors.map(a=>[a.index,a]));
    const entries = new Map(), roots = new Map();
    const group = a => /^(BP_GameSpawnerGroup_C|BP_SingleGameSpawnerGroup_C)$/.test(a?.name);
    for (const a of actors) {
        const label = bytes(a).toString('latin1').match(/GameSpawner_(Id_Spawner_New_Props_(?:Cursed)?Statue0[1-4])/);
        if (label || shrine.test(a.kind)) assert.equal(a.kind,label?.[1],info.path+' '+a.index);
    }
    assert.deepEqual([...new Set(actors.filter(a=>shrine.test(a.kind)).map(a=>a.kind))].sort(),
        imports.map(p=>p.split('/').at(-1)).sort());
    for (const c of actors) {
        let offset;
        if (c.name==='SceneComponent' && c.body.startsWith('680214')) offset=c.body.startsWith('68021403')?10:12;
        else if (c.name==='StaticMeshComponent0' && c.body.startsWith('7F002802')) offset=6;
        else if (c.name==='DefaultSceneRoot' && c.body.startsWith('0102030')) offset=9;
        const root = offset && byIndex.get(bytes(c).readUInt32LE(offset)-1);
        const owner = byIndex.get(+c.outer);
        const parent = root && byIndex.get(+root.outer);
        if (!shrine.test(owner?.kind) && !group(parent)) continue;
        if (!offset && c.name!=='SceneComponent') continue;
        if (offset) assert.ok(group(parent),info.path);
        const key = parent ? parent.index : owner.index;
        if (!entries.has(key)) entries.set(key,[]);
        entries.get(key).push({owner,c,offset});
        if (parent) roots.set(key,{parent,root});
    }
    const rows = [];
    for (const [key,children] of entries) {
        if (!children.some(({owner})=>shrine.test(owner?.kind))) continue;
        let parent=null;
        if (roots.has(key)) {
            const {parent:p,root} = roots.get(key);
            assert.match(p.body,/^00023C021503/);
            assert.match(root.body,/^05(029A|0499)04070301/);
            parent={...actor(p,root,vec(root,7)),rotation:root.body.startsWith('050499')?vec(root,31):[0,0,0],
                label:bytes(p).toString('latin1').match(/(?:BP_)?GameSpawnerGroup\w*/)?.[0]??null};
        }
        const candidates=children.map(({owner:a,c,offset})=>{
            assert.equal(c.name,'SceneComponent');
            assert.match(c.body,/^6802(180[357]|1403|1402030[35]|14020403)2B03FFFF6045/);
            const xyz = /^680214(03|020403)/.test(c.body)?[0,0,0]:vec(c,offset?16:10);
            const rows = grade.resources[a.kind].rows;
            const isShrine = shrine.test(a.kind);
            if (isShrine) {
                assert.equal(rows.length,1);
                assert.equal(rows[0].rate,10000);
                assert.ok(rows[0].props);
            }
            return {...actor(a,c,xyz),parentOffset:offset??null,kind:a.kind,
                props:rows.length===1?rows[0].props:null,isShrine};
        }).sort((a,b)=>a.index-b.index);
        const {classification,shrineSpreadCm}=classify(parent,candidates);
        rows.push({...info,classification,parent,candidates,shrineSpreadCm});
    }
    assert.equal(rows.flatMap(x=>x.candidates).filter(c=>c.isShrine).length,actors.filter(a=>shrine.test(a.kind)).length);
    return rows;
}
function verify(groups) {
    const seen = new Set(), count = {}, positions = new Map();
    for (const row of groups) {
        const room=getCatalog(row.floor).modules.find(m=>m.moduleId===row.module);
        assert.equal(room.layers[row.layer],row.path);
        assert.equal(room.layerSha256[row.layer].toLowerCase(),row.hash.toLowerCase());
        const {classification,shrineSpreadCm}=classify(row.parent,row.candidates);
        assert.equal(row.classification,classification);
        assert.equal(row.shrineSpreadCm,shrineSpreadCm);
        for(const c of row.candidates){
            const key=row.path+'|'+c.name;
            assert(!seen.has(key),key);
            seen.add(key);
            assert.equal(c.isShrine,shrine.test(c.kind));
            assert.equal(c.number,Number(c.name.split('_').at(-1))+1);
            if(c.isShrine) {
                assert.equal(c.props,grade.resources[c.kind].rows[0].props);
                const [pitch,yaw,roll]=row.parent?.rotation??[0,0,0];
                assert.equal(Math.abs(pitch)+Math.abs(roll),0);
                const theta=yaw*Math.PI/180, [x,y,z]=c.xyz;
                const [ox,oy,oz]=row.parent?.xyz??[0,0,0];
                const xyz=[ox+x*Math.cos(theta)-y*Math.sin(theta),oy+x*Math.sin(theta)+y*Math.cos(theta),oz+z];
                if (!positions.has(row.module)) positions.set(row.module,[]);
                const prior=positions.get(row.module);
                for (const other of prior) if (other.row!==row) {
                    assert.ok(Math.hypot(...xyz.map((v,i)=>v-other.xyz[i]))>380,'Review separate groups in '+row.module);
                }
                prior.push({row,xyz});
            }
        }
        count[row.classification]=(count[row.classification]||0)+1;
    }
    assert.deepEqual(count,{standalone:44,shared:37,mixed:6,distant:1});
    assert.equal(seen.size,148);
    assert.equal(groups.flatMap(r=>r.candidates).filter(c=>c.isShrine).length,142);
    assert.equal(new Set(groups.map(r=>r.path)).size,54);
    console.log(count,'actors:',seen.size);
}
if (process.argv.includes('--assets') || process.argv.includes('--write')) {
    const raw = execFileSync('pwsh',['-NoProfile','-File',path.join(__dirname,'collect.ps1')],{maxBuffer:32*1024*1024});
    const groups = JSON.parse(raw).flatMap(read);
    verify(groups);
    if (process.argv.includes('--write')) fs.writeFileSync(target,JSON.stringify(groups,null,2)+'\n');
    else assert.deepEqual(groups,JSON.parse(fs.readFileSync(target)));
} else verify(JSON.parse(fs.readFileSync(target)));
