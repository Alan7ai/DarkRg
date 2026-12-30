'use strict';
const crypto=require('node:crypto');
// Local, single-player configuration UI. No host assignment or native start.
class CustomRoom {
 constructor(store,results){this.store=store;this.results=results;this.rooms=new Map();}
 options(){return{options:[{gameType:1,dungeonIdTag:'Id.Dungeon.Goblin.Normal',customPlayType:1}],limit:{gearScoreMin:0,gearScoreMax:1000}};}
 settings(){return{gameType:1,dungeonIdTag:'Id.Dungeon.Goblin.Normal',dungeonGrade:0,maxGameUser:1,waitGameTimeSec:30,maxIncludingRarity:0,isLegendaryStatusOnly:0,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0,gearScoreMin:0,gearScoreMax:1000,escapeFailApOnOff:0,rankPointRatio:0,password:'',minStartPlayerCount:1,skipExpressRoomOnDown:0,region:8};}
 info(room,character){return{roomId:room.id,roomCode:room.code,hostAccountId:room.hostOrdinal,settings:{...room.settings},slots:[{slotIndex:0,isOccupied:1,isReady:room.ready?1:0,metaLocation:0,member:{accountId:room.accountId,characterId:character.id,characterClass:character.class_id,gender:character.gender,level:this.store.characterLoadout(room.accountId,character.id).state?.level??1,nickName:{originalNickName:character.nickname,streamingModeNickName:character.nickname},isPartyLeader:1}}],roomState:1,currentPlayerCount:1,minStartPlayerCount:1,maxStartPlayerCount:1,rosterGroupSize:1,maxObservers:0};}
 validate(next){
  if(next.gameType!==1||next.dungeonIdTag!=='Id.Dungeon.Goblin.Normal'||next.maxGameUser!==1||next.minStartPlayerCount!==1||next.region!==8)return false;
  const bounds={dungeonGrade:[0,1],waitGameTimeSec:[0,600],maxIncludingRarity:[0,10],entranceGoldFee:[0,10000],entranceLevel:[1,200],gearScoreMin:[0,1000],gearScoreMax:[0,1000],rankPointRatio:[0,1000]};
  for(const [k,[lo,hi]]of Object.entries(bounds))if(!Number.isSafeInteger(next[k])||next[k]<lo||next[k]>hi)return false;
  for(const k of ['isLegendaryStatusOnly','isRequireFullParty','escapeFailApOnOff','skipExpressRoomOnDown'])if(![0,1].includes(next[k]))return false;
  if(next.gearScoreMin>next.gearScoreMax||typeof next.password!=='string'||next.password.length>32)return false;
  return true;
 }
 handle(name,request,context,accountStatus){
  const suffix=name.slice(4).replace(/_REQ$/,'_RES'),notify=[];
  const answer=(key,extra={},reason=null)=>({suffix,body:{result:this.results[key],...extra},notify,operation:{type:'custom_room',action:name,accepted:key==='SUCCESS',reason}});
  if(!context.selectedCharacter)return answer('FAIL_CUSTOM_MATCH_NOT_LOBBY');
  const character=this.store.getCharacter(context.accountId,context.selectedCharacter);
  let room=this.rooms.get(context.accountId);
  if(name==='C2S_CUSTOM_MATCH_CREATE_REQ'){
   if(accountStatus!==2)return answer('FAIL_CUSTOM_MATCH_LEGENDARY_STATUS_REQUIRED');
   if(room){if(room.characterId!==character.id)return answer('FAIL_CUSTOM_MATCH_ALREADY_IN_ROOM');return answer('SUCCESS',{roomInfo:this.info(room,character)});}
   // Descriptor requires uint64 here. This is a local numeric account alias,
   // never used for authorization; UUID ownership remains authoritative.
   const hostOrdinal=this.store.db.prepare('SELECT rowid AS n FROM accounts WHERE id=?').get(context.accountId).n;
   room={id:crypto.randomInt(1,0x100000000),code:crypto.randomBytes(3).toString('hex').toUpperCase(),accountId:context.accountId,hostOrdinal,characterId:character.id,settings:this.settings(),ready:true};
   this.rooms.set(context.accountId,room);return answer('SUCCESS',{roomInfo:this.info(room,character)});
  }
  if(!room)return answer('FAIL_CUSTOM_MATCH_NOT_FOUND');
  if(room.characterId!==context.selectedCharacter)return answer('FAIL_CUSTOM_MATCH_NOT_MEMBER');
  if(name==='C2S_CUSTOM_MATCH_SETTINGS_UPDATE_REQ'){
   const provided=request.settings;
   if(!provided||typeof provided!=='object'||Array.isArray(provided)||Object.keys(provided).some(k=>!Object.hasOwn(room.settings,k)))return answer('FAIL_CUSTOM_MATCH_INVALID_PARAMS');
   const next={...room.settings,...provided};if(!this.validate(next))return answer('FAIL_CUSTOM_MATCH_INVALID_PARAMS');
   room.settings=next;notify.push({suffix:'CUSTOM_MATCH_SETTINGS_UPDATE_NOT',body:{settings:{...next},minStartPlayerCount:1,maxStartPlayerCount:1,rosterGroupSize:1}});return answer('SUCCESS');
  }
  if(name==='C2S_CUSTOM_MATCH_READY_REQ'){
   if(![0,1].includes(request.isReady??0))return answer('FAIL_CUSTOM_MATCH_INVALID_PARAMS');room.ready=Boolean(request.isReady);
   notify.push({suffix:'CUSTOM_MATCH_ROSTER_UPDATE_NOT',body:{slots:this.info(room,character).slots,observers:[],currentPlayerCount:1}});return answer('SUCCESS');
  }
  if(name==='C2S_CUSTOM_MATCH_DELETE_REQ'||name==='C2S_CUSTOM_MATCH_LEAVE_REQ'){this.rooms.delete(context.accountId);return answer('SUCCESS');}
  if(name==='C2S_CUSTOM_MATCH_START_REQ'){
   if(!room.ready)return answer('FAIL_CUSTOM_MATCH_NOT_ALL_READY');
   room.startIntent={at:new Date().toISOString(),characterId:character.id,settings:{...room.settings}};
   // Capture the click. No fake STARTED/753 and no reuse of an unconfigured host.
   const out=answer('FAIL_CUSTOM_MATCH_GENERAL',{},'native_custom_host_start_not_connected');
   out.operation.startIntentCaptured=true;out.operation.settings={...room.settings,password:room.settings.password?'[set]':''};return out;
  }
  return answer('FAIL_CUSTOM_MATCH_INVALID_PARAMS');
 }
}
module.exports={CustomRoom};
