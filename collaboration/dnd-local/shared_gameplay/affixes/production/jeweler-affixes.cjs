'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');

const crystal=require('../../config/jeweler-affix-crystal.v1.json');
const CRYSTAL=crystal.itemId;
const CRYSTAL_SHAPE={width:1,height:1,maxCount:crystal.maxCount,allowedClasses:[]};
const bytes=fs.readFileSync(path.resolve(__dirname,'../../config/native-jeweler-affixes.v1.json'));
const nativeJewelerAffixesSHA256=crypto.createHash('sha256').update(bytes).digest('hex');
if(nativeJewelerAffixesSHA256!=='6c12da9ab0d2a8a9559435e7026c0a9fe7e7fa179af696589055b91eb4dab733')throw new Error('Native jeweler catalog hash mismatch');
const catalog=JSON.parse(bytes);
const nativeSocketBytes=fs.readFileSync(path.resolve(__dirname,'../../config/native-socket-enchant.v1.json'));
const nativeSocket=JSON.parse(nativeSocketBytes);
const nativeSocketEnchantSHA256=crypto.createHash('sha256').update(nativeSocketBytes).digest('hex');
const qualityBytes=fs.readFileSync(path.resolve(__dirname,'../../config/native-craft-quality.v1.json'));
const nativeCraftQualitySHA256=crypto.createHash('sha256').update(qualityBytes).digest('hex');
if(nativeCraftQualitySHA256!=='c18c5490012824c33ab34cc22f40a356ac15a747e02eae0a5bd171c2f2ee8dd4')throw new Error('Native craft quality catalog hash mismatch');
const qualityCatalog=JSON.parse(qualityBytes).items;
const stoneQualityTiers=new Set(['Common','Uncommon','Rare','Epic','Legend']);
const fractureMaterial='ItemData:Id_Item_AffixFractureStone';
const reworkEffects=new Map([
 ['reroll_secondary_values',{handler:rerollSecondaryValues,minimumSecondaryCount:1}],
 ['replace_one_secondary',{handler:replaceOneSecondary,minimumSecondaryCount:1}],
 ['raise_quality',{handler:raiseQuality,minimumSecondaryCount:0}],
 ['lower_quality',{handler:lowerQuality,minimumSecondaryCount:1}],
 ['lock_one_secondary',{handler:lockOneSecondary,minimumSecondaryCount:4}]
]);

function createReworkRegistry(definition){
 const operations=definition?.operations;
 if(definition?.schemaVersion!==1||!Array.isArray(operations)||operations.length<1||operations.length>255){
  throw new Error('Unsupported affix operation registry version or size');
 }
 const byToken=new Map(),stoneDonors=new Map(),operationIds=new Set(),assetNames=new Set(),groupKeys=new Set();
 const identifier=value=>typeof value==='string'&&/^[a-z][a-z0-9_]*$/.test(value);
 const asset=value=>typeof value==='string'&&/^Id_Item_[A-Za-z][A-Za-z0-9_]*$/.test(value);
 for(const row of operations){
  const {operationId,wireToken,effectId,displayName,assetName,donorAssetName,nativeGroupKey,materialCount,goldCost,minimumSecondaryCount=1}=row??{};
  const effect=reworkEffects.get(effectId);
  if(!identifier(operationId)||typeof wireToken!=='string'||!/^DndLocalAffixRework:[A-Za-z][A-Za-z0-9_]*$/.test(wireToken)||
     !effect||minimumSecondaryCount!==effect.minimumSecondaryCount||
     typeof displayName!=='string'||!displayName.trim()||/[\p{C}\p{Z}]/u.test(displayName.replaceAll(' ',''))||
     !asset(assetName)||!asset(donorAssetName)||!Number.isInteger(nativeGroupKey)||nativeGroupKey<1||nativeGroupKey>0x7fffffff||
     materialCount!==1||goldCost!==0){
   throw new Error('Invalid affix operation registry row');
  }
  // Native FName matching is case-insensitive.
  const foldedAssetName=assetName.toLowerCase();
  const itemId='DesignDataItem:'+assetName;
  if(operationIds.has(operationId)||byToken.has(wireToken)||assetNames.has(foldedAssetName)||groupKeys.has(nativeGroupKey)){
   throw new Error('Duplicate affix operation registry identity');
  }
  operationIds.add(operationId);
  assetNames.add(foldedAssetName);
  groupKeys.add(nativeGroupKey);
  stoneDonors.set(itemId,'DesignDataItem:'+donorAssetName);
  byToken.set(wireToken,{...effect,itemId,materialCount,mode:'affix_'+operationId});
 }
 return{byToken,stoneDonors};
}

