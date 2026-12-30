'use strict';
const crypto=require('node:crypto');
const {binding}=require('../store/match-inventory-capture.cjs');
const {protocolItem}=require('./application.cjs');
const {TutorialLiveInput}=require('./tutorial-live-input.cjs');
const {isRoguelikeSelection}=require('./dungeon-directory.cjs');
const {requireBarbarian,bindEntryStarter,buildEntryLoadout}=require('../../../../../rglike/entry/barbarian-entry.cjs');
const roundModeFor=context=>isRoguelikeSelection(context?.dungeonSelection)?'rglike':undefined;
function dungeonDifficultyFor(context){
 const selection=context?.dungeonSelection;
 if([1,3,4].includes(selection?.gameTypeIndex)&&
    ['Id.Dungeon.Ruins.Normal','Id.Dungeon.Random.Normal'].includes(selection.dungeonIdTag))return 'normal';
}
const {selectedPreparations}=require('./class-preparations.cjs');
const {recordAbandon,REASON:abandonReason}=require('./tutorial-abandon.cjs');
// Optional loopback controller API. The controller still has to verify actual
// process identity, native snapshot ABI, accepted exit and lifetime. These
// envelope checks do not replace that evidence. No tutorial notification settles.
class TutorialInventoryControl{
 constructor(options){
  if(!options||options.enabled!==true||typeof options.token!=='string'||!/^[a-f0-9]{64}$/.test(options.token))throw new Error('Explicit tutorial inventory controller configuration required');
  this.token=options.token;this.binding=binding(options.binding);
  if(options.layoutReplay!==undefined&&options.liveInputEnabled!==true)throw new Error('Layout replay requires live input');
  this.liveInput=options.liveInputEnabled===true?new TutorialLiveInput({directory:options.sourceDirectory,binding:this.binding,nativeNonce:options.nativeNonce,layoutInputEnabled:options.layoutInputEnabled,layoutReplay:options.layoutReplay,threeFloors:options.startOnClick===true}):null;
  this.repeatRounds=options.repeatRounds===true;
  this.followSelection=options.followSelection===true&&this.repeatRounds&&!!this.liveInput;
  this.startOnClick=options.startOnClick===true;
  if(this.startOnClick&&(!this.followSelection||!this.liveInput.layoutInputEnabled))
   throw Error('A click requires the bound role, live input and layout handoff');
  this.sourceAccountId=options.accountId;this.sourceCharacterId=options.characterId;
 }
 authorize(token){return typeof token==='string'&&/^[a-f0-9]{64}$/.test(token)&&crypto.timingSafeEqual(Buffer.from(token),Buffer.from(this.token));}
 selected(app,accountId,characterId){
  const contexts=[...app.contexts].filter(([,c])=>c.state==='authenticated'&&c.accountId===accountId&&c.selectedCharacter===characterId);
  if(contexts.length!==1||app.store.session(contexts[0][1].token)!==accountId)throw new Error('One authenticated current selection is required');
  return contexts[0][0];
 }
 currentSelection(app){
  const contexts=[...app.contexts.values()].filter(c=>c.state==='authenticated'&&app.store.session(c.token)===c.accountId);
  if(contexts.length!==1||!contexts[0].selectedCharacter)throw new Error('One authenticated current selection is required');
  const {accountId,selectedCharacter:characterId}=contexts[0];
  app.store.getCharacter(accountId,characterId);
  return {accountId,characterId};
 }
 observeSelection(app,channel){
  if(this.startOnClick)return;
  if(this.pendingNextRound)return;
  const context=app.contexts.get(channel);
  const published=this.followSelection&&this.liveInput.lastPrepared;
  if(published&&published.accountId===context?.accountId){
   const deleted=app.store.db.prepare('SELECT 1 FROM deleted_characters WHERE character_id=?').get(published.characterId);
   if(deleted)this.liveInput.invalidatePublication(published.matchId);
  }
  if(!this.liveInput||this.liveInput.consumed()||context?.state!=='authenticated'||(!this.followSelection&&(context.accountId!==this.sourceAccountId||context.selectedCharacter!==this.sourceCharacterId))||!context.selectedCharacter)return;
  const active=app.store.db.prepare("SELECT state FROM matches WHERE character_id=? AND state IN ('prepared','entered')").get(context.selectedCharacter);
  if(active?.state==='entered')return;
  this.handle('prepare',{accountId:context.accountId,characterId:context.selectedCharacter},app);
 }
 async arm(player,app){
  const snapshot=this.#loadout(player,app,this.startOnClick);
  if(this.lobby){
   if(this.lobby.accountId!==player.accountId)throw Error('Armed account changed');
   await this.listening;
   if(!this.routeDigest)this.lobby.initialCharacter=player.characterId;
   return snapshot;
  }
  const {LobbyStart}=require('./lobby-start.cjs');
  const lobby=this.lobby=new LobbyStart(this,app,player.accountId);
  lobby.initialCharacter=player.characterId;
  this.listening=lobby.listen();
  try {await this.listening;}
  catch(err){this.lobby=null;throw err;}
  return snapshot;
 }
 // Listening alone does not make the first entry usable. Only the controller
 // that published the initial route for this run can acknowledge it. Later
 // rounds still resolve the current character on the actual start action.
 confirmRoute(body,app){
  const {accountId,characterId,clientPid,runId,roleRecordSHA256}=body;
  if(!this.lobby?.server?.listening||this.lobby.closed||accountId!==this.lobby.accountId||
     characterId!==this.lobby.initialCharacter||runId!==this.binding.runId||clientPid!==this.binding.clientPid||
     typeof roleRecordSHA256!=='string'||!/^[a-f0-9]{64}$/i.test(roleRecordSHA256))
   throw Error('Lobby route does not match this run and armed role');
  const current=this.currentSelection(app);
  if(accountId!==current.accountId||characterId!==current.characterId)
   throw Error('Selection changed before lobby publication');
  const digest=roleRecordSHA256.toLowerCase();
  if(this.routeDigest&&this.routeDigest!==digest)throw Error('Lobby route changed after publication');
  if(!this.routeDigest)this.lobby.note('route-ready');
  this.routeDigest=digest;
  return {ready:true};
 }
 entryReady(accountId){
  return !this.startOnClick||Boolean(this.routeDigest&&this.lobby?.server?.listening&&
   !this.lobby.closed&&this.lobby.accountId===accountId);
 }
 async close(){await this.lobby?.close();}
 async startSelected(player,app,stillValid=()=>true,normalButton=false) {
  if(!this.startOnClick||!this.lobby||this.lobby.closed||player.accountId!==this.lobby.accountId||
     this.liveInput.consumed()||!stillValid())throw Error('No eligible lobby start');
  const {accountId,characterId}=player;
  const channel=this.selected(app,player.accountId,player.characterId);
  const context=app.contexts.get(channel);
  if(context.lobbyEntryPending)throw Error('Lobby entry not released');
  const roundMode=roundModeFor(context);
  // The original lobby may start directly on a preselected card. Only
  // use the validated Normal action if there is no conflicting selection.
  const fromNormalButton=normalButton===true;
  const difficultyFor=current=>!current?.dungeonSelection && fromNormalButton
   ? 'normal' : dungeonDifficultyFor(current);
  const dungeonDifficulty=difficultyFor(context);
  if(fromNormalButton && (dungeonDifficulty!=='normal'||!this.entryReady(accountId)))
   throw Error('Normal start does not match the active lobby selection');
  if(roundMode==='rglike'){
   if(!this.entryReady(accountId))throw Error('Roguelike lobby route is not ready');
   requireBarbarian(app.store.getCharacter(accountId,characterId).class_id);
  }
  const sameMode=()=>{
   const current=app.contexts.get(channel);
   return !!current&&roundModeFor(current)===roundMode&&difficultyFor(current)===dungeonDifficulty;
  };
  const pending=this.preparing;
  if(pending){
   if(pending.characterId!==characterId||pending.roundMode!==roundMode||pending.dungeonDifficulty!==dungeonDifficulty)throw Error('Start selection changed');
   return pending.promise;
  }
  const job={characterId,roundMode,dungeonDifficulty};
  job.promise=this.#start(player,app,()=>stillValid()&&sameMode(),roundMode,dungeonDifficulty).finally(()=>{
   if(this.preparing===job)this.preparing=null;
  });
  this.preparing=job;
  return job.promise;
 }
 async #start(player,app,stillValid,roundMode,dungeonDifficulty) {
  const {accountId,characterId}=player;
  const before=this.#loadout(player,app,roundMode==='rglike');
  const published=this.liveInput.lastPrepared;
  if(published) {
   if(published.accountId!==accountId||published.characterId!==characterId)throw Error('Published start belongs to another selection');
   const m=app.store.db.prepare('SELECT state,snapshot FROM matches WHERE id=? AND character_id=?').get(published.matchId,characterId);
   if(m?.state!=='prepared')throw Error('Start already admitted');
   if(published.roundMode===roundMode&&published.dungeonDifficulty===dungeonDifficulty){
    if(published.characterRevision!==before.characterRevision||published.equipmentRevision!==before.equipmentRevision)
     throw Error('Published start belongs to another selection');
    return published;
   }
   if(this.liveInput.consumed()||!stillValid()||
      JSON.stringify(JSON.parse(m.snapshot).inventoryCaptureBinding)!==JSON.stringify(this.binding))
    throw Error('Previous round cannot be switched');
   app.store.abortMatch(accountId,published.matchId);
   this.liveInput.invalidatePublication(published.matchId);
  }
  this.lobby.note('start-requested',{after:this.liveInput.generation,roundMode,dungeonDifficulty});
  let prepared=this.#prepare(player,app,false,roundMode);
  if(dungeonDifficulty==='normal')prepared.dungeonDifficulty=dungeonDifficulty;
  try {
   if(roundMode==='rglike'){
    const {rglike}=bindEntryStarter(app.store,{accountId,characterId,matchId:prepared.matchId,runId:this.binding.runId});
    prepared={...buildEntryLoadout(prepared,rglike,app),roundMode,rglike};
   }
   const built=await this.liveInput.buildNextRoundLayout(prepared);
   const current=this.#loadout(player,app,roundMode==='rglike');
   if(!stillValid()||this.liveInput.consumed()||this.lobby.closed||
      current.characterRevision!==prepared.characterRevision||current.equipmentRevision!==prepared.equipmentRevision||
      current.wire44Hex!==before.wire44Hex||JSON.stringify(current.equips)!==JSON.stringify(before.equips)||
      JSON.stringify(current.classPreparations)!==JSON.stringify(before.classPreparations))
       throw Error('Selection changed or start expired while planning');
   const m=app.store.db.prepare('SELECT state FROM matches WHERE id=?').get(prepared.matchId);
   if(m?.state!=='prepared')throw Error('Start no longer pending');
   if(roundMode!=='rglike')return this.liveInput.publish(prepared,built);
   const {bindPreparedGear}=require('../../../../../rglike/entry/gear-prepare.cjs');
   const prepareGear=deck=>bindPreparedGear(app.store,{
    accountId,characterId,matchId:prepared.matchId,runId:this.binding.runId,deck,codec:app.codec
   });
   return this.liveInput.publish(prepared,built,{prepareGear});
  } catch(e){
   const m=app.store.db.prepare('SELECT state FROM matches WHERE id=?').get(prepared.matchId);
   if(m?.state==='prepared'&&this.liveInput.lastPrepared?.matchId!==prepared.matchId)
    app.store.abortMatch(accountId,prepared.matchId);
   throw e;
  }
 }
 async #prepareNextRound(app,next,matchId){
  // Keep the consumed marker while the worker runs so lobby dispatch cannot
  // publish a competing generation.
  for(;;){
   const candidate=this.#prepare(next,app,false);
   const layout=await this.liveInput.buildNextRoundLayout(candidate);
   const current=this.followSelection?this.currentSelection(app):next;
   if(current.accountId!==next.accountId)throw new Error('Next round account changed');
   if(current.characterId!==next.characterId){next=current;continue;}
   const latest=this.#prepare(next,app,false);
   if(latest.matchId!==candidate.matchId)continue;
   this.liveInput.releaseCompletedRound(matchId);
   return this.liveInput.publish(latest,layout);
  }
 }
 handle(op,body,app,refresh){
  if(!body||typeof body!=='object'||Array.isArray(body))throw new Error('Controller body required');
  if(op==='selection'){
   if(!this.followSelection)throw new Error('Dynamic tutorial selection is disabled');
   return this.currentSelection(app);
  }
  const {accountId,characterId,matchId}=body;
  if(this.startOnClick&&op==='route-ready')return this.confirmRoute(body,app);
  if(this.startOnClick&&op==='arm')return this.arm({accountId,characterId},app);
  if(this.startOnClick&&op==='prepare')throw Error('Use the authenticated start action');
  // A run-bound failed lease may be released after its TCP client has gone.
  // Inventory publication still requires the live authenticated selection.
  if(op==='abandon'){
   if(!this.startOnClick||this.currentSelection(app).accountId!==accountId)
    throw new Error('Abandonment requires the current authenticated account and native lobby route');
  }else if(op!=='abort'&&!(this.followSelection&&op==='next-round'))this.selected(app,accountId,characterId);
  if(op==='next-round'){
   if(!this.repeatRounds||!this.liveInput)throw new Error('Repeated tutorial rounds are disabled');
   const next=this.followSelection?this.currentSelection(app):{accountId,characterId};
   if(this.startOnClick&&this.released?.releasedMatchId===matchId&&this.releasedAccount===accountId&&
      this.releasedRole===characterId&&next.accountId===accountId)return this.released;
   const pending=this.pendingNextRound;
   if(pending&&pending.matchId===matchId&&pending.accountId===accountId&&pending.characterId===characterId&&next.accountId===accountId)return pending.promise;
   const completed=this.completedNextRound;
   if(completed&&completed.matchId===matchId&&completed.accountId===accountId&&completed.characterId===characterId&&next.accountId===accountId&&
      this.liveInput.lastPrepared?.matchId===completed.result.matchId&&next.characterId===completed.result.characterId)return this.liveInput.lastPrepared;
   const source=this.liveInput.lastPrepared;
   if(this.followSelection){
    if(!source||source.matchId!==matchId||source.accountId!==accountId||source.characterId!==characterId||next.accountId!==accountId)throw new Error('Previous published round owner mismatch');
   }else if(accountId!==this.sourceAccountId||characterId!==this.sourceCharacterId)throw new Error('Selected role is outside this controller binding');
   const previous=app.store.db.prepare('SELECT state,snapshot FROM matches WHERE id=? AND character_id=?').get(matchId,characterId);
   const snapshot=previous&&JSON.parse(previous.snapshot);
   const died=previous?.state==='aborted'&&snapshot.inventoryDeath?.reason==='player-health-zero'&&
      snapshot.inventoryDeath.generation===source?.sourceGeneration;
   const abandoned=this.startOnClick&&previous?.state==='aborted'&&snapshot.inventoryAbandon?.reason===abandonReason&&
      snapshot.inventoryAbandon.generation===source?.sourceGeneration;
   if((previous?.state!=='extracted'&&!died&&!abandoned)||JSON.stringify(snapshot?.inventoryCaptureBinding)!==JSON.stringify(this.binding))throw new Error('Previous bound round must be extracted, have a confirmed player death, or have confirmed abandonment');
   if(this.startOnClick){
    this.liveInput.releaseCompletedRound(matchId);
    this.liveInput.invalidatePublication(matchId);
    this.releasedAccount=accountId;this.releasedRole=characterId;
    this.released={releasedMatchId:matchId,sourceGeneration:source.sourceGeneration};
    this.lobby?.note('released',{generation:source.sourceGeneration});
    return this.released;
   }
   if(this.liveInput.layoutInputEnabled){
    if(pending)throw new Error('Another next round is already being prepared');
    const promise=this.#prepareNextRound(app,next,matchId).then(result=>{
     this.completedNextRound={accountId,characterId,matchId,result};
     return result;
    }).finally(()=>{this.pendingNextRound=null;});
    this.pendingNextRound={accountId,characterId,matchId,promise};
    return promise;
   }
   this.liveInput.releaseCompletedRound(matchId);
   return this.handle('prepare',next,app);
  }
  if(op==='prepare'){
   if(this.pendingNextRound)throw new Error('Next round layout is being prepared');
   return this.#prepare({accountId,characterId},app,true);
  }
  const match=app.store.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId,characterId);
  if(!match)throw new Error('Current match not found');
  const stored=JSON.parse(match.snapshot);
  if(JSON.stringify(stored.inventoryCaptureBinding)!==JSON.stringify(this.binding))throw new Error('Controller run does not own this match');
  return this.#handleMatch(op,body,app,refresh,{accountId,characterId,matchId,match});
 }
 #loadout({accountId,characterId},app,readingLobby=false){
   this.selected(app,accountId,characterId);
   if(this.followSelection){
    const current=this.currentSelection(app);
    if(current.accountId!==accountId||current.characterId!==characterId)throw new Error('Current selection changed');
    const published=this.liveInput.lastPrepared;
    if(published&&published.characterId!==characterId){
     const prior=app.store.db.prepare('SELECT state FROM matches WHERE id=?').get(published.matchId);
     if(prior?.state==='entered')throw new Error('Previous character still has an active tutorial round');
    }
   }
   const loadout=app.store.characterLoadout(accountId,characterId),role=loadout.character;
   // Reading the lobby roster does not forward it to the 64-row ordinary game input.
   // RGL publishes only the separately reserved starter. Retain every original item for comparison.
   const limit=readingLobby?require('../store/inventory-rules.cjs').carryCapacity:64;
   if(!Number.isSafeInteger(limit)||loadout.status!=='ready'||!loadout.state||role.items.length>limit)throw new Error('Complete supported selected loadout is required');
   const items=role.items.map(protocolItem),lobby={result:app.generic.SUCCESS,characterDataBase:{accountId,accountNickname:app.store.accountName(accountId)||role.nickname,nickName:{originalNickName:role.nickname,streamingModeNickName:role.nickname},characterClass:role.class_id,characterId,gender:role.gender,level:loadout.state.level,CharacterItemList:items}};
   // Encode before reserving: unknown or malformed SItem never leaves a lease.
   const wire44Hex=app.codec.encode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',lobby).toString('hex');
   return {version:1,binding:this.binding,accountId,characterId,nickname:role.nickname,classId:role.class_id,gender:role.gender,level:loadout.state.level,characterRevision:role.revision,equipmentRevision:loadout.equipmentRevision,items:role.items,equips:loadout.state.equips,wire44Hex,
    ...selectedPreparations(role.class_id,loadout.state)};
 }
 #prepare({accountId,characterId},app,publish,roundMode){
   if(publish&&this.liveInput?.consumed())throw new Error('This run input is already consumed');
   const data=this.#loadout({accountId,characterId},app,roundMode==='rglike');
   const role={revision:data.characterRevision};
   const active=app.store.db.prepare("SELECT * FROM matches WHERE character_id=? AND state IN ('prepared','entered')").get(characterId);
   let match;
   if(active){const stored=JSON.parse(active.snapshot);if(active.state!=='prepared'||JSON.stringify(stored.inventoryCaptureBinding)!==JSON.stringify(this.binding))throw new Error('A different or stale match is active');
    if(stored.roundMode!==roundMode)throw new Error('Prepared match belongs to another mode');
    match=this.liveInput?app.store.refreshPreparedMatch(accountId,characterId,active.id,this.binding):{id:active.id,entryRevision:active.entry_revision,state:'prepared'};if(!this.liveInput&&active.entry_revision!==role.revision)throw new Error('A different or stale match is active');}
   else match=app.store.prepareMatch(accountId,characterId,this.binding,roundMode);
   const {version,...rest}=data;
   const prepared={version,matchId:match.id,...rest};
   return publish&&this.liveInput?(this.liveInput.publish(prepared)||prepared):prepared;
 }
 #handleMatch(op,body,app,refresh,{accountId,characterId,matchId,match}){
  const stored=JSON.parse(match.snapshot);
  const roguelike=stored.roundMode==='rglike';
  if(roguelike&&(op==='extract'||op.startsWith('room-')))
   throw Error('Roguelike uses its own settlement');
  if(op==='rglike-extract'||op==='rglike-cleared'){
   if(!roguelike||stored.rglike?.runId!==this.binding.runId)throw Error('Roguelike match required');
   require('../../../../../rglike/server/terminal.cjs').requireTerminal(this.liveInput?.lastPrepared,stored,match,op,body);
   if(!Array.isArray(body.capture?.items))throw Error('Full native item records required');
   for(const item of body.capture.items)app.codec.encode('DC.Packet.SItem',item.payload);
   const outcome=op==='rglike-extract'?'extracted':'cleared';
   const receipt=require('../store/rglike-settle-run.cjs').settleRun(app.store,{
    accountId,characterId,matchId,runId:this.binding.runId,outcome,capture:body.capture
   });
   return {...receipt,refreshed:refresh(accountId,characterId)};
  }
  if(op.startsWith('room-')){
   if(op==='room-journal'&&Array.isArray(body.events)){
    for(const event of body.events){
     for(const item of event.capture?.items||[])app.codec.encode('DC.Packet.SItem',item.payload);
     for(const row of event.receiver?.slots||[])app.codec.encode('DC.Packet.SItem',row.item.payload);
    }
   }
   if(op==='room-arrive'||op==='room-transfer'||op==='room-depart')for(const item of body.capture?.items||[])app.codec.encode('DC.Packet.SItem',item.payload);
   return require('../store/courier-room.cjs').courierRoom(app.store,op,body);
  }
  if(op==='death')return require('./tutorial-death.cjs').recordDeath(this.liveInput,this.binding,body,app,refresh,match);
  if(op==='abandon')return recordAbandon(this.liveInput,this.binding,body,app.store);
  if(op==='abort'){
   app.store.getCharacter(accountId,characterId); // retain account ownership
   if(match.state==='aborted')return{matchId,state:'aborted'};
   app.store.abortMatch(accountId,matchId);
   return{matchId,state:'aborted'};
  }
  if(op==='entry'){
   const receipt=app.store.enterMatch(accountId,matchId,body.capture);
   if(this.followSelection){
    // An accepted entry identifies the sole round consumed by this client.
    // Retire unused preparations for other selections from this same run.
    const abandoned=app.store.db.prepare("SELECT m.id,m.snapshot FROM matches m JOIN characters c ON c.id=m.character_id WHERE c.account_id=? AND m.id<>? AND m.state='prepared'").all(accountId,matchId);
    for(const row of abandoned){
     if(JSON.stringify(JSON.parse(row.snapshot).inventoryCaptureBinding)===JSON.stringify(this.binding))app.store.abortMatch(accountId,row.id);
    }
   }
   return receipt;
  }
  if(op==='extract'){
   if(!Array.isArray(body.items))throw new Error('Full native item records required');
   for(const item of body.items)app.codec.encode('DC.Packet.SItem',item.payload);
   const receipt=app.store.extract(accountId,matchId,body.items,body.capture);
   // Same native44 full refresh used by existing inventory interactions; occurs
   // after the atomic commit. Refresh retries never repeat inventory creation.
   const refreshed=refresh(accountId,characterId);
   return{...receipt,refreshed};
  }
  throw new Error('Unsupported inventory controller operation');
 }
}
module.exports={TutorialInventoryControl};






