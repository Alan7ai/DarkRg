'use strict';
const crypto=require('node:crypto');
const ROOM='/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Refectory/Ruins_Refectory';
// Input preparation only: no world calls, publication or changes to saved roles.
function prepareTutorialRoomInput({store,accountId,characterId}){
 return store.tx(()=>{
  const view=store.characterLoadout(accountId,characterId);
  if(view.status!=='ready'||!view.state)throw Error('Current character loadout unavailable');
  const c=view.character,s=view.state;
  const items=c.items.map(i=>{
   if(String(i.payload.itemUniqueId)!==i.id)throw Error('Item identity mismatch');
   return structuredClone(i.payload);
  });
  const equips=structuredClone(s.equips);
  for(const e of equips)if(e.equipId&&!(e.type===1?s.perkChoices:s.skillChoices).includes(e.equipId))throw Error('Ability lacks current class qualification');
  const input={accountId,characterId:c.id,classId:c.class_id,nickname:c.nickname,gender:c.gender,level:s.level,characterRevision:c.revision,equipmentRevision:view.equipmentRevision,items,equips};
  return {version:1,room:{id:'Ruins_Refectory',layers:[ROOM+'_A',ROOM+'_D',ROOM+'_S'],difficulty:'normal',evidence:'2740/2741',navigationReady:false},character:input,inputSHA256:crypto.createHash('sha256').update(JSON.stringify(input)).digest('hex'),nativeSubmissionImplemented:false,worldConsumptionVerified:false};
 });
}
function encodeTutorialRoomInput({store,codec,accountId,characterId}){
 const prepared=prepareTutorialRoomInput({store,accountId,characterId});
 const c=prepared.character;
 const lobby44=codec.encode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',{result:1,characterDataBase:{accountId,accountNickname:store.accountName(accountId)||c.nickname,characterId:c.characterId,characterClass:c.classId,gender:c.gender,level:c.level,nickName:{originalNickName:c.nickname,streamingModeNickName:c.nickname},CharacterItemList:c.items}});
 const equips3032=codec.encode('DC.Packet.SS2C_CLASS_EQUIP_INFO_RES',{equips:c.equips});
 // The native local consumer is still disconnected; these are conversion inputs.
 return {...prepared,wire:{lobby44,equips3032}};
}
module.exports={prepareTutorialRoomInput,encodeTutorialRoomInput};
