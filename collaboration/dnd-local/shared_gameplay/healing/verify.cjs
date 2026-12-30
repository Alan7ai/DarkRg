'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {install, families} = require('./materialization.cjs');
const root = path.resolve(__dirname, '../../../..');
const catalog = require(path.join(root, 'backend/config/native-item-materialization.v3.json')).items;
const items = require(path.join(root, 'research/evidence/3094-native-all-item-catalog.json')).records;
const rules = structuredClone(catalog);
install(rules);
install(rules);
for (const key of Object.keys(catalog)) assert.deepEqual(rules[key], catalog[key]);
const medical = items.filter(({id}) => /^DesignDataItem:Id_Item_(Bandage|HealingPotion|Hemostatic|SurgicalKit)_\d+$/.test(id));
assert.equal(medical.length, 28);
assert.equal(Object.keys(rules).length, Object.keys(catalog).length+26);
assert.equal(new Set(medical.map(r=>r.id)).size, 28);
const move = 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_MoveSpeed';
const property = {propertyTypeId:move, propertyValue:-10};
for (const {id,decoded} of medical) {
  const p = decoded.Properties;
  const rule = rules[id];
  assert.equal(rule.resource,p['PrimaryProperty[42]'].AssetPathName);
  assert.equal(rule.nativeId,'ItemData:'+decoded.Name);
  const [, , family, grade] = decoded.Name.split('_');
  const asset = x => x.AssetPathName.split('.').pop();
  const targets = ['SurgicalKit','Bandage'].includes(family);
  const drink = family==='HealingPotion';
  assert.equal(p['MaxCount[14]'],family==='SurgicalKit'?1:3);
  assert.equal(p['UtilityType[10]'].TagName, 'Type.Item.Utility.'+(drink?'Drink':'Consumable'));
  assert.deepEqual(p['Abilities[38]'].map(asset), (targets?['','ToTarget']:['']).map(t=>'Id_ItemAbility_'+family+'Consume'+t+'_'+grade));
  if (drink) assert.equal(p['ConsumeData[30]'],undefined);
  else assert.equal(asset(p['ConsumeData[30]']),'Id_ItemConsume_'+family+'_'+grade);
}
if (process.argv.includes('--assets')) {
  for (const family of families) {
    const name='Id_ItemProperty_Primary_'+family;
    const source='DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/ItemProperty/ItemProperty/'+name+'.uasset';
    const output=execFileSync(path.join(root,'tools/dotnet10/dotnet.exe'),[
      'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll','--inventory-property-resource',
      '--asset-names='+name,'--asset-path='+source],{cwd:root,encoding:'utf8'});
    const data=JSON.parse(output.slice(output.indexOf('{',output.indexOf('EXPORT DCItemPropertyDataAsset '+name+' '))));
    assert.equal(data.Package+'.'+data.Name, rules['DesignDataItem:Id_Item_'+family+'_1001'].resource);
    const rows=data.Properties.ItemPropertyItemArray;
    assert.equal(rows.length,1);
    assert.equal('DesignDataItemPropertyType:'+rows[0].PropertyTypeId.AssetPathName.split('.').pop(), move);
    assert.deepEqual([rows[0]['MinValue[1]'],rows[0]['MaxValue[2]']],[-10,-10]);
  }
  console.log('Verified four V2 primary resources against installed data');
}
// Exercise the candidates' real compare function with synthetic in-memory entry rows.
// Inject only catalog data and dependencies so no running service, save or DB is touched.
for (const branch of ['3745','3745-rglike-1']) {
  const store=path.join(root,'candidates',branch,'backend/src/store');
  const source=file=>fs.readFileSync(path.join(store,file+'.cjs'),'utf8');
  const material=source('native-item-materialization');
  const capture=fs.readFileSync(path.join(root,'candidates',branch,'runtime/lower-floor-3744/backend/src/store/match-inventory-capture.cjs'),'utf8');
  const aliases=material.indexOf('const aliases=');
  const end=material.indexOf('module.exports=');
  assert.ok(aliases>0 && end>aliases);
  const matcher=new Function('catalog', material.slice(aliases,end)+'\nreturn {designId,primaryMatches,fillsEmptyPrimary};');
  const compare=new Function('materialization',capture.slice(capture.indexOf('const stable='),capture.indexOf('function binding('))+'\nreturn entryMatches;');
  const old=compare(matcher(structuredClone(catalog)));
  const current=compare(require(path.join(root,'candidates',branch,'runtime/lower-floor-3744/backend/src/store/native-item-materialization.cjs')));
  let prior=0;
  for (const {id} of medical) {
    const expected={id:'120099',slot:15,payload:{inventoryId:3,itemId:id,itemCount:1}};
    const actual={...expected,payload:{...expected.payload,itemId:rules[id].nativeId,primaryPropertyArray:[property]}};
    const test=(change,base={})=>current([{...expected,payload:{...expected.payload,...base}}],[{...actual,payload:{...actual.payload,...change}}]);
    prior+=Number(old([expected],[actual]));
    assert.ok(test({}), id);
    for (const change of [{itemCount:2},{itemId:rules[id].nativeId+'0'},{primaryPropertyArray:[{...property,propertyValue:-9}]},
      {primaryPropertyArray:[property,property]},{primaryPropertyArray:[{...property,propertyTypeId:'unknown'}]}]) assert.ok(!test(change));
    assert.ok(!test({},{primaryPropertyArray:[]}));
    assert.ok(!test({},{primaryPropertyArray:[{...property,propertyValue:-11}]}));
    assert.ok(test({},{primaryPropertyArray:[property]}));
  }
  assert.equal(prior,2);
  console.log(branch,'synthetic native entry matches v3=2/28 shared=28/28, negative cases rejected');
}
