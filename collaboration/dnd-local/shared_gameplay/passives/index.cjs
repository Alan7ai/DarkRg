'use strict';
// The read-only catalog is indexed by the exact asset identity already verified by shape().
const rules = require('./rules.json').map(r=>({...r,hashes:new Set(r.hashes)}));
const required = [1,5,10,15];
function selected(state,id) {
  return Number.isSafeInteger(state?.level) && Array.isArray(state.equips) &&
    state.equips.some(e=>e.type===1 && Number.isInteger(e.index) && e.index>=1 && e.index<=4 &&
      state.level>=required[e.index-1] && e.isAvailableSlot===1 && e.equipId===id);
}
function allowsEquipment(classId,shape,state) {
  const classes=shape.classRequirements;
  if(!Array.isArray(classes)) return false;
  let allowed=!classes.length || classes.includes(classId);
  for(const rule of rules){
    if(rule.classId!==classId || !selected(state,rule.id) || !rule.hashes.has(shape.sourceSHA256))continue;
    if(!rule.allow)return false;
    allowed=true;
  }
  return allowed;
}
function canChangePerks(character,before,after,shape) {
  for(const {payload:p} of character.items){
    if(p.inventoryId!==3)continue;
    const item=shape(p.itemId);
    if(allowsEquipment(character.class_id,item,before) && !allowsEquipment(character.class_id,item,after))return false;
  }
  return true;
}
// A preexisting save may already have a now-prohibited item. Never discard it
// on an unchanged world roundtrip. This exception cannot authorize a new equip.
function worldEquipment(character,state) {
  return {state,previous:character.items.filter(i=>i.payload.inventoryId===3)};
}
function placementAllowed(classId,shape,context,item,slotId) {
  if(allowsEquipment(classId,shape,context?.state))return true;
  return !!context?.previous?.some(old=>old.id===item.id && old.payload.itemId===item.payload.itemId &&
    old.payload.slotId===slotId && old.payload.itemCount===item.payload.itemCount &&
    allowsEquipment(classId,shape,null));
}
module.exports={allowsEquipment,canChangePerks,worldEquipment,placementAllowed};