const reworkBytes=fs.readFileSync(path.resolve(__dirname,'../../config/affix-rework-3711-operations.v1.json'));
const affixReworkSHA256=crypto.createHash('sha256').update(reworkBytes).digest('hex');
const reworkRegistry=createReworkRegistry(JSON.parse(reworkBytes));
const reworkStoneDonors=reworkRegistry.stoneDonors;
function itemId(value){return value?.startsWith('ItemData:')?'DesignDataItem:'+value.slice(9):value;}
function markerIndex(marker){return marker?.propertyIndex??0;}
function refuse(result){throw Object.assign(new Error(result),{jewelerResult:result});}
const incompatible='FAIL_ITEM_SOCKET_ENCHANT_ALREADY_IN_SECOND_PROPERTY';
const noSlot='FAIL_ITEM_SOCKET_ENCHANT_HAS_NO_REMAINING_SOCKETS';
const noMaterial='FAIL_ITEM_SOCKET_ENCHANT_NOT_ENOUGH_MATERIAL_ITEMS';

// Shared by material checkout and the lobby wallet. V2 DCItemContainerDataAsset,
// Type.Item.Misc.Container.Gold.
const goldItemId='DesignDataItem:Id_Item_GoldCoins';
const goldContainers=new Map([
 ['GoldCoinBag',2500],['GoldCoinChest',25000],['GoldCoinPouch',500],
 ['GoldCoinPurse',100],['SpectralCoinbag',5000],
].map(([name,count])=>['DesignDataItem:Id_Item_'+name,count]));

function tradeInventory(character,id){return id===2||(character.stashPageIds??[4]).includes(id);}
function materialChanges(character,excludeId,requested,costs,shape,{failure=noMaterial,maxRows=32}={}){
 const reject=()=>refuse(failure);
 if(!Array.isArray(requested)||!requested.length||requested.length>maxRows)reject();
 const remaining=new Map(costs.map(cost=>[cost.itemId,cost.count])),seen=new Set(),updates=[];
 const byId=new Map(character.items.map(item=>[item.id,item]));
 if(byId.size!==character.items.length)reject();
 for(const row of requested){
  const id=String(row?.itemUniqueId),item=byId.get(id);
  if(!item||id===excludeId||seen.has(id)||!tradeInventory(character,item.payload.inventoryId))reject();
  const asset=itemId(item.payload.itemId),capacity=goldContainers.get(asset);
  const container=capacity!==undefined;
  const amount=container?row.itemContentsCount:row.itemCount;
  const available=container?item.payload.itemContentsCount:item.payload.itemCount;
  const resource=container?goldItemId:asset,required=remaining.get(resource);
  if(container ? ![0,1].includes(row.itemCount??0)||item.payload.itemCount!==1 : (row.itemContentsCount??0)!==0)reject();
  if(!Number.isSafeInteger(amount)||amount<1||!Number.isSafeInteger(required)||amount>required||
     !Number.isSafeInteger(available)||amount>available||available>(capacity??shape(resource).maxCount))reject();
  seen.add(id);remaining.set(resource,required-amount);
  const payload=container?{...item.payload,itemContentsCount:available-amount}:
   amount===available?null:{...item.payload,itemCount:available-amount};
  updates.push({id,payload});
 }
 if([...remaining.values()].some(count=>count!==0))reject();
 return updates;
}

function plan(character,req,shape){
 const target=character.items.find(i=>i.id===String(req.targetItemId));
 if(!target||target.payload.inventoryId!==2||target.payload.itemCount!==1)refuse('FAIL_ITEM_SOCKET_ENCHANT_NOT_IN_EQUIPMENT_BAG');
 const gear=catalog.items[itemId(target.payload.itemId)];
 if(!gear?.slots?.length)refuse(noSlot);
 const oldType=req.targetPropertyTypeId||'';
 const newType=req.replacePropertyTypeId;
 if(!newType)refuse(incompatible);
 const secondary=target.payload.secondaryPropertyArray||[];
 const matches=secondary.map((row,index)=>row.propertyTypeId===oldType?index:-1).filter(index=>index>=0);
 const index=oldType?matches[0]:secondary.length;
 const mode=!oldType?'add':oldType===newType?'reroll':'replace';
 if(oldType&&matches.length!==1)refuse(incompatible);
 // Native loot fills its ordinary slots. The local crystal allows one extra
 // entry in the existing SItem array, using the last native slot's pool.
 const extra=index===gear.slots.length&&crystal.maxAdditionalAffixes===1;
 const pool=catalog.pools[extra?gear.slots.at(-1):gear.slots[index]];
 if(!pool)refuse(noSlot);
 const otherAffixes=[...(target.payload.primaryPropertyArray||[]),...secondary.filter((_,i)=>i!==index)];
 const range=Object.hasOwn(pool,newType)?pool[newType]:null;
 if(!(range?.rate>0))refuse(incompatible);
 const group=catalog.properties[newType].group;
 if(otherAffixes.some(row=>row.propertyTypeId===newType||catalog.properties[row.propertyTypeId]?.group===group))refuse(incompatible);
 if(target.payload.secondaryEnchantArray?.some(row=>markerIndex(row)===index))refuse(incompatible);
 const cost=catalog.costs[gear.rarity];
 if(!cost)refuse(noSlot);
 const updates=materialChanges(character,target.id,req.materialItemList,[{itemId:CRYSTAL,count:crystal.consumePerEnchant},cost],shape);
 const properties=[...secondary];
 properties[index]={...properties[index],propertyTypeId:newType,propertyValue:crypto.randomInt(range.min,range.max+1)};
 return{target:{...target.payload,secondaryPropertyArray:properties},materials:updates,mode};
}

