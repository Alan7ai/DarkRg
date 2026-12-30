'use strict';
// Run from any directory. Read only the frozen source, static QA inputs and build scripts.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = file => fs.readFileSync(file,'utf8');
const types = [
  ['Statue01','Statue01','Buff.ShineofHealth'],
  ['Statue02','Statue02','Buff.DamageReduce.Activate'],
  ['Statue03','Statue03','Buff.AttackPower.Activate'],
  ['Statue04','Statue04','Buff.MoveSpeed.Activate'],
  ['CursedStatue01','StatueCursedPower','Debuff.CursedPower.Execute'],
  ['CursedStatue02','StatueCursedLuck','Debuff.CursedLuck.Execute']
];
let previous;
for (const branch of ['3745','3745-rglike-1']) {
  const root=path.resolve(__dirname,'../../../../candidates',branch);
  const file=relative=>path.join(root,relative);
  for(const [local,dest] of [['catalog.cjs','qa/shrine-groups'],['ShrineGroups3745.hpp','framework/native']])
    assert.equal(read(path.join(__dirname,local)),read(file(dest+'/'+local)),branch+' drift in '+local);
  const {header,groups,shrineCount}=require(file('qa/shrine-groups/catalog.cjs'));
  assert.equal(header,read(file('framework/native/ShrineCatalog3745.hpp')),branch+' stale generated table');
  if(previous) assert.equal(header,previous,'mode-specific table drift');
  previous=header;
  assert.equal(shrineCount,40);
  const keys=g=>g.path+'#'+g.parent.index;
  assert.equal(new Set(groups.map(keys)).size,46);
  const kinds=new Set(types.map(([key])=>'Id_Spawner_New_Props_'+key));
  const counts=groups.map(g=>g.candidates.filter(c=>kinds.has(c.kind)).length);
  assert.deepEqual(counts.slice(40),Array(6).fill(0));
  assert.equal(counts.filter((n,i)=>n===groups[i].candidates.length).length,37);
  assert.equal(counts.reduce((a,b)=>a+b),92);
  const census=require(file('qa/shrine-groups/groups.json'));
  assert.equal(census.flatMap(g=>g.candidates).filter(c=>kinds.has(c.kind)).length,142);
  const resources=require(file('qa/grade-rows/grade-rows.json')).resources;
  const assets=read(file('qa/shrine-reference/native-meta.txt')).split(/^ASSET /m);
  for(const [key,prop,cue] of types) {
    const rows=resources['Id_Spawner_New_Props_'+key].rows;
    assert.deepEqual(rows.map(r=>r.props),['Id_Props_'+prop]);
    assert.ok(header.includes('bind(u"Id_Props_'+prop+'")'));
    const bp=assets.find(a=>a.startsWith('DungeonCrawler/Content/DungeonCrawler/Props/Common/Statue/BP_'+prop+'.uasset '));
    const markers=['super=BP_StatueBase_C','super=InteractSucceed','"InCount"','"Ability.Props.Off"',
                   '"Ability.Props.On"','"State.Interactable.On"','"GameplayCue.Statue.'+cue+'"'];
    if(key.startsWith('Cursed')) markers.push('"HasEnoughHealthForInteract"','"HealthCostEffects"',
       '"AbilityBlockedReason.Interactable.NotEnoughHealth"','"Data.SetByCaller.Exec.HealthCostByMaxHealthRatio"');
    for(const marker of markers) assert.ok(bp && bp.includes(marker),branch+' '+prop+' missing '+marker);
  }
  const adapter=read(file('framework/native/client_sources.py'));
  for(const marker of ['src=shrine_rows(src)','shrine3745::identify(assets.shrines,refs)',
                       'shrine3745::filter(assets.shrines,layout.seed,source,name,*shrine,refs)'])
    assert.equal(adapter.split(marker).length,2,branch+' '+marker);
  assert.ok(read(file('framework/ue/build.py')).includes("SHRINE_STEM = 'SM_Cursed_Shrine_Fortune_01'"));
  console.log(branch+' OK. 6 native types, 142 shrine points, 92 grouped, 37 pure + 3 mixed + 6 other groups.');
}
