'use strict';
// Pure source transformation. The caller owns branch installation and verification.
const path=require('node:path');
function transform(file,text,sharedDir=__dirname){
  const name=path.basename(file);
  if(!['store.cjs','inventory-rules.cjs','courier-room.cjs'].includes(name))throw Error('Unexpected target '+file);
  if(text.includes('const passiveEquipment='))return text;
  function replace(a,b){
    if(text.split(a).length!==2)throw Error('Unexpected '+name+' anchor '+a);
    text=text.replace(a,b);
  }
  let link=path.relative(path.dirname(file),path.join(sharedDir,'index.cjs')).replaceAll('\\','/');
  if(!link.startsWith('.'))link='./'+link;
  replace("'use strict';","'use strict';\nconst passiveEquipment=require("+JSON.stringify(link)+");");
  if(name==='inventory-rules.cjs'){
    replace('function placement(character,item,inventoryId,slotId){','function placement(character,item,inventoryId,slotId,context){');
    if(text.includes('function observedArenaLocation(')){
      replace('function observedArenaLocation(character,item,inventoryId,slotId){','function observedArenaLocation(character,item,inventoryId,slotId,context){');
      replace('function checkLocation(character,item,inventoryId,slotId,observed){','function checkLocation(character,item,inventoryId,slotId,observed,context){');
      for(const observed of [true,false])replace('return checkLocation(character,item,inventoryId,slotId,'+observed+');','return checkLocation(character,item,inventoryId,slotId,'+observed+',context);');
    }
    replace('(requirements.length&&!requirements.includes(classId))','!passiveEquipment.placementAllowed(classId,s,context,item,slotId)');
  }else if(name==='store.cjs'){
    const update='if(equipId)slot.equipId=equipId;else delete slot.equipId;';
    replace(update,'const beforePerks=type===1?structuredClone(state):null;\n   '+update+
      "\n   if(type===1&&!passiveEquipment.canChangePerks(current.character,beforePerks,state,inventoryRules.shape))throw Object.assign(new Error('Unequip incompatible items before changing perks'),{code:'CLASS_MOVE_INVALID'});");
    for(const args of ['character,item,dstInventory,dstSlot','final,item,item.payload.inventoryId,item.payload.slotId','current.character,split,inventoryId,slotId']){
      replace('inventoryRules.placement('+args+');','inventoryRules.placement('+args+',{state:current.state});');
    }
    replace('const final={...character,items:newItems};','const final={...character,items:newItems};\n    const passiveContext=passiveEquipment.worldEquipment(character,loadoutView(JSON.parse(equipment.state)).state);');
    replace('inventoryRules.placement(final,item,payload.inventoryId,payload.slotId);','inventoryRules.placement(final,item,payload.inventoryId,payload.slotId,passiveContext);');
  }else{
    replace('const entry = snapshot.inventoryEntryCapture;', 'const entry = snapshot.inventoryEntryCapture;\n  const passiveContext = passiveEquipment.worldEquipment(character,store.characterLoadout(character.account_id,character.id).state);');
    const call=text.includes('const check = committedArena')?'check':'placement';
    replace(call+'({...character, items}, item, p.inventoryId, p.slotId);',call+'({...character, items}, item, p.inventoryId, p.slotId, passiveContext);');
  }
  return text;
}
module.exports={transform};

