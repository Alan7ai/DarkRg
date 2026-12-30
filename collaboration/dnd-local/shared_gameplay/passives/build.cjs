'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname,'../../../..');
const cfg = path.join(root,'candidates/3745/runtime/lower-floor-3744/backend/config');
const groups = fs.readFileSync(path.join(__dirname,'groups.jsonl'),'utf8').trim().split(/\r?\n/).map(line=>JSON.parse(line));
const items = require(path.join(root,'research/evidence/3094-native-all-item-catalog.json')).records;
const catalog = require(path.join(root,'research/evidence/915-native-perk-class-catalog.json')).records;
const classes = require(path.join(cfg,'native-class-perks.v1.json')).classes;
const shapes = require(path.join(cfg,'native-inventory-shapes.v5.json')).items;
const rules = [], effects = [];
for(const [classId,rows] of Object.entries(classes)) for(const row of rows){
  const source=catalog.find(r=>r.id===row.id);
  assert.equal(source.sha256,row.sha256);
  const p=source.decoded.Properties;
  assert.equal(p['CanUse[2]'],true);
  const names = k=>(p[k]||[]).map(v=>v.AssetPathName.split('.').at(-1));
  const ability=names('Abilities[8]'),effect=names('Effects[9]');
  effects.push({classId,id:row.id,ability,effect});
  for(const [field,allow] of [['AllowIdTagGroup[5]',true],['NotAllowIdTagGroup[6]',false]]){
    if(!p[field])continue;
    const group=groups.find(g=>p[field].ObjectPath==='/Game/'+g.path.slice('DungeonCrawler/Content/'.length,-7)+'.0');
    assert(group, row.id);
    const hashes=[];
    for(const item of items){
      if(!group.tags.includes(item.decoded.Properties['IdTag[1]']?.TagName))continue;
      const shape=shapes[item.id];
      if(!shape)continue;
      assert.equal(shape.sourceSHA256,item.sha256);
      hashes.push(shape.sourceSHA256);
    }
    assert(hashes.length);
    rules.push({classId,id:row.id,allow,hashes});
    console.log(group.kind,group.tags.length,hashes.length);
  }
}
assert.equal(rules.length,4);
assert.equal(effects.length,150);
for(const [file,data] of [['rules.json',rules],['effects.json',effects]]){
  fs.writeFileSync(path.join(__dirname,file),JSON.stringify(data,null,2)+'\n');
}
console.log('Perks, with Abilities, with Effects, neither',effects.length,effects.filter(x=>x.ability.length).length,effects.filter(x=>x.effect.length).length,effects.filter(x=>!x.ability.length&&!x.effect.length).map(x=>x.id));
