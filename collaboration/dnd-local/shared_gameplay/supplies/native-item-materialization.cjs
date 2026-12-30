'use strict';
// Resource-backed validation only. Native code generates the actual values;
// this module neither rolls attributes nor substitutes an item instance.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const bytes=fs.readFileSync(path.resolve(__dirname,'../../config/native-item-materialization.v3.json'));
if(crypto.createHash('sha256').update(bytes).digest('hex')!=='8a1bea85a22115b0b9cc4870d634df07fe46b38fe1a0974f25d16f96c8e77183')throw Error('Native item materialization catalog hash mismatch');
const catalog=JSON.parse(bytes).items;
// Id_Item_TrollBlood_5001 links to Id_ItemProperty_Primary_TrollBlood, whose
// sole native row has both bounds at -10. The client also fills an empty array.
catalog['DesignDataItem:Id_Item_TrollBlood_5001']={
 nativeId:'ItemData:Id_Item_TrollBlood_5001',
 fillsEmptyPrimary:true,
 primaryProperties:[{propertyTypeId:'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_MoveSpeed',min:-10,max:-10}]
};
require('./healing-materialization.cjs').install(catalog);
require('./native-affixes.cjs').installNativeAttributes(catalog);
const {supplyDesignId}=require('./native-supplies.cjs');
const aliases=new Map(Object.entries(catalog).map(([id,row])=>[row.nativeId,id]));
function designId(id){return aliases.get(id)??supplyDesignId(id);}
function primaryMatches(id,properties){
 const canonical=designId(id);
 if(typeof canonical!=='string'||!Object.hasOwn(catalog,canonical))return false;
 const rule=catalog[canonical];
 if(!rule||!Array.isArray(properties)||properties.length!==rule.primaryProperties.length)return false;
 const seen=new Set();
 return properties.every(p=>{
  if(!p||Object.keys(p).some(k=>!['propertyTypeId','propertyValue'].includes(k))||seen.has(p.propertyTypeId)||!Number.isSafeInteger(p.propertyValue))return false;
  seen.add(p.propertyTypeId);
  return rule.primaryProperties.some(r=>r.propertyTypeId===p.propertyTypeId&&p.propertyValue>=r.min&&p.propertyValue<=r.max);
 });
}
function fillsEmptyPrimary(id){
 const key=designId(id);
 return typeof key==='string'&&Object.hasOwn(catalog,key)&&catalog[key].fillsEmptyPrimary===true;
}
module.exports={designId,primaryMatches,fillsEmptyPrimary};


