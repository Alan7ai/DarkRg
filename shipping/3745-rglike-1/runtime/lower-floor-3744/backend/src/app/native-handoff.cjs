'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const ROOT=path.resolve(__dirname,'../../..'),RUNS=path.join(ROOT,'runtime/runs');
const HOST=path.join(ROOT,'runtime/client/DungeonCrawler/Binaries/Win64/DungeonCrawler.host-diagnostic-v72.exe');
const stringify=x=>JSON.stringify(x,(_,v)=>typeof v==='bigint'?v.toString():v);
const digest=x=>crypto.createHash('sha256').update(x).digest('hex');
const admissionFailure=message=>Object.assign(new Error(message),{status:409,worldAdmissionRejected:true});
function insideRun(runName,file){if(!/^[A-Za-z0-9_-]+$/.test(runName))throw new Error('Invalid controlled run name');const dir=path.join(RUNS,runName),resolved=path.resolve(file);if(path.dirname(resolved)!==dir)throw new Error('Handoff evidence must be directly inside controlled run');return resolved;}
function identity(host){
 if(!host||!Number.isSafeInteger(host.pid)||host.pid<=0||!/^[a-f0-9]{32,64}$/.test(host.runNonce)||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}(Z|[+-]\d\d:\d\d)$/.test(host.startUtc)||!Number.isFinite(Date.parse(host.startUtc))||path.resolve(host.executablePath)!==HOST||!/^[a-f0-9]{64}$/.test(host.sha256))throw new Error('Invalid explicit host identity');
 insideRun(host.runName,path.join(RUNS,host.runName,'identity.json'));
 if(!host.endpoint||host.endpoint.transport!=='udp'||host.endpoint.host!=='127.0.0.1'||host.endpoint.port!==18081||!Number.isFinite(Date.parse(host.expiresAt)))throw new Error('Invalid explicit host endpoint/expiry');
 return {runName:host.runName,runNonce:host.runNonce,pid:host.pid,startUtc:host.startUtc,executablePath:host.executablePath,sha256:host.sha256,endpoint:host.endpoint,expiresAt:host.expiresAt};
}
class NativeHandoff{
 constructor(options={},clock=Date.now){this.enabled=options.enabled===true;this.clock=clock;this.selections=new Map();this.active=null;if(!this.enabled)return;
  // expectedHost is a separately reviewed controller option, never derived from the actual receipt.
  if(!options.expectedHost||!options.receiptPath)throw new Error('Controlled handoff requires separate expected host and actual receipt');
  this.expected=identity(structuredClone(options.expectedHost));this.receiptPath=insideRun(this.expected.runName,options.receiptPath);this.file=insideRun(this.expected.runName,path.join(RUNS,this.expected.runName,'native-selected-assignment.json'));this.lock=this.file+'.lease';
  this.roleIdentityOnly=options.roleIdentityOnly===true;
  this.selectedLoadoutEnabled=options.selectedLoadoutEnabled===true;
  // Diagnostic/UI observation target only. Business admission follows the
  // authenticated account's current selection and its authoritative loadout.
  this.expectedCharacterId=options.expectedCharacterId;
  if(this.expectedCharacterId!==undefined&&(typeof this.expectedCharacterId!=='string'||!/^[a-f0-9-]{36}$/.test(this.expectedCharacterId)))throw new Error('Invalid expected test character');
  if(this.roleIdentityOnly&&typeof options.publishRoleIdentity!=='function')throw new Error('Role identity publisher required');
  this.publishRoleIdentity=options.publishRoleIdentity;
 }
 select(accountId,characterId){if(!this.enabled)return;this.invalidate(accountId);const token=crypto.randomUUID();this.selections.set(accountId,{characterId,token});return token;}
 invalidate(accountId){if(!this.enabled)return;this.selections.delete(accountId);let published;try{published=JSON.parse(fs.readFileSync(this.file,'utf8'));}catch(error){if(error.code!=='ENOENT')throw error;}if(published){if(stringify(published.host)!==stringify(this.expected))throw new Error('Published assignment belongs to a different controlled host');if(published.accountId===accountId)fs.unlinkSync(this.file);}if(this.active?.accountId===accountId)this.active=null;}
 check(world){const actual=identity(JSON.parse(fs.readFileSync(this.receiptPath,'utf8').replace(/^\uFEFF/,'')));if(stringify(actual)!==stringify(this.expected)||Date.parse(actual.expiresAt)<=this.clock()||world.pid!==actual.pid||stringify(world.endpoint)!==stringify(actual.endpoint)||Date.parse(world.expiresAt)<=this.clock())throw new Error('Controlled host receipt/world identity mismatch or expired');return actual;}
 // Read-only input preparation for SelectedRole730; no publication, session
 // creation, native invocation, or initialization of legacy equipment records.
 roleIdentitySnapshot({store,codec,protocolItem,context,world,lobbyLevel}){
  if(!this.enabled)throw new Error('Controlled role handoff is disabled');
  const host=this.check(world),selection=this.selections.get(context.accountId);
  if(!selection||selection.characterId!==context.selectedCharacter||selection.token!==context.nativeSelectionToken)throw admissionFailure('Stale selected-character binding');
  const snapshot=store.tx(()=>{
   const loadout=store.characterLoadout(context.accountId,context.selectedCharacter),character=loadout.character,state=loadout.state;
   // Exactly the existing lobby rule; a missing legacy row is not persisted level1.
   const level=state?.level??lobbyLevel;
   if(!Number.isSafeInteger(level)||level<1||level>0x7fffffff)throw new Error('Selected role level unavailable');
   for(const value of [context.accountId,character.id,character.nickname,character.class_id])if(typeof value!=='string'||!value.length||value.length>64||/[\u0000-\u001f\u007f]/.test(value))throw new Error('Selected role identity unavailable');
   let selectedLoadout;
   if(this.selectedLoadoutEnabled){
    if(loadout.status!=='ready'||![1,2].includes(character.gender)||typeof protocolItem!=='function'||!codec)throw admissionFailure('Complete selected loadout input unavailable');
    const slots=state.equips.map(e=>({index:e.index,type:e.type,equipId:e.equipId||''}));
    for(const e of slots)if(e.equipId&&!(e.type===1?state.perkChoices:state.skillChoices).includes(e.equipId))throw admissionFailure('Equipped ability has no native class qualification');
    const items=character.items.map(protocolItem);if(items.length>64)throw admissionFailure('Bounded native item capacity exceeded');
    const body=codec.encode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',{result:1,characterDataBase:{accountId:context.accountId,accountNickname:store.accountName(context.accountId)||character.nickname,nickName:{originalNickName:character.nickname,streamingModeNickName:character.nickname},characterClass:character.class_id,characterId:character.id,gender:character.gender,level,CharacterItemList:items}});
    if(!body.length||body.length>32768)throw admissionFailure('Bounded native44 input unavailable');
    selectedLoadout={version:1031,gender:character.gender,itemCount:items.length,wire44Hex:body.toString('hex'),wire44SHA256:digest(body),slots,characterRevision:character.revision,equipmentRevision:loadout.equipmentRevision};
   }
   return {...(selectedLoadout?{selectedLoadout}:{}),version:730,host,selectionToken:selection.token,accountId:context.accountId,characterId:character.id,nickname:character.nickname,classId:character.class_id,level,levelSource:state?.level==null?'existing_lobby_default':'persisted_equipment_state',loadoutStatus:loadout.status,equipmentRevision:loadout.equipmentRevision,nativeConsumerImplemented:false};
  });
  this.check(world);
  if(this.selections.get(context.accountId)!==selection)throw new Error('Selection changed while reading role snapshot');
  return snapshot;
 }
 assignRoleIdentity({store,codec,protocolItem,context,world,contentId,lobbyLevel}){
  const snapshot=this.roleIdentitySnapshot({store,codec,protocolItem,context,world,lobbyLevel});
  // Reuse the existing durable one-host lease. An ambiguous failed write must
  // never silently resend into this same process, including after backend restart.
  const fd=fs.openSync(this.lock,'wx');
  try{fs.writeFileSync(fd,stringify({runNonce:snapshot.host.runNonce,selectionToken:snapshot.selectionToken,mode:this.selectedLoadoutEnabled?'selected_role_loadout':'role_identity_only'}));fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
  let session;
  try{
   session=store.createWorldSession(context.accountId,context.selectedCharacter,contentId);
   const payload={...snapshot,worldSessionId:session.id,worldExpiresAt:session.expiresAt};
   const payloadSHA256=digest(stringify(payload));
   const ack=this.publishRoleIdentity(payload);
   if(!ack||ack.then||ack.roleRecordPublished!==true||ack.payloadSHA256!==payloadSHA256||ack.hostRunNonce!==snapshot.host.runNonce||ack.worldSessionId!==session.id||ack.selectionToken!==snapshot.selectionToken)throw new Error('Role record publication acknowledgement mismatch');
   if(this.selectedLoadoutEnabled&&(ack.loadoutRecordPublished!==true||!/^([a-f0-9]{64})$/.test(ack.loadoutRecordSHA256||'')))throw new Error('Complete loadout publication acknowledgement missing');
   this.check(world);
   const selected=this.selections.get(context.accountId);
   if(!selected||selected.token!==snapshot.selectionToken||selected.characterId!==snapshot.characterId)throw new Error('Selection changed before role admission');
   this.active={accountId:context.accountId,selectionToken:snapshot.selectionToken};
   return session;
  }catch(error){
   if(session)store.db.prepare('DELETE FROM world_sessions WHERE id=? AND account_id=? AND character_id=?').run(session.id,context.accountId,snapshot.characterId);
   // Keep the consumed lease; the controller must clean up this host on failure.
   throw error;
  }
 }
 assign({store,codec,context,world,contentId,protocolItem,lobbyLevel}){
  if(this.roleIdentityOnly)return this.assignRoleIdentity({store,codec,protocolItem,context,world,contentId,lobbyLevel});
  const host=this.check(world),selection=this.selections.get(context.accountId);if(!selection||selection.characterId!==context.selectedCharacter||selection.token!==context.nativeSelectionToken)throw new Error('Stale selected-character binding');
  let lockFd,temp,published=false,committed;
  try{
   lockFd=fs.openSync(this.lock,'wx');fs.writeFileSync(lockFd,stringify({runNonce:host.runNonce,selectionToken:selection.token}));fs.fsyncSync(lockFd);fs.closeSync(lockFd);lockFd=null;
   const result=store.tx(()=>{
    const loadout=store.characterLoadout(context.accountId,context.selectedCharacter),character=loadout.character,state=loadout.state;
    if(loadout.status!=='ready'||!state||!Number.isSafeInteger(state.level)||state.level<1||!Array.isArray(state.equips))throw new Error('Current persisted character equipment/level is unavailable');
    const id='psess-'+crypto.randomUUID(),expiresAt=Math.min(Date.parse(host.expiresAt),Date.parse(world.expiresAt),store.clock()+3600000);
    store.db.prepare('INSERT INTO world_sessions VALUES(?,?,?,?,?,?)').run(id,context.accountId,character.id,contentId,store.clock(),expiresAt);
    const items=character.items.map(protocolItem),equips=state.equips;
    const lobby={result:1,characterDataBase:{accountId:context.accountId,accountNickname:store.accountName(context.accountId)||character.nickname,nickName:{originalNickName:character.nickname,streamingModeNickName:character.nickname},characterClass:character.class_id,characterId:character.id,gender:character.gender,level:state.level,CharacterItemList:items}};
    const equip={equips},body44=codec.encode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',lobby),body3032=codec.encode('DC.Packet.SS2C_CLASS_EQUIP_INFO_RES',equip);
    const snapshot={characterRevision:character.revision,equipmentRevision:loadout.equipmentRevision,characterId:character.id,classId:character.class_id,nickname:character.nickname,gender:character.gender,level:state.level,items,equips};
    const payload={version:1,nativeConsumerImplemented:false,host,accountId:context.accountId,characterId:character.id,worldSessionId:id,contentId,expiresAt:new Date(expiresAt).toISOString(),selectionToken:selection.token,snapshotSHA256:digest(stringify(snapshot)),snapshot,wire:{lobby44Hex:body44.toString('hex'),classEquip3032Hex:body3032.toString('hex')},equippedPerks:equips.filter(e=>e.type===1&&e.isAvailableSlot&&e.equipId),equippedSkills:equips.filter(e=>e.type===2&&e.isAvailableSlot&&e.equipId)};
    this.check(world);if(this.selections.get(context.accountId)!==selection)throw new Error('Selection changed during assignment');
    temp=this.file+'.'+crypto.randomUUID()+'.tmp';const fd=fs.openSync(temp,'wx');try{fs.writeFileSync(fd,stringify(payload));fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
    return {id,accountId:context.accountId,characterId:character.id,contentId,expiresAt,character};
   });
   // Commit the DB session before publishing: a crash cannot expose an uncommitted FK.
   // Atomic no-replace publication; the persistent exclusive lease survives backend restart.
   committed=result;this.check(world);if(this.selections.get(context.accountId)!==selection)throw new Error('Selection changed before publication');fs.linkSync(temp,this.file);published=true;fs.unlinkSync(temp);temp=null;this.active={accountId:context.accountId,selectionToken:selection.token};return result;
  }catch(error){if(committed)store.db.prepare('DELETE FROM world_sessions WHERE id=?').run(committed.id);if(published)fs.rmSync(this.file,{force:true});if(temp)fs.rmSync(temp,{force:true});if(lockFd!==undefined&&lockFd!==null)fs.closeSync(lockFd);throw error;}
 }
}
module.exports={NativeHandoff};
