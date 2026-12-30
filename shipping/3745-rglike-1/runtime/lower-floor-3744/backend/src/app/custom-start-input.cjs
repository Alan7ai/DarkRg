'use strict';
// Unconnected diagnostic candidate. Descriptor-derived field translation only;
// this neither starts a host nor proves a native configuration was consumed.
// Native map IDs, floor and host region must be supplied by an evidenced host
// context. A lobby dungeon tag is not a replacement for a native map ID.
const DIRECT={gameType:'gameType',dungeonIdTag:'dungeonIdTag',dungeonGrade:'dungeonGrade',maxGameUser:'maxGameUser',waitGameTimeSec:'waitTimeSec',maxIncludingRarity:'customMatchMaxItemRarity',escapeFailApOnOff:'escapeFailAdventurePointOnOff',rankPointRatio:'rankPointRatio',skipExpressRoomOnDown:'customMatchSkipExpressRoomOnDown'};
const INTEGER=new Set(Object.keys(DIRECT).filter(k=>k!=='dungeonIdTag'));
const ROOM_ONLY=new Set(['region','isLegendaryStatusOnly','entranceGoldFee','entranceLevel','isRequireFullParty','gearScoreMin','gearScoreMax','password','minStartPlayerCount']);
function prepareCustomStartInput(settings,host){
 if(!settings||typeof settings!=='object'||Array.isArray(settings)||!host||typeof host!=='object')throw new Error('Explicit room settings and host context required');
 for(const key of Object.keys(settings))if(!Object.hasOwn(DIRECT,key)&&!ROOM_ONLY.has(key))throw new Error('Unsupported diagnostic rule: '+key);
 for(const key of Object.keys(DIRECT)){
  if(!Object.hasOwn(settings,key))throw new Error('Missing explicit room rule: '+key);
  if(INTEGER.has(key)&&(!Number.isSafeInteger(settings[key])||settings[key]<0||settings[key]>0xffffffff))throw new Error('Invalid uint32 rule: '+key);
 }
 if(settings.maxGameUser!==1||settings.minStartPlayerCount!==1)throw new Error('Only a single-player diagnostic room is supported');
 if(typeof settings.dungeonIdTag!=='string'||!/^Id\.Dungeon\.[A-Za-z0-9_]+\.Normal$/.test(settings.dungeonIdTag))throw new Error('Explicit Normal dungeon tag required');
 if(!Number.isSafeInteger(settings.region)||settings.region<0)throw new Error('Explicit numeric lobby region required');
 for(const k of ['skipExpressRoomOnDown','escapeFailApOnOff'])if(![0,1].includes(settings[k]))throw new Error('Invalid boolean rule: '+k);
 if(typeof host.accountId!=='string'||!host.accountId.trim())throw new Error('Authenticated host account required');
 if(!Array.isArray(host.dungeonMapIds)||!host.dungeonMapIds.length||host.dungeonMapIds.length>16||host.dungeonMapIds.some(id=>typeof id!=='string'||!id.trim()))throw new Error('Evidenced native dungeonMapIds required; no map inference');
 if(!Number.isSafeInteger(host.currentFloor)||host.currentFloor<0||host.currentFloor>0xffffffff)throw new Error('Explicit native currentFloor required');
 if(typeof host.region!=='string'||!host.region.trim())throw new Error('Explicit native region required; no numeric-region coercion');
 const input={isCustomMatch:1,customMatchHostAccountId:host.accountId,dungeonMapIds:[...host.dungeonMapIds],currentFloor:host.currentFloor,region:host.region};
 for(const [key,field]of Object.entries(DIRECT))input[field]=settings[key];
 return{input,roomOnly:Object.fromEntries(Object.entries(settings).filter(([key])=>ROOM_ONLY.has(key))),nativeSubmissionImplemented:false,nativeConsumptionVerified:false};
}
module.exports={prepareCustomStartInput};
