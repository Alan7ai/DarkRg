'use strict';
const passiveEquipment=require("./passives/index.cjs");
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const bytes=fs.readFileSync(path.resolve(__dirname,'../../config/native-inventory-shapes.v5.json'));
if(crypto.createHash('sha256').update(bytes).digest('hex')!=='75bec71afd7364851abef45a46549d5fe4f733967311574e3d3739815cc32f42')throw new Error('Native inventory shape catalog hash mismatch');
const catalog=JSON.parse(bytes);
const {designId}=require('./native-item-materialization.cjs');
const {classSkillChoices}=require('./native-skill-catalog.cjs');
const {CRYSTAL,CRYSTAL_SHAPE,reworkStoneDonors}=require('./jeweler-affixes.cjs');
function reject(reason){throw Object.assign(new Error(reason),{code:'INVENTORY_MOVE_REJECTED'});}
// Geometry matches the current native backpack UI. Captured native SItems prove
// zero-based bag slots (including0,1,10,40,41), unlike one-based equipment slots.
const BAG_WIDTH=10,BAG_HEIGHT=5;
// Native primary storage screenshot shows 12 columns by 20 rows.
const STASH_ID=4,STASH_WIDTH=12,STASH_HEIGHT=20;
const {isStash,storageKey,touchesStash}=require('./stash-pages.cjs');
function supportedInventory(id){return id===2||id===3||isStash(id);}
function shape(id){const canonical=designId(id);const alias=typeof canonical==='string'&&canonical.startsWith('ItemData:')?'DesignDataItem:'+canonical.slice(9):canonical;const s=alias===CRYSTAL?CRYSTAL_SHAPE:catalog.items[canonical]||catalog.items[reworkStoneDonors.get(alias)??alias];if(!s||!Number.isInteger(s.width)||!Number.isInteger(s.height)||s.width<1||s.height<1||s.width>BAG_WIDTH||s.height>BAG_HEIGHT)reject('Native item footprint unavailable');return s;}
function cells(slot,s,inventoryId=2){
 const [width,height,label]=isStash(inventoryId)?[STASH_WIDTH,STASH_HEIGHT,'Stash']:[BAG_WIDTH,BAG_HEIGHT,'Backpack'];
 if(!Number.isSafeInteger(slot)||slot<0||slot>=width*height)reject(label+' slot out of bounds');
 const x=slot%width,y=Math.floor(slot/width);
 if(x+s.width>width||y+s.height>height)reject('Item footprint crosses '+label.toLowerCase()+' edge');
 const result=[];for(let row=y;row<y+s.height;row++)for(let col=x;col<x+s.width;col++)result.push(row*width+col);return result;
}
const equipmentSlots={
 'Type.Item.Slot.Head':[1],'Type.Item.Slot.Chest':[2],'Type.Item.Slot.Hands':[3],
 'Type.Item.Slot.Legs':[4],'Type.Item.Slot.Foot':[5],
 'Type.Item.Slot.Primary':[10,12],'Type.Item.Slot.Secondary':[11,13],
 'Type.Item.Slot.Utility':[8,9,14,15,16,17],
 'Type.Item.Slot.Necklace':[19],'Type.Item.Slot.Ring':[20,21],
 'Type.Item.Slot.Back':[22],'Type.Item.Slot.Sash':[23]
};
const carryCapacity=BAG_WIDTH*BAG_HEIGHT+new Set(Object.values(equipmentSlots).flat()).size;
function placement(character,item,inventoryId,slotId,context){
 return checkLocation(character,item,inventoryId,slotId,false,context);
}
function observedArenaLocation(character,item,inventoryId,slotId,context){
 return checkLocation(character,item,inventoryId,slotId,true,context);
}
function checkLocation(character,item,inventoryId,slotId,observed,context){
 const s=shape(item.payload.itemId),others=character.items.filter(i=>i.id!==item.id);
 if(inventoryId===2||isStash(inventoryId)){
  const wanted=new Set(cells(slotId,s,inventoryId));
  for(const other of others.filter(i=>i.payload.inventoryId===inventoryId)){
   if(cells(other.payload.slotId??0,shape(other.payload.itemId),inventoryId).some(c=>wanted.has(c)))reject('Item footprint overlaps another item');
  }
 }else if(inventoryId===3){
  if(!equipmentSlots[s.slotType]?.includes(slotId))reject('Item is incompatible with equipment slot');
  const classId=character.class_id,requirements=s.classRequirements;
  // V5 filled allowedClasses for unrestricted items from the old starter list.
  // An empty native ClassRequirements allows any class in the class catalog.
  if(typeof classId!=='string'||!classId.startsWith('DesignDataPlayerCharacter:')||!classSkillChoices(classId)||
     !Array.isArray(requirements)||!passiveEquipment.placementAllowed(classId,s,context,item,slotId))reject('Native class requirement not met');
  if(!observed&&Object.keys(s.numericRequirements||{}).length)reject('Native attribute requirement needs actual attribute verification');
  if(s.perkRequirements?.length||s.pairWeaponRequirements)reject('Native special equipment requirement needs verification');
  if(others.some(i=>i.payload.inventoryId===3&&i.payload.slotId===slotId))reject('Equipment destination occupied');
  const pair=({10:11,11:10,12:13,13:12})[slotId];
  const paired=others.find(i=>i.payload.inventoryId===3&&i.payload.slotId===pair);
  if(pair&&paired&&(s.handType==='Type.Item.Hand.TwoHanded'||shape(paired.payload.itemId).handType==='Type.Item.Hand.TwoHanded'))reject('Two-handed equipment conflicts with paired hand');
 }else reject('Inventory type is not supported by this move path');
}
module.exports={carryCapacity,observedArenaLocation,BAG_WIDTH,BAG_HEIGHT,STASH_ID,STASH_WIDTH,STASH_HEIGHT,supportedInventory,storageKey,touchesStash,shape,cells,placement,reject};