function planNative(character,req,shape){
 const target=character.items.find(i=>i.id===String(req.targetItemId));
 if(!target||target.payload.inventoryId!==2||target.payload.itemCount!==1)refuse('FAIL_ITEM_SOCKET_ENCHANT_NOT_IN_EQUIPMENT_BAG');
 const gear=catalog.items[itemId(target.payload.itemId)];
 if(!gear?.slots?.length)refuse(noSlot);
 const {targetPropertyTypeId:oldType,replacePropertyTypeId:newType}=req;
 if(!oldType||!newType||oldType===newType)refuse(incompatible);
 const secondary=target.payload.secondaryPropertyArray||[];
 const index=secondary.findIndex(row=>row.propertyTypeId===oldType);
 if(index<0||index!==secondary.findLastIndex(row=>row.propertyTypeId===oldType))refuse(incompatible);
 const pool=nativeSocket.pools[gear.slots[index]];
 if(!pool||!Object.hasOwn(pool,newType))refuse(incompatible);
 const marker=target.payload.secondaryEnchantArray||[];
 if(marker.some(row=>markerIndex(row)===index))refuse(noSlot);
 const definition=catalog.properties[newType];
 const otherAffixes=[...(target.payload.primaryPropertyArray||[]),...secondary.filter((_,i)=>i!==index)];
 if(otherAffixes.some(row=>row.propertyTypeId===newType||catalog.properties[row.propertyTypeId]?.group===definition.group))refuse(incompatible);
 const gem=Object.keys(catalog.items).find(id=>catalog.items[id].gem===definition.gem&&catalog.items[id].rarity===gear.rarity);
 const cost=catalog.costs[gear.rarity];
 if(!gem||!cost)refuse(noSlot);
 const materials=materialChanges(character,target.id,req.materialItemList,[{itemId:gem,count:1},cost],shape);
 const gemRow=character.items.find(row=>itemId(row.payload.itemId)===gem&&materials.some(material=>material.id===row.id));
 const {min,max}=pool[newType];
 const properties=[...secondary];
 properties[index]={...properties[index],propertyTypeId:newType,propertyValue:crypto.randomInt(min,max+1)};
 return{target:{...target.payload,secondaryPropertyArray:properties,
  secondaryEnchantArray:[...marker,{propertyIndex:index,materialItemId:gemRow.payload.itemId}]},materials,mode:'native_socket'};
}

function rollValue(range){
 return crypto.randomInt(range.min,range.max+1);
}

function weightedReplacement(candidates){
 const total=candidates.reduce((weight,[,range])=>weight+range.rate,0);
 let roll=crypto.randomInt(total);
 return candidates.find(([,range])=>(roll-=range.rate)<0);
}

function lockedSecondary(markers,secondary){
 const locks=markers.filter(marker=>itemId(marker?.materialItemId)===itemId(fractureMaterial));
 if(!locks.length)return null;
 const [marker]=locks,index=markerIndex(marker),row=secondary[index];
 if(locks.length!==1||!Number.isInteger(index)||index<0||!row)refuse(incompatible);
 return{marker,index,row};
}

function replacementCandidates(pool,retained,excludedType){
 const types=new Set(retained.map(row=>row?.propertyTypeId));
 const groups=new Set([...types].map(type=>catalog.properties[type]?.group));
 return Object.entries(pool).filter(([type,range])=>
  type!==excludedType&&range.rate>0&&!types.has(type)&&!groups.has(catalog.properties[type].group));
}

