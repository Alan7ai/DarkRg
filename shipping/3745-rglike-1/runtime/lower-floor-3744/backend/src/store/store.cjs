'use strict';
const passiveEquipment=require("./passives/index.cjs");
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {DatabaseSync}=require('node:sqlite');
const {loadoutView}=require('./loadout-rules.cjs');
const {classPerkChoices}=require('./native-perk-catalog.cjs');
const {classSkillChoices}=require('./native-skill-catalog.cjs');
const {classPreparationChoices}=require('./native-class-preparations.cjs');
const inventoryRules=require('./inventory-rules.cjs');
const {supportedInventory,storageKey}=inventoryRules;
const stashPages=require('./stash-pages.cjs');
const {planStashSort}=require('./stash-sort.cjs');
const {planGoldContainerMerge}=require('./gold-container.cjs');
const {planCollectorSale}=require('./collector-sale.cjs');
// Keep every purchased page out of world capture and extraction replacement.
// Legacy items with no inventory ID belong to the character, as before.
const stashFilter="COALESCE(json_extract(payload,'$.inventoryId') IN ("+stashPages.sqlIds+"),0)";
const inventoryCapture=require('./match-inventory-capture.cjs');
const jeweler=require('./jeweler-affixes.cjs');
const {planExpressClaim}=require('./merchant-courier-checkout.cjs');
const {temporaryNativeItemId,allocatePersistentItemId}=require('./native-item-identity.cjs');
const PROJECT=path.resolve(__dirname,'../../..');
const json=value=>JSON.stringify(value,(_,v)=>typeof v==='bigint'?v.toString():v);
function canonical(value){if(Array.isArray(value))return '['+value.map(canonical).join(',')+']';if(value&&typeof value==='object')return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';return json(value);}
function settlementFingerprint(items, nativeBound) {
 const ordered = nativeBound ? [...items].sort((a,b)=>a.id.localeCompare(b.id)) : items;
 return crypto.createHash('sha256').update(canonical(ordered)).digest('hex');
}
function text(value,label){if(typeof value!=='string'||!value.trim()||value.length>256)throw new Error('Invalid '+label);return value;}
class Store{
 constructor(file,clock=()=>Date.now()){const absolute=path.resolve(file),relative=path.relative(PROJECT,absolute);if(relative.startsWith('..')||path.isAbsolute(relative))throw new Error('Database must remain inside DND project');fs.mkdirSync(path.dirname(absolute),{recursive:true});this.db=new DatabaseSync(absolute);this.clock=clock;const previousVersion=this.db.prepare('PRAGMA user_version').get().user_version;this.db.exec(`PRAGMA foreign_keys=ON;PRAGMA journal_mode=WAL;PRAGMA busy_timeout=3000;
 CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY,username TEXT NOT NULL UNIQUE COLLATE NOCASE,salt TEXT NOT NULL,password_hash TEXT NOT NULL,created_at INTEGER NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS characters(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),nickname TEXT NOT NULL UNIQUE COLLATE NOCASE,class_id TEXT NOT NULL,gender INTEGER NOT NULL,revision INTEGER NOT NULL DEFAULT 0,created_at INTEGER NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),expires_at INTEGER NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS world_sessions(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),character_id TEXT NOT NULL REFERENCES characters(id),content_id TEXT NOT NULL,created_at INTEGER NOT NULL,expires_at INTEGER NOT NULL) STRICT;
 CREATE INDEX IF NOT EXISTS world_sessions_character_expiry ON world_sessions(character_id,expires_at);
 CREATE TABLE IF NOT EXISTS world_host_sessions(id TEXT PRIMARY KEY,process_id INTEGER NOT NULL,port INTEGER NOT NULL,created_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,UNIQUE(process_id,port)) STRICT;
 CREATE INDEX IF NOT EXISTS world_host_sessions_expiry ON world_host_sessions(expires_at);
 CREATE TABLE IF NOT EXISTS account_names(account_id TEXT PRIMARY KEY REFERENCES accounts(id),nickname TEXT NOT NULL UNIQUE COLLATE NOCASE,created_at INTEGER NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS agreements(account_id TEXT NOT NULL REFERENCES accounts(id),eula_hash TEXT NOT NULL,is_agreed INTEGER NOT NULL CHECK(is_agreed IN (0,1)),decided_at INTEGER NOT NULL,PRIMARY KEY(account_id,eula_hash)) STRICT;
 CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY,character_id TEXT NOT NULL REFERENCES characters(id),slot INTEGER NOT NULL,payload TEXT NOT NULL,UNIQUE(character_id,slot)) STRICT;
 CREATE TABLE IF NOT EXISTS matches(id TEXT PRIMARY KEY,character_id TEXT NOT NULL REFERENCES characters(id),state TEXT NOT NULL CHECK(state IN ('prepared','entered','extracted','aborted')),entry_revision INTEGER NOT NULL,snapshot TEXT NOT NULL,created_at INTEGER NOT NULL) STRICT;
 CREATE UNIQUE INDEX IF NOT EXISTS one_active_match ON matches(character_id) WHERE state IN ('prepared','entered');
 CREATE TABLE IF NOT EXISTS match_item_identities(match_id TEXT NOT NULL REFERENCES matches(id),native_item_id TEXT NOT NULL,persistent_item_id TEXT NOT NULL,PRIMARY KEY(match_id,native_item_id),UNIQUE(match_id,persistent_item_id)) STRICT;
 CREATE TABLE IF NOT EXISTS item_identity_migrations(character_id TEXT NOT NULL REFERENCES characters(id),before_revision INTEGER NOT NULL,after_revision INTEGER NOT NULL,mapping_json TEXT NOT NULL,created_at INTEGER NOT NULL,PRIMARY KEY(character_id,before_revision)) STRICT;
 CREATE TABLE IF NOT EXISTS settlements(match_id TEXT PRIMARY KEY REFERENCES matches(id),fingerprint TEXT NOT NULL,receipt TEXT NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS express_shipments(match_id TEXT PRIMARY KEY REFERENCES matches(id),manifest TEXT NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS express_items(ticket TEXT PRIMARY KEY,match_id TEXT NOT NULL REFERENCES express_shipments(match_id),native_id TEXT NOT NULL,payload TEXT NOT NULL,claimed_id TEXT,UNIQUE(match_id,native_id)) STRICT;
 CREATE TABLE IF NOT EXISTS game_results(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),character_id TEXT NOT NULL REFERENCES characters(id),world_session_id TEXT NOT NULL UNIQUE REFERENCES world_sessions(id),content_id TEXT NOT NULL,is_escape INTEGER NOT NULL CHECK(is_escape IN (0,1)),response_body BLOB NOT NULL,created_at INTEGER NOT NULL) STRICT;
 CREATE INDEX IF NOT EXISTS game_results_character_created ON game_results(character_id,created_at DESC);
 CREATE TABLE IF NOT EXISTS tutorial_progress_events(id INTEGER PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),character_id TEXT REFERENCES characters(id),event_type INTEGER NOT NULL,step_id TEXT NOT NULL,checkpoint_order INTEGER NOT NULL,tutorial_version TEXT NOT NULL,steps_total INTEGER NOT NULL,fingerprint TEXT NOT NULL,created_at INTEGER NOT NULL,UNIQUE(account_id,fingerprint)) STRICT;
 CREATE TABLE IF NOT EXISTS character_initializations(character_id TEXT PRIMARY KEY REFERENCES characters(id),catalog_sha256 TEXT NOT NULL,policy_version TEXT NOT NULL,starter_snapshot TEXT NOT NULL,created_at INTEGER NOT NULL) STRICT;
 CREATE TABLE IF NOT EXISTS character_equipment_state(character_id TEXT PRIMARY KEY REFERENCES characters(id),state TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0) STRICT;
 CREATE TABLE IF NOT EXISTS deleted_characters(character_id TEXT PRIMARY KEY REFERENCES characters(id),nickname TEXT NOT NULL,deleted_at INTEGER NOT NULL) STRICT;
 `);if(previousVersion<8)this.db.exec('PRAGMA user_version=8');
  stashPages.initialize(this.db);
 }
 close(){require('./courier-room.cjs').stopCourierClock(this);this.db.close();}
 recordTutorialProgress(accountId,characterId,input){
  text(accountId,'account ID');if(characterId!==null)this.getCharacter(accountId,characterId);
  const event={eventType:input.eventType??0,stepId:input.stepId??'',checkpointOrder:input.checkpointOrder??0,tutorialVersion:input.tutorialVersion??'',stepsTotal:input.stepsTotal??0};
  for(const key of ['eventType','checkpointOrder','stepsTotal'])if(!Number.isInteger(event[key])||event[key]<0||event[key]>0xffffffff)throw new Error('Invalid tutorial '+key);
  for(const key of ['stepId','tutorialVersion'])if(typeof event[key]!=='string'||event[key].length>256||/[\u0000-\u001f\u007f]/.test(event[key]))throw new Error('Invalid tutorial '+key);
  const fingerprint=crypto.createHash('sha256').update(canonical({characterId,...event})).digest('hex');
  const result=this.db.prepare('INSERT INTO tutorial_progress_events(account_id,character_id,event_type,step_id,checkpoint_order,tutorial_version,steps_total,fingerprint,created_at) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(account_id,fingerprint) DO NOTHING').run(accountId,characterId,event.eventType,event.stepId,event.checkpointOrder,event.tutorialVersion,event.stepsTotal,fingerprint,this.clock());
  return{inserted:result.changes===1};
 }
 tutorialProgress(accountId){text(accountId,'account ID');return this.db.prepare('SELECT character_id,event_type,step_id,checkpoint_order,tutorial_version,steps_total,created_at FROM tutorial_progress_events WHERE account_id=? ORDER BY id').all(accountId);}
 tx(action){this.db.exec('BEGIN IMMEDIATE');try{const result=action();this.db.exec('COMMIT');return result;}catch(error){this.db.exec('ROLLBACK');throw error;}}
 account(username,password){text(username,'username');if(typeof password!=='string'||password.length<1||password.length>1024)throw new Error('Invalid password');const salt=crypto.randomBytes(16).toString('hex'),hash=crypto.scryptSync(password,salt,32).toString('hex'),id=crypto.randomUUID();this.db.prepare('INSERT INTO accounts VALUES(?,?,?,?,?)').run(id,username,salt,hash,this.clock());return{id,username};}
 login(username,password,ttl=3600000){if(typeof username!=='string'||typeof password!=='string'||!Number.isSafeInteger(ttl)||ttl<=0)throw new Error('Invalid credentials');const row=this.db.prepare('SELECT * FROM accounts WHERE username=?').get(username);const expected=row?Buffer.from(row.password_hash,'hex'):Buffer.alloc(32),candidate=crypto.scryptSync(password,row?row.salt:'local-invalid-account',32);if(!row||!crypto.timingSafeEqual(candidate,expected))throw new Error('Invalid credentials');const token=crypto.randomBytes(32).toString('hex'),hash=crypto.createHash('sha256').update(token).digest('hex');this.db.prepare('INSERT INTO sessions VALUES(?,?,?)').run(hash,row.id,this.clock()+ttl);return{accountId:row.id,token};}
 session(token){if(typeof token!=='string'||token.length!==64)throw new Error('Invalid session');const hash=crypto.createHash('sha256').update(token).digest('hex'),row=this.db.prepare('SELECT account_id,expires_at FROM sessions WHERE token_hash=?').get(hash);if(!row||row.expires_at<=this.clock())throw new Error('Invalid session');return row.account_id;}
 createWorldSession(accountId,characterId,contentId,ttl=3600000){text(accountId,'account ID');this.getCharacter(accountId,characterId);text(contentId,'world content ID');if(!Number.isSafeInteger(ttl)||ttl<=0)throw new Error('Invalid world session lifetime');return this.tx(()=>{const now=this.clock(),id=`psess-${crypto.randomUUID()}`;this.db.prepare('DELETE FROM world_sessions WHERE character_id=? AND expires_at<=?').run(characterId,now);this.db.prepare('INSERT INTO world_sessions VALUES(?,?,?,?,?,?)').run(id,accountId,characterId,contentId,now,now+ttl);return{id,accountId,characterId,contentId,expiresAt:now+ttl};});}
 worldSession(sessionId){text(sessionId,'world session ID');if(!sessionId.startsWith('psess-'))throw new Error('Invalid world session');const row=this.db.prepare('SELECT * FROM world_sessions WHERE id=?').get(sessionId);if(!row||row.expires_at<=this.clock())throw new Error('Invalid world session');return{id:row.id,accountId:row.account_id,characterId:row.character_id,contentId:row.content_id,expiresAt:row.expires_at};}
 createWorldHostSession(processId,port,ttl=3600000){if(!Number.isSafeInteger(processId)||processId<=0)throw new Error('Invalid world process ID');if(!Number.isSafeInteger(port)||port<1024||port>65535)throw new Error('Invalid world port');if(!Number.isSafeInteger(ttl)||ttl<=0)throw new Error('Invalid world host session lifetime');return this.tx(()=>{const now=this.clock(),raw=crypto.randomBytes(8);raw[0]&=0x7f;let id=BigInt('0x'+raw.toString('hex'));if(id===0n)id=1n;const textId=id.toString();this.db.prepare('DELETE FROM world_host_sessions WHERE expires_at<=?').run(now);this.db.prepare('INSERT INTO world_host_sessions VALUES(?,?,?,?,?) ON CONFLICT(process_id,port) DO UPDATE SET id=excluded.id,created_at=excluded.created_at,expires_at=excluded.expires_at').run(textId,processId,port,now,now+ttl);return{id:textId,processId,port,expiresAt:now+ttl};});}
 worldHostSession(sessionId){const key=typeof sessionId==='bigint'?sessionId.toString():text(sessionId,'world host session ID');const row=this.db.prepare('SELECT * FROM world_host_sessions WHERE id=?').get(key);if(!row||row.expires_at<=this.clock())throw new Error('Invalid world host session');return{id:row.id,processId:row.process_id,port:row.port,expiresAt:row.expires_at};}
 recordGameResult(accountId,characterId,worldSessionId,{isEscape,responseBody}){text(accountId,'account ID');this.getCharacter(accountId,characterId);text(worldSessionId,'world session ID');if(typeof isEscape!=='boolean')throw new Error('Invalid escape result');if(!Buffer.isBuffer(responseBody)||responseBody.length===0||responseBody.length>1024*1024)throw new Error('Invalid game result body');return this.tx(()=>{const session=this.worldSession(worldSessionId);if(session.accountId!==accountId||session.characterId!==characterId)throw new Error('World session ownership mismatch');const id=crypto.randomUUID(),now=this.clock();this.db.prepare('INSERT INTO game_results VALUES(?,?,?,?,?,?,?,?)').run(id,accountId,characterId,worldSessionId,session.contentId,isEscape?1:0,responseBody,now);return{id,accountId,characterId,worldSessionId,contentId:session.contentId,isEscape,createdAt:now};});}
 latestGameResult(accountId,characterId,worldSessionId){text(accountId,'account ID');this.getCharacter(accountId,characterId);text(worldSessionId,'world session ID');const row=this.db.prepare('SELECT * FROM game_results WHERE account_id=? AND character_id=? AND world_session_id=? ORDER BY created_at DESC,id DESC LIMIT 1').get(accountId,characterId,worldSessionId);if(!row)return null;return{id:row.id,accountId:row.account_id,characterId:row.character_id,worldSessionId:row.world_session_id,contentId:row.content_id,isEscape:Boolean(row.is_escape),responseBody:Buffer.from(row.response_body),createdAt:row.created_at};}
 accountName(accountId){text(accountId,'account ID');return this.db.prepare('SELECT nickname FROM account_names WHERE account_id=?').get(accountId)?.nickname||null;}
 inspectAccountName(accountId,nickname){text(accountId,'account ID');text(nickname,'account nickname');const current=this.accountName(accountId);if(current)return{state:current.toLowerCase()===nickname.toLowerCase()?'own':'already_created',nickname:current};const owner=this.db.prepare('SELECT account_id FROM account_names WHERE nickname=?').get(nickname);return{state:owner?'duplicate':'available',nickname};}
 createAccountName(accountId,nickname){return this.tx(()=>{const status=this.inspectAccountName(accountId,nickname);if(status.state!=='available')return status;this.db.prepare('INSERT INTO account_names VALUES(?,?,?)').run(accountId,nickname,this.clock());return{state:'created',nickname};});}
 agreement(accountId,eulaHash){text(accountId,'account ID');text(eulaHash,'agreement hash');return this.db.prepare('SELECT is_agreed,decided_at FROM agreements WHERE account_id=? AND eula_hash=?').get(accountId,eulaHash)||null;}
 recordAgreement(accountId,eulaHash,isAgreed){text(accountId,'account ID');text(eulaHash,'agreement hash');if(typeof isAgreed!=='boolean')throw new Error('Invalid agreement decision');this.db.prepare('INSERT INTO agreements VALUES(?,?,?,?) ON CONFLICT(account_id,eula_hash) DO UPDATE SET is_agreed=excluded.is_agreed,decided_at=excluded.decided_at').run(accountId,eulaHash,isAgreed?1:0,this.clock());return this.agreement(accountId,eulaHash);}
 character(accountId,{nickname,classId,gender=1}){text(nickname,'nickname');text(classId,'class ID');if(![1,2].includes(gender))throw new Error('Invalid gender');const id=crypto.randomUUID();this.db.prepare('INSERT INTO characters(id,account_id,nickname,class_id,gender,created_at) VALUES(?,?,?,?,?,?)').run(id,accountId,nickname,classId,gender,this.clock());return this.getCharacter(accountId,id);}
 createInitializedCharacter(accountId,identity,plan){
  if(!plan||plan.level!==1||!Array.isArray(plan.items)||!plan.items.length||!Array.isArray(plan.equips)||plan.equips.length!==6||!/^[a-f0-9]{64}$/.test(plan.catalogSHA256)||typeof plan.policyVersion!=='string'||!plan.classId.startsWith('DesignDataPlayerCharacter:'))throw new Error('Invalid character initialization plan');
  const slots=new Set(),bagItems=[];
  for(const item of plan.items){
   const {inventoryId,slotId,itemId,itemCount}=item;
   if(![2,3].includes(inventoryId)||!Number.isInteger(slotId)||!Number.isInteger(itemCount)||itemCount<1||itemCount>100||!/^DesignDataItem:Id_[A-Za-z0-9_]+$/.test(itemId))throw new Error('Unsupported starter item');
   const key=storageKey(inventoryId,slotId);
   if(slots.has(key))throw new Error('Repeated starter item slot');
   if(inventoryId===3){
    if(slotId<1||slotId>23)throw new Error('Unsupported starter equipment slot');
   }else{
    const metadata=inventoryRules.shape(itemId);
    if(itemCount>metadata.maxCount)throw new Error('Invalid starter backpack stack count');
    const entry={id:String(key),payload:item};
    inventoryRules.placement({class_id:plan.classId,items:bagItems},entry,inventoryId,slotId);
    bagItems.push(entry);
   }
   slots.add(key);
  }
  const state={level:1,equips:structuredClone(plan.equips),perkChoices:[...plan.perkChoices],skillChoices:[...plan.skillChoices],spells:structuredClone(plan.spells??[])};
  for(const key of ['musics','shapeShifts']){
   if(plan[key]?.length)state[key]=structuredClone(plan[key]);
  }
  return this.tx(()=>{const character=this.character(accountId,{...identity,classId:plan.classId}),persisted=[];
   for(const item of plan.items){const id=allocatePersistentItemId(x=>Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(x))),payload={itemId:item.itemId,inventoryId:item.inventoryId,slotId:item.slotId,itemCount:item.itemCount,itemUniqueId:id};this.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(id,character.id,storageKey(item.inventoryId,item.slotId),json(payload));persisted.push(payload);}
   const starter={...structuredClone(plan),items:persisted};
   this.db.prepare('INSERT INTO character_initializations VALUES(?,?,?,?,?)').run(character.id,plan.catalogSHA256,plan.policyVersion,json(starter),this.clock());
   this.db.prepare('INSERT INTO character_equipment_state(character_id,state) VALUES(?,?)').run(character.id,json(state));return this.getCharacter(accountId,character.id);
  });
 }
 characterInitialization(accountId,id){const owner=this.db.prepare('SELECT id FROM characters WHERE id=? AND account_id=?').get(id,accountId);if(!owner)throw new Error('Character not found');const row=this.db.prepare('SELECT starter_snapshot FROM character_initializations WHERE character_id=?').get(id);return row?JSON.parse(row.starter_snapshot):null;}
 characterEquipmentState(accountId,id){const owner=this.db.prepare('SELECT id FROM characters WHERE id=? AND account_id=?').get(id,accountId);if(!owner)throw new Error('Character not found');const row=this.db.prepare('SELECT state FROM character_equipment_state WHERE character_id=?').get(id);return row?JSON.parse(row.state):null;}
 // Current persisted items/state are authoritative; starter_snapshot is provenance
 // only. Does not backfill missing legacy records. Caller may own a transaction.
 characterLoadout(accountId,id){
  const character=this.getCharacter(accountId,id),row=this.db.prepare('SELECT state,revision FROM character_equipment_state WHERE character_id=?').get(id);
   const view=loadoutView(row?JSON.parse(row.state):null);
   // Availability belongs to native class resources, not the starter selection.
   // Leave persisted equipped slots, level, items and provenance untouched.
   if(view.status==='ready'){
    const choices=classPerkChoices(character.class_id);
    if(choices)view.state.perkChoices=choices;
    const skills=classSkillChoices(character.class_id);if(skills)view.state.skillChoices=skills;
   }
  return{character,status:view.status,state:view.state,equipmentRevision:row?.revision??null,source:row?'persisted_current_state':'missing_record'};
 }
 changeClassEquip(accountId,id,{index,type,equipId,expectedEquipId}){
  if(!Number.isInteger(index)||![1,2].includes(type)||typeof equipId!=='string'||typeof expectedEquipId!=='string')throw Object.assign(new Error('Invalid class equip change'),{code:'CLASS_MOVE_INVALID'});
  return this.tx(()=>{
   const current=this.characterLoadout(accountId,id);
   if(current.status!=='ready')throw Object.assign(new Error('Current character loadout is '+current.status),{code:'LOADOUT_UNAVAILABLE'});
   const state=current.state,slot=state.equips.find(e=>e.index===index&&e.type===type);
   if(!slot||!slot.isAvailableSlot)throw Object.assign(new Error('Class equip slot is locked or invalid'),{code:'SLOT_LOCKED'});
   const choices=type===1?state.perkChoices:state.skillChoices;
   if(equipId&&!choices.includes(equipId))throw Object.assign(new Error('Class ability is not available to this character'),{code:'CLASS_CHOICE_UNAVAILABLE'});
   if(equipId&&state.equips.some(e=>e.index!==index&&e.type===type&&e.equipId===equipId))throw Object.assign(new Error('Class ability is already equipped'),{code:'CLASS_CHOICE_DUPLICATE'});
   if((slot.equipId||'')===equipId)return current; // Harmless exact replay.
   if((slot.equipId||'')!==expectedEquipId)throw Object.assign(new Error('Stale class equip change'),{code:'STALE_LOADOUT'});
   const beforePerks=type===1?structuredClone(state):null;
   if(equipId)slot.equipId=equipId;else delete slot.equipId;
   if(type===1&&!passiveEquipment.canChangePerks(current.character,beforePerks,state,inventoryRules.shape))throw Object.assign(new Error('Unequip incompatible items before changing perks'),{code:'CLASS_MOVE_INVALID'});
   const changed=this.db.prepare('UPDATE character_equipment_state SET state=?,revision=revision+1 WHERE character_id=? AND revision=?').run(json(state),id,current.equipmentRevision);
   if(changed.changes!==1)throw new Error('Concurrent class equip change');
   this.db.prepare('UPDATE characters SET revision=revision+1 WHERE id=? AND account_id=?').run(id,accountId);
   return this.characterLoadout(accountId,id);
  });
 }
 changeClassPreparation(accountId,id,key,idField,abilityId,position,destination){
  return this.tx(()=>{
   const current=this.characterLoadout(accountId,id);
   if(current.status!=='ready')return{status:'unavailable',entries:[]};
   const {state}=current;
   const entries=state[key]??[];
   const choices=classPreparationChoices(current.character.class_id,key);
   if(!choices.length)return{status:'unavailable',entries};
   const item=entries.find(entry=>entry[idField]===abilityId);
   if(!choices.includes(abilityId))return{status:'unknown',entries};
   let next=[...entries].sort((a,b)=>a.sequenceIndex-b.sequenceIndex);
   if(position==='sequenceIndex'){
    if(!item)return{status:'unknown',entries};
    if(!Number.isInteger(destination)||destination<0||destination>=entries.length)return{status:'invalid',entries};
    if(item.sequenceIndex===destination)return{status:'unchanged',entries};
    next.splice(next.indexOf(item),1);
    next.splice(destination,0,item);
   }else{
    const activeSkills=state.equips.filter(equip=>equip.type===2&&equip.equipId).map(equip=>equip.equipId);
    const skillType={spells:'SpellMemory',musics:'MusicMemory',shapeShifts:'ShapeShiftMemory'}[key];
    const enabled=abilityNumber=>activeSkills.includes(`DesignDataSkill:Id_Skill_${skillType}${abilityNumber}`)||
     (key==='spells'&&activeSkills.includes(`DesignDataSkill:Id_Skill_Sorcery${abilityNumber}`));
    const allowed=Number.isInteger(destination)&&destination>=0&&destination<10&&enabled(destination<5?1:2);
    if(destination!==-1&&!allowed)return{status:'invalid',entries};
    if((!item&&destination===-1)||item?.slotIndex===destination)return{status:'unchanged',entries};
    const occupant=entries.find(entry=>entry.slotIndex===destination);
    if(destination===-1)next=next.filter(entry=>entry!==item);
    else if(item){
     next=next.map(entry=>entry===item?{...entry,slotIndex:destination}:
      entry===occupant?{...entry,slotIndex:item.slotIndex}:entry);
    }else{
     const equipped={slotIndex:destination,[idField]:abilityId};
     if(occupant)next[next.indexOf(occupant)]=equipped;
     else next.push(equipped);
    }
   }
   next=next.map((entry,sequenceIndex)=>({...entry,sequenceIndex}));
   state[key]=next;
   const changed=this.db.prepare('UPDATE character_equipment_state SET state=?,revision=revision+1 WHERE character_id=? AND revision=?').run(json(state),id,current.equipmentRevision);
   if(changed.changes!==1)throw new Error('Concurrent class preparation change');
   this.db.prepare('UPDATE characters SET revision=revision+1 WHERE id=? AND account_id=?').run(id,accountId);
   return{status:'changed',entries:next};
  });
 }
 #inventoryLoadout(accountId,id,request){
  const current=this.characterLoadout(accountId,id);
  const touchesStash=inventoryRules.touchesStash(request);
  if(current.status!=='ready'&&!(touchesStash&&current.source==='missing_record'))inventoryRules.reject('Current loadout unavailable');
  if(this.db.prepare("SELECT 1 FROM matches WHERE character_id=? AND state='entered'").get(id))
   inventoryRules.reject('Lobby inventory is unavailable during an entered match');
  if(touchesStash){
   stashPages.requireOwned(this.db,id,request);
   current.character.items.push(...this.storageItems(accountId,id));
  }
  return current;
 }
 moveInventoryItem(accountId,id,request){
  return this.tx(()=>{
   const current=this.#inventoryLoadout(accountId,id,request),character=current.character;
   const src=request.srcInfo,dstInventory=request.dstInventoryId??0,dstSlot=request.dstSlotId??0;
   if(!src||!supportedInventory(src.inventoryId)||!Number.isSafeInteger(src.slotId??0))inventoryRules.reject('Invalid inventory source');
   const uniqueId=String(src.uniqueId);if(!/^[1-9][0-9]*$/.test(uniqueId))inventoryRules.reject('Invalid inventory item identity');
   const item=character.items.find(i=>i.id===uniqueId);
   if(!item)inventoryRules.reject('Inventory item does not belong to selected character');
   const payload=item.payload,metadata=inventoryRules.shape(payload.itemId);
   if(!Number.isSafeInteger(payload.itemCount)||payload.itemCount<1||payload.itemCount>metadata.maxCount)inventoryRules.reject('Invalid item count');
   if(!supportedInventory(dstInventory))inventoryRules.reject('Inventory type is not supported by this move path');
   // Validate even a replay so corrupt/overlapping state cannot be blessed.
   inventoryRules.placement(character,item,dstInventory,dstSlot,{state:current.state});
   if(payload.inventoryId===dstInventory&&(payload.slotId??0)===dstSlot)return{character:this.getCharacter(accountId,id),changed:false};
   if(payload.inventoryId!==src.inventoryId||(payload.slotId??0)!==(src.slotId??0))inventoryRules.reject('Stale inventory source');
   if(payload.inventoryId===3&&metadata.unequipLocked)inventoryRules.reject('Native item is unequip locked');
   const next={...payload,inventoryId:dstInventory,slotId:dstSlot};
   return this.#commitInventoryLocations(accountId,id,current,[{id:uniqueId,payload:next}]);
  });
 }
 #inventoryPair(character,request){
  const infos=[request.srcInfo,request.dstInfo];
  if(infos.some(i=>!i||!supportedInventory(i.inventoryId)))inventoryRules.reject('Invalid inventory pair');
  const items=infos.map(info=>character.items.find(i=>i.id===String(info.uniqueId)));
  if(items.some(i=>!i)||items[0].id===items[1].id)inventoryRules.reject('Inventory pair is not two owned items');
  for(let i=0;i<2;i++){
   if(items[i].payload.inventoryId!==infos[i].inventoryId||(items[i].payload.slotId??0)!==(infos[i].slotId??0))inventoryRules.reject('Stale inventory pair');
   const metadata=inventoryRules.shape(items[i].payload.itemId),count=items[i].payload.itemCount;
   if(!Number.isSafeInteger(count)||count<1||count>metadata.maxCount)inventoryRules.reject('Invalid inventory item count');
  }
  return items;
 }
 swapInventoryItems(accountId,id,request,positions=false){
  return this.tx(()=>{
   if(request.swapInfos?.length>16)inventoryRules.reject('Too many displaced inventory items');
   const current=this.#inventoryLoadout(accountId,id,request);
   const [src,dst]=this.#inventoryPair(current.character,request);
   for(const item of [src,dst])if(item.payload.inventoryId===3&&inventoryRules.shape(item.payload.itemId).unequipLocked)inventoryRules.reject('Native item is unequip locked');
   if(positions&&(src.payload.inventoryId!==dst.payload.inventoryId||src.payload.inventoryId===3))inventoryRules.reject('Position swap requires two items in the same grid');
   const updates=[{id:src.id,payload:{...src.payload,inventoryId:dst.payload.inventoryId,slotId:positions?(request.srcNewSlotId??0):(dst.payload.slotId??0)}},{id:dst.id,payload:{...dst.payload,inventoryId:src.payload.inventoryId,slotId:positions?(request.dstNewSlotId??0):(src.payload.slotId??0)}}];
   const seen=new Set();
   for(const extra of request.swapInfos||[]){
    if(!extra.dstInfo)inventoryRules.reject('Displaced inventory source missing');
    const [,item]=this.#inventoryPair(current.character,{srcInfo:request.srcInfo,dstInfo:extra.dstInfo});
    if(seen.has(item.id))inventoryRules.reject('Duplicate displaced inventory item');seen.add(item.id);
    if(item.payload.inventoryId===3&&inventoryRules.shape(item.payload.itemId).unequipLocked)inventoryRules.reject('Native item is unequip locked');
    const update={id:item.id,payload:{...item.payload,inventoryId:extra.newInventoryId??0,slotId:extra.newSlotId??0}},at=updates.findIndex(u=>u.id===item.id);
    if(at<0)updates.push(update);else updates[at]=update;
   }
   const final={...current.character,items:current.character.items.map(i=>({...i,payload:updates.find(u=>u.id===i.id)?.payload??i.payload}))};
   for(const update of updates){const item=final.items.find(i=>i.id===update.id);inventoryRules.placement(final,item,item.payload.inventoryId,item.payload.slotId,{state:current.state});}
   return this.#commitInventoryLocations(accountId,id,current,updates);
  });
 }
 mergeInventoryItems(accountId,id,request){
  return this.tx(()=>{
   const current=this.#inventoryLoadout(accountId,id,request);
   const [src,dst]=this.#inventoryPair(current.character,request),metadata=inventoryRules.shape(src.payload.itemId);
   const gold=planGoldContainerMerge(src,dst,request.count);
   if(gold)return {...this.#commitInventoryLocations(accountId,id,current,gold.updates),goldTransfer:gold.log};
   const stackKey=p=>{const x={...p};for(const k of ['inventoryId','slotId','itemUniqueId','itemCount'])delete x[k];return canonical(x);};
   if(stackKey(src.payload)!==stackKey(dst.payload)||metadata.maxCount<=1)inventoryRules.reject('Items cannot be stacked together');
   const requested=request.count??src.payload.itemCount;
   if(!Number.isSafeInteger(requested)||requested<1||requested>src.payload.itemCount)inventoryRules.reject('Invalid stack merge count');
   const transferred=Math.min(requested,metadata.maxCount-dst.payload.itemCount);
   if(transferred===0)return{character:this.getCharacter(accountId,id),changed:false};
   const remaining=src.payload.itemCount-transferred;
   return this.#commitInventoryLocations(accountId,id,current,[{id:src.id,payload:remaining?{...src.payload,itemCount:remaining}:null},{id:dst.id,payload:{...dst.payload,itemCount:dst.payload.itemCount+transferred}}]);
  });
 }
 splitInventoryItem(accountId,id,request){
  return this.tx(()=>{
   const current=this.#inventoryLoadout(accountId,id,request);
   const info=request.srcInfo,item=current.character.items.find(i=>i.id===String(info?.uniqueId));
   if(!info||!item||item.payload.inventoryId!==info.inventoryId||(item.payload.slotId??0)!==(info.slotId??0))inventoryRules.reject('Stale split source');
   const count=request.count,metadata=inventoryRules.shape(item.payload.itemId);
   if(!Number.isSafeInteger(count)||count<1||count>=item.payload.itemCount||item.payload.itemCount>metadata.maxCount)inventoryRules.reject('Invalid split count');
   if(item.payload.inventoryId===3&&metadata.unequipLocked)inventoryRules.reject('Native item is unequip locked');
   const inventoryId=request.dstInventoryId??0,slotId=request.dstSlotId??0;
   const newId=allocatePersistentItemId(x=>Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(x)));
   const next={...item.payload,itemUniqueId:newId,itemCount:count,inventoryId,slotId},split={id:newId,payload:next};
   // Original stack remains, so placement must account for its whole footprint.
   inventoryRules.placement(current.character,split,inventoryId,slotId,{state:current.state});
   const source={...item.payload,itemCount:item.payload.itemCount-count};
   this.db.prepare('UPDATE items SET payload=? WHERE id=? AND character_id=?').run(json(source),item.id,id);
   this.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(newId,id,storageKey(inventoryId,slotId),json(next));
   const result=this.#commitInventoryLocations(accountId,id,current,[{id:item.id,payload:source}]);
   return{...result,newUniqueId:newId,newInventoryId:inventoryId,newSlotId:slotId};
  });
 }
 #merchantLoadout(accountId,id){
  const current=this.characterLoadout(accountId,id);
  if(current.status!=='ready'&&current.source!=='missing_record')jeweler.refuse('FAIL_GENERAL');
  if(this.db.prepare("SELECT 1 FROM matches WHERE character_id=? AND state='entered'").get(id))jeweler.refuse('FAIL_MERCHANT_IS_MATCHING');
  current.character.stashPageIds=stashPages.owned(this.db,id);
  current.character.items.push(...this.storageItems(accountId,id));
  return current;
 }
 stashPageIds(accountId,id){
  this.#characterRow(accountId,id);
  return stashPages.owned(this.db,id);
 }
 sortStorage(accountId,id,page,encode){
  return this.tx(()=>{
   if(!stashPages.owned(this.db,id).includes(page))
    throw Object.assign(new Error('Invalid or locked stash page'),{code:'INVALID_STASH_PAGE'});
   const current=this.#inventoryLoadout(accountId,id,{dstInventoryId:page});
   const onPage=item=>item.payload.inventoryId===page;
   const rows=current.character.items.filter(onPage);
   const updates=planStashSort(rows,page);
   if(updates.length)this.#commitInventoryLocations(accountId,id,current,updates);
   const sorted=this.storageItems(accountId,id).filter(onPage);
   if(sorted.length!==rows.length)throw new Error('Stash sort changed the item count');
   return {body:encode(sorted),moved:updates.length,count:sorted.length};
  });
 }
 expandStorage(accountId,id,request,verify){
  return this.tx(()=>{
   const current=this.#merchantLoadout(accountId,id);
   const result=stashPages.purchase(this.db,current.character,request,
    updates=>this.#commitInventoryLocations(accountId,id,current,updates));
   verify?.();
   return result;
  });
 }
 sellCollector(accountId,id,request,encodeResponse){
  return this.tx(()=>{
   const current=this.#merchantLoadout(accountId,id);
   const plan=planCollectorSale(current.character,request,reserved=>allocatePersistentItemId(x=>
    reserved.has(x)||Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(x))));
   this.#commitInventoryLocations(accountId,id,current,plan.updates,plan.inserts);
   return {...encodeResponse(plan.response),operation:plan.operation};
  });
 }
 #merchantResult(materials){
  return{
   updateItems:materials.filter(row=>row.payload!==null).map(row=>row.payload),
   deleteUniqueIds:materials.filter(row=>row.payload===null).map(row=>BigInt.asIntN(64,BigInt(row.id)))
  };
 }
 enchantInventoryItem(accountId,id,request,encodeResponse,{native=false,affixRework=false}={}){
  const planner=affixRework?jeweler.planRework:native?jeweler.planNative:jeweler.plan;
  return this.tx(()=>{
   const current=this.#merchantLoadout(accountId,id);
   const plan=planner(current.character,request,inventoryRules.shape);
   const targetId=String(plan.target.itemUniqueId);
   if(targetId!==String(request.targetItemId))jeweler.refuse('FAIL_GENERAL');
   const merchantResult=this.#merchantResult(plan.materials);
   if(affixRework)merchantResult.updateItems.push(plan.target);
   const body=encodeResponse({enchantedItem:plan.target,merchantResult});
   this.#commitInventoryLocations(accountId,id,current,[{id:targetId,payload:plan.target},...plan.materials]);
   return{body,mode:plan.mode};
  });
 }
 buyAffixCrystal(accountId,id,request,encodeResponse){
  return this.tx(()=>{
   const current=this.#merchantLoadout(accountId,id);
   const {existing,payload,materials}=jeweler.planPurchase(current.character,request,inventoryRules.shape);
   const merchantResult=this.#merchantResult(materials),updates=[...materials];
   if(existing){
    updates.push({id:existing.id,payload});
    merchantResult.updateItems.push(payload);
   }else{
    const newId=allocatePersistentItemId(candidate=>Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(candidate)));
    payload.itemUniqueId=newId;
    try{inventoryRules.placement(current.character,{id:newId,payload},payload.inventoryId,payload.slotId);}
    catch(error){if(error.code!=='INVENTORY_MOVE_REJECTED')throw error;jeweler.refuse('FAIL_GENERAL');}
    merchantResult.insertItems=[payload];
   }
   const body=encodeResponse({givenItemId:jeweler.CRYSTAL,merchantResult});
   if(!existing)this.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(payload.itemUniqueId,id,storageKey(payload.inventoryId,payload.slotId),json(payload));
   this.#commitInventoryLocations(accountId,id,current,updates);
   return{body,mode:'buy_crystal'};
  });
 }
 #commitInventoryLocations(accountId,id,current,updates,inserts=[]){
  // Internal SQL location keys distinguish backpack, equipment and stash.
  // Vacate only affected keys inside this transaction before a two-item swap.
  for(let n=0;n<updates.length;n++)this.db.prepare('UPDATE items SET slot=? WHERE id=? AND character_id=?').run(-1000000-n,updates[n].id,id);
  for(const u of updates){if(u.payload===null)this.db.prepare('DELETE FROM items WHERE id=? AND character_id=?').run(u.id,id);else this.db.prepare('UPDATE items SET slot=?,payload=? WHERE id=? AND character_id=?').run(storageKey(u.payload.inventoryId,u.payload.slotId??0),json(u.payload),u.id,id);}
  for(const item of inserts)
   this.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(item.id,id,item.slot,json(item.payload));
  if(current.state){
   const state=current.state;
   state.items=this.getCharacter(accountId,id).items.map(i=>i.payload);
   const changed=this.db.prepare('UPDATE character_equipment_state SET state=?,revision=revision+1 WHERE character_id=? AND revision=?').run(json(state),id,current.equipmentRevision);
   if(changed.changes!==1)throw new Error('Concurrent inventory move');
  }
  this.db.prepare('UPDATE characters SET revision=revision+1 WHERE id=? AND account_id=?').run(id,accountId);
  return{character:this.getCharacter(accountId,id),changed:true};
 }
 deleteCharacter(accountId,id){
  return this.tx(()=>{
   const row=this.db.prepare('SELECT nickname FROM characters WHERE id=? AND account_id=? AND id NOT IN (SELECT character_id FROM deleted_characters)').get(id,accountId);
   if(!row)return false;
   if(this.db.prepare("SELECT 1 FROM matches WHERE character_id=? AND state='entered'").get(id))return false;
   this.db.prepare("UPDATE matches SET state='aborted' WHERE character_id=? AND state='prepared'").run(id);
   this.db.prepare('INSERT INTO deleted_characters VALUES(?,?,?)').run(id,row.nickname,this.clock());
   this.db.prepare('UPDATE characters SET nickname=? WHERE id=?').run('~deleted:'+id,id);
   return true;
  });
 }
 #characterRow(accountId,id){
  const row=this.db.prepare('SELECT * FROM characters WHERE id=? AND account_id=? AND id NOT IN (SELECT character_id FROM deleted_characters)').get(id,accountId);
  if(!row)throw new Error('Character not found');
  return row;
 }
 getCharacter(accountId,id){
  const row=this.#characterRow(accountId,id);
  return{...row,items:this.db.prepare("SELECT id,slot,payload FROM items WHERE character_id=? AND NOT "+stashFilter+" ORDER BY slot").all(id).map(i=>({...i,payload:JSON.parse(i.payload)}))};
 }
 storageItems(accountId,id){
  this.#characterRow(accountId,id);
  return this.db.prepare("SELECT id,slot,payload FROM items WHERE character_id=? AND "+stashFilter+" ORDER BY slot DESC").all(id).map(i=>({...i,payload:JSON.parse(i.payload)}));
 }
 listCharacters(accountId){return this.db.prepare('SELECT id FROM characters WHERE account_id=? AND id NOT IN (SELECT character_id FROM deleted_characters) ORDER BY created_at,id').all(accountId).map(c=>this.getCharacter(accountId,c.id));}
 prepareMatch(accountId,characterId,nativeBinding,roundMode){return this.tx(()=>{const character=this.getCharacter(accountId,characterId);if(nativeBinding&&character.items.some(i=>temporaryNativeItemId(i.id)))throw new Error('Persisted temporary item IDs require explicit identity migration');const id=crypto.randomUUID();const snapshot=nativeBinding?{...character,inventoryCaptureBinding:inventoryCapture.binding(nativeBinding)}:character;if(roundMode!==undefined){
   if(roundMode!=='rglike'||!nativeBinding)throw Error('Unexpected match mode');
   const {reserveStarter}=require('../../../../../rglike/entry/barbarian-entry.cjs');
   snapshot.roundMode=roundMode;
   snapshot.rglike=reserveStarter(this.db,character,snapshot.inventoryCaptureBinding.runId,snapshot.inventoryCaptureBinding.clientStartUtc);
  }
  this.db.prepare('INSERT INTO matches VALUES(?,?,?,?,?,?)').run(id,characterId,'prepared',character.revision,json(snapshot),this.clock());return{id,state:'prepared',entryRevision:character.revision};});}
 // Refresh only a bound, not-yet-entered lease. Items and character records
 // remain untouched; the entry baseline follows acknowledged lobby changes.
 refreshPreparedMatch(accountId,characterId,matchId,nativeBinding){return this.tx(()=>{
  const expected=inventoryCapture.binding(nativeBinding),character=this.getCharacter(accountId,characterId);
  const match=this.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId,characterId);
  if(!match||match.state!=='prepared'||JSON.stringify(JSON.parse(match.snapshot).inventoryCaptureBinding)!==JSON.stringify(expected))throw new Error('Prepared match binding cannot be refreshed');
  if(match.entry_revision!==character.revision){
   const stored=JSON.parse(match.snapshot);
   const snapshot={...character,inventoryCaptureBinding:expected};
   if(stored.roundMode==='rglike'){
    snapshot.roundMode=stored.roundMode;
    snapshot.rglike=stored.rglike;
   }
   this.db.prepare('UPDATE matches SET entry_revision=?,snapshot=? WHERE id=?').run(character.revision,json(snapshot),matchId);
  }
  return{id:matchId,state:'prepared',entryRevision:character.revision};
 });}
 enterMatch(accountId,matchId,entryCapture){return this.tx(()=>{const match=this.db.prepare('SELECT m.* FROM matches m JOIN characters c ON c.id=m.character_id WHERE m.id=? AND c.account_id=?').get(matchId,accountId);if(!match||match.state!=='prepared')throw new Error('Match is not prepared');const snapshot=JSON.parse(match.snapshot);if(snapshot.inventoryCaptureBinding){if(this.getCharacter(accountId,match.character_id).revision!==match.entry_revision)throw new Error('Stale character revision at entry');const entryItems=snapshot.roundMode==='rglike'?
   require('../../../../../rglike/entry/barbarian-entry.cjs').starterItemsFromSnapshot(snapshot.rglike):snapshot.items;
  const items=entryItems.map(({id,slot,payload})=>({id,slot,payload}));snapshot.inventoryEntryCapture=inventoryCapture.capture(entryCapture,{binding:snapshot.inventoryCaptureBinding,accountId,characterId:match.character_id,matchId,phase:'entry',items});}this.db.prepare("UPDATE matches SET state='entered',snapshot=? WHERE id=?").run(json(snapshot),matchId);return{id:matchId,state:'entered'};});}
 promoteTransientItemIds(accountId,characterId,expectedRevision){return this.tx(()=>{
  const character=this.getCharacter(accountId,characterId);
  if(character.revision!==expectedRevision)throw new Error('Stale identity migration revision');
  if(this.db.prepare("SELECT id FROM matches WHERE character_id=? AND state IN ('prepared','entered')").get(characterId))throw new Error('Active match prevents identity migration');
  const transient=character.items.filter(i=>temporaryNativeItemId(i.id));
  if(!transient.length)return{characterId,beforeRevision:expectedRevision,revision:expectedRevision,itemIdMappings:[]};
  const mappings=[];
  for(const item of transient){
   if(String(item.payload.itemUniqueId)!==item.id)throw new Error('Legacy item identity is inconsistent');
   const id=allocatePersistentItemId(x=>Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(x)));
   const payload={...item.payload,itemUniqueId:id};
   this.db.prepare('UPDATE items SET id=?,payload=? WHERE id=? AND character_id=?').run(id,json(payload),item.id,characterId);
   mappings.push({nativeItemId:item.id,persistentItemId:id});
  }
  const equipment=this.db.prepare('SELECT state,revision FROM character_equipment_state WHERE character_id=?').get(characterId);
  if(equipment){const state=JSON.parse(equipment.state);state.items=this.getCharacter(accountId,characterId).items.map(i=>i.payload);this.db.prepare('UPDATE character_equipment_state SET state=?,revision=revision+1 WHERE character_id=?').run(json(state),characterId);}
  this.db.prepare('UPDATE characters SET revision=revision+1 WHERE id=?').run(characterId);
  const receipt={characterId,beforeRevision:expectedRevision,revision:expectedRevision+1,itemIdMappings:mappings};
  this.db.prepare('INSERT INTO item_identity_migrations VALUES(?,?,?,?,?)').run(characterId,expectedRevision,receipt.revision,json(receipt),this.clock());
  return receipt;
 });}
 abortMatch(accountId,matchId,death){return this.tx(()=>{
  const match=this.db.prepare('SELECT m.* FROM matches m JOIN characters c ON c.id=m.character_id WHERE m.id=? AND c.account_id=?').get(matchId,accountId);
  if(!match||!['prepared','entered'].includes(match.state))throw new Error('Match cannot be aborted');
  if(death===undefined){this.db.prepare("UPDATE matches SET state='aborted' WHERE id=?").run(matchId);return;}
  const snapshot=JSON.parse(match.snapshot);
  if(match.state!=='entered'||!snapshot.inventoryEntryCapture||snapshot.inventoryDeath||
     this.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(matchId))throw new Error('Match cannot record player death');
  snapshot.inventoryDeath=death;
  this.db.prepare("UPDATE matches SET state='aborted',snapshot=? WHERE id=?").run(json(snapshot),matchId);
 });}
 abandonMatch(accountId,characterId,matchId,runBinding,evidence){return this.tx(()=>{
  this.#characterRow(accountId,characterId);
  const match=this.db.prepare('SELECT state,snapshot FROM matches WHERE id=? AND character_id=?').get(matchId,characterId);
  if(!match)throw new Error('Abandoned match has a different owner');
  const snapshot=JSON.parse(match.snapshot),entry=snapshot.inventoryEntryCapture;
  const expected=JSON.stringify(runBinding);
  if(entry?.phase!=='entry'||entry.accountId!==accountId||entry.characterId!==characterId||entry.matchId!==matchId||
     JSON.stringify(inventoryCapture.binding(entry.binding))!==expected||JSON.stringify(snapshot.inventoryCaptureBinding)!==expected||
     !(Date.parse(evidence.lobbyLoadStartedAt)>=Date.parse(entry.capturedAt))||
     snapshot.inventoryDeath||this.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(matchId))
   throw new Error('Abandonment requires an unsettled, verified entry for this run');
  if(match.state==='aborted'&&snapshot.inventoryAbandon&&
     JSON.stringify(snapshot.inventoryAbandon)===JSON.stringify(evidence))return false;
  if(match.state!=='entered'||snapshot.inventoryAbandon)throw new Error('Only an entered round can be abandoned');
  snapshot.inventoryAbandon=evidence;
  this.db.prepare("UPDATE matches SET state='aborted',snapshot=? WHERE id=?").run(json(snapshot),matchId);
  return true;
 });}
 expressList(accountId,id){
  this.getCharacter(accountId,id);
  require('./courier-room.cjs').scheduleCourierClock(this);
  const rows=this.db.prepare("SELECT e.ticket,e.payload FROM express_items e JOIN matches m ON m.id=e.match_id WHERE m.character_id=? AND m.state='extracted' AND e.claimed_id IS NULL ORDER BY e.ticket").all(id);
  return require('./merchant-courier-presentation.cjs').merchantCourierList(rows);
 }
 claimExpress(accountId,id,request){
  return this.tx(()=>{
   const current=this.#merchantLoadout(accountId,id);
   const ids=(request.expressUniqueIds||[]).map(String);
   if(!ids.length||ids.length>100||new Set(ids).size!==ids.length)
    jeweler.refuse('FAIL_EXPRESS_NOT_FOUND_ITEM');
   const ticket=this.db.prepare("SELECT e.* FROM express_items e JOIN matches m ON m.id=e.match_id WHERE e.ticket=? AND m.character_id=? AND m.state='extracted'");
   const rows=ids.map(key=>ticket.get(key,id));
   if(rows.some(row=>!row))jeweler.refuse('FAIL_EXPRESS_NOT_FOUND_ITEM');
   const givenItemId=JSON.parse(rows[0].payload).itemId;
   if(rows.every(row=>row.claimed_id))return{givenItemId};
   if(rows.some(row=>row.claimed_id))jeweler.refuse('FAIL_EXPRESS_NOT_FOUND_ITEM');

   const exists=this.db.prepare('SELECT 1 FROM items WHERE id=?');
   const plan=planExpressClaim(current.character,rows,request,
    candidate=>allocatePersistentItemId(key=>candidate.has(key)||Boolean(exists.get(key))));
   this.#commitInventoryLocations(accountId,id,current,plan.payment,plan.claims);
   const mark=this.db.prepare('UPDATE express_items SET claimed_id=? WHERE ticket=? AND claimed_id IS NULL');
   for(let i=0;i<rows.length;i++){
    if(mark.run(plan.claims[i].id,rows[i].ticket).changes!==1)throw new Error('Concurrent courier claim');
   }
   return{givenItemId};
  });
 }
 verifyCourierSettlement(match, character, final) {
  const snapshot = JSON.parse(match.snapshot);
  const settlement = this.db.prepare('SELECT fingerprint,receipt FROM settlements WHERE match_id=?').get(match.id);
  if (!settlement || match.state !== 'extracted' || !snapshot.inventoryCaptureBinding ||
      final?.matchId !== match.id || final?.characterId !== character.id || final?.accountId !== character.account_id ||
      !Array.isArray(final.items)) throw new Error('Bound completed extraction required for courier recovery');
  inventoryCapture.capture(final.capture,{binding:snapshot.inventoryCaptureBinding, accountId:character.account_id,
    characterId:character.id,matchId:match.id,phase:'final',entry:snapshot.inventoryEntryCapture,items:final.items});
  const receipt = JSON.parse(settlement.receipt);
  if (settlementFingerprint(final.items,true) !== settlement.fingerprint ||
      receipt.matchId !== match.id || receipt.characterId !== character.id || receipt.itemCount !== final.items.length)
    throw new Error('Final inventory conflicts with the committed extraction');
  return settlement.fingerprint;
 }
 extract(accountId,matchId,newItems,finalCapture){
  if(!Array.isArray(newItems)||newItems.length>1024)throw new Error('Invalid extraction items');
  const ids=new Set(),slots=new Set();
  for(const item of newItems){
   text(item.id,'item ID');
   if(!Number.isSafeInteger(item.slot)||ids.has(item.id)||slots.has(item.slot)||!item.payload||typeof item.payload!=='object')throw new Error('Invalid or duplicate item');
   ids.add(item.id);slots.add(item.slot);
  }
  return this.tx(()=>{
   const match=this.db.prepare('SELECT m.* FROM matches m JOIN characters c ON c.id=m.character_id WHERE m.id=? AND c.account_id=?').get(matchId,accountId);
   if(!match)throw new Error('Match not found');
   const snapshot=JSON.parse(match.snapshot);
   if(snapshot.roundMode==='rglike')throw new Error('Roguelike uses its own settlement');
   const fingerprint=settlementFingerprint(newItems,snapshot.inventoryCaptureBinding);
   if(snapshot.inventoryCaptureBinding)inventoryCapture.capture(finalCapture,{binding:snapshot.inventoryCaptureBinding,accountId,characterId:match.character_id,matchId,phase:'final',entry:snapshot.inventoryEntryCapture,items:newItems});
   require('./courier-room.cjs').checkCourierExtraction(this,matchId,newItems);
   const settled=this.db.prepare('SELECT * FROM settlements WHERE match_id=?').get(matchId);
   if(settled){if(settled.fingerprint!==fingerprint)throw new Error('Conflicting settlement replay');return JSON.parse(settled.receipt);}
   if(match.state!=='entered')throw new Error('Match has not entered the world');
   const courierVisits=require('./courier-visit.cjs').stageVisitShipments(this.db,matchId,ids,finalCapture);
   const deposited=this.db.prepare('SELECT native_id FROM express_items WHERE match_id=?').all(matchId);
   if(deposited.some(row=>ids.has(row.native_id)))throw new Error('Deposited express item is still in final inventory');
   const character=this.getCharacter(accountId,match.character_id);
   if(character.revision!==match.entry_revision)throw new Error('Stale character revision');
   if(snapshot.inventoryCaptureBinding)require('./courier-journal.cjs').checkWorldIds(
    this,character,[...ids],'World item belongs to a different inventory');
   const equipment=this.db.prepare('SELECT state,revision FROM character_equipment_state WHERE character_id=?').get(character.id);
   if(equipment){
    // Reuse exactly the current native bag/equipment mapping and placement
    // rules. Unknown loot families remain refused until native data exists.
    const final={...character,items:newItems};
    const passiveContext=passiveEquipment.worldEquipment(character,loadoutView(JSON.parse(equipment.state)).state);
    for(const item of newItems){
     const payload=item.payload,shape=inventoryRules.shape(payload.itemId);
     const key=storageKey(payload.inventoryId,payload.slotId);
     if(stashPages.isStash(payload.inventoryId))throw new Error('Stash is not a world settlement inventory');
     if(!/^[1-9][0-9]*$/.test(item.id)||String(payload.itemUniqueId)!==item.id||!Number.isSafeInteger(payload.itemCount)||payload.itemCount<1||payload.itemCount>shape.maxCount||item.slot!==key)throw new Error('Invalid native settlement item');
     inventoryRules.placement(final,item,payload.inventoryId,payload.slotId,passiveContext);
    }
   }else if(newItems.some(item=>item.slot<0||stashPages.isStash(item.payload.inventoryId)))throw new Error('Invalid legacy settlement slot');
   // Preserve the full native capture/fingerprint, but do not send transient
   // world IDs back as persistent lobby IDs. Allocation is in this transaction
   // and occurs only after the duplicate-settlement check above.
   const itemIdMappings=[],reservedIds=new Set(newItems.map(i=>i.id));
   const persistedItems=newItems.map(item=>{
    if(!snapshot.inventoryCaptureBinding||!temporaryNativeItemId(item.id))return item;
    const persistentItemId=allocatePersistentItemId(x=>reservedIds.has(x)||Boolean(this.db.prepare('SELECT 1 FROM items WHERE id=?').get(x)));
    reservedIds.add(persistentItemId);itemIdMappings.push({nativeItemId:item.id,persistentItemId});
    this.db.prepare('INSERT INTO match_item_identities VALUES(?,?,?)').run(matchId,item.id,persistentItemId);
    return{...item,id:persistentItemId,payload:{...item.payload,itemUniqueId:persistentItemId}};
   });
   this.db.prepare("DELETE FROM items WHERE character_id=? AND NOT "+stashFilter).run(character.id);
   for(const item of persistedItems)this.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(item.id,character.id,item.slot,json(item.payload));
   // Keep initialized snapshots in the same transaction. No legacy backfill.
   if(equipment){
    const state=JSON.parse(equipment.state);state.items=this.getCharacter(accountId,character.id).items.map(item=>item.payload);
    const changed=this.db.prepare('UPDATE character_equipment_state SET state=?,revision=revision+1 WHERE character_id=? AND revision=?').run(json(state),character.id,equipment.revision);
    if(changed.changes!==1)throw new Error('Concurrent extraction equipment update');
   }
   const revision=character.revision+1;
   this.db.prepare('UPDATE characters SET revision=? WHERE id=?').run(revision,character.id);
   this.db.prepare("UPDATE matches SET state='extracted' WHERE id=?").run(matchId);
   const receipt={matchId,characterId:character.id,revision,itemCount:newItems.length,...(courierVisits?{courierVisits}:{}),...(itemIdMappings.length?{itemIdMappings}:{})};
   this.db.prepare('INSERT INTO settlements VALUES(?,?,?)').run(matchId,fingerprint,json(receipt));
   return receipt;
  });
 }

}
module.exports={Store};




