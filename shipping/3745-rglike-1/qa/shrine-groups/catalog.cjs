'use strict';
// Turn the authenticated room census into a small table of exact actor keys.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const raw = require('./groups.json');
const rows = require('../grade-rows/grade-rows.json').resources;
const shrines = raw.filter(g=>g.classification==='shared' ||
  (g.classification==='mixed' && ['Id_DungeonModule_AdmirerRoom','Id_DungeonModule_LowPyramid'].includes(g.module)));
// Append only. The first 40 ordinals also determine the existing per-run rolls.
const chests = require('../chest-groups/groups.json').filter(g=>['shared','mixed'].includes(g.classification));
const groups = [...shrines];
const identity = g=>g.candidates.map(c=>[c.index,c.name,c.number,c.kind,c.xyz]);
for (const g of chests) {
  assert.equal(g.parent.class,'BP_GameSpawnerGroup');
  assert(g.candidates.some(c=>c.isChest));
  const existing=shrines.find(s=>s.path===g.path && s.parent.index===g.parent.index);
  if (existing) {
    assert.equal(existing.hash,g.hash);
    assert.deepEqual(identity(existing),identity(g));
  } else {
    assert.equal(g.candidates.length,2);
    assert(g.candidates.every(c=>c.class==='BP_GameSpawner' && !c.children));
    groups.push(g);
  }
}
assert.deepEqual([shrines.length,chests.length,groups.length],[40,9,46]);
const paths = [...new Set(groups.map(g=>g.path))];
const kinds = [...new Set(groups.flatMap(g=>g.candidates.map(x=>x.kind)))];
// One matching key may occur in several generators (including mimic rows).
// This index records membership only; the engine owns the actual weighted rows.
assert(kinds.length<=31);
const signatures=new Map();
for (const [i,kind] of kinds.entries()) for(const row of rows[kind].rows) {
  assert(!row.lookup && !(row.props && row.monster) && (row.props || row.monster || row.loot));
  const key=JSON.stringify([row.props,row.monster,row.loot]);
  if (!signatures.has(key)) signatures.set(key,{
    kinds:0,monster:!!row.monster,asset:row.props||row.monster,loot:row.loot
  });
  signatures.get(key).kinds |= 1<<i;
}
const templates = [...signatures.values()];
const ids = [...new Set(templates.flatMap(t=>[t.asset,t.loot]).filter(Boolean))];
const names = [...new Set(groups.flatMap(g=>g.candidates.map(c=>c.name.replace(/_\d+$/,''))))];
assert.deepEqual(names,['BP_GameSpawner_C','BP_GameSpawner14','BP_WoodChestMedium_HR_C']);
assert.deepEqual([paths.length,groups.length,kinds.length,templates.length],[31,46,13,33]);
assert.deepEqual([2,3,4].map(n=>groups.filter(g=>g.candidates.length===n).length),[32,13,1]);
const data = [], markers = [], placed = new Set();
for(const [index,g] of groups.entries()){
  const first=markers.length;
  assert.ok(g.parent && g.candidates.some(c=>c.isShrine || c.isChest));
  if(index<shrines.length && g.classification==='mixed') {
    assert.ok(g.candidates.every(x=>x.isShrine || /_Props_Chest(Large|Medium)$/.test(x.kind)));
    for(const x of g.candidates) for(const y of g.candidates)
      assert.ok(Math.hypot(...x.xyz.map((n,i)=>n-y.xyz[i]))<=7);
  }
  for(const c of g.candidates){
    assert.ok(c.number>=1 && c.number<=297);
    const name=names.indexOf(c.name.slice(0,c.name.lastIndexOf('_')));
    assert.equal(names[name]+'_'+(c.number-1),c.name);
    const key=g.path+'|'+c.name;
    assert(!placed.has(key),key);
    placed.add(key);
    markers.push([c.number,name,kinds.indexOf(c.kind)]);
  }
  data.push([paths.indexOf(g.path),first,markers.length-first]);
}
assert.equal(markers.length,107);
assert(ids.length<255);
function table(type,name,items) {
  return 'inline constexpr '+type+' '+name+'[] = {\n'+items.map(x=>'    {'+x.join(',')+'},').join('\n')+'\n};\n';
}
function init(field,values) {
  return values.map((v,i)=>{
    assert.match(v,/^[a-zA-Z0-9_/]+$/);
    return '    cache.'+field+'['+i+']=bind(u"'+v+'");';
  }).join('\n');
}
const header = '// Built by qa/shrine-groups/catalog.cjs from the three original room catalogs.\n'+
  'namespace shrine3745 {\n'+
  'struct Group {unsigned char path, first, count;};\n'+
  'struct Point {unsigned short number; unsigned char actor, kind;};\n'+
  'struct Choice {unsigned kinds; unsigned char monster, asset, loot;};\n'+
  table('Group','groups',data)+table('Point','points',markers)+
  table('Choice','choices',templates.map(t=>[t.kinds,+t.monster,t.asset?ids.indexOf(t.asset):255,t.loot?ids.indexOf(t.loot):255]))+
  'struct Observation {unsigned char seen, kept, skipped, unexpected;};\n'+
  'struct Cache {\n    unsigned version; Observation notes['+groups.length+'];\n    Name paths['+paths.length+'], actors['+names.length+'], objects['+ids.length+'];\n};\n'+
  'template<class Binder> static void prepare(Cache& cache, Binder bind) {\n'+
  init('paths',paths)+'\n'+init('actors',names)+'\n'+init('objects',ids)+'\n'+
  '    for(auto& note:cache.notes) note={};\n    cache.version=0x36524853;\n}\n}\n';
const file=path.resolve(__dirname,'../../framework/native/ShrineCatalog3745.hpp');
if(require.main===module){
  if(process.argv.includes('--write'))fs.writeFileSync(file,header);
  assert.equal(fs.readFileSync(file,'utf8'),header);
  console.log(JSON.stringify({groups:groups.length,markers:markers.length,names:ids.length,packages:paths.length,
    floors:Object.fromEntries(['ruins','crypt','inferno'].map(f=>[f,groups.filter(g=>g.floor===f).length]))}));
}
module.exports={groups,templates,header,shrineCount:shrines.length};