function rerollSecondaryValues({current,lock}){
 if(current.length===(lock?1:0))refuse(noSlot);
 const properties=current.map(({row,range,index})=>index===lock?.index?row:{...row,propertyValue:rollValue(range)});
 return{secondaryPropertyArray:properties,secondaryEnchantArray:lock?[lock.marker]:[]};
}

function replaceOneSecondary({current,primary,secondary,lock}){
 const eligible=current.filter(({index})=>index!==lock?.index).map(({row,pool,index})=>{
  const candidates=replacementCandidates(pool,[...primary,...secondary.filter((_,i)=>i!==index)],row.propertyTypeId);
  return{index,candidates};
 }).filter(({candidates})=>candidates.length);
 if(!eligible.length)refuse(noSlot);
 const {index,candidates}=eligible[crypto.randomInt(eligible.length)];
 const [propertyTypeId,range]=weightedReplacement(candidates);
 const properties=[...secondary];
 properties[index]={...secondary[index],propertyTypeId,propertyValue:rollValue(range)};
 return{secondaryPropertyArray:properties,secondaryEnchantArray:lock?[lock.marker]:[]};
}

function secondaryRange(slots,row,index){
 const pool=catalog.pools[slots[index]];
 const range=pool&&row&&Object.hasOwn(pool,row.propertyTypeId)?pool[row.propertyTypeId]:null;
 return range?.rate>0?range:null;
}

function qualityTransition(payload,primary,direction){
 const source=qualityCatalog[itemId(payload.itemId)];
 if(!stoneQualityTiers.has(source?.rarity))refuse(noSlot);
 const nextId=source?.[direction];
 const destination=qualityCatalog[nextId];
 if(!stoneQualityTiers.has(destination?.rarity))refuse(noSlot);
 const ranges=new Map(destination.ranges.map(range=>[range.propertyTypeId,range]));
 if(primary.length!==ranges.size||new Set(primary.map(row=>row?.propertyTypeId)).size!==ranges.size||
    primary.some(row=>!ranges.has(row?.propertyTypeId)||!Number.isSafeInteger(row.propertyValue)))refuse(incompatible);
 return{
  itemId:payload.itemId.startsWith('ItemData:')?'ItemData:'+nextId.slice('DesignDataItem:'.length):nextId,
  slots:catalog.items[nextId]?.slots??[],
  primaryPropertyArray:primary.map(row=>({...row,propertyValue:rollValue(ranges.get(row.propertyTypeId))}))
 };
}

function raiseQuality({payload,primary,secondary,markers}){
 const {slots,...change}=qualityTransition(payload,primary,'upgrade');
 const pool=catalog.pools[slots[secondary.length]];
 if(!pool||secondary.some((row,index)=>!secondaryRange(slots,row,index)))refuse(noSlot);
 const candidates=replacementCandidates(pool,[...change.primaryPropertyArray,...secondary]);
 if(!candidates.length)refuse(noSlot);
 const [propertyTypeId,range]=weightedReplacement(candidates);
 return{...change,secondaryPropertyArray:[...secondary,{propertyTypeId,propertyValue:rollValue(range)}],secondaryEnchantArray:markers};
}

function lowerQuality({payload,primary,secondary,markers,lock}){
 const {slots,...change}=qualityTransition(payload,primary,'downgrade');
 if(secondary.length-1>slots.length)refuse(noSlot);
 const eligible=secondary.flatMap((_,index)=>{
  if(index===lock?.index)return [];
  const retained=secondary.filter((_,i)=>i!==index);
  return retained.every((row,i)=>secondaryRange(slots,row,i))?[{index,retained}]:[];
 });
 if(!eligible.length)refuse(noSlot);
 const {index,retained}=eligible[crypto.randomInt(eligible.length)];
 const nextMarkers=markers.filter(marker=>markerIndex(marker)!==index).map(marker=>
  markerIndex(marker)>index?{...marker,propertyIndex:markerIndex(marker)-1}:marker);
 return{...change,secondaryPropertyArray:retained,secondaryEnchantArray:nextMarkers};
}

function lockOneSecondary({secondary,markers,lock}){
 if(lock)refuse(noSlot);
 const index=crypto.randomInt(secondary.length);
 return{secondaryEnchantArray:[...markers.filter(marker=>markerIndex(marker)!==index),
  {propertyIndex:index,materialItemId:fractureMaterial}]};
}

