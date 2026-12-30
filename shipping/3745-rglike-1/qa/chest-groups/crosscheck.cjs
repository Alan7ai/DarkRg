'use strict';
// Reconcile the placement census with the three independently collected
// room reports. A label alone is not enough to identify a placed generator.
const assert = require('node:assert/strict');
const census = require('./groups.json');
const rows = require('../grade-rows/grade-rows.json').resources;
const {groups,shrineCount} = require('../shrine-groups/catalog.cjs');
const {pick} = require('../shrine-groups/review.cjs');
const isBox = text=>/Chest|Coffer/i.test(text);
for (const [kind,r] of Object.entries(rows)) {
    if (r.rows.some(row=>[row.props,row.loot,row.holder,row.lookup].some(isBox)))
        assert(isBox(kind),kind);
}
const reports = {
    ruins:require('../chest-audit-ruins/evidence.json').chestMarkers,
    crypt:require('../chest-audit-crypt/audit.json').actors.filter(c=>isBox(c.kind)),
    inferno:require('../chest-audit-inferno/report.json').points
};
function* leaves(nodes) {
    for (const item of nodes) {
        if (item.children) yield* leaves(item.children);
        else if(item.isChest) yield item;
    }
}
const floors={}, boxes=[];
for(const [floor,report] of Object.entries(reports)) {
    const listed = [];
    for(const g of census.filter(g=>g.floor===floor)) {
        const room=g.module.replace(/^Id_DungeonModule_/,'').replace(/^Ruins_/,'');
        for(const point of leaves(g.candidates)) {
            listed.push([room,g.layer,point.index,point.name,point.kind.replace(/^Id_Spawner_New_Props_/,'')].join('/'));
            boxes.push(g.path+'|'+point.name);
        }
    }
    const other=report.map(p=>[p.room??p.module,p.layer,p.index??p.id,p.name??p.actor,
        p.kind.replace(/^Id_Spawner_New_Props_/,'')].join('/'));
    assert.deepEqual(listed.sort(),other.sort(),floor);
    floors[floor]=listed.length;
}
assert.equal(new Set(boxes).size,1580);
const targets = [], draws=120000;
let eligible=0;
for(const [i,g] of groups.entries()) {
    const members=g.candidates.filter(c=>isBox(c.kind));
    if(!members.length) continue;
    for(const m of members) assert(boxes.includes(g.path+'|'+m.name));
    eligible+=members.length;
    const counts=g.candidates.map(()=>0);
    for(let seed=0;seed<draws;++seed) ++counts[pick(seed,i,counts.length)];
    const n=counts.length;
    for(const count of counts)assert((count-draws/n)**2*n<=36*(draws/n)*(n-1));
    targets.push({floor:g.floor,module:g.module,parent:g.parent.name,prior:i<shrineCount,
        group:i,counts,candidates:g.candidates.map(c=>c.kind)});
}
assert.deepEqual([eligible,targets.length,targets.filter(g=>g.prior).length],[11,9,3]);
assert.deepEqual([2,3].map(n=>targets.filter(g=>g.counts.length===n).length),[8,1]);
console.log(JSON.stringify({floors,eligible,excluded:boxes.length-eligible,draws,targets},null,2));
