'use strict';
// Explicit local directory. Asset tags and game-type numbers are client-derived.
// Rotation, local indexes and admission limits below are local settings, not recovered production rules.
const maps=['Goblin','Crypts','Ruins','IceCavern','ShipGraveyard','Random'];
function dungeonDirectory(){return maps.flatMap((map,index)=>[
 ...[1,3,4].map(gameType=>({dungeonIndex:index*2,gameType,dungeonIdTag:`Id.Dungeon.${map}.Normal`,dungeonPoolInfos:[{gearPoolIndex:0,maxIncludingRarity:0,isLegendaryStatusOnly:0,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0}]})),
 ...[2,5,6].map(gameType=>({dungeonIndex:index*2+1,gameType,dungeonIdTag:`Id.Dungeon.${map}.HighRoller`,dungeonPoolInfos:[{gearPoolIndex:0,maxIncludingRarity:0,isLegendaryStatusOnly:1,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0}]}))]);}

// Observed lobby selection (command 51) in the recorded 100913 session.
function isRoguelikeSelection(selection){
 return selection?.gameTypeIndex===8&&selection.dungeonIdTag==='Id.Arena'&&selection.gearPoolIndex===0;
}
function branchDungeonDirectory({includeArena=true}={}){
 const dungeons=dungeonDirectory();
 if(!includeArena)return dungeons;
 const dungeonIndex=Math.max(...dungeons.map(d=>d.dungeonIndex))+1;
 return [...dungeons,{dungeonIndex,gameType:8,dungeonIdTag:'Id.Arena',dungeonPoolInfos:[{
  gearPoolIndex:0,maxIncludingRarity:0,isLegendaryStatusOnly:0,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0
 }]}];
}
module.exports={dungeonDirectory:branchDungeonDirectory,isRoguelikeSelection};
