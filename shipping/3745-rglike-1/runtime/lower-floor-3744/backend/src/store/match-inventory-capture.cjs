'use strict';
// Internal native-capture boundary. This validates completeness and correlation;
// it is not a network authentication scheme or proof that a reader ran correctly.
// No tutorial progress, map-load or portal-collision message is sufficient here.
const crypto=require('node:crypto');
const materialization=require('./native-item-materialization.cjs');
const fail=message=>{throw new Error('Inventory capture: '+message);};
const stable=value=>JSON.stringify(value,(_,v)=>typeof v==='bigint'?v.toString():v);
function ordered(value){if(Array.isArray(value))return value.map(ordered);if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,ordered(value[k])]));return value;}
function wireComparable(item){
 // Proto3 omitted defaults and an explicit native zero/empty value describe
 // the same SItem. Normalize only for comparison; never strip saved data.
 const p={itemAmmoCount:0,itemContentsCount:0,lootState:0,originType:0,originNickName:'',originSteamingModeNickName:'',tradable:0,primaryPropertyArray:[],secondaryPropertyArray:[],secondaryEnchantArray:[],permittedAreaArray:[],...item.payload};
 if(p.itemUniqueId!==undefined)p.itemUniqueId=String(p.itemUniqueId);
 for(const key of ['primaryPropertyArray','secondaryPropertyArray'])if(Array.isArray(p[key]))p[key]=p[key].map(row=>({propertyTypeId:'',propertyValue:0,...row}));
 if(Array.isArray(p.secondaryEnchantArray))p.secondaryEnchantArray=p.secondaryEnchantArray.map(row=>({propertyIndex:0,materialItemId:'',...row}));
 if(Array.isArray(p.permittedAreaArray))p.permittedAreaArray=p.permittedAreaArray.map(row=>({type:0,...row}));
 return{...item,payload:p};
}
function itemFingerprint(items){return crypto.createHash('sha256').update(stable(ordered([...items].sort((a,b)=>a.id.localeCompare(b.id)).map(wireComparable)))).digest('hex');}
function entryMatches(expected,actual){
 if(!Array.isArray(actual)||expected.length!==actual.length)return false;
 const unique=new Map(actual.map(i=>[i.id,i]));if(unique.size!==actual.length)return false;
 return expected.every(item=>{
  const got=unique.get(item.id);if(!got||item.slot!==got.slot)return false;
  const a=wireComparable(item),b=wireComparable(got);
  a.payload.itemId=materialization.designId(a.payload.itemId);b.payload.itemId=materialization.designId(b.payload.itemId);
  // Populated arrays must match exactly. A persisted empty array can be
  // materialized only for a resource explicitly verified to do so.
  if(!Array.isArray(b.payload.primaryPropertyArray))return false;
  const storedPrimary=item.payload.primaryPropertyArray;
  if(!Object.hasOwn(item.payload,'primaryPropertyArray')||
     (Array.isArray(storedPrimary)&&storedPrimary.length===0&&materialization.fillsEmptyPrimary(a.payload.itemId))){
   if(b.payload.primaryPropertyArray.length&&!materialization.primaryMatches(a.payload.itemId,b.payload.primaryPropertyArray))return false;
   a.payload.primaryPropertyArray=b.payload.primaryPropertyArray;
  }
  return stable(ordered(a))===stable(ordered(b));
 });
}
function binding(value){
 if(!value||value.version!==1||typeof value.runId!=='string'||!/^[A-Za-z0-9_-]{1,120}$/.test(value.runId)||!Number.isSafeInteger(value.clientPid)||value.clientPid<=0||typeof value.clientStartUtc!=='string'||!Number.isFinite(Date.parse(value.clientStartUtc))||typeof value.nonce!=='string'||!/^[a-f0-9]{32,64}$/.test(value.nonce))fail('invalid process/session binding');
 return{version:1,runId:value.runId,clientPid:value.clientPid,clientStartUtc:value.clientStartUtc,nonce:value.nonce};
}
function capture(value,{binding:expected,accountId,characterId,matchId,phase,entry,items}){
 if(!value||value.version!==1||value.phase!==phase||value.accountId!==accountId||value.characterId!==characterId||value.matchId!==matchId)fail('account, character, match or phase mismatch');
 if(stable(binding(value.binding))!==stable(binding(expected)))fail('process/session mismatch');
 if(typeof value.playerKey!=='string'||!value.playerKey||value.playerKey.length>256||typeof value.worldKey!=='string'||!value.worldKey||value.worldKey.length>256)fail('missing actual player/world identity');
 if(value.nativeCharacterBinding){
  const relation=value.nativeCharacterBinding;
  if(relation.kind!=='selected-character-in-world'||relation.accountId!==accountId||relation.characterId!==characterId||
     typeof relation.pawnKey!=='string'||!relation.pawnKey||relation.pawnKey.length>256||
     value.playerKey!=='character:'+accountId+':'+characterId||(phase==='final'&&relation.controlled!==true))fail('native selected character relation invalid');
 }
 if(!Number.isSafeInteger(value.sequence)||value.sequence<1||typeof value.capturedAt!=='string'||!Number.isFinite(Date.parse(value.capturedAt)))fail('invalid capture ordering');
 if(!Array.isArray(value.errors)||value.errors.length)fail('reader errors or missing error status');
 if(!Array.isArray(items)||items.length>1024||!Array.isArray(value.inventories)||value.inventories.length!==2)fail('incomplete inventory coverage');
 for(const inventoryId of [2,3]){
  const rows=value.inventories.filter(row=>row?.inventoryId===inventoryId),count=items.filter(item=>item?.payload?.inventoryId===inventoryId).length;
  if(rows.length!==1||rows[0].complete!==true||!Number.isSafeInteger(rows[0].expectedCount)||rows[0].expectedCount<0||rows[0].readCount!==rows[0].expectedCount||rows[0].readCount!==count)fail('incomplete bag/equipment read');
 }
 if(items.some(item=>!item?.payload||![2,3].includes(item.payload.inventoryId)))fail('unsupported inventory in full snapshot');
 if(phase==='entry'){
  if(!Array.isArray(value.items)||itemFingerprint(value.items)!==value.itemsSHA256)fail('entry inventory mismatch');
  if(!entryMatches(items,value.items))fail('inventory digest mismatch: native entry differs from persisted input/resource rules');
 }else{
  if(value.itemsSHA256!==itemFingerprint(items))fail('inventory digest mismatch');
  if(!entry||value.playerKey!==entry.playerKey||value.worldKey!==entry.worldKey||value.sequence<=entry.sequence||Date.parse(value.capturedAt)<Date.parse(entry.capturedAt))fail('player/world changed or stale final capture');
  if(value.extraction?.kind!=='native-extraction-accepted'||value.extraction.accepted!==true||!Number.isSafeInteger(value.extraction.sequence)||value.extraction.sequence<1)fail('native accepted extraction is required');
 }
 return structuredClone(value);
}
module.exports={binding,capture,itemFingerprint};