const reworkTargetFields=new Set(['itemId','primaryPropertyArray','secondaryPropertyArray','secondaryEnchantArray']);
function applyReworkChange(payload,change,lock){
 if(Object.keys(change).some(field=>!reworkTargetFields.has(field)))throw new Error('Unexpected affix target change');
 const next={...payload,...change};
 const nextLock=lockedSecondary(next.secondaryEnchantArray??[],next.secondaryPropertyArray??[]);
 // Protect the persisted lock even if a newly registered effect neglects it.
 if(lock&&(!nextLock||nextLock.marker.materialItemId!==lock.marker.materialItemId||
    nextLock.row.propertyTypeId!==lock.row.propertyTypeId||nextLock.row.propertyValue!==lock.row.propertyValue))refuse(incompatible);
 return next;
}

function planRework(character,req,shape,registry=reworkRegistry){
 const operation=registry.byToken.get(req.replacePropertyTypeId);
 if(!operation||req.targetPropertyTypeId)refuse(incompatible);
 const target=character.items.find(i=>i.id===String(req.targetItemId));
 if(!target||target.payload.inventoryId!==2||target.payload.itemCount!==1)refuse('FAIL_ITEM_SOCKET_ENCHANT_NOT_IN_EQUIPMENT_BAG');
 const slots=catalog.items[itemId(target.payload.itemId)]?.slots||[];
 const secondary=target.payload.secondaryPropertyArray??[];
 const primary=target.payload.primaryPropertyArray??[];
 const markers=target.payload.secondaryEnchantArray??[];
 if(!Array.isArray(primary)||!Array.isArray(secondary)||!Array.isArray(markers)||secondary.length>slots.length)refuse(incompatible);
 if(secondary.length<operation.minimumSecondaryCount)refuse(noSlot);
 const current=secondary.map((row,index)=>{
  const pool=catalog.pools[slots[index]];
  const range=secondaryRange(slots,row,index);
  if(!range||!Number.isSafeInteger(row.propertyValue))refuse(incompatible);
  return{row,pool,range,index};
 });
 const lock=lockedSecondary(markers,secondary);
 if(req.materialItemList?.length!==1)refuse(noMaterial);
 const materials=materialChanges(character,target.id,req.materialItemList,[{itemId:operation.itemId,count:operation.materialCount}],shape);
 const change=operation.handler({payload:target.payload,current,primary,secondary,markers,lock});
 return{
  target:applyReworkChange(target.payload,change,lock),
  materials,mode:operation.mode
 };
}

function stockOffer(){
 return{stockBuyId:crystal.stockBuyId,stockUniqueId:crystal.stockUniqueId,originPrice:crystal.stockPrice,finalPrice:crystal.stockPrice,stockCount:1,
  itemInfo:{itemUniqueId:crystal.stockUniqueId,itemId:CRYSTAL,itemCount:1}};
}
function planPurchase(character,request,shape){
 const slot=request.merchantSlotInfo?.[0];
 if(String(request.stockUniqueId)!==crystal.stockUniqueId||request.tradeId!==crystal.stockBuyId)refuse('FAIL_MERCHANT_NO_OPEN');
 if((request.bulkCount??1)!==1||request.merchantSlotInfo?.length!==1||!tradeInventory(character,slot.inventoryId)||(slot.itemCount??1)!==1||(slot.itemContentsCount??0)!==0||itemId(slot.itemId??CRYSTAL)!==CRYSTAL)refuse('FAIL_MERCHANT_BUY_BULK_COUNT_ERROR');
 const id=String(slot.itemUniqueId??0),existing=id!=='0'?character.items.find(i=>i.id===id):null;
 if(id!=='0'&&(!existing||itemId(existing.payload.itemId)!==CRYSTAL||existing.payload.inventoryId!==slot.inventoryId||existing.payload.slotId!==(slot.slotId??0)||!Number.isInteger(existing.payload.itemCount)||existing.payload.itemCount<1||existing.payload.itemCount>=crystal.maxCount))refuse('FAIL_GENERAL');
 const updates=materialChanges(character,id,request.dealItemList,[{itemId:crystal.stockPriceItemId,count:crystal.stockPrice}],shape);
 return{existing,payload:existing?{...existing.payload,itemCount:existing.payload.itemCount+1}:{itemId:CRYSTAL,inventoryId:slot.inventoryId,slotId:slot.slotId??0,itemCount:1},materials:updates};
}

module.exports={CRYSTAL,CRYSTAL_SHAPE,refuse,goldContainers,goldItemId,materialChanges,plan,planNative,planRework,createReworkRegistry,stockOffer,planPurchase,
 nativeSocketEnchantSHA256,nativeJewelerAffixesSHA256,nativeCraftQualitySHA256,affixReworkSHA256,reworkStoneDonors};
