'use strict';
// Protocol slot definitions from the existing native starter catalog. Passive
// thresholds were confirmed against the original game; active skills stay at2.
const slots=Object.freeze([
 {index:1,type:1,requiredLevel:1},{index:2,type:1,requiredLevel:5},
 {index:3,type:1,requiredLevel:10},{index:4,type:1,requiredLevel:15},
 {index:5,type:2,requiredLevel:1},{index:6,type:2,requiredLevel:1}
].map(Object.freeze));
function loadoutView(state){
 if(state===null)return{status:'missing',state:null};
 if(!state||!Number.isSafeInteger(state.level)||state.level<1||state.level>0x7fffffff||!Array.isArray(state.equips)||state.equips.length!==slots.length||!Array.isArray(state.perkChoices)||!Array.isArray(state.skillChoices))return{status:'incomplete',state};
 const seen=new Set(),equips=[];
 for(const rule of slots){
  const entries=state.equips.filter(e=>e&&e.index===rule.index&&e.type===rule.type);
  if(entries.length!==1)return{status:'incomplete',state};
  const equip=entries[0];if(equip.equipId!==undefined&&typeof equip.equipId!=='string')return{status:'incomplete',state};
  const isAvailableSlot=state.level>=rule.requiredLevel?1:0;
  if(equip.equipId&&(!isAvailableSlot||seen.has(equip.equipId)))return{status:'invalid',state};
  if(equip.equipId)seen.add(equip.equipId);
  equips.push({...equip,...rule,isAvailableSlot});
 }
 return{status:'ready',state:{...structuredClone(state),equips}};
}
module.exports={slots,loadoutView};
