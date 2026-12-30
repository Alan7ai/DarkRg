'use strict';
const {pageReply}=require('./lobby-pages.cjs');
const stashPages=require('./stash-pages.cjs');
const {handleCollectorSale}=require('./collector-sale.cjs');
const {wireGoldItem}=require('./gold-container.cjs');
const crypto=require('node:crypto');
const fs=require('node:fs');
const {CustomRoom}=require('./custom-room.cjs');
// SS2C_SERVICE_POLICY_NOT uses wire84 -> native EServicePolicyType66.
// Native handler6D94F80 jump table6D95698; wire66 maps to native51.
const {dungeonDirectory,isRoguelikeSelection}=require('./dungeon-directory.cjs');
const {Codec}=require('../protocol/codec.cjs');
const {NativeHandoff}=require('./native-handoff.cjs');
const {udpEndpointOwned}=require('./world-endpoint.cjs');
const {supportedClasses,initializationPlan}=require('./character-defaults.cjs');
const {stockOffer}=require('../store/jeweler-affixes.cjs');
const nativeGoldsmithBytes=fs.readFileSync(require.resolve('../../config/native-goldsmith-directory.v1.json'));
const nativeGoldsmith=JSON.parse(nativeGoldsmithBytes);
const nativeGoldsmithDirectorySHA256=crypto.createHash('sha256').update(nativeGoldsmithBytes).digest('hex');
function protocolItem(item){
 if(!item||typeof item!=='object'||!item.payload||typeof item.payload!=='object'||Array.isArray(item.payload))throw new Error('Stored item payload must be an SItem');
 const value={...item.payload};
 if(!Object.hasOwn(value,'itemUniqueId'))value.itemUniqueId=item.id;
 if(!Object.hasOwn(value,'slotId'))value.slotId=item.slot;
 if(!Object.hasOwn(value,'itemCount'))value.itemCount=1;
 if(typeof value.itemId!=='string'||!value.itemId)throw new Error('Stored item is missing itemId');
 if(!Number.isSafeInteger(value.inventoryId))throw new Error('Stored item is missing inventoryId');
 if(!(typeof value.itemUniqueId==='bigint'||(typeof value.itemUniqueId==='number'&&Number.isSafeInteger(value.itemUniqueId))||/^[0-9]+$/.test(String(value.itemUniqueId))))throw new Error('Stored item is missing numeric identity');
 return value;
}
class Application{
 constructor(schema,store,{classAssets,merchantAssets=[],openDungeonProbe=false,accountStatus=2,slots=99,level=1,loginAddress='',loginResult='SUCCESS',eulaStatus='DISAGREE',worldService=null,worldEndpointBound=udpEndpointOwned,nativeHandoff,nativeHandoffFactory,customRoomUi=false,jewelerPreview=false,affixRework=false}={}){if(!['','127.0.0.1:18081'].includes(loginAddress))throw new Error('Unverified login address');if(!['SUCCESS','SUCCESS_FIRST'].includes(loginResult))throw new Error('Unverified login result mode');if(!['NONE','DISAGREE'].includes(eulaStatus))throw new Error('Unsupported local agreement status');if(typeof openDungeonProbe!=='boolean')throw new Error('Invalid dungeon probe option');if(typeof worldEndpointBound!=='function')throw new Error('World endpoint check is required');this.openDungeonProbe=openDungeonProbe;if(![1,2].includes(accountStatus))throw new Error('Unsupported local account status');this.accountStatus=accountStatus;this.dungeons=dungeonDirectory({includeArena:!customRoomUi&&!openDungeonProbe});this.eulaStatus=eulaStatus;this.eulaStatuses=schema.enums['DC.Packet.SS2C_ACCOUNT_LOGIN_RES.EulaAgreementStatus'].values;this.loginResult=loginResult;this.loginAddress=loginAddress;this.schema=schema;this.codec=new Codec(schema);this.store=store;this.nativeHandoff=new NativeHandoff(nativeHandoff,store.clock);if(nativeHandoffFactory!==undefined&&typeof nativeHandoffFactory!=='function')throw new Error('Invalid controlled handoff factory');this.nativeHandoffFactory=nativeHandoffFactory;this.worldService=worldService;this.worldEndpointBound=worldEndpointBound;this.classAssets=new Set((classAssets||[]).filter(id=>supportedClasses().includes(id)));this.merchantAssets=[...new Set(merchantAssets)];this.jewelerPreview=jewelerPreview===true&&this.merchantAssets.includes('Id_Merchant_Goldsmith');this.affixRework=affixRework===true&&!this.jewelerPreview&&this.merchantAssets.includes('Id_Merchant_Goldsmith');this.slots=slots;this.level=level;this.commands=schema.enums['DC.Packet.PacketCommand'].values;this.names=new Map(Object.entries(this.commands).map(([k,v])=>[v,k]));this.generic=schema.enums['DC.Packet.PacketResult'].values;this.loginResults=schema.enums['DC.Packet.SS2C_ACCOUNT_LOGIN_RES.RESULT'].values;this.contexts=new Map();this.customRoomUi=customRoomUi?new CustomRoom(store,this.generic):null;let account=store.db.prepare('SELECT id FROM accounts WHERE username=?').get('DND-Local-Profile');if(!account)account=store.account('DND-Local-Profile',crypto.randomBytes(32).toString('hex'));this.localAccount=account.id;}
 open(){if(this.nativeHandoffFactory&&!this.nativeHandoff.enabled){const next=new NativeHandoff(this.nativeHandoffFactory(),this.store.clock);if(!next.enabled)throw new Error('Controlled handoff factory did not enable binding');this.nativeHandoff=next;}const id=crypto.randomBytes(24).toString('hex');this.contexts.set(id,{state:'connected',accountId:null,token:null,selectedCharacter:null});return id;}
 close(id){this.contexts.delete(id);}
 storageInfo(context){
  const results=this.schema.enums['DC.Packet.SS2C_STORAGE_INFO_RES.RESULT_STORAGE_INFO'].values;
  return context.selectedCharacter?{result:results.OK_SEND_DATA,storageItems:this.store.storageItems(context.accountId,context.selectedCharacter).map(item=>wireGoldItem(protocolItem(item)))}:{result:results.FAIL};
 }
 lobbyCharacterInfo(accountId,character){
  const storage=this.store.storageItems(accountId,character.id).map(item=>wireGoldItem(protocolItem(item)));
  return{result:this.generic.SUCCESS,characterDataBase:{
   accountId,accountNickname:this.store.accountName(accountId)||character.nickname,
   nickName:{originalNickName:character.nickname,streamingModeNickName:character.nickname},
   characterClass:character.class_id,characterId:character.id,gender:character.gender,
   level:this.store.characterLoadout(accountId,character.id).state?.level??this.level,
   CharacterItemList:character.items.map(protocolItem),...stashPages.characterStorage(this.store.stashPageIds(accountId,character.id),storage)
  }};
 }
 recoverInteractionFailure(channel,commandId,error){
  const context=this.contexts.get(channel),name=this.names.get(commandId);
  if(context?.state==='authenticated'&&name==='C2S_AUTO_MATCH_REG_REQ'&&error.worldAdmissionRejected===true&&error.status===409){
   const message='DC.Packet.SS2C_AUTO_MATCH_REG_RES',results=this.schema.enums[message+'.RESULT'].values;
   return{commandId:this.commands.S2C_AUTO_MATCH_REG_RES,message,body:this.codec.encode(message,{result:results.FAIL}),notifications:[],postNotifications:[],operation:{type:'world_admission',accepted:false,reason:error.message,recovery:'native_failure_result'}};
  }
  if(!context||context.state!=='authenticated'||!context.selectedCharacter||![400,409,501].includes(error.status)||!name?.startsWith('C2S_INVENTORY_'))return null;
  // Bounded recovery for the inventory family. Never infer a success result,
  // fabricate a new item ID or apply a client-supplied inventory snapshot.
  const character=this.store.getCharacter(context.accountId,context.selectedCharacter),message='DC.Packet.SS2C_'+name.slice(4).replace(/_REQ$/,'_RES');
  const descriptor=this.schema.messages[message];if(!descriptor)return null;
  const resultField=descriptor.fields.find(f=>f.name==='result'&&f.type===13),empty=descriptor.fields.length===0;
  const body=resultField?{result:this.generic.FAIL_GENERAL}:{};
  const refresh='DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
  const notification={commandId:this.commands.S2C_LOBBY_CHARACTER_INFO_RES,message:refresh,body:this.codec.encode(refresh,this.lobbyCharacterInfo(context.accountId,character))};
  if(!resultField&&!empty){
   // Split responses that require a newly created ID cannot be forged. Keep
   // transport alive and resync; pending native action completion is unknown.
   return{commandId:notification.commandId,message:notification.message,body:notification.body,notifications:[],postNotifications:[],operation:{type:'inventory_move',action:name,accepted:false,changed:false,reason:error.message,recovery:'authority_only_response_contract_incomplete'}};
  }
  return{commandId:this.commands[message.replace(/^DC.Packet.S/,'')],message,body:this.codec.encode(message,body),notifications:[],postNotifications:[notification],operation:{type:'inventory_move',action:name,accepted:false,changed:false,reason:error.message,recovery:resultField?'native_failure_result':'empty_ack_and_authority_resync'}};
 }
 dispatch(channel,commandId,bytes){const context=this.contexts.get(channel);if(!context)throw Object.assign(new Error('Unknown local channel'),{status:401});const name=this.names.get(commandId);if(!name||(!name.startsWith('C2S_')&&name!=='D2S_SESSION_HELLO_REQ'))throw Object.assign(new Error('Unsupported client command'),{status:501});const requestName='DC.Packet.S'+name;let responseName,body,operation=null,encodedResponseBody=null;const postNotifications=[];
 // This build reserves the repair command IDs but ships no messages for
 // either direction. Keep the lobby, without acknowledging a repair or
 // guessing a payload. No other malformed or unknown request is accepted.
 if(name==='C2S_MERCHANT_SERVICE_REPAIR_REQ'&&!this.schema.messages[requestName]&&
    context.state==='authenticated'&&this.store.session(context.token)===context.accountId){
  return {sendOnly:true,commandId:null,body:Buffer.alloc(0),notifications:[],postNotifications:[],
   operation:{type:'unavailable_merchant_repair',accepted:false}};
 }
 const decoded=this.codec.decode(requestName,bytes);
 if(name==='D2S_SESSION_HELLO_REQ'){
  if(!Number.isSafeInteger(decoded.processId)||decoded.processId<=0)throw Object.assign(new Error('Invalid world process ID'),{status:400});
  if(decoded.port!==18081)throw Object.assign(new Error('Unsupported local world port'),{status:400});
  try{process.kill(decoded.processId,0);}catch(error){if(!error||error.code!=='EPERM')throw Object.assign(new Error('Local world process is not alive'),{status:409});}
  let endpointBound;
  try{endpointBound=Boolean(this.worldEndpointBound({processId:decoded.processId,port:decoded.port,host:'localhost'}));}
  catch{throw Object.assign(new Error('Local world UDP endpoint probe failed'),{status:503});}
  if(!endpointBound)throw Object.assign(new Error('Local world UDP endpoint is not owned by the registering process'),{status:409});
  const hostSession=this.store.createWorldHostSession(decoded.processId,decoded.port);
  responseName='DC.Packet.SS2D_SESSION_HELLO_RES';
  return{commandId:this.commands.S2D_SESSION_HELLO_RES,message:responseName,body:this.codec.encode(responseName,{result:this.generic.SUCCESS,sessionId:hostSession.id}),notifications:[],postNotifications:[],worldHostSession:hostSession};
 }
 if(!name.startsWith('C2S_'))throw Object.assign(new Error('Unsupported server command'),{status:501});
 const request=decoded;
 const answer=(suffix,value)=>{responseName='DC.Packet.SS2C_'+suffix;body=value;};
 if(name==='C2S_ALIVE_REQ'){answer('ALIVE_RES',{});}else if(name==='C2S_ALIVE_REVERSE_REQ'){answer('ALIVE_REVERSE_RES',{});}else if(name==='C2S_ACCOUNT_LOGIN_REQ'){
  if(request.buildVersion&&request.buildVersion!==this.schema.clientVersion){answer('ACCOUNT_LOGIN_RES',{Result:this.loginResults.FAIL_BUILD_VERSION_ID});}
  else{const token=crypto.randomBytes(32).toString('hex'),hash=crypto.createHash('sha256').update(token).digest('hex');this.store.db.prepare('INSERT INTO sessions VALUES(?,?,?)').run(hash,this.localAccount,this.store.clock()+86400000);context.accountId=this.localAccount;context.token=token;context.state='authenticated';context.selectedCharacter=null;if(isRoguelikeSelection(context.dungeonSelection))delete context.dungeonSelection;context.eulaHash=request.eulaHash||null;const agreement=context.eulaHash?this.store.agreement(this.localAccount,context.eulaHash):null;const eulaAgreementStatus=agreement?(agreement.is_agreed?this.eulaStatuses.AGREEMENT:this.eulaStatuses.DISAGREE):(this.eulaStatus==='DISAGREE'?this.eulaStatuses.DISAGREE:null);answer('ACCOUNT_LOGIN_RES',{Result:this.loginResults[this.loginResult],...(eulaAgreementStatus!==null?{eulaAgreementStatus}:{}),AccountInfo:{AccountID:this.localAccount},accountId:this.localAccount,sessionId:token,isReconnect:false,...(this.loginAddress?{address:this.loginAddress}:{})});}
 }else{
  if(context.state!=='authenticated'||this.store.session(context.token)!==context.accountId)throw Object.assign(new Error('Local login required'),{status:401});
  if(name.startsWith('C2S_CUSTOM_MATCH_')){
   const result=this.customRoomUi?this.customRoomUi.handle(name,request,context,this.accountStatus):{suffix:name.slice(4).replace(/_REQ$/,'_RES'),body:{result:this.generic.FAIL_CUSTOM_MATCH_DISABLED},notify:[],operation:{type:'custom_room',accepted:false,reason:'disabled'}};
   const message='DC.Packet.SS2C_'+result.suffix;
   return{commandId:this.commands['S2C_'+result.suffix],message,body:this.codec.encode(message,result.body),notifications:[],postNotifications:result.notify.map(n=>({commandId:this.commands['S2C_'+n.suffix],message:'DC.Packet.SS2C_'+n.suffix,body:this.codec.encode('DC.Packet.SS2C_'+n.suffix,n.body)})),operation:result.operation};
  }
  switch(name){
   case 'C2S_TUTORIAL_PROGRESS_REQ':{
    this.store.recordTutorialProgress(context.accountId,context.selectedCharacter,request);
    return{sendOnly:true,commandId:null,message:null,body:Buffer.alloc(0),notifications:[],postNotifications:[]};
   }
   case 'C2S_FRIEND_CHECK_ACCOUNTNICKNAME_REQ':
   case 'C2S_FRIEND_CREATE_ACCOUNTNICKNAME_REQ':{
    const create=name==='C2S_FRIEND_CREATE_ACCOUNTNICKNAME_REQ',nickname=(request.accountNickname||'').trim();let result=this.generic.SUCCESS,saved;
    if(!nickname)result=this.generic.FAIL_FRIEND_PARAM_EMPTY_ACCOUNTNICKNAME;
    else if(nickname.length>64||/[\u0000-\u001f\u007f]/.test(nickname))result=this.generic.FAIL_CHARACTER_BAD_NICKNAME;
    else{const status=create?this.store.createAccountName(context.accountId,nickname):this.store.inspectAccountName(context.accountId,nickname);if(status.state==='already_created')result=this.generic.FAIL_FRIEND_ALREADY_CREATED_ACCOUNTNICKNAME;else if(status.state==='duplicate')result=this.generic.FAIL_FRIEND_ALREADY_EXISTED_ACCOUNTNICKNAME;else saved=status.nickname;}
    answer(create?'FRIEND_CREATE_ACCOUNTNICKNAME_RES':'FRIEND_CHECK_ACCOUNTNICKNAME_RES',{result,...(create&&result===this.generic.SUCCESS?{accountNickname:saved}:{})});break;
   }
   case 'C2S_ACCOUNT_AGREE_ANSWER_REQ':{
    const decision=request.isAgree??0;if(![0,1].includes(decision))throw Object.assign(new Error('Invalid agreement decision'),{status:400});
    if(typeof request.eulaHash!=='string'||!request.eulaHash||!context.eulaHash||request.eulaHash!==context.eulaHash)throw Object.assign(new Error('Agreement hash does not match login'),{status:400});
    this.store.recordAgreement(context.accountId,request.eulaHash,decision===1);answer('ACCOUNT_AGREE_ANSWER_RES',{result:this.generic.SUCCESS});break;
   }
   case 'C2S_AUTO_MATCH_REG_REQ':{
    if(this.customRoomUi){answer('AUTO_MATCH_REG_RES',{result:this.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values.FAIL_SERVER_DISABLE});break;}
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409,worldAdmissionRejected:true});
    try{this.store.getCharacter(context.accountId,context.selectedCharacter);}catch{throw Object.assign(new Error('Current character is unavailable for this account'),{status:409,worldAdmissionRejected:true});}
    const results=this.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values,selection=context.dungeonSelection;
    let result=results.FAIL_SERVER_DISABLE;
    // All lobby regions share the same local world. A cached match region
    // may differ from the last UI choice and must not change the destination.
    if(request.mode!==1||![0,1].includes(request.isRandomMatchmaking??0)||(request.gearPoolIndex??0)!==0)result=results.FAIL;
    else if(!selection||selection.gameTypeIndex!==request.gameType||selection.dungeonIdTag!==request.dungeonIdTag)result=results.FAIL_CONTENT_NOT_ALLOWED_FOR_MATCHING;
    // Arena in this branch starts through the run-bound local controller.
    if(isRoguelikeSelection(selection)){
     answer('AUTO_MATCH_REG_RES',{result:results.FAIL_SERVER_DISABLE});break;
    }
    if(result===results.FAIL_SERVER_DISABLE&&selection){
     const world=this.worldService?.assignmentFor({contentId:selection.dungeonIdTag});
     if(world){
      const playerSession=this.nativeHandoff.enabled?this.nativeHandoff.assign({store:this.store,codec:this.codec,context,world,contentId:selection.dungeonIdTag,protocolItem,lobbyLevel:this.level}):this.store.createWorldSession(context.accountId,context.selectedCharacter,selection.dungeonIdTag),character=playerSession.character||this.store.getCharacter(context.accountId,context.selectedCharacter),message='DC.Packet.SS2C_ENTER_GAME_SERVER_NOT';
      result=results.SUCCESS;
      context.worldSessionId=playerSession.id;
      postNotifications.push({commandId:this.commands.S2C_ENTER_GAME_SERVER_NOT,message,headerUnknown:0x0100,body:this.codec.encode(message,{port:world.endpoint.port,ip:world.endpoint.host,sessionId:playerSession.id,accountId:context.accountId,nickName:{originalNickName:character.nickname,streamingModeNickName:character.nickname},serviceUrl:world.serviceUrl,perfReportStartDelaySec:30,perfReportEnabled:1})});
     }
    }
    answer('AUTO_MATCH_REG_RES',{result,...(result===results.SUCCESS?{contentId:selection.dungeonIdTag}:{})});break;
   }
   case 'C2S_LOBBY_GAME_TYPE_SELECT_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    this.store.getCharacter(context.accountId,context.selectedCharacter);
    const selected=this.dungeons.find(d=>d.gameType===request.gameTypeIndex&&d.dungeonIdTag===request.dungeonIdTag);
    if(!selected)throw Object.assign(new Error('Unadvertised local dungeon selection'),{status:400});
    if(selected.dungeonIdTag==='Id.Arena'&&(request.gearPoolIndex??0)!==0){
     answer('LOBBY_GAME_TYPE_SELECT_RES',{result:this.generic.FAIL_GENERAL});break;
    }
    if(selected.dungeonPoolInfos.some(p=>p.isLegendaryStatusOnly)&&this.accountStatus!==2)throw Object.assign(new Error('Local Legendary status required'),{status:403});
    context.dungeonSelection={gameTypeIndex:selected.gameType,dungeonIdTag:selected.dungeonIdTag,gearPoolIndex:0};
    answer('LOBBY_GAME_TYPE_SELECT_RES',{result:this.generic.SUCCESS,...context.dungeonSelection});break;
   }
   case 'C2S_LOBBY_REGION_SELECT_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    this.store.getCharacter(context.accountId,context.selectedCharacter);
    // The ordinary Start button reached the local route only after region 8
    // (East Asia) in 003119. Confirm that route in 48 before Start. The
    // transport still audits the original 47, and custom rooms keep their UI.
    context.region=this.customRoomUi?(request.region??0):8;
    answer('LOBBY_REGION_SELECT_RES',{result:this.generic.SUCCESS,region:context.region});break;
   }
   case 'C2S_LOBBY_RANDOM_MATCHMAKING_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local lobby entry required'),{status:409});
    const preference=request.isRandomMatchmaking??0;if(![0,1].includes(preference))throw Object.assign(new Error('Invalid local matchmaking preference'),{status:400});
    context.randomMatchmaking=preference;answer('LOBBY_RANDOM_MATCHMAKING_RES',{result:this.generic.SUCCESS});break;
   }
   case 'C2S_OPEN_LOBBY_MAP_REQ':{if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});answer('OPEN_LOBBY_MAP_RES',{});break;}
   case 'C2S_PARTY_FINDER_LIST_REQ':{
    const page=request.currentPage||1,capacity=request.perPage||9;
    if(page<1||page>100000||capacity<1||capacity>100){
     answer('PARTY_FINDER_LIST_RES',{result:this.generic.FAIL_GENERAL,currentPage:1,maxPage:1,partyInfos:[]});break;
    }
    answer('PARTY_FINDER_LIST_RES',{result:this.generic.SUCCESS,currentPage:page,maxPage:1,partyInfos:[]});break;
   }
   case 'C2S_CLASS_LEVEL_INFO_REQ':{if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});this.store.getCharacter(context.accountId,context.selectedCharacter);const state=this.store.characterLoadout(context.accountId,context.selectedCharacter).state;answer('CLASS_LEVEL_INFO_RES',{level:state?.level??this.level,exp:0});break;}
   case 'C2S_INVENTORY_INFO_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const character=this.store.getCharacter(context.accountId,context.selectedCharacter);
    answer('INVENTORY_INFO_RES',{result:this.generic.SUCCESS,inventoryItems:character.items.map(protocolItem)});break;
   }
   case 'C2S_STORAGE_INFO_REQ':answer('STORAGE_INFO_RES',this.storageInfo(context));break;
   case 'C2S_INVENTORY_SORT_REQ':{
    const sorted=stashPages.sort(this,context,request,item=>wireGoldItem(protocolItem(item)));
    answer('INVENTORY_SORT_RES',{});
    encodedResponseBody=sorted.body;
    operation=sorted.operation;
    postNotifications.push(...sorted.postNotifications);
    break;
   }
   case 'C2S_INVENTORY_EXPAND_STORAGE_REQ':
    operation=stashPages.expand(this,context,request,answer,postNotifications);break;
   case 'C2S_INVENTORY_MOVE_REQ':
   case 'C2S_INVENTORY_SWAP_REQ':
   case 'C2S_INVENTORY_MERGE_REQ':
   case 'C2S_INVENTORY_SPLIT_MOVE_REQ':
   case 'C2S_INVENTORY_SPLIT_MERGE_REQ':
   case 'C2S_INVENTORY_POSITION_SWAP_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    let moved,reason=null;
    const method=name==='C2S_INVENTORY_SPLIT_MOVE_REQ'?'splitInventoryItem':name.includes('SWAP_REQ')?'swapInventoryItems':name.includes('MERGE_REQ')?'mergeInventoryItems':'moveInventoryItem';
    if(name==='C2S_INVENTORY_SPLIT_MERGE_REQ'&&request.count===undefined)request.count=0;
    try{moved=this.store[method](context.accountId,context.selectedCharacter,request,name==='C2S_INVENTORY_POSITION_SWAP_REQ');}catch(error){
     if(error.code!=='INVENTORY_MOVE_REJECTED')throw error;
     reason=error.message;moved={character:this.store.getCharacter(context.accountId,context.selectedCharacter),changed:false};
    }
    const character=moved.character;
    operation={type:'inventory_move',action:method,accepted:reason===null,changed:moved.changed,reason,srcInventoryId:request.srcInfo?.inventoryId??null,srcSlotId:request.srcInfo?.slotId??0,dstInventoryId:request.dstInfo?.inventoryId??request.dstInventoryId??0,dstSlotId:request.dstInfo?.slotId??request.dstSlotId??0};
    if(moved.goldTransfer)operation.goldTransfer=moved.goldTransfer;
    // An empty508 acknowledges processing, not a successful state change. A
    // rejected user action is resynchronized from authority, never a TCP error.
    const response=name.slice(4).replace(/_REQ$/,'_RES');
    if(name==='C2S_INVENTORY_SPLIT_MOVE_REQ'&&reason){
     // No fake newly allocated ID on refusal; recover through the explicit
     // inventory rejection contract in the transport boundary.
     throw Object.assign(new Error(reason),{status:409});
    }
    answer(response,name==='C2S_INVENTORY_SPLIT_MOVE_REQ'?{newUniqueId:moved.newUniqueId,newInventoryId:moved.newInventoryId,newSlotId:moved.newSlotId}:{});
    // The move response has no item fields. Refresh through the already-used
    // native full character consumer, after the move ACK, from committed data.
    const message='DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
    postNotifications.push({commandId:this.commands.S2C_LOBBY_CHARACTER_INFO_RES,message,body:this.codec.encode(message,this.lobbyCharacterInfo(context.accountId,character))});
    break;
   }
   case 'C2S_CLASS_ITEM_MOVE_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    // Native same-slot replacement uses old(move2)/new(move1); a real
    // right-click unequip sends old(move2) and an explicitly empty newMove.
    const old=request.oldMove||{},next=request.newMove||{};
    const empty=m=>!(m.index||m.type||m.move||m.moveId);
    const oldEmpty=empty(old),nextEmpty=empty(next),target=nextEmpty?old:next;
    let result=this.generic.SUCCESS,reason=null;
    try{
     if((oldEmpty&&nextEmpty)||(!oldEmpty&&(old.move!==2||![1,2].includes(old.type)||!old.moveId))||(!nextEmpty&&(next.move!==1||![1,2].includes(next.type)||!next.moveId))||(!oldEmpty&&!nextEmpty&&(old.index!==next.index||old.type!==next.type)))throw Object.assign(new Error('Unsupported class move shape'),{code:'CLASS_MOVE_INVALID'});
     this.store.changeClassEquip(context.accountId,context.selectedCharacter,{index:target.index,type:target.type,equipId:nextEmpty?'':next.moveId,expectedEquipId:oldEmpty?'':old.moveId});
    }catch(error){
     const failures={CLASS_MOVE_INVALID:'FAIL_CLASS_SWAP',LOADOUT_UNAVAILABLE:'FAIL_CLASS_NOT_FOUND_OLD_ITEM',SLOT_LOCKED:'FAIL_CLASS_NEW_ITEM_CONDITION',CLASS_CHOICE_UNAVAILABLE:'FAIL_CLASS_NOT_FOUND_NEW_ITEM',CLASS_CHOICE_DUPLICATE:'FAIL_CLASS_NEW_ITEM_CONDITION',STALE_LOADOUT:'FAIL_CLASS_NOT_FOUND_OLD_ITEM'};
     if(!failures[error.code])throw error;
     result=this.generic[failures[error.code]];if(!Number.isInteger(result))throw new Error('Native class rejection result unavailable');reason=error.message;
    }
    answer('CLASS_ITEM_MOVE_RES',{result,oldMove:old,newMove:next});
    operation={type:'class_item_move',accepted:reason===null,reason,index:target.index??0,abilityType:target.type??0,action:nextEmpty?'unequip':oldEmpty?'equip':'replace'};
    const state=this.store.characterLoadout(context.accountId,context.selectedCharacter).state,message='DC.Packet.SS2C_CLASS_EQUIP_INFO_RES';
    postNotifications.push({commandId:this.commands.S2C_CLASS_EQUIP_INFO_RES,message,body:this.codec.encode(message,{equips:state?.equips||[]})});break;
   }
   case 'C2S_CLASS_EQUIP_INFO_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    this.store.getCharacter(context.accountId,context.selectedCharacter);const state=this.store.characterLoadout(context.accountId,context.selectedCharacter).state;answer('CLASS_EQUIP_INFO_RES',{equips:state?.equips||[]});break;
   }
   case 'C2S_TRAINING_INFO_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const selected=this.store.getCharacter(context.accountId,context.selectedCharacter);
    // No local training/redemption has been implemented or granted. Native EDCTrainingState::None=0.
    // This read reports that state, never grants a token, learned ability, mastery or reward.
    answer('TRAINING_INFO_RES',{info:{state:0,classAbilityChoices:[],rewardChoices:[],characterClass:selected.class_id,isMaster:0},characters:this.store.listCharacters(context.accountId).map(c=>({characterId:c.id,nickname:{originalNickName:c.nickname,streamingModeNickName:c.nickname},characterClass:c.class_id,gender:c.gender,level:this.store.characterLoadout(context.accountId,c.id).state?.level??this.level,isMaster:0,hasLearn:0}))});break;
   }
   case 'C2S_CLASS_PERK_LIST_REQ':
   case 'C2S_CLASS_SKILL_LIST_REQ':
   case 'C2S_CLASS_SPELL_LIST_REQ':
   case 'C2S_CLASS_MUSIC_LIST_REQ':
   case 'C2S_CLASS_SHAPESHIFT_LIST_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const state=this.store.characterLoadout(context.accountId,context.selectedCharacter).state;
    if(name==='C2S_CLASS_PERK_LIST_REQ')answer('CLASS_PERK_LIST_RES',{perks:(state?.perkChoices||[]).map((perkId,i)=>({index:i+1,perkId}))});
    else if(name==='C2S_CLASS_SKILL_LIST_REQ')answer('CLASS_SKILL_LIST_RES',{skills:(state?.skillChoices||[]).map((skillId,i)=>({index:i+5,skillId}))});
    else if(name==='C2S_CLASS_SPELL_LIST_REQ')answer('CLASS_SPELL_LIST_RES',{spells:state?.spells||[]});
    else if(name==='C2S_CLASS_MUSIC_LIST_REQ')answer('CLASS_MUSIC_LIST_RES',{musics:state?.musics||[]});
    else answer('CLASS_SHAPESHIFT_LIST_RES',{shapeShifts:state?.shapeShifts||[]});break;
   }
   case 'C2S_CLASS_SPELL_SLOT_MOVE_REQ':
   case 'C2S_CLASS_SPELL_SEQUENCE_CHANGE_REQ':
   case 'C2S_CLASS_MUSIC_SLOT_MOVE_REQ':
   case 'C2S_CLASS_MUSIC_SEQUENCE_CHANGE_REQ':
   case 'C2S_CLASS_SHAPESHIFT_SLOT_MOVE_REQ':
   case 'C2S_CLASS_SHAPESHIFT_SEQUENCE_CHANGE_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const type=name.split('_')[2];
    const [key,idField,replyField]={
     SPELL:['spells','spellId','equipSpellList'],
     MUSIC:['musics','musicId','equipMusicList'],
     SHAPESHIFT:['shapeShifts','shapeShiftId','equipShapeShiftList']
    }[type];
    const sequence=name.endsWith('_SEQUENCE_CHANGE_REQ');
    const position=sequence?'sequenceIndex':'slotIndex';
    const destination=(sequence?request.dstSequenceIndex:request.dstSlotIndex)??0;
    const output=this.store.changeClassPreparation(context.accountId,context.selectedCharacter,key,idField,request[idField],position,destination);
    const failure={
     unavailable:'FAIL_GENERAL',unknown:'FAIL_CLASS_NOT_FOUND_'+type+'_ITEM',
     invalid:'FAIL_CLASS_NEW_ITEM_CONDITION'
    }[output.status];
    answer(name.slice(4,-4)+'_RES',{result:failure?this.generic[failure]:this.generic.SUCCESS,[replyField]:output.entries});
    break;
   }
   case 'C2S_MERCHANT_EXPRESS_LIST_REQ':{
    const infos=context.selectedCharacter?this.store.expressList(context.accountId,context.selectedCharacter):[];
    answer('MERCHANT_EXPRESS_LIST_RES',{infos});break;
   }
   case 'C2S_MERCHANT_EXPRESS_BUY_REQ':{
    answer('MERCHANT_EXPRESS_BUY_RES',{result:this.generic.FAIL_EXPRESS_NOT_FOUND_CONDITION});
    if(!context.selectedCharacter)break;
    try{
     const claim=this.store.claimExpress(context.accountId,context.selectedCharacter,request);
     body={result:this.generic.SUCCESS,...claim};
    }catch(error){
     body={result:this.generic[error.jewelerResult]??this.generic.FAIL_EXPRESS_NOT_FOUND_CONDITION};
     break;
    }
    const refresh='DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
    const character=this.store.getCharacter(context.accountId,context.selectedCharacter);
    postNotifications.push({commandId:this.commands.S2C_LOBBY_CHARACTER_INFO_RES,message:refresh,body:this.codec.encode(refresh,this.lobbyCharacterInfo(context.accountId,character))});
    break;
   }
   // No local merchant sales are recorded. Courier parcels are separate from buyback.
   case 'C2S_MERCHANT_BUY_BACK_LIST_REQ':answer('MERCHANT_BUY_BACK_LIST_RES',{result:this.generic.SUCCESS,buyBackInfos:[]});break;
   case 'C2S_MERCHANT_QUEST_LOG_LIST_REQ':answer('MERCHANT_QUEST_LOG_LIST_RES',{result:this.generic.SUCCESS,questList:[]});break;
   case 'C2S_MERCHANT_LIST_REQ':{
    const expressFlag=this.schema.enums['DC.Packet.SMERCHANT_INFO.FLAG'].values.EXPRESS;
    answer('MERCHANT_LIST_RES',{merchantList:this.merchantAssets.map(id=>({merchantId:'DesignDataMerchant:'+id,
     affinityId:'DesignDataMerchantAffinity:Id_MerchantAffinity_Neutral',
     ...(id==='Id_Merchant_Expressman'?{merchantFlag:expressFlag}:{})}))});break;
   }
   case 'C2S_MERCHANT_STOCK_BUY_ITEM_LIST_REQ':
   case 'C2S_MERCHANT_STOCK_SELL_BACK_ITEM_LIST_REQ':
   case 'C2S_MERCHANT_SERVICE_CRAFT_LIST_REQ':
   case 'C2S_MERCHANT_QUEST_LIST_INFO_REQ':{
    const advertised=this.merchantAssets.some(id=>request.merchantId==='DesignDataMerchant:'+id);
    const directory={result:advertised?this.generic.SUCCESS:this.generic.FAIL_MERCHANT_NO_OPEN};
    if(advertised&&context.selectedCharacter&&request.merchantId===nativeGoldsmith.merchantId){
     if(name==='C2S_MERCHANT_STOCK_BUY_ITEM_LIST_REQ'&&this.jewelerPreview)directory.stockList=[stockOffer()];
     if(name==='C2S_MERCHANT_SERVICE_CRAFT_LIST_REQ'){
      directory.stockCraftList=nativeGoldsmith.craft.map(({stockCraftId,stockUniqueId,itemId})=>({
       stockCraftId,stockUniqueId,itemInfo:{itemUniqueId:stockUniqueId,itemId,itemCount:1}
      }));
     }
     if(name==='C2S_MERCHANT_QUEST_LIST_INFO_REQ'){
      // The current store has no merchant quest progress. Every Goldsmith quest has an unmet prerequisite.
      const {LOCKED}=this.schema.enums['DC.Packet.SMERCHANT_QUEST_INFO.FLAG'].values;
      directory.chapters=nativeGoldsmith.chapters;
      directory.quests=nativeGoldsmith.quests.map(({questOrder,questId,chapterId,requiredQuestMerchantId,contentIds})=>({
       questOrder,questId,chapterId,requiredQuestMerchantId,questFlag:LOCKED,
       missions:contentIds.map(contentId=>({contentId,contentCurrentValue:0}))
      }));
     }
    }
    answer(name.slice(4).replace(/_REQ$/,'_RES'),directory);break;
   }
   case 'C2S_MERCHANT_SERVICE_CRAFT_REQ':answer('MERCHANT_SERVICE_CRAFT_RES',{result:this.generic.FAIL_MERCHANT_NO_OPEN});break;
   case 'C2S_MERCHANT_STOCK_SELL_BACK_REQ':{
    answer('MERCHANT_STOCK_SELL_BACK_RES',{});
    const sale=handleCollectorSale(this,context,request);
    encodedResponseBody=sale.body;
    operation=sale.operation;
    postNotifications.push(...sale.postNotifications);
    break;
   }
   case 'C2S_MERCHANT_STOCK_BUY_REQ':
   case 'C2S_MERCHANT_ITEM_SOCKET_ENCHANT_REQ':{
    answer(name.slice(4).replace(/_REQ$/,'_RES'),{result:this.generic.FAIL_MERCHANT_NO_OPEN});
    const buying=name==='C2S_MERCHANT_STOCK_BUY_REQ';
    if(!context.selectedCharacter||!this.merchantAssets.includes('Id_Merchant_Goldsmith')||(buying&&!this.jewelerPreview))break;
    try{
     const encodeResponse=result=>{
      try{return this.codec.encode(responseName,{result:this.generic.SUCCESS,...result});}
      catch{throw Object.assign(new Error('Stored item cannot be sent by the native enchant response'),{jewelerResult:'FAIL_GENERAL'});}
     };
     const applied=buying
      ?this.store.buyAffixCrystal(context.accountId,context.selectedCharacter,request,encodeResponse)
      :this.store.enchantInventoryItem(context.accountId,context.selectedCharacter,request,encodeResponse,{native:!this.jewelerPreview,affixRework:this.affixRework});
     encodedResponseBody=applied.body;
     operation={type:'merchant_enchant',accepted:true,mode:applied.mode};
    }catch(error){
     const failure=this.generic[error.jewelerResult];
     if(!Number.isInteger(failure))throw error;
     body.result=failure;operation={type:'merchant_enchant',accepted:false,reason:error.jewelerResult};
    }
    break;
   }
   case 'C2S_META_LOCATION_REQ':{
    // Location is an opaque uint32 UI position, not a capability or an
    // instruction to join a room. Only the current lobby channel tracks it.
    const location=request.location??0;
    if(!context.selectedCharacter&&![2,4,5,7].includes(location))
     throw Object.assign(new Error('Local lobby entry required'),{status:409});
    context.metaLocation=location;answer('META_LOCATION_RES',{location});break;
   }
   case 'C2S_CUSTOMIZE_INFO_REQ':answer('CUSTOMIZE_INFO_RES',{loopFlag:0,infos:[]});break;
   case 'C2S_NEWS_ENDPOINT_REQ':answer('NEWS_ENDPOINT_RES',{result:this.generic.SUCCESS,allUrl:'',recentUrl:'',articleUrl:''});break;
   case 'C2S_USER_HW_INFO_REQ':answer('USER_HW_INFO_RES',{});break;
   case 'C2S_ACCOUNT_CHARACTER_CREATE_REQ':{
    let result=this.generic.SUCCESS;const nickname=request.nickName||'',classId=request.characterClass||'',baseId=classId.split(':').at(-1);
    if(!nickname.trim())result=this.generic.FAIL_CHARACTER_NICKNAME_LENGTH_SHORTAGE;
    else if(!this.classAssets.has(baseId)||(classId!==baseId&&classId!=='DesignDataPlayerCharacter:'+baseId))result=this.generic.FAIL_CHATACTER_CLASS;
    else if(this.store.listCharacters(context.accountId).length>=this.slots)result=this.generic.FAIL_CHARACTER_MAX_COUNT;
    else if(this.store.db.prepare('SELECT id FROM characters WHERE nickname=?').get(nickname))result=this.generic.FAIL_DUPLICATE_NICKNAME;
    else if(![1,2].includes(request.gender??1))result=this.generic.FAIL_GENERAL;
    else this.store.createInitializedCharacter(context.accountId,{nickname,gender:request.gender??1},initializationPlan(classId));
    answer('ACCOUNT_CHARACTER_CREATE_RES',{result});break;
   }
   case 'C2S_ACCOUNT_CHARACTER_DELETE_REQ':{
    const id=request.characterId||'';
    const deleted=this.store.deleteCharacter(context.accountId,id);
    if(deleted&&context.selectedCharacter===id){
     context.selectedCharacter=null;
     context.nativeSelectionToken=null;
    }
    answer('ACCOUNT_CHARACTER_DELETE_RES',{result:deleted?this.generic.SUCCESS:this.generic.FAIL_GENERAL,usePlatformLink:0});break;
   }
   case 'C2S_ACCOUNT_CHARACTER_LIST_REQ':{
    const page=request.pageIndex??1,capacity=request.pageCapacity??this.slots;if(!Number.isSafeInteger(page)||page<0||!Number.isSafeInteger(capacity)||capacity<1||capacity>100)throw Object.assign(new Error('Unsupported pagination'),{status:400});const all=this.store.listCharacters(context.accountId),offset=Math.max(0,page-1)*capacity,characters=all.slice(offset,offset+capacity);answer('ACCOUNT_CHARACTER_LIST_RES',{totalCharacterCount:all.length,pageIndex:page,availableSlotCount:this.slots,slotInfos:Array.from({length:Math.min(capacity,Math.max(0,this.slots-offset))},(_,i)=>({orderIndex:offset+i,slotStatus:1})),characterList:characters.map((c,i)=>({orderIndex:offset+i,characterId:c.id,nickName:{originalNickName:c.nickname,streamingModeNickName:c.nickname},characterClass:c.class_id,createAt:BigInt(c.created_at),gender:c.gender,level:this.store.characterLoadout(context.accountId,c.id).state?.level??this.level}))});break;
   }
   case 'C2S_CHARACTER_SELECT_ENTER_REQ':answer('CHARACTER_SELECT_ENTER_RES',{result:this.generic.SUCCESS});break;
   case 'C2S_LOBBY_ENTER_REQ':{
    const character=this.store.getCharacter(context.accountId,request.characterId||'');context.nativeSelectionToken=this.nativeHandoff.select(context.accountId,character.id);context.selectedCharacter=character.id;answer('LOBBY_ENTER_RES',{result:this.generic.SUCCESS,accountId:context.accountId});break;
   }
   case 'C2S_BLOCK_CHARACTER_LIST_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    this.store.getCharacter(context.accountId,context.selectedCharacter);answer('BLOCK_CHARACTER_LIST_RES',{});break;
   }
   case 'C2S_LOBBY_CHARACTER_INFO_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const character=this.store.getCharacter(context.accountId,context.selectedCharacter);
    answer('LOBBY_CHARACTER_INFO_RES',this.lobbyCharacterInfo(context.accountId,character));break;
   }
   case 'C2S_LAST_GAME_ADVENTURE_RESULT_REQ':{
    if(!context.selectedCharacter)throw Object.assign(new Error('Local character selection required'),{status:409});
    const gameResult=context.worldSessionId&&this.store.latestGameResult(context.accountId,context.selectedCharacter,context.worldSessionId);
    if(!gameResult){answer('LAST_GAME_ADVENTURE_RESULT_RES',{result:this.generic.FAIL_NO_VALUE});break;}
    responseName='DC.Packet.SS2C_LAST_GAME_ADVENTURE_RESULT_RES';encodedResponseBody=gameResult.responseBody;break;
   }
   default:{
    const page=pageReply(this,context,name,request);
    if(!page)throw Object.assign(new Error('Command has no verified implementation: '+name),{status:501});
    answer(name.slice(4).replace(/_REQ$/,'_RES'),page);break;
   }
  }
 }
 const commandName=responseName.replace(/^DC.Packet.S/,'');const responseId=this.commands[commandName];if(responseId===undefined)throw new Error('Response command missing from descriptor');const notifications=[];if(this.customRoomUi&&name==='C2S_LOBBY_ENTER_REQ'&&body.result===this.generic.SUCCESS){for(const [suffix,value]of [['SERVICE_POLICY_NOT',{policyList:[{policyType:84,policyValue:1}]}],['CUSTOM_MATCH_ROOM_OPTIONS_NOT',this.customRoomUi.options()]]){const message='DC.Packet.SS2C_'+suffix;postNotifications.push({commandId:this.commands['S2C_'+suffix],message,body:this.codec.encode(message,value)});}const room=this.customRoomUi.rooms.get(context.accountId);if(room?.characterId===context.selectedCharacter){const suffix='CUSTOM_MATCH_ROOM_RESTORE_NOT',message='DC.Packet.SS2C_'+suffix;postNotifications.push({commandId:this.commands['S2C_'+suffix],message,body:this.codec.encode(message,{roomInfo:this.customRoomUi.info(room,this.store.getCharacter(context.accountId,context.selectedCharacter))})});}}if(name==='C2S_USER_HW_INFO_REQ'){const nickname=this.store.accountName(context.accountId);if(nickname){const message='DC.Packet.SS2C_FRIEND_INFO_NOT';notifications.push({commandId:this.commands.S2C_FRIEND_INFO_NOT,message,body:this.codec.encode(message,{accountNickname:nickname})});}}if(name==='C2S_ACCOUNT_CHARACTER_LIST_REQ'){const message='DC.Packet.SS2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT';notifications.push({commandId:this.commands.S2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT,message,body:this.codec.encode(message,{characterClassList:[...this.classAssets].map(characterClassId=>({characterClassId:'DesignDataPlayerCharacter:'+characterClassId,isOwned:1}))})});}if(name==='C2S_LOBBY_ENTER_REQ'&&body.result===this.generic.SUCCESS){const message='DC.Packet.SS2C_ACCOUNT_STATUS_NOT';notifications.push({commandId:this.commands.S2C_ACCOUNT_STATUS_NOT,message,body:this.codec.encode(message,{accountStatus:this.accountStatus,ownedDlcInfos:[]})});const character=this.store.getCharacter(context.accountId,context.selectedCharacter),characterInfo='DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';const initialLoadout=this.store.characterLoadout(context.accountId,character.id);if(initialLoadout.status==='ready'){const equipMessage='DC.Packet.SS2C_CLASS_EQUIP_INFO_RES';notifications.push({commandId:this.commands.S2C_CLASS_EQUIP_INFO_RES,message:equipMessage,body:this.codec.encode(equipMessage,{equips:initialLoadout.state.equips})});}notifications.push({commandId:this.commands.S2C_LOBBY_CHARACTER_INFO_RES,message:characterInfo,body:this.codec.encode(characterInfo,this.lobbyCharacterInfo(context.accountId,character))});}if(this.openDungeonProbe&&name==='C2S_LOBBY_ENTER_REQ'&&body.result===this.generic.SUCCESS){const message='DC.Packet.SS2C_OPEN_DUNGEON_INFO_NOT';notifications.push({commandId:this.commands.S2C_OPEN_DUNGEON_INFO_NOT,message,body:this.codec.encode(message,{infos:[{dungeonIndex:0,gameType:3,dungeonIdTag:'Id.Dungeon.Goblin.Normal',dungeonPoolInfos:[{gearPoolIndex:0,maxIncludingRarity:0,isLegendaryStatusOnly:0,entranceGoldFee:0,entranceLevel:1,isRequireFullParty:0}]}]})});}if(!this.openDungeonProbe&&name==='C2S_LOBBY_ENTER_REQ'&&body.result===this.generic.SUCCESS){const message='DC.Packet.SS2C_OPEN_DUNGEON_INFO_NOT';notifications.push({commandId:this.commands.S2C_OPEN_DUNGEON_INFO_NOT,message,body:this.codec.encode(message,{infos:this.dungeons})});
  if(!this.customRoomUi){
   // Wire policy 59 is the native ArenaEnabled policy (44).
   const policy='DC.Packet.SS2C_SERVICE_POLICY_NOT';
   const body=this.codec.encode(policy,{policyList:[{policyType:59,policyValue:1}]});
   notifications.push({commandId:this.commands.S2C_SERVICE_POLICY_NOT,message:policy,body});
   // The native lobby also requires a window. Use whole Unix seconds from just
   // after the epoch through the last representable second of FDateTime.
   const schedule='DC.Packet.SS2C_ARENA_SCHEDULE_NOT';
   const scheduleBody=this.codec.encode(schedule,{schedules:[{gameType:8,beginUnixTime:1n,endUnixTime:253402300799n}]});
   notifications.push({commandId:this.commands.S2C_ARENA_SCHEDULE_NOT,message:schedule,body:scheduleBody});
  }
 }return{commandId:responseId,message:responseName,body:encodedResponseBody??this.codec.encode(responseName,body),notifications,postNotifications,...(operation?{operation}:{})};
 }
}
module.exports={Application,protocolItem,nativeGoldsmithDirectorySHA256};




























