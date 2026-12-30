'use strict';
// Local controller helper: use the Store's exact digest normalization rather
// than a PowerShell JSON serialization approximation. No database is opened.
const fs=require('node:fs');
const {itemFingerprint}=require('../runtime/lower-floor-3744/backend/src/store/match-inventory-capture.cjs');
function roundConfig(config,prepared){
 if(config.followSelection!==true)return config;
 if(config.repeatRounds!==true||!prepared.accountId||!prepared.characterId)throw Error('Dynamic prepared role required');
 return {...config,accountId:prepared.accountId,characterId:prepared.characterId};
}
function envelope(config,prepared,snapshot){
 config=roundConfig(config,prepared);
 if(config.version!==3032||snapshot.complete!==true||snapshot.nativeStatus!==100||snapshot.nativeSequence!==2||!['entry','final'].includes(snapshot.phase)||!Array.isArray(snapshot.items))throw Error('Complete native owned snapshot required');
 if(prepared.accountId!==config.accountId||prepared.characterId!==config.characterId||JSON.stringify(prepared.binding)!==JSON.stringify(config.binding))throw Error('Prepared run identity mismatch');
 const counts=[snapshot.bagCount,snapshot.equipCount];
 for(let i=0;i<2;i++)if(!Number.isSafeInteger(counts[i])||counts[i]<0||snapshot.items.filter(x=>x.payload?.inventoryId===i+2).length!==counts[i])throw Error('Native inventory coverage mismatch');
 const value={version:1,phase:snapshot.phase,accountId:prepared.accountId,characterId:prepared.characterId,matchId:prepared.matchId,binding:config.binding,playerKey:snapshot.playerKey,worldKey:snapshot.worldKey,sequence:snapshot.sequence,capturedAt:snapshot.capturedAt,errors:[],inventories:counts.map((n,i)=>({inventoryId:i+2,complete:true,expectedCount:n,readCount:n})),itemsSHA256:itemFingerprint(snapshot.items)};
 if(snapshot.characterBindingVerified===true){
  if(snapshot.phase==='final'&&snapshot.controlledPawnVerified!==true)throw Error('Final native selected character is not controlled');
  value.playerKey='character:'+prepared.accountId+':'+prepared.characterId;
  value.nativeCharacterBinding={kind:'selected-character-in-world',accountId:prepared.accountId,characterId:prepared.characterId,pawnKey:snapshot.playerKey,controlled:snapshot.controlledPawnVerified===true};
 }
 if(snapshot.phase==='entry')value.items=snapshot.items;
 else value.extraction={kind:'native-extraction-accepted',accepted:true,sequence:snapshot.nativeSequence};
 return {accountId:prepared.accountId,characterId:prepared.characterId,matchId:prepared.matchId,capture:value,...(snapshot.phase==='final'?{items:snapshot.items}:{})};
}
function abortBoundMatch(store,config,prepared){
 config=roundConfig(config,prepared);
 if(!config.binding||JSON.stringify(prepared.binding)!==JSON.stringify(config.binding))throw Error('Prepared cleanup binding mismatch');
 const match=store.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(prepared.matchId,config.characterId);
 if(!match||prepared.accountId!==config.accountId||prepared.characterId!==config.characterId||JSON.stringify(JSON.parse(match.snapshot).inventoryCaptureBinding)!==JSON.stringify(config.binding))throw Error('Failed match cleanup binding mismatch');
 const deleted=store.db.prepare('SELECT 1 FROM deleted_characters d JOIN characters c ON c.id=d.character_id WHERE d.character_id=? AND c.account_id=?').get(config.characterId,config.accountId);
 if(deleted){
  if(!['aborted','extracted'].includes(match.state))throw Error('Deleted role has a nonterminal match');
  return {matchId:prepared.matchId,state:match.state,characterUnchanged:true};
 }
 const before=JSON.stringify(store.characterLoadout(config.accountId,config.characterId));
 // The watcher can disappear between native acceptance and SQLite commit.
 // Keep the old lease intact until the supervisor has stopped both owners
 // and the native terminal, entry and inventory can be arbitrated together.
 if(match.state==='prepared'||match.state==='entered'){
  const snapshot=JSON.parse(match.snapshot);
  if(snapshot.roundMode==='rglike'||snapshot.rglike||prepared.roundMode==='rglike'){
   if(snapshot.roundMode!=='rglike'||![1, 2].includes(snapshot.rglike?.version)||snapshot.rglike.runId!==config.binding.runId||
      snapshot.account_id!==config.accountId||snapshot.id!==config.characterId)throw Error('Inconsistent Roguelike cleanup identity');
   return{matchId:prepared.matchId,state:match.state,characterUnchanged:true,deferredRoguelike:true};
  }
 }
 if(match.state==='prepared'||match.state==='entered')store.abortMatch(config.accountId,prepared.matchId);
 else if(!['aborted','extracted'].includes(match.state))throw Error('Unexpected match cleanup state');
 if(before!==JSON.stringify(store.characterLoadout(config.accountId,config.characterId)))throw Error('Match cleanup unexpectedly changed character');
 return{matchId:prepared.matchId,state:store.db.prepare('SELECT state FROM matches WHERE id=?').get(prepared.matchId).state,characterUnchanged:true};
}
if(require.main===module){
 const read=p=>JSON.parse(fs.readFileSync(p,'utf8').replace(/^\uFEFF/,''));
 if(process.argv[2]==='--abort'){
  const path=require('node:path'),root=path.resolve(__dirname,'..'),config=read(process.argv[3]),prepared=read(process.argv[4]);
  if(config.followSelection!==true){
   const registry=read(path.join(root,'runtime/playable-loop-test-character.json'));
   if(!registry.registeredCharacters.some(x=>x.accountId===config.accountId&&x.characterId===config.characterId)||config.characterId===registry.protectedCharacterId)throw Error('Cleanup role is not a registered test role');
  }
  const profile=require('./LocalFloorProfile3744.cjs').localFloorProfile(root);
  const {Store}=require(profile.store),store=new Store(profile.database);
  try{process.stdout.write(JSON.stringify(abortBoundMatch(store,config,prepared)));}finally{store.close();}
 }else process.stdout.write(JSON.stringify(envelope(...process.argv.slice(2).map(read))));
}
module.exports={envelope,abortBoundMatch};


